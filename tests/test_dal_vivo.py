"""Prove del collegamento dal vivo, con un Rack finto.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import json
import os
import queue
import threading
import time
from typing import ClassVar

import pytest

import dal_vivo
import griglia as g
import rack
from rack import PonteCaduto, RackAssente, RackGiaAperto

LARGHEZZE = {"VCO": 9, "VCF": 8, "Audio": 6, "AudioInterface2": 5}


class PonteFinto:
    def __init__(self, cade_su=None):
        self.moduli = {1: {"id": 1, "ponte": True, "larghezza": 3}}
        self.dimenticati = []
        self.posti = {}
        self.prossimo = 2
        self.richieste = []
        self.cade_su = cade_su
        self.versione = rack.PONTE_MINIMO

    def chiedi(self, cmd, **argomenti):
        self.richieste.append((cmd, argomenti))
        if cmd == self.cade_su:
            raise PonteCaduto("caduto per prova")
        if cmd == "ping":
            return {"ok": True, "rack": "VCV Rack 2.6.4", "ponte": self.versione}
        if cmd == "moduli":
            return {"ok": True, "moduli": list(self.moduli.values())}
        if cmd == "aggiungi":
            if argomenti["modello"] == "Mancante":
                return {"ok": False, "errore": "modulo non installato"}
            # Come il ponte 2.21.0: l'id chiesto se è libero, altrimenti uno nuovo.
            numero = argomenti.get("id")
            if numero is None or numero in self.moduli:
                while self.prossimo in self.moduli:
                    self.prossimo += 1
                numero, self.prossimo = self.prossimo, self.prossimo + 1
            modulo = {"id": numero, "larghezza": LARGHEZZE[argomenti["modello"]], "ponte": False}
            self.moduli[numero] = modulo
            return {"ok": True, "modulo": modulo}
        if cmd == "togli":
            del self.moduli[argomenti["id"]]
            if argomenti.get("dimentica"):
                self.dimenticati.append(argomenti["id"])
            return {"ok": True}
        if cmd == "disponi":
            self.posti = {m["id"]: (m["hp"], m["riga"]) for m in argomenti["moduli"]}
            return {"ok": True}
        if cmd == "stato":
            return {"ok": True, "frequenza": 48000.0}
        if cmd == "param":
            valore = 9.0 if "testo" in argomenti else argomenti["valore"]
            return {"ok": True, "parametro": {"indice": argomenti["indice"], "valore": valore, "testo": str(valore)}}
        if cmd == "info":
            return {"ok": True, "id": argomenti["id"], "parametri": []}
        if cmd == "letture":
            return {"ok": True, "testi": ["No device"], "led": [], "led_completi": True, "prese": []}
        if cmd == "osserva":
            return {"ok": True}
        if cmd == "spegni":
            return {"ok": True, "spento": argomenti["spento"]}
        if cmd == "periferiche":
            return {"ok": True, "porte": [{"indice": 0, "tipo": "midi", "canale": -1}]}
        if cmd == "periferica":
            if argomenti["indice"] != 0:
                return {"ok": False, "errore": "porta audio o MIDI inesistente"}
            return {"ok": True, "porta": {"indice": 0, "tipo": "midi", "canale": argomenti.get("canale", -1)}}
        if cmd == "esporta":
            moduli = [{"id": i, "plugin": "SoundClay" if m.get("ponte") else "Fundamental", "model": "Bridge" if m.get("ponte") else "VCO"}
                      for i, m in self.moduli.items()]
            return {"ok": True, "patch": {"version": "2.6.6", "modules": moduli, "cables": []}}
        if cmd == "collega":
            self.cavi = getattr(self, "cavi", {})
            capi = ("da", "uscita", "a", "ingresso")
            for c in self.cavi.values():
                if all(c[capo] == argomenti[capo] for capo in capi):
                    return {"ok": True, "cavo": c, "c_era": True}
            cavo = {"id": 100 + self.prossimo, **argomenti}
            self.prossimo += 1
            self.cavi[cavo["id"]] = cavo
            return {"ok": True, "cavo": cavo, "c_era": False}
        if cmd == "scollega":
            if self.cavi.pop(argomenti["id"], None) is None:
                return {"ok": False, "errore": "nessun cavo"}
            return {"ok": True}
        return {"ok": False, "errore": "sconosciuto"}

    def esigi(self, cmd, **argomenti):
        risposta = self.chiedi(cmd, **argomenti)
        if not risposta.get("ok"):
            raise RuntimeError(f"{cmd}: {risposta.get('errore')}")
        return risposta


class RackFinto:
    aperti = 0
    gia_aperto = False
    assente = False
    prossimo_ponte = None

    def __init__(self, cartella, eseguibile):
        self.ponte = None
        self.eseguibile = eseguibile

    def avvia(self, patch):
        if RackFinto.assente:
            raise RackAssente(self.eseguibile)
        if RackFinto.gia_aperto:
            raise RackGiaAperto("c'è già un Rack")
        RackFinto.aperti += 1
        self.ponte = RackFinto.prossimo_ponte or PonteFinto()
        RackFinto.prossimo_ponte = None
        RackFinto.ultimo = self.ponte
        return self.ponte

    def chiudi(self):
        RackFinto.aperti -= 1


@pytest.fixture
def collegamento(tmp_path, monkeypatch):
    compilato = tmp_path / "compilato"
    compilato.mkdir()
    (compilato / "plugin.json").write_text(json.dumps({"slug": "SoundClay", "version": rack.PONTE_MINIMO}), encoding="utf-8")
    notizie = []
    arrivata = threading.Condition()

    def notifica(evento, dati):
        with arrivata:
            notizie.append((evento, dati))
            arrivata.notify_all()
    RackFinto.aperti, RackFinto.gia_aperto, RackFinto.assente, RackFinto.prossimo_ponte = 0, False, False, None
    # La sorveglianza del carico la vuole solo la sua prova.
    monkeypatch.setattr(dal_vivo, "OGNI_QUANTO_IL_CARICO", None)
    vivo = dal_vivo.Collegamento(notifica, str(tmp_path / "rack"), str(compilato), fabbrica=RackFinto)

    def aspetta(evento, quante=1):
        with arrivata:
            assert arrivata.wait_for(lambda: sum(1 for e, _d in notizie if e == evento) >= quante, timeout=5), notizie
        return [d for e, d in notizie if e == evento][quante - 1]
    vivo.aspetta = aspetta
    vivo.notizie = notizie
    yield vivo
    vivo.chiudi(5)


def _o(modello):
    return g.Oggetto("Fundamental", modello, modello)


def test_disposizione_per_colonne():
    griglia = g.Griglia(4, 2)
    vco, vcf, audio = _o("VCO"), _o("VCF"), _o("Audio")
    vco.larghezza, vcf.larghezza, audio.larghezza = 9, 8, 6
    griglia.metti(0, 1, vco)
    griglia.metti(0, 0, vcf)
    griglia.metti(2, 0, audio)
    posti = {o.modello: (hp, fila) for o, hp, fila in dal_vivo.disposizione(dal_vivo.fotografia(griglia))}
    # La colonna A è larga quanto il VCO, la B, vuota, LARGHEZZA_VUOTA; la riga 2 è la prima fila.
    assert posti == {"VCO": (0, 0), "VCF": (0, 1), "Audio": (9 + dal_vivo.LARGHEZZA_VUOTA, 1)}


def test_le_case_vicine_si_toccano():
    """Dalla 2.6.1: un espansore resta attaccato al suo modulo anche dove la colonna è più larga di lui;
    una casa vuota li stacca, e dopo un vuoto si riparte dall'inizio della colonna."""
    griglia = g.Griglia(5, 2)
    larghi = {}
    for casa, larghezza in {(0, 0): 4, (1, 0): 3, (2, 0): 5, (4, 0): 6, (0, 1): 20, (1, 1): 10, (3, 1): 2}.items():
        larghi[casa] = _o("VCO")
        larghi[casa].larghezza = larghezza
        griglia.metti(*casa, larghi[casa])
    posti = {casa: (hp, fila) for o, hp, fila in dal_vivo.disposizione(dal_vivo.fotografia(griglia)) for casa in larghi if larghi[casa] is o}
    # La riga 1: tre attaccati, poi il vuoto della D, e la E comincia dov'è la sua colonna: 20 + 10 + 5 + 2.
    assert [posti[c, 0][0] for c in (0, 1, 2, 4)] == [0, 4, 7, 37]
    assert [posti[c, 1][0] for c in (0, 1, 3)] == [0, 20, 35]
    assert posti[0, 0][1] == 1 and posti[0, 1][1] == 0


def test_un_modulo_nasce_lontano_dagli_altri(collegamento):
    """Dalla 2.6.1: ognuno in una fila sua, finché non sono tutti disposti insieme."""
    griglia = g.Griglia()
    for x in range(3):
        griglia.metti(x, 0, _o("VCO"))
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    richieste = RackFinto.ultimo.richieste
    file = [a["riga"] for c, a in richieste if c == "aggiungi"]
    assert len(set(file)) == 3 and min(file) >= dal_vivo.FILA_DI_ATTESA > g.MASSIMO_RIGHE
    assert [c for c, _a in richieste if c in ("aggiungi", "disponi")] == ["aggiungi"] * 3 + ["disponi"]


def test_avvio_aggiunta_e_rimozione(collegamento, tmp_path):
    griglia = g.Griglia()
    collegamento.avvia(griglia)
    avviato = collegamento.aspetta("avviato")
    # Dalla 2.14.0 la notizia dice anche il ponte, che serve a sapere se la cache ha i suoi moduli.
    assert avviato.pop("ponte") == rack.PONTE_MINIMO
    assert avviato == {"rack": "VCV Rack 2.6.4", "moduli": 0, "tastiera": None, "scheda": None, "passati": []}
    assert (tmp_path / "rack" / dal_vivo.NOME_PATCH).exists()
    assert (tmp_path / "rack" / "plugins-win-x64" / "SoundClay" / "plugin.json").exists()
    vco, vcf = _o("VCO"), _o("VCF")
    griglia.metti(1, 0, vco)
    collegamento.aggiungi(vco, griglia)
    griglia.metti(2, 0, vcf)
    collegamento.aggiungi(vcf, griglia)
    collegamento.chiedi_stato()
    stato = collegamento.aspetta("stato")
    assert stato["moduli"] == 2 and stato["stato"] == "in funzione"
    ponte = RackFinto.ultimo
    assert (vco.id, vco.larghezza) == (2, 9)
    assert ponte.posti == {vco.id: (dal_vivo.LARGHEZZA_VUOTA, 1), vcf.id: (dal_vivo.LARGHEZZA_VUOTA + 9, 1), 1: (0, dal_vivo.RIGA_DEL_PONTE)}
    griglia.togli(1, 0)
    collegamento.togli(vco, griglia)
    collegamento.chiedi_stato()
    assert collegamento.aspetta("stato", 2)["moduli"] == 1
    assert vco.id is None
    assert ponte.posti[vcf.id] == (2 * dal_vivo.LARGHEZZA_VUOTA, 1)


def test_la_playlist_non_torna_indietro(collegamento, monkeypatch):
    """Chi cambia la playlist la scrive subito nell'oggetto: quando Rack risponde, può essere già cambiata ancora."""
    griglia = g.Griglia()
    vco = _o("VCO")
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    vco.opzioni["playlist"] = ["nuova"]
    monkeypatch.setattr(collegamento, "_metti_opzioni", lambda _oggetto, _scelte: {"ok": True})
    risposte = queue.Queue()
    collegamento.opzioni(vco, {"playlist": ["vecchia"]}, lambda *esito: risposte.put(esito), ricorda=False)
    assert risposte.get(timeout=5)[1] is None and vco.opzioni["playlist"] == ["nuova"]
    collegamento.opzioni(vco, {"playlist": ["vecchia"]}, lambda *esito: risposte.put(esito))
    assert risposte.get(timeout=5)[1] is None and vco.opzioni["playlist"] == ["vecchia"]


def test_errore_e_caduta(collegamento):
    griglia = g.Griglia()
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    mancante = _o("Mancante")
    griglia.metti(0, 0, mancante)
    collegamento.aggiungi(mancante, griglia)
    oggetto, testo = collegamento.aspetta("non_creato")
    assert oggetto is mancante and "modulo non installato" in testo
    RackFinto.ultimo.cade_su = "disponi"
    collegamento.disponi(griglia)
    assert collegamento.aspetta("caduto") == "caduto per prova"
    assert collegamento.stato_rack == "caduto" and RackFinto.aperti == 0
    # Riavviando, gli oggetti della griglia rinascono in Rack.
    vco = _o("VCO")
    griglia.togli(0, 0)
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    assert collegamento.aspetta("avviato", 2)["moduli"] == 1
    assert vco.id == 2 and RackFinto.aperti == 1


def test_rack_gia_aperto(collegamento):
    RackFinto.gia_aperto = True
    collegamento.avvia(g.Griglia())
    assert "già un Rack" in collegamento.aspetta("non_avviato")
    assert collegamento.stato_rack == "non avviato"


def test_rack_assente(collegamento):
    RackFinto.assente = True
    collegamento.avvia(g.Griglia())
    assert collegamento.aspetta("rack_assente") == collegamento.eseguibile
    assert collegamento.stato_rack == "non avviato"


def test_ponte_uguale_non_si_reinstalla(tmp_path, monkeypatch):
    import rack
    compilato = tmp_path / "compilato"
    compilato.mkdir()
    (compilato / "plugin.dll").write_bytes(b"uno")
    rack.installa_ponte(str(tmp_path / "rack"), str(compilato))
    installato = tmp_path / "rack" / "plugins-win-x64" / "SoundClay" / "plugin.dll"
    assert installato.read_bytes() == b"uno"

    def bloccato(*_argomenti, **_opzioni):
        raise PermissionError("bloccato")
    monkeypatch.setattr(rack.shutil, "rmtree", bloccato)
    # Uguale: non si cancella niente, e il blocco non si vede.
    rack.installa_ponte(str(tmp_path / "rack"), str(compilato))
    # Di un'altra grandezza: scritti nello stesso istante, due file grandi uguali sembrerebbero lo stesso.
    (compilato / "plugin.dll").write_bytes(b"due, compilato dopo")
    monkeypatch.setattr(rack.time, "sleep", lambda _s: None)
    with pytest.raises(PermissionError):
        rack.installa_ponte(str(tmp_path / "rack"), str(compilato), tentativi=2)


def test_parametri_e_ripristino(collegamento):
    griglia = g.Griglia()
    vco = _o("VCO")
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    risposte = []
    arrivata = threading.Event()

    def richiamo(dati, problema):
        risposte.append((dati, problema))
        arrivata.set()
    collegamento.param(vco, 2, richiamo, testo="440")
    assert arrivata.wait(5)
    assert risposte[-1] == ({"indice": 2, "valore": 9.0, "testo": "9"}, None)
    assert vco.valori == {2: 9.0}
    arrivata.clear()
    collegamento.info(vco, richiamo)
    assert arrivata.wait(5) and risposte[-1][0]["id"] == vco.id
    # Riavviando, il VCO rinasce col suo valore.
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato", 2)
    assert ("param", {"id": vco.id, "indice": 2, "valore": 9.0}) in RackFinto.ultimo.richieste
    arrivata.clear()
    collegamento.letture(vco, richiamo)
    assert arrivata.wait(5) and risposte[-1][0]["testi"] == ["No device"]
    collegamento.smetti_di_osservare()
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert ("letture", {"id": vco.id}) in RackFinto.ultimo.richieste
    assert ("osserva", {}) in RackFinto.ultimo.richieste
    collegamento.ferma(5)
    arrivata.clear()
    collegamento.letture(vco, richiamo)
    assert arrivata.wait(5) and risposte[-1] == (None, "Rack non è in funzione")
    arrivata.clear()
    collegamento.info(vco, richiamo)
    assert arrivata.wait(5) and risposte[-1] == (None, "Rack non è in funzione")


def test_cavi_e_riavvio(collegamento):
    griglia = g.Griglia()
    vco, vcf, audio = _o("VCO"), _o("VCF"), _o("Audio")
    for x, o in enumerate((vco, vcf, audio)):
        griglia.metti(x, 0, o)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    primo, _altri = griglia.collega(vco, 0, audio, 0)
    collegamento.collega(primo)
    # Dalla 2.5.0 il secondo cavo sullo stesso ingresso si aggiunge, anche in Rack.
    secondo, altri = griglia.collega(vcf, 0, audio, 0)
    assert altri == [primo]
    collegamento.collega(secondo)
    terzo, _altri = griglia.collega(vco, 0, vcf, 0)
    collegamento.collega(terzo)
    collegamento.scollega(terzo)
    griglia.scollega(terzo)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    ponte = RackFinto.ultimo
    assert terzo.id is None and {primo.id, secondo.id} == set(ponte.cavi)
    assert [(c["da"], c["a"]) for c in ponte.cavi.values()] == [(vco.id, audio.id), (vcf.id, audio.id)]
    # Riavviando, i cavi rinascono dopo gli oggetti, con gli id nuovi.
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato", 2)
    ponte = RackFinto.ultimo
    assert [(c["da"], c["uscita"], c["a"], c["ingresso"]) for c in ponte.cavi.values()] == [(vco.id, 0, audio.id, 0), (vcf.id, 0, audio.id, 0)]
    assert [primo.id, secondo.id] == list(ponte.cavi)
    comandi = [cmd for cmd, _a in ponte.richieste]
    assert comandi.index("collega") > max(i for i, cmd in enumerate(comandi) if cmd == "aggiungi")


def test_ferma_e_pausa(collegamento):
    griglia = g.Griglia()
    vco = _o("VCO")
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    assert collegamento.ferma(5)
    assert RackFinto.aperti == 0 and collegamento.stato_rack == "fermo"
    collegamento.pausa(lambda: "fatto", griglia)
    assert collegamento.aspetta("lavoro") == ("fatto", None)
    assert collegamento.aspetta("avviato", 2)["moduli"] == 1
    assert RackFinto.aperti == 1


def test_mentre_legge_i_nomi_rack_e_in_avvio(collegamento):
    """Dalla 2.11.1: durante la pausa e la ripartenza chi vuole Rack fermo, come la libreria dei plugin,
    lo vede in avvio e lo aspetta; chiudendo il programma a metà, Rack non riparte e nessuno avvisa."""
    griglia, stati = g.Griglia(), []
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    collegamento.pausa(lambda: stati.append(collegamento.stato_rack) or "fatto", griglia)
    assert collegamento.aspetta("lavoro") == ("fatto", None) and stati == ["in avvio"]
    collegamento.aspetta("avviato", 2)
    assert collegamento.stato_rack == "in funzione"
    avvii, inizio, fine = len(collegamento.notizie), threading.Event(), threading.Event()
    collegamento.pausa(lambda: inizio.set() or fine.wait(5), griglia)
    assert inizio.wait(5)
    collegamento._in_chiusura.set()
    fine.set()
    collegamento.chiudi(5)
    assert [evento for evento, _dati in collegamento.notizie[avvii:]] == ["chiuso"] and RackFinto.aperti == 0


def test_preset_esporta_e_carica(collegamento):
    griglia = g.Griglia()
    vco = _o("VCO")
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    patch, foto = collegamento.esporta_e_aspetta(griglia, 5)
    assert [m["model"] for m in patch["modules"]] == ["Bridge", "VCO"]
    assert foto["case"] == [(vco, 0, 0)]
    # Un preset aperto: il vecchio esce da Rack, il nuovo nasce col suo stato salvato.
    nuova = g.Griglia()
    vcf = _o("VCF")
    vcf.salvato = {"id": 70, "plugin": "Fundamental", "model": "VCF", "params": [{"value": 0.4, "id": 0}]}
    nuova.metti(1, 1, vcf)
    collegamento.carica(griglia.case.values(), nuova)
    assert collegamento.aspetta("caricato") == 1
    ponte = RackFinto.ultimo
    assert vco.id is None and vcf.id is not None
    aggiunta = [a for c, a in ponte.richieste if c == "aggiungi"][-1]
    assert aggiunta["json"] == vcf.salvato
    assert ("togli", {"id": 2, "dimentica": True}) in ponte.richieste


def test_esporta_senza_rack(collegamento):
    assert collegamento.esporta_e_aspetta(g.Griglia(), 5) is None


def test_periferiche(collegamento):
    griglia = g.Griglia()
    midi = _o("VCO")
    griglia.metti(0, 0, midi)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append((dati, problema))
        if len(risposte) == 3:
            fatto.set()
    collegamento.periferiche(midi, richiamo)
    collegamento.periferica(midi, 0, richiamo, canale=3)
    collegamento.periferica(midi, 4, richiamo, canale=3)
    assert fatto.wait(5)
    assert risposte[0] == ([{"indice": 0, "tipo": "midi", "canale": -1}], None)
    assert risposte[1] == ({"indice": 0, "tipo": "midi", "canale": 3}, None)
    assert risposte[2] == (None, "porta audio o MIDI inesistente")
    assert ("periferica", {"id": midi.id, "indice": 0, "canale": 3}) in RackFinto.ultimo.richieste

class PonteConTastiera(PonteFinto):
    """Un ponte i cui moduli hanno un ingresso MIDI, col driver SoundClay fra le scelte."""

    def chiedi(self, cmd, **argomenti):
        if cmd == "periferiche":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "porte": [{"indice": 0, "tipo": "midi", "ingresso": True, "driver": 1, "dispositivo": -1,
                                           "drivers": [{"id": 1, "nome": "Windows MIDI"}, {"id": 5371, "nome": "SoundClay"}]},
                                          {"indice": 1, "tipo": "midi", "ingresso": False, "driver": 1, "dispositivo": -1,
                                           "drivers": [{"id": 1, "nome": "Windows MIDI"}]}]}
        if cmd == "periferica":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "porta": {"indice": argomenti["indice"], "tipo": "midi", "ingresso": True,
                                          "driver": argomenti.get("driver", 1), "dispositivo": argomenti.get("dispositivo", 0), "canale": -1}}
        return super().chiedi(cmd, **argomenti)


def _scelte(ponte):
    return [a for c, a in ponte.richieste if c == "periferica"]


def test_modulo_nuovo_ascolta_la_tastiera(collegamento):
    RackFinto.prossimo_ponte = PonteConTastiera()
    griglia = g.Griglia()
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    vco = _o("VCO")
    griglia.metti(0, 0, vco)
    collegamento.aggiungi(vco, griglia)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    # Solo l'ingresso MIDI va sulla tastiera; l'uscita resta com'è.
    assert _scelte(RackFinto.ultimo) == [{"id": vco.id, "indice": 0, "driver": 5371, "dispositivo": 0}]
    assert vco.periferiche == {}


def test_modulo_da_preset_tiene_la_sua_periferica(collegamento):
    RackFinto.prossimo_ponte = PonteConTastiera()
    griglia = g.Griglia()
    vco = _o("VCO")
    vco.salvato = {"plugin": "Fundamental", "model": "VCO"}
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    assert _scelte(RackFinto.ultimo) == []


def test_periferiche_scelte_tornano_alla_rinascita(collegamento):
    RackFinto.prossimo_ponte = PonteConTastiera()
    griglia = g.Griglia()
    vco = _o("VCO")
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    fatto = threading.Event()
    collegamento.periferica(vco, 0, lambda dati, problema: fatto.set(), driver=1, dispositivo=2)
    assert fatto.wait(5)
    assert vco.periferiche == {0: {"driver": 1, "dispositivo": 2, "canale": -1}}
    RackFinto.prossimo_ponte = PonteConTastiera()
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato", 2)
    # Rinascendo, il modulo riprende la tastiera vera, e la virtuale non lo tocca.
    assert _scelte(RackFinto.ultimo) == [{"id": vco.id, "indice": 0, "driver": 1, "dispositivo": 2, "canale": -1}]


class PonteConAudio(PonteFinto):
    """Un ponte i cui moduli hanno una porta audio, con due driver: DirectSound, quello di
    partenza, e WASAPI, con due dispositivi."""

    def __init__(self):
        super().__init__()
        self.porte = {}
        self.dispositivi = {3: ["Primario"], 6: ["Cuffie", "Altoparlanti (Realtek) 2", "Microfono (Realtek)"]}

    def _porta(self, id_modulo):
        stato = self.porte.setdefault(id_modulo, {"driver": 3, "dispositivo": -1, "frequenza": 44100.0, "blocco": 256})
        nomi = self.dispositivi[stato["driver"]]
        return {"indice": 0, "tipo": "audio", **stato, "nome_driver": {3: "DirectSound", 6: "WASAPI"}[stato["driver"]],
                "nome_dispositivo": nomi[stato["dispositivo"]] if stato["dispositivo"] >= 0 else "",
                "drivers": [{"id": 3, "nome": "DirectSound"}, {"id": 6, "nome": "WASAPI"}],
                "dispositivi": [{"id": i, "nome": n, "ingressi": 2 * n.startswith("Microfono"), "uscite": 2 * (not n.startswith("Microfono"))}
                                for i, n in enumerate(nomi)],
                "frequenze": [44100.0, 48000.0], "blocchi": [256, 512]}

    def chiedi(self, cmd, **argomenti):
        if cmd == "periferiche":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "porte": [self._porta(argomenti["id"])]}
        if cmd == "periferica":
            self.richieste.append((cmd, argomenti))
            stato = self.porte.setdefault(argomenti["id"], {"driver": 3, "dispositivo": -1, "frequenza": 44100.0, "blocco": 256})
            if "driver" in argomenti:
                stato.update(driver=argomenti["driver"], dispositivo=-1)
            stato.update({k: argomenti[k] for k in ("dispositivo", "frequenza", "blocco") if k in argomenti})
            return {"ok": True, "porta": self._porta(argomenti["id"])}
        return super().chiedi(cmd, **argomenti)


def test_modulo_audio_nuovo_sulla_scheda_ricordata(collegamento):
    RackFinto.prossimo_ponte = PonteConAudio()
    collegamento.scheda_audio = {"nome_driver": "WASAPI", "nome_dispositivo": "Altoparlanti (Realtek) 1",
                                 "frequenza": 48000.0, "blocco": 512}
    griglia = g.Griglia()
    audio = _o("Audio")
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    # Prima il driver, poi il dispositivo, ritrovato anche col numero cambiato, poi frequenza e blocco.
    assert _scelte(RackFinto.ultimo) == [{"id": audio.id, "indice": 0, "driver": 6}, {"id": audio.id, "indice": 0, "dispositivo": 1},
                                         {"id": audio.id, "indice": 0, "frequenza": 48000.0, "blocco": 512}]
    assert audio.periferiche == {}
    assert not [e for e, _d in collegamento.notizie if e == "scheda_assente"]


def test_scheda_ricordata_assente(collegamento):
    RackFinto.prossimo_ponte = PonteConAudio()
    collegamento.scheda_audio = {"nome_driver": "WASAPI", "nome_dispositivo": "Monitor"}
    griglia = g.Griglia()
    griglia.metti(0, 0, _o("Audio"))
    collegamento.avvia(griglia)
    # All'avvio si dice con Rack pronto; per un modulo aggiunto dopo, da sola.
    assert collegamento.aspetta("avviato")["scheda"] == "Monitor"
    assert len(_scelte(RackFinto.ultimo)) == 1
    audio = _o("Audio")
    griglia.metti(1, 0, audio)
    collegamento.aggiungi(audio, griglia)
    assert collegamento.aspetta("scheda_assente") == "Monitor"


def test_senza_scheda_ricordata_e_da_preset(collegamento):
    RackFinto.prossimo_ponte = PonteConAudio()
    griglia = g.Griglia()
    griglia.metti(0, 0, _o("Audio"))
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    assert _scelte(RackFinto.ultimo) == []
    # Da un preset: l'Audio senza scheda prende quella ricordata, quello con la sua la tiene.
    collegamento.scheda_audio = {"nome_driver": "WASAPI", "nome_dispositivo": "Cuffie"}
    for gia_scelta, attese in ((False, 2), (True, 0)):
        ponte = RackFinto.prossimo_ponte = PonteConAudio()
        if gia_scelta:
            ponte.porte[2] = {"driver": 6, "dispositivo": 1, "frequenza": 44100.0, "blocco": 256}
        audio = _o("Audio")
        audio.salvato = {"plugin": "Core", "model": "AudioInterface2"}
        griglia = g.Griglia()
        griglia.metti(0, 0, audio)
        collegamento.avvia(griglia)
        collegamento.aspetta("avviato", 2 + gia_scelta)
        assert audio.id == 2
        assert len(_scelte(ponte)) == attese


def test_scheda_scelta_nel_fronte_si_ricorda(collegamento):
    RackFinto.prossimo_ponte = PonteConAudio()
    griglia = g.Griglia()
    audio = _o("Audio")
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    collegamento.periferica(audio, 0, lambda dati, problema: None, driver=6)
    collegamento.periferica(audio, 0, lambda dati, problema: None, dispositivo=0)
    scheda = collegamento.aspetta("scheda_audio")
    assert scheda == {"nome_driver": "WASAPI", "nome_dispositivo": "Cuffie", "frequenza": 44100.0, "blocco": 256}
    assert collegamento.scheda_audio == scheda
    # La stessa scelta, di nuovo, non si annuncia un'altra volta.
    collegamento.periferica(audio, 0, lambda dati, problema: None, blocco=256)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert sum(1 for e, _d in collegamento.notizie if e == "scheda_audio") == 1
    # Un microfono non diventa la scheda delle griglie nuove: da lì non si sente niente.
    collegamento.periferica(audio, 0, lambda dati, problema: None, dispositivo=2)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato", 2)
    assert collegamento.scheda_audio == scheda


def test_un_microfono_ricordato_si_dimentica(collegamento):
    """Prima della 2.21.2 un microfono scelto in un secondo Audio 2 diventava la scheda ricordata."""
    RackFinto.prossimo_ponte = PonteConAudio()
    collegamento.scheda_audio = {"nome_driver": "WASAPI", "nome_dispositivo": "Microfono (Realtek)"}
    griglia = g.Griglia()
    griglia.metti(0, 0, _o("Audio"))
    collegamento.avvia(griglia)
    assert collegamento.aspetta("scheda_muta") == "Microfono (Realtek)"
    collegamento.aspetta("avviato")
    assert collegamento.scheda_audio is None and not any("dispositivo" in s for s in _scelte(RackFinto.ultimo))


class PonteConDati(PonteFinto):
    """Moduli coi dati di un MIDI to CV, che come il vero rimette pwRange a 0 se manca."""

    def __init__(self):
        super().__init__()
        self.dati = {}

    def chiedi(self, cmd, **argomenti):
        if cmd == "info":
            self.richieste.append((cmd, argomenti))
            dati = self.dati.setdefault(argomenti["id"], {"channels": 1, "pwRange": 0.0, "midi": {"driver": 5371}})
            return {"ok": True, "id": argomenti["id"], "parametri": [], "dati": dict(dati)}
        if cmd == "dati":
            self.richieste.append((cmd, argomenti))
            nuovi = {"pwRange": 0.0, **argomenti["dati"]}
            self.dati.setdefault(argomenti["id"], {}).update(nuovi)
            return {"ok": True, "dati": dict(self.dati[argomenti["id"]])}
        return super().chiedi(cmd, **argomenti)


def test_opzioni_e_rinascita(collegamento):
    RackFinto.prossimo_ponte = PonteConDati()
    griglia = g.Griglia()
    midi = _o("VCO")
    griglia.metti(0, 0, midi)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append(dati)
        fatto.set()
    collegamento.opzioni(midi, {"channels": 8}, richiamo)
    assert fatto.wait(5)
    fatto.clear()
    collegamento.opzioni(midi, {"pwRange": 2.0}, richiamo)
    assert fatto.wait(5)
    # La seconda scrittura non perde la prima, e la porta MIDI non si riscrive.
    assert risposte[-1]["channels"] == 8 and risposte[-1]["pwRange"] == 2.0
    assert all("midi" not in a["dati"] for c, a in RackFinto.ultimo.richieste if c == "dati")
    assert midi.opzioni == {"channels": 8, "pwRange": 2.0}
    # Rinascendo, il modulo riprende le sue opzioni.
    RackFinto.prossimo_ponte = PonteConDati()
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato", 2)
    assert RackFinto.ultimo.dati[midi.id]["channels"] == 8 and RackFinto.ultimo.dati[midi.id]["pwRange"] == 2.0


def test_messaggio(collegamento):
    collegamento.avvia(g.Griglia())
    collegamento.aspetta("avviato")
    collegamento.messaggio(0xE0, 0, 64)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert ("messaggio", {"byte": [0xE0, 0, 64]}) in RackFinto.ultimo.richieste


class PonteConLevel(PonteFinto):
    """Un modulo col Level dell'Audio 2 a 1, il parametro 0."""

    def chiedi(self, cmd, **argomenti):
        if cmd == "info":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "id": argomenti["id"], "parametri": [{"indice": 0, "valore": 1.0, "testo": "0", "unita": " dB"}]}
        return super().chiedi(cmd, **argomenti)


def test_regola(collegamento):
    RackFinto.prossimo_ponte = PonteConLevel()
    griglia = g.Griglia()
    uscita = _o("VCO")
    griglia.metti(0, 0, uscita)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append((dati, problema))
        fatto.set()
    collegamento.regola(uscita, 0, lambda valore: valore * 2, richiamo)
    assert fatto.wait(5)
    assert risposte[-1][0]["valore"] == 2.0 and uscita.valori[0] == 2.0
    fatto.clear()
    collegamento.regola(uscita, 0, lambda valore: None, richiamo)
    assert fatto.wait(5)
    assert risposte[-1][0]["limite"] and risposte[-1][0]["valore"] == 1.0
    fatto.clear()
    collegamento.regola(uscita, 3, lambda valore: valore, richiamo)
    assert fatto.wait(5)
    assert risposte[-1][0] is None and "3" in risposte[-1][1]


def test_nota(collegamento):
    collegamento.avvia(g.Griglia())
    collegamento.aspetta("avviato")
    collegamento.nota(60, 127)
    collegamento.nota(60, 0)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert [a for c, a in RackFinto.ultimo.richieste if c == "nota"] == [{"nota": 60, "velocita": 127}, {"nota": 60, "velocita": 0}]


class PonteConTastieraVera(PonteFinto):
    """Un ponte con due tastiere MIDI vere collegate e l'inoltro del ponte 2.9.0."""

    def __init__(self):
        super().__init__()
        self.inoltro = (-1, -1)

    def chiedi(self, cmd, **argomenti):
        if cmd != "tastiera":
            return super().chiedi(cmd, **argomenti)
        self.richieste.append((cmd, argomenti))
        if "dispositivo" in argomenti:
            self.inoltro = (argomenti.get("driver", -1), argomenti["dispositivo"]) if argomenti["dispositivo"] >= 0 else (-1, -1)
        dispositivi = [{"driver": 0, "nome_driver": "Windows MIDI", "dispositivo": i, "nome_dispositivo": nome}
                       for i, nome in enumerate(("Piano 0", "Pad 1"))]
        return {"ok": True, "tastiera": {"driver": self.inoltro[0], "dispositivo": self.inoltro[1], "dispositivi": dispositivi}}


def test_tastiera_vera_ricordata_all_avvio(collegamento):
    RackFinto.prossimo_ponte = PonteConTastieraVera()
    collegamento.tastiera_vera = {"nome_driver": "Windows MIDI", "nome_dispositivo": "Pad 1"}
    collegamento.avvia(g.Griglia())
    assert collegamento.aspetta("avviato")["tastiera"] == ("Pad 1", True)
    assert RackFinto.ultimo.inoltro == (0, 1)
    # Scollegata, non si trova: lo si dice, e l'inoltro resta spento.
    RackFinto.prossimo_ponte = PonteConTastieraVera()
    collegamento.tastiera_vera = {"nome_driver": "Windows MIDI", "nome_dispositivo": "Organo"}
    collegamento.avvia(g.Griglia())
    assert collegamento.aspetta("avviato", 2)["tastiera"] == ("Organo", False)
    assert RackFinto.ultimo.inoltro == (-1, -1)
    # Windows ha cambiato il numero della porta: la tastiera si ritrova lo stesso.
    RackFinto.prossimo_ponte = PonteConTastieraVera()
    collegamento.tastiera_vera = {"nome_driver": "Windows MIDI", "nome_dispositivo": "Pad 3"}
    collegamento.avvia(g.Griglia())
    assert collegamento.aspetta("avviato", 3)["tastiera"] == ("Pad 3", True)
    assert RackFinto.ultimo.inoltro == (0, 1)


def test_tastiera_scelta_e_lasciata(collegamento):
    RackFinto.prossimo_ponte = PonteConTastieraVera()
    collegamento.avvia(g.Griglia())
    collegamento.aspetta("avviato")
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append((dati, problema))
        if len(risposte) == 3:
            fatto.set()
    collegamento.tastiera(richiamo)
    collegamento.tastiera(richiamo, driver=0, dispositivo=0)
    collegamento.tastiera(richiamo, dispositivo=-1)
    assert fatto.wait(5)
    assert [d["dispositivo"] for d, _p in risposte] == [-1, 0, -1]
    assert ("tastiera", {"dispositivo": -1}) in RackFinto.ultimo.richieste


class PonteConDueSchede(PonteConAudio):
    """Le frequenze di ogni dispositivo, i blocchi da 64 in su, e chi dà il tempo al motore: il primo che trova il posto
    libero. Un dispositivo che si chiude o si riapre lo lascia. Uno pigro non lo prende mai."""

    frequenze = ([44100.0, 48000.0], [44100.0, 48000.0], [44100.0, 48000.0])
    principale, pigri, occupati = None, (), ()
    # Il blocco più grande di un dispositivo che lo limita, come certi driver ASIO.
    massimi: ClassVar[dict] = {}

    def _porta(self, id_modulo):
        porta = super()._porta(id_modulo)
        return {**porta, "blocchi": [64, 256, 1024, 2048], "frequenze": self.frequenze[porta["dispositivo"]] if porta["dispositivo"] >= 0 else []}

    def chiedi(self, cmd, **argomenti):
        if cmd == "stato":
            if self.principale is None:
                self.principale = next((i for i, p in sorted(self.porte.items()) if p["dispositivo"] >= 0 and i in self.moduli and i not in self.pigri), None)
            return {**super().chiedi(cmd, **argomenti), "principale": self.principale}
        if cmd in ("periferica", "inizializza", "dati") and argomenti["id"] == self.principale:
            self.principale = None
        if cmd == "inizializza":
            return {"ok": True}
        if cmd == "dati":
            return {"ok": True, "dati": argomenti["dati"]}
        if cmd == "periferica" and argomenti.get("dispositivo") in self.occupati:
            return {"ok": False, "errore": "la scheda audio non si apre", "porta": self._porta(argomenti["id"])}
        risposta = super().chiedi(cmd, **argomenti)
        stato = self.porte.get(argomenti.get("id"), {})
        if cmd == "periferica" and stato.get("dispositivo") in self.massimi:
            stato["blocco"] = min(stato["blocco"], self.massimi[stato["dispositivo"]])
            risposta["porta"] = self._porta(argomenti["id"])
        return risposta


def _griglia_con_due_audio(ponte, prima, seconda):
    """Due Audio 2, coi loro stati già in Rack: (griglia, primo, secondo)."""
    ponte.porte = {2: {"driver": 6, **prima}, 3: {"driver": 6, **seconda}}
    griglia = g.Griglia(3, 1)
    audio = [g.Oggetto("Core", "AudioInterface2", "Audio 2", proprio=nome, salvato={"plugin": "Core", "model": "AudioInterface2"}) for nome in ("Primo", "Secondo")]
    for colonna, oggetto in enumerate(audio):
        griglia.metti(colonna, 0, oggetto)
    return griglia, *audio


def _stato_audio(ponte, oggetto):
    return tuple(ponte.porte[oggetto.id][k] for k in ("frequenza", "blocco"))


def test_due_schede_si_accordano(collegamento):
    """Dalla 3.2.0, chiesto da Gabriele: con due dispositivi la stessa frequenza; il tempo lo dà quello da cui si sente, che
    tiene il suo blocco, e l'altro va a 1024, o il suono gracchia."""
    ponte = RackFinto.prossimo_ponte = PonteConDueSchede()
    # Il microfono, il dispositivo 2, è il primo, e prenderebbe lui il tempo; la frequenza la dà quello da cui si sente.
    griglia, microfono, cuffie = _griglia_con_due_audio(ponte, {"dispositivo": 2, "frequenza": 48000.0, "blocco": 64}, {"dispositivo": 0, "frequenza": 44100.0, "blocco": 64})
    collegamento.avvia(griglia)
    assert collegamento.aspetta("schede_accordate") == {"schede": 2, "frequenza": 44100.0, "blocco": 1024, "chi": [microfono], "discordi": False}
    collegamento.aspetta("avviato")
    assert _stato_audio(ponte, microfono) == (44100.0, 1024) and _stato_audio(ponte, cuffie) == (44100.0, 64)
    assert ponte.principale == cuffie.id and ponte.porte[microfono.id]["dispositivo"] == 2
    # Aprire una patch non la fa sembrare cambiata.
    assert microfono.periferiche == cuffie.periferiche == {}
    # Chi cambia la frequenza di uno comanda gli altri, e il tempo torna a chi si sente, che riaprendosi l'aveva lasciato.
    porte = []
    collegamento.scheda_audio = {"nome_driver": "WASAPI", "nome_dispositivo": "Cuffie", "frequenza": 44100.0, "blocco": 64}
    collegamento.periferica(microfono, 0, lambda porta, problema: porte.append(porta), frequenza=48000.0)
    assert collegamento.aspetta("schede_accordate", 2) == {"schede": 2, "frequenza": 48000.0, "blocco": None, "chi": [], "discordi": False}
    assert _stato_audio(ponte, microfono) == (48000.0, 1024) and _stato_audio(ponte, cuffie) == (48000.0, 64) and ponte.principale == cuffie.id
    # Un blocco piccolo al microfono torna grande, e chi l'ha scelto lo vede.
    collegamento.periferica(microfono, 0, lambda porta, problema: porte.append(porta), blocco=64)
    assert collegamento.aspetta("schede_accordate", 3) == {"schede": 2, "frequenza": None, "blocco": 1024, "chi": [microfono], "discordi": False}
    assert porte[-1]["blocco"] == 1024 and microfono.periferiche[0]["blocco"] == 1024
    # Quello di chi si sente resta come lo si vuole, senza avvisi, e si ricorda per le griglie nuove.
    collegamento.periferica(cuffie, 0, lambda porta, problema: porte.append(porta), blocco=256)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert porte[-1]["blocco"] == 256 and _stato_audio(ponte, cuffie) == (48000.0, 256) and ponte.principale == cuffie.id
    assert _stato_audio(ponte, microfono) == (48000.0, 1024) and collegamento.scheda_audio["blocco"] == 256
    assert sum(1 for e, _d in collegamento.notizie if e == "schede_accordate") == 3


def _due_accordate(collegamento, frequenza=44100.0):
    """Microfono e cuffie già accordati, aperti da un preset: (ponte, microfono, cuffie)."""
    ponte = RackFinto.prossimo_ponte = PonteConDueSchede()
    griglia, microfono, cuffie = _griglia_con_due_audio(ponte, {"dispositivo": 2, "frequenza": frequenza, "blocco": 1024}, {"dispositivo": 0, "frequenza": frequenza, "blocco": 64})
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    assert ponte.principale == cuffie.id
    return ponte, microfono, cuffie


def _finito(collegamento):
    quanti = sum(1 for e, _d in collegamento.notizie if e == "stato")
    collegamento.chiedi_stato()
    collegamento.aspetta("stato", quanti + 1)
    return [d for e, d in collegamento.notizie if e == "schede_accordate"]


def test_ctrl_z_sulla_frequenza_del_microfono(collegamento):
    """La frequenza che torna con Ctrl+Z comanda: le cuffie, che l'avevano seguita, non la riportano a quella annullata."""
    ponte, microfono, cuffie = _due_accordate(collegamento)
    prima = dal_vivo.scelte_della_porta(ponte._porta(microfono.id))
    collegamento.periferica(microfono, 0, lambda porta, problema: None, frequenza=48000.0)
    collegamento.rimetti_porta(microfono, 0, prima)
    notizie = _finito(collegamento)
    assert [n["frequenza"] for n in notizie] == [48000.0, 44100.0]
    assert _stato_audio(ponte, microfono) == (44100.0, 1024) and _stato_audio(ponte, cuffie) == (44100.0, 64) and ponte.principale == cuffie.id


def test_il_tempo_torna_a_chi_si_sente(collegamento):
    """Inizializza, un'opzione e un dispositivo che non si apre riaprono la porta, che lascia il posto al microfono."""
    ponte, microfono, cuffie = _due_accordate(collegamento)
    ponte.occupati = (1,)
    for comando in (lambda: collegamento.inizializza(cuffie, lambda *_a: None), lambda: collegamento.opzioni(cuffie, {"dcFilter": True}, lambda *_a: None),
                    lambda: collegamento.periferica(cuffie, 0, lambda *_a: None, dispositivo=1)):
        comando()
        assert _finito(collegamento) == []
        assert ponte.principale == cuffie.id and _stato_audio(ponte, cuffie) == (44100.0, 64) and ponte.porte[microfono.id]["dispositivo"] == 2


def test_un_driver_col_blocco_fisso_non_si_insiste(collegamento):
    """Un driver che non passa i 256 campioni: non si dice 1024, e non glielo si richiede ogni volta, che lo riaprirebbe."""
    ponte = RackFinto.prossimo_ponte = PonteConDueSchede()
    ponte.massimi = {2: 256}
    griglia, microfono, _cuffie = _griglia_con_due_audio(ponte, {"dispositivo": 2, "frequenza": 44100.0, "blocco": 256}, {"dispositivo": 0, "frequenza": 44100.0, "blocco": 64})
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    vco = _o("VCO")
    griglia.metti(2, 0, vco)
    collegamento.aggiungi(vco, griglia)
    assert _finito(collegamento) == []
    assert sum(1 for c, a in ponte.richieste if c == "periferica" and a["id"] == microfono.id and a.get("blocco") == 1024) == 1


def test_il_blocco_alzato_non_si_ricorda(collegamento):
    """Una seconda uscita, a cui SoundClay ha alzato il blocco: le griglie nuove tengono quello di prima."""
    ponte = RackFinto.prossimo_ponte = PonteConDueSchede()
    collegamento.scheda_audio = {"nome_driver": "WASAPI", "nome_dispositivo": "Cuffie", "frequenza": 44100.0, "blocco": 64}
    griglia, _cuffie, altra = _griglia_con_due_audio(ponte, {"dispositivo": 0, "frequenza": 44100.0, "blocco": 64}, {"dispositivo": 1, "frequenza": 44100.0, "blocco": 256})
    collegamento.avvia(griglia)
    collegamento.aspetta("schede_accordate")
    collegamento.periferica(altra, 0, lambda porta, problema: None, frequenza=48000.0)
    _finito(collegamento)
    assert _stato_audio(ponte, altra) == (48000.0, 1024)
    assert collegamento.scheda_audio == {"nome_driver": "WASAPI", "nome_dispositivo": "Altoparlanti (Realtek) 2", "frequenza": 48000.0, "blocco": 64}


def test_se_il_tempo_non_passa_i_blocchi_sono_tutti_grandi(collegamento, monkeypatch):
    """Se chi si sente non prende il tempo, il microfono si riapre lo stesso, e va a 1024 anche lui."""
    monkeypatch.setattr(dal_vivo, "ATTESA_DEL_TEMPO", 0.05)
    ponte = RackFinto.prossimo_ponte = PonteConDueSchede()
    ponte.pigri = (3,)
    griglia, microfono, cuffie = _griglia_con_due_audio(ponte, {"dispositivo": 2, "frequenza": 44100.0, "blocco": 64}, {"dispositivo": 0, "frequenza": 44100.0, "blocco": 64})
    collegamento.avvia(griglia)
    assert collegamento.aspetta("schede_accordate") == {"schede": 2, "frequenza": None, "blocco": 1024, "chi": [microfono, cuffie], "discordi": False}
    collegamento.aspetta("avviato")
    assert _stato_audio(ponte, microfono) == _stato_audio(ponte, cuffie) == (44100.0, 1024)
    assert ponte.porte[microfono.id]["dispositivo"] == 2 and ponte.principale != cuffie.id


def test_una_scheda_sola_resta_com_e(collegamento):
    """Due moduli sulla stessa scheda, o uno senza: niente da accordare, e i blocchi piccoli vanno bene."""
    for seconda in ({"dispositivo": 0, "frequenza": 44100.0, "blocco": 64}, {"dispositivo": -1, "frequenza": 48000.0, "blocco": 64}):
        ponte = RackFinto.prossimo_ponte = PonteConDueSchede()
        griglia, primo, _secondo = _griglia_con_due_audio(ponte, {"dispositivo": 0, "frequenza": 44100.0, "blocco": 64}, seconda)
        quanti = sum(1 for e, _d in collegamento.notizie if e == "avviato")
        collegamento.avvia(griglia)
        collegamento.aspetta("avviato", quanti + 1)
        assert _stato_audio(ponte, primo) == (44100.0, 64)
    assert not [e for e, _d in collegamento.notizie if e == "schede_accordate"]


def test_due_schede_senza_una_frequenza_in_comune(collegamento):
    """La frequenza voluta che manca a una scheda lascia il posto a una comune; se non c'è, si avvisa una volta sola."""
    ponte = RackFinto.prossimo_ponte = PonteConDueSchede()
    ponte.frequenze = ([44100.0, 48000.0], [], [48000.0])
    griglia, _microfono, cuffie = _griglia_con_due_audio(ponte, {"dispositivo": 2, "frequenza": 48000.0, "blocco": 1024}, {"dispositivo": 0, "frequenza": 44100.0, "blocco": 1024})
    collegamento.avvia(griglia)
    assert collegamento.aspetta("schede_accordate") == {"schede": 2, "frequenza": 48000.0, "blocco": None, "chi": [], "discordi": False}
    assert _stato_audio(ponte, cuffie) == (48000.0, 1024)
    ponte.frequenze = ([44100.0], [], [48000.0])
    for _volta in range(2):
        collegamento.periferica(cuffie, 0, lambda porta, problema: None, blocco=2048)
    assert collegamento.aspetta("schede_accordate", 2) == {"schede": 2, "frequenza": None, "blocco": None, "chi": [], "discordi": True}
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert sum(1 for e, _d in collegamento.notizie if e == "schede_accordate") == 2
    # In un'altra patch si ridice. E una frequenza insolita, se ce l'hanno tutti, va bene.
    altra = g.Griglia(3, 1)
    for colonna, oggetto in enumerate(list(griglia.case.values())):
        altra.metti(colonna, 0, g.Oggetto("Core", "AudioInterface2", "Audio 2", proprio=oggetto.proprio, salvato=oggetto.salvato))
    ponte.porte.update({4: dict(ponte.porte[2]), 5: dict(ponte.porte[3])})
    collegamento.carica(list(griglia.case.values()), altra)
    assert collegamento.aspetta("schede_accordate", 3)["discordi"]
    ponte.frequenze = ([44100.0, 96000.0], [], [48000.0, 96000.0])
    collegamento.periferica(altra.oggetto(1, 0), 0, lambda porta, problema: None, blocco=256)
    assert collegamento.aspetta("schede_accordate", 4)["frequenza"] == 96000.0


class PonteConRecorder(PonteFinto):
    """I Recorder: registrano se la loro cartella c'è; uno sordo non cambia mai stato."""

    def __init__(self):
        super().__init__()
        self.dati, self.registrano, self.sordi, self.col_gate = {}, set(), set(), set()

    def chiedi(self, cmd, **argomenti):
        if cmd == "aggiungi" and argomenti["modello"] == "Recorder":
            self.richieste.append((cmd, argomenti))
            modulo = {"id": self.prossimo, "larghezza": 5, "ponte": False}
            self.moduli[self.prossimo] = modulo
            self.prossimo += 1
            return {"ok": True, "modulo": modulo}
        if cmd in ("info", "dati", "registra"):
            self.richieste.append((cmd, argomenti))
            identita = argomenti["id"]
            if cmd == "info":
                return {"ok": True, "id": identita, "parametri": [], "dati": dict(self.dati.get(identita, {}))}
            if cmd == "dati":
                self.dati[identita] = dict(argomenti["dati"])
                return {"ok": True, "dati": self.dati[identita]}
            registrava = identita in self.registrano
            if argomenti.get("premi", True) and identita not in self.sordi:
                if not registrava and not os.path.isdir(os.path.dirname(self.dati.get(identita, {}).get("path", ""))):
                    return {"ok": False, "errore": "il Recorder non ha un file in una cartella che esiste"}
                self.registrano ^= {identita}
            return {"ok": True, "registrava": registrava, "dal_gate": identita in self.col_gate}
        return super().chiedi(cmd, **argomenti)


def test_il_recorder_prende_la_frequenza_del_motore(collegamento, tmp_path, monkeypatch):
    """Dalla 3.2.0: il Recorder non converte, e con la frequenza di un'altra scheda il file suonerebbe a un'altra velocità."""
    monkeypatch.setattr(dal_vivo, "TEMPO_REGISTRAZIONE", 0.01)
    ponte = RackFinto.prossimo_ponte = PonteConRecorder()
    griglia = g.Griglia(1, 1)
    recorder = g.Oggetto("VCV-Recorder", "Recorder", "Recorder", opzioni={"path": str(tmp_path / "voce.wav"), "sampleRate": 44100})
    griglia.metti(0, 0, recorder)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    fatto = threading.Event()
    collegamento.registra([recorder], lambda dati, problema: fatto.set())
    assert fatto.wait(5)
    # Il ponte finto dice che il motore va a 48000.
    assert ponte.dati[recorder.id]["sampleRate"] == recorder.opzioni["sampleRate"] == 48000
    assert ponte.dati[recorder.id]["path"] == str(tmp_path / "voce.wav")


def test_registra(collegamento, tmp_path, monkeypatch):
    import percorsi
    monkeypatch.setattr(percorsi, "file_registrazione", lambda: str(tmp_path / "partenza" / "Registrazione.wav"))
    monkeypatch.setattr(dal_vivo, "TEMPO_REGISTRAZIONE", 0.01)
    ponte = RackFinto.prossimo_ponte = PonteConRecorder()
    griglia = g.Griglia(3, 1)
    primo, secondo = g.Oggetto("VCV-Recorder", "Recorder", "Recorder"), g.Oggetto("VCV-Recorder", "Recorder", "Recorder")
    secondo.opzioni["path"] = str(tmp_path / "mio" / "voce.wav")
    griglia.metti(0, 0, primo)
    griglia.metti(1, 0, secondo)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    # Un Recorder nuovo nasce col file di partenza; uno che ha il suo file lo tiene.
    assert primo.opzioni["path"] == str(tmp_path / "partenza" / "Registrazione.wav")
    assert ponte.dati[secondo.id]["path"] == str(tmp_path / "mio" / "voce.wav")
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append((dati, problema))
        fatto.set()

    def registra(oggetti):
        fatto.clear()
        collegamento.registra(oggetti, richiamo)
        assert fatto.wait(5)
        return risposte[-1]
    # Si accendono tutti, dopo aver creato le cartelle che mancano.
    assert registra([primo, secondo]) == ({"accesa": True, "quanti": 2, "problemi": []}, None)
    assert (tmp_path / "partenza").is_dir() and (tmp_path / "mio").is_dir()
    # Se uno registra già, si spengono quelli che registrano.
    ponte.registrano.discard(secondo.id)
    assert registra([primo, secondo]) == ({"accesa": False, "quanti": 1, "problemi": []}, None)
    assert not ponte.registrano
    # Uno che non cambia stato si dice.
    ponte.sordi.add(secondo.id)
    dati, problema = registra([primo, secondo])
    assert problema is None and dati["accesa"] and dati["quanti"] == 1 and dati["problemi"] == ["Recorder: la registrazione non è partita"]


class PonteConRecorderEPlayer(PonteConRecorder):
    """Un Player finto: Play lo fa partire se ha brani buoni, Stop lo sfuma per qualche domanda, un secondo lo taglia."""

    def __init__(self):
        super().__init__()
        self.stato, self.sfuma, self.con_la_registrazione, self.brani, self.premuti = "fermo", 3, 1.0, [{"id": 5, "file": "C:\\Sigla C4.mp3", "stato": "buono"}], []
        # Un file che si apre piano: per tante domande il Player dice ancora di essere fermo.
        self.lento = 0
        self.ordine = []

    def chiedi(self, cmd, **argomenti):
        if cmd == "aggiungi":
            # Al ponte finto dei Recorder basta che sia un modulo.
            argomenti["modello"] = "Recorder"
        if cmd == "player":
            if argomenti.get("mescola"):
                self.ordine.append("mescola")
            if self.lento:
                self.lento -= 1
                return {"ok": True, "player": {"stato": "fermo", "brano": 5, "brani": self.brani}}
            if self.stato == "si_ferma":
                self.sfuma -= 1
                self.stato = "si_ferma" if self.sfuma > 0 else "fermo"
            return {"ok": True, "player": {"stato": self.stato, "brano": 5, "brani": self.brani}}
        if cmd == "param" and argomenti["valore"] == 1.0:
            self.ordine.append({0: "play", 2: "stop"}[argomenti["indice"]])
            if argomenti["indice"] == 0:
                self.stato = "suona" if any(b["stato"] == "buono" for b in self.brani) else "fermo"
            else:
                self.lento = 0
                self.stato, self.sfuma = "si_ferma" if self.stato == "suona" else "fermo", 3
            return {"ok": True, "parametro": {"indice": argomenti["indice"], "valore": 1.0, "testo": ""}}
        if cmd == "registra" and argomenti.get("premi", True):
            self.ordine.append("recorder")
        risposta = super().chiedi(cmd, **argomenti)
        if cmd == "info":
            risposta["parametri"] = [{"indice": 6, "valore": 2.0}, {"indice": 9, "valore": self.con_la_registrazione}]
        return risposta


def test_la_musica_parte_e_sfuma_con_la_registrazione(collegamento, tmp_path, monkeypatch):
    import opzioni_moduli
    for nome in ("TEMPO_REGISTRAZIONE", "TEMPO_PULSANTE", "ATTESA_DEL_PLAYER"):
        monkeypatch.setattr(dal_vivo, nome, 0.01)
    ponte = RackFinto.prossimo_ponte = PonteConRecorderEPlayer()
    griglia = g.Griglia(2, 1)
    recorder = g.Oggetto("VCV-Recorder", "Recorder", "Recorder", opzioni={"path": str(tmp_path / "voce.wav")})
    player = g.Oggetto("SoundClay", "Player", "Player", opzioni={"playlist": ponte.brani})
    griglia.metti(0, 0, recorder)
    griglia.metti(1, 0, player)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    ponte.ordine.clear()
    risposte = queue.Queue()

    def registra():
        collegamento.registra([recorder], lambda *esito: risposte.put(esito), player=[player])
    registra()
    dati, problema = risposte.get(timeout=5)
    # Prima l'esito, e poi, quando si sa, che cosa suona.
    assert problema is None and dati["accesa"] and opzioni_moduli.testo_della_musica(collegamento.aspetta("musica_partita")) == "Suona Sigla C4"
    # Dalla 3.3.1 prima di Play il Player rimescola, se ha il Casuale acceso: lo sa lui.
    assert ponte.ordine == ["recorder", "mescola", "play"]
    # Prima sfuma la musica, e lo si dice; poi si ferma il Recorder.
    ponte.ordine.clear()
    registra()
    dati, problema = risposte.get(timeout=5)
    assert problema is None and dati["accesa"] is False and dati["quanti"] == 1 and ponte.ordine == ["stop", "recorder"] and not ponte.registrano
    assert collegamento.aspetta("musica_sfuma") is None and ponte.stato == "fermo"
    # Ripremuto durante la sfumatura: un secondo stop, e una risposta sola.
    registra()
    risposte.get(timeout=5)
    ponte.ordine.clear()
    vero = ponte.chiedi

    def lunga(cmd, **argomenti):
        if cmd == "player" and ponte.stato == "si_ferma":
            ponte.sfuma = 10 ** 6
        return vero(cmd, **argomenti)
    monkeypatch.setattr(ponte, "chiedi", lunga)
    registra()
    collegamento.aspetta("musica_sfuma", 2)
    registra()
    dati, _problema = risposte.get(timeout=5)
    assert dati["accesa"] is False and ponte.ordine == ["stop", "stop", "recorder"] and risposte.empty()
    # Un Recorder che si ferma da sé mentre la musica sfuma non si ripreme: ripartirebbe.
    registra()
    risposte.get(timeout=5)
    ponte.ordine.clear()
    registra()
    collegamento.aspetta("musica_sfuma", 3)
    ponte.registrano.clear()
    ponte.stato = "fermo"
    dati, _problema = risposte.get(timeout=5)
    assert opzioni_moduli.testo_della_registrazione(dati) == "Registrazione fermata" and ponte.ordine == ["stop"] and not ponte.registrano
    # Con la riga sul no il Player non si tocca; e se la playlist è vuota lo si dice.
    monkeypatch.setattr(ponte, "chiedi", vero)
    partite = sum(1 for e, _d in collegamento.notizie if e == "musica_partita")
    ponte.con_la_registrazione = 0.0
    ponte.ordine.clear()
    registra()
    risposte.get(timeout=5)
    registra()
    risposte.get(timeout=5)
    assert ponte.ordine == ["recorder", "recorder"] and sum(1 for e, _d in collegamento.notizie if e == "musica_partita") == partite
    ponte.con_la_registrazione, buoni, ponte.brani = 1.0, ponte.brani, []
    registra()
    risposte.get(timeout=5)
    assert opzioni_moduli.testo_della_musica(collegamento.aspetta("musica_partita", partite + 1)) == "La playlist è vuota"
    registra()
    risposte.get(timeout=5)
    # Coi file che mancano tutti non si aspetta: si dice subito.
    ponte.brani = [dict(buoni[0], stato="manca")]
    monkeypatch.setattr(dal_vivo, "ATTESA_DEL_PLAYER", 60)
    registra()
    risposte.get(timeout=5)
    assert opzioni_moduli.testo_della_musica(collegamento.aspetta("musica_partita", partite + 2)) == "Non è partito nessun brano"
    monkeypatch.setattr(dal_vivo, "ATTESA_DEL_PLAYER", 0.01)
    registra()
    risposte.get(timeout=5)
    # Un disco che dorme: si dice che il file si sta aprendo, e non che non è partito.
    ponte.brani, ponte.lento = buoni, 10 ** 6
    registra()
    risposte.get(timeout=5)
    assert opzioni_moduli.testo_della_musica(collegamento.aspetta("musica_partita", partite + 3)) == "Sigla C4 si sta aprendo"
    # Fermando prima che si apra si preme Stop lo stesso, o partirebbe a registrazione finita.
    ponte.ordine.clear()
    registra()
    dati, _problema = risposte.get(timeout=5)
    assert dati["accesa"] is False and ponte.ordine == ["stop", "recorder"]
    # E chi aspettava di dire che cosa suona, se intanto si è ripremuto, tace.
    monkeypatch.setattr(dal_vivo, "ATTESA_DEL_PLAYER", 0.2)
    ponte.lento = 10 ** 6
    registra()
    risposte.get(timeout=5)
    registra()
    assert risposte.get(timeout=5)[0]["accesa"] is False
    time.sleep(0.5)
    assert sum(1 for e, _d in collegamento.notizie if e == "musica_partita") == partite + 3


def test_due_recorder_e_uno_col_gate(collegamento, tmp_path, monkeypatch):
    """Mentre la musica sfuma non si fa partire un altro Recorder: chi aspettava restava senza fermare il suo, e da lì
    Ctrl+Shift+R non rispondeva più. E un Recorder col cavo nel Gate non si comanda: la musica non si tocca."""
    for nome in ("TEMPO_REGISTRAZIONE", "TEMPO_PULSANTE"):
        monkeypatch.setattr(dal_vivo, nome, 0.01)
    monkeypatch.setattr(dal_vivo, "ATTESA_DEL_PLAYER", 0.1)
    ponte = RackFinto.prossimo_ponte = PonteConRecorderEPlayer()
    griglia = g.Griglia(3, 1)
    primo, secondo = (g.Oggetto("VCV-Recorder", "Recorder", "Recorder", opzioni={"path": str(tmp_path / f"{n}.wav")}) for n in "ab")
    player = g.Oggetto("SoundClay", "Player", "Player")
    for colonna, oggetto in enumerate((primo, secondo, player)):
        griglia.metti(colonna, 0, oggetto)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    risposte = queue.Queue()

    def registra(oggetti, player=()):
        collegamento.registra(oggetti, lambda *esito: risposte.put(esito), player=player)
    registra([primo], [player])
    assert risposte.get(timeout=5)[0]["accesa"]
    collegamento.aspetta("musica_partita")
    registra([primo, secondo], [player])
    collegamento.aspetta("musica_sfuma")
    registra([secondo])
    assert risposte.get(timeout=5) == (None, "la musica sta ancora sfumando")
    dati, _problema = risposte.get(timeout=5)
    assert dati["accesa"] is False and dati["quanti"] == 1 and not ponte.registrano
    registra([primo, secondo], [player])
    dati, _problema = risposte.get(timeout=5)
    assert dati["accesa"] and dati["quanti"] == 2
    collegamento.aspetta("musica_partita", 2)
    # Tutti e due col Gate: non si ferma niente, neanche la musica. Con uno solo, l'altro si ferma, e lo si dice.
    ponte.col_gate = {primo.id, secondo.id}
    ponte.ordine.clear()
    registra([primo, secondo], [player])
    assert risposte.get(timeout=5) == (None, "Recorder: lo comanda il cavo nel suo Gate") and ponte.ordine == [] and ponte.stato == "suona"
    ponte.col_gate = {primo.id}
    registra([primo, secondo], [player])
    dati, _problema = risposte.get(timeout=5)
    assert dati["quanti"] == 1 and dati["problemi"] == ["Recorder: lo comanda il cavo nel suo Gate"] and ponte.registrano == {primo.id}


class PonteCheRitarda(PonteConRecorderEPlayer):
    """Un Player con le uscite Ducking collegate alla registrazione, che ritardano dell'anticipo."""

    anticipo, collegate = 0.3, (2, 3)

    def chiedi(self, cmd, **argomenti):
        risposta = super().chiedi(cmd, **argomenti)
        if cmd == "info":
            risposta["parametri"].append({"indice": dal_vivo.playlist.ANTICIPO, "valore": self.anticipo})
            risposta["uscite"] = [{"indice": i, "collegato": i in self.collegate} for i in range(4)]
        return risposta


def test_la_registrazione_aspetta_le_voci_ritardate(collegamento, tmp_path, monkeypatch):
    """Dalla 3.3.0: dalle uscite Ducking le voci escono dopo l'anticipo, e fermando subito l'ultima parola si perderebbe.
    Ripremendo mentre aspetta si ferma subito, e senza un cavo da quelle uscite non si aspetta."""
    monkeypatch.setattr(dal_vivo, "TEMPO_REGISTRAZIONE", 0.01)
    monkeypatch.setattr(dal_vivo, "TEMPO_PULSANTE", 0.0)
    monkeypatch.setattr(dal_vivo, "ATTESA_DEL_PLAYER", 0.01)
    ponte = RackFinto.prossimo_ponte = PonteCheRitarda()
    griglia = g.Griglia(3, 1)
    recorder, secondo = (g.Oggetto("VCV-Recorder", "Recorder", "Recorder", opzioni={"path": str(tmp_path / nome)}) for nome in ("voce.wav", "altra.wav"))
    griglia.metti(2, 0, secondo)
    player = g.Oggetto("SoundClay", "Player", "Player")
    griglia.metti(0, 0, recorder)
    griglia.metti(1, 0, player)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    risposte = queue.Queue()

    def premi():
        collegamento.registra([recorder], lambda dati, _problema: risposte.put((dati["accesa"], time.monotonic())), player=[player])
        return time.monotonic()

    def durata():
        premi()
        assert risposte.get(timeout=5)[0]
        inizio = premi()
        accesa, fine = risposte.get(timeout=5)
        assert not accesa and not ponte.registrano
        return fine - inizio
    # Prima la musica sfuma, poi si aspetta la coda.
    assert 0.3 <= durata() < 1.5
    # Anche se il Player non parte con la registrazione: le voci passano da lui lo stesso.
    ponte.con_la_registrazione = 0.0
    assert 0.3 <= durata() < 1.5
    # Ripremuto mentre aspetta.
    ponte.anticipo = 3.0
    premi()
    assert risposte.get(timeout=5)[0]
    inizio = premi()
    time.sleep(0.2)
    assert ponte.registrano
    premi()
    accesa, fine = risposte.get(timeout=2)
    assert not accesa and not ponte.registrano and fine - inizio < 1.5
    # Dal Fronte del Recorder, che i Player non li nomina, si aspetta lo stesso; e intanto un altro Recorder non parte,
    # perché chi aspetta resterebbe a registrare per sempre.
    ponte.anticipo = 0.4
    premi()
    assert risposte.get(timeout=5)[0]
    inizio, altre = time.monotonic(), queue.Queue()
    collegamento.registra([recorder], lambda dati, _problema: risposte.put((dati["accesa"], time.monotonic())))
    collegamento.registra([secondo], lambda dati, problema: altre.put((dati, problema)))
    assert altre.get(timeout=2) == (None, "la registrazione si sta ancora fermando")
    accesa, fine = risposte.get(timeout=5)
    assert not accesa and fine - inizio >= 0.4 and not ponte.registrano
    # Un Player spento non ritarda.
    player.spento = True
    assert durata() < 0.3
    player.spento = False
    # La coda di prima, scaduta, non riaccende e non risponde due volte; e chi non usa quelle uscite non aspetta.
    ponte.collegate = (0, 1)
    assert durata() < 0.3
    assert risposte.empty()


def test_rack_che_cade_mentre_la_musica_sfuma(collegamento, tmp_path, monkeypatch):
    """Dopo il riavvio Ctrl+Shift+R deve funzionare come prima: chi sfumava non c'è più."""
    for nome in ("TEMPO_REGISTRAZIONE", "TEMPO_PULSANTE", "ATTESA_DEL_PLAYER"):
        monkeypatch.setattr(dal_vivo, nome, 0.01)
    griglia = g.Griglia(2, 1)
    recorder = g.Oggetto("VCV-Recorder", "Recorder", "Recorder", opzioni={"path": str(tmp_path / "voce.wav")})
    player = g.Oggetto("SoundClay", "Player", "Player")
    griglia.metti(0, 0, recorder)
    griglia.metti(1, 0, player)
    risposte = queue.Queue()

    def registra():
        collegamento.registra([recorder], lambda *esito: risposte.put(esito), player=[player])
    ponte = RackFinto.prossimo_ponte = PonteConRecorderEPlayer()
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    registra()
    assert risposte.get(timeout=5)[0]["accesa"]
    collegamento.aspetta("musica_partita")
    vero = ponte.chiedi

    def cade(cmd, **argomenti):
        if cmd == "player" and ponte.stato == "si_ferma" and any(e == "musica_sfuma" for e, _d in collegamento.notizie):
            raise PonteCaduto("caduto per prova")
        ponte.sfuma = 10 ** 6 if ponte.stato == "si_ferma" else ponte.sfuma
        return vero(cmd, **argomenti)
    monkeypatch.setattr(ponte, "chiedi", cade)
    registra()
    collegamento.aspetta("caduto")
    RackFinto.prossimo_ponte = PonteConRecorderEPlayer()
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato", 2)
    while not risposte.empty():
        risposte.get()
    for accesa in (True, False):
        registra()
        assert risposte.get(timeout=5)[0]["accesa"] is accesa


def test_errore_imprevisto_non_uccide_il_filo(collegamento, monkeypatch):
    """Una risposta del ponte senza una chiave attesa dà un KeyError: il filo lo racconta, chiude
    Rack, scrive la traccia e resta in ascolto, così Riavvia Rack riparte."""
    collegamento.avvia()
    collegamento.aspetta("avviato")
    monkeypatch.setattr(RackFinto.ultimo, "chiedi", lambda cmd, **argomenti: {}["manca"])
    collegamento.chiedi_stato()
    assert collegamento.aspetta("imprevisto").startswith("KeyError")
    assert collegamento.filo.is_alive()
    assert collegamento.stato_rack == "caduto"
    assert RackFinto.aperti == 0
    with open(os.path.join(collegamento.cartella, dal_vivo.FILE_ERRORI), encoding="utf-8") as f:
        assert "KeyError" in f.read()
    collegamento.avvia()
    collegamento.aspetta("avviato", 2)
    assert collegamento.stato_rack == "in funzione"


def test_lavoro_che_inciampa_torna_a_chi_lo_chiede(collegamento):
    """Il lavoro di pausa è di chi chiama: un suo errore qualunque arriva con la notizia lavoro, e
    Rack riparte lo stesso."""
    collegamento.avvia()
    collegamento.aspetta("avviato")
    collegamento.pausa(lambda: {}["manca"], g.Griglia())
    risultato, problema = collegamento.aspetta("lavoro")
    assert risultato is None
    assert isinstance(problema, KeyError)
    collegamento.aspetta("avviato", 2)
    assert collegamento.filo.is_alive()


def test_esporta_prende_gli_id_del_momento(collegamento):
    """Rilievo A3: salvare e subito caricare un'altra griglia. La fotografia che arriva con la
    patch porta gli id di quando Rack l'ha esportata, anche se poi il filo ha svuotato Rack."""
    griglia = g.Griglia()
    vco = g.Oggetto("Fundamental", "VCO", "VCO")
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    in_rack = vco.id
    arrivi = []
    collegamento.esporta(griglia, lambda dati, problema: arrivi.append(dati))
    collegamento.carica(list(griglia.case.values()), g.Griglia())
    collegamento.aspetta("caricato")
    _patch, foto = arrivi[0]
    assert vco.id is None and in_rack is not None
    assert foto["id"] == {vco: in_rack} and foto["id_cavi"] == {}


class PonteConSchedaOccupata(PonteConAudio):
    """Come il ponte vero dalla 2.11.3: la scheda che non si apre dà ok falso, e la porta resta
    com'era. Qui è occupato il dispositivo 1 di WASAPI."""

    def chiedi(self, cmd, **argomenti):
        if cmd == "periferica" and argomenti.get("dispositivo") == 1:
            self.richieste.append((cmd, argomenti))
            return {"ok": False, "errore": "la scheda audio non si apre: forse è occupata o scollegata",
                    "chiesto": "Altoparlanti (Realtek) 2", "porta": self._porta(argomenti["id"])}
        return super().chiedi(cmd, **argomenti)


def test_scheda_che_non_si_apre_nel_fronte(collegamento):
    RackFinto.prossimo_ponte = PonteConSchedaOccupata()
    griglia = g.Griglia()
    audio = _o("Audio")
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    esiti = []
    arrivato = threading.Event()

    def richiamo(dati, problema):
        esiti.append((dati, problema))
        arrivato.set()
    collegamento.periferica(audio, 0, lambda dati, problema: None, driver=6)
    collegamento.periferica(audio, 0, richiamo, dispositivo=1)
    assert arrivato.wait(5)
    porta, problema = esiti[0]
    # Il problema arriva con la porta com'è rimasta, e la scelta fallita non si ricorda.
    assert "non si apre" in problema
    assert porta["dispositivo"] == -1
    assert audio.periferiche == {0: {"driver": 6, "dispositivo": -1, "frequenza": 44100.0, "blocco": 256,
                                     "nome_driver": "WASAPI", "nome_dispositivo": ""}}
    assert not [e for e, _d in collegamento.notizie if e == "scheda_audio"]


def test_scheda_ricordata_che_non_si_riapre(collegamento):
    RackFinto.prossimo_ponte = PonteConSchedaOccupata()
    griglia = g.Griglia()
    audio = _o("Audio")
    audio.periferiche = {0: {"driver": 6, "dispositivo": 1, "frequenza": 48000.0, "blocco": 512}}
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    assert collegamento.aspetta("avviato")["scheda"] == "Altoparlanti (Realtek) 2"


def test_ponte_compilato_troppo_vecchio(collegamento, tmp_path):
    """Rilievo M12: una bridge/dist rimasta da una compilazione precedente si dice, e Rack non parte."""
    (tmp_path / "compilato" / "plugin.json").write_text(json.dumps({"slug": "SoundClay", "version": "2.2.0"}), encoding="utf-8")
    collegamento.avvia(g.Griglia())
    motivo = collegamento.aspetta("non_avviato")
    assert "2.2.0" in motivo and rack.PONTE_MINIMO in motivo and "make dist" in motivo
    assert RackFinto.aperti == 0
    assert not (tmp_path / "rack" / "plugins-win-x64").exists()


def test_rack_carica_un_ponte_vecchio(collegamento):
    """Il ponte che risponde al ping è più vecchio di quello installato: Rack si ferma."""
    ponte = RackFinto.prossimo_ponte = PonteFinto()
    ponte.versione = "2.11.5"
    collegamento.avvia(g.Griglia())
    motivo = collegamento.aspetta("non_avviato")
    assert "2.11.5" in motivo and rack.PONTE_MINIMO in motivo
    assert RackFinto.aperti == 0


def test_porta_ricordata_si_ritrova_per_nome(collegamento):
    """Rilievo B3: fra un avvio di Rack e l'altro i numeri di driver e dispositivi cambiano, se si
    collega o si scollega una periferica. La porta scelta nel Fronte si ritrova per nome."""
    RackFinto.prossimo_ponte = PonteConAudio()
    griglia = g.Griglia()
    audio = _o("Audio")
    # Ricordata quando gli Altoparlanti erano il dispositivo 0 del driver 9: ora sono l'1 del 6.
    audio.periferiche = {0: {"driver": 9, "dispositivo": 0, "frequenza": 48000.0, "blocco": 512,
                             "nome_driver": "WASAPI", "nome_dispositivo": "Altoparlanti (Realtek) 2"}}
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    assert "scheda" not in collegamento.aspetta("avviato") or not collegamento.aspetta("avviato")["scheda"]
    assert _scelte(RackFinto.ultimo) == [{"id": audio.id, "indice": 0, "driver": 6},
                                         {"id": audio.id, "indice": 0, "dispositivo": 1, "frequenza": 48000.0, "blocco": 512}]


def test_porta_ricordata_che_non_c_e_piu(collegamento):
    """Il dispositivo scollegato non si sostituisce con quello che ha preso il suo numero."""
    RackFinto.prossimo_ponte = PonteConAudio()
    griglia = g.Griglia()
    audio = _o("Audio")
    audio.periferiche = {0: {"driver": 6, "dispositivo": 0, "nome_driver": "WASAPI", "nome_dispositivo": "Monitor"}}
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    assert collegamento.aspetta("avviato")["scheda"] == "Monitor"
    # Solo il driver: nessun dispositivo è stato aperto al posto di quello che manca.
    assert _scelte(RackFinto.ultimo) == [{"id": audio.id, "indice": 0, "driver": 6}]


def test_scelta_nel_fronte_ricorda_anche_i_nomi(collegamento):
    RackFinto.prossimo_ponte = PonteConAudio()
    griglia = g.Griglia()
    audio = _o("Audio")
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    collegamento.periferica(audio, 0, lambda dati, problema: None, driver=6)
    collegamento.periferica(audio, 0, lambda dati, problema: None, dispositivo=0)
    collegamento.aspetta("scheda_audio")
    assert audio.periferiche[0] == {"driver": 6, "dispositivo": 0, "frequenza": 44100.0, "blocco": 256,
                                    "nome_driver": "WASAPI", "nome_dispositivo": "Cuffie"}


class PonteCheInizializza(PonteConAudio):
    """Initialize di Rack rimette la porta audio come appena posata, il parametro 0 a zero e
    l'opzione dim a False; Randomize cambia solo il parametro."""

    def __init__(self):
        super().__init__()
        self.valore, self.dim = 0.5, True

    def _modulo(self, numero):
        return {"params": [{"id": 0, "value": self.valore}], "data": {"dim": self.dim, "audio": {"driver": self._porta(numero)["driver"]}}}

    def chiedi(self, cmd, **argomenti):
        if cmd == "incolla":
            # Come Rack, che con lo stato rimette anche la porta.
            self.richieste.append((cmd, argomenti))
            prima = self._modulo(argomenti["id"])
            self.valore = argomenti["json"]["params"][0]["value"]
            self.dim = argomenti["json"]["data"]["dim"]
            self.porte[argomenti["id"]] = {"driver": 3, "dispositivo": -1, "frequenza": 44100.0, "blocco": 256}
            return {"ok": True, "prima": prima, "modulo": self._modulo(argomenti["id"])}
        if cmd not in ("inizializza", "casuali"):
            return super().chiedi(cmd, **argomenti)
        self.richieste.append((cmd, argomenti))
        prima = self._modulo(argomenti["id"])
        if cmd == "casuali":
            self.valore = 0.75
        else:
            self.valore, self.dim = 0.0, False
            self.porte[argomenti["id"]] = {"driver": 3, "dispositivo": -1, "frequenza": 44100.0, "blocco": 256}
        return {"ok": True, "prima": prima, "modulo": self._modulo(argomenti["id"])}


def test_inizializza_tiene_le_porte(collegamento):
    ponte = RackFinto.prossimo_ponte = PonteCheInizializza()
    griglia = g.Griglia()
    audio = _o("Audio")
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    ponte.porte[audio.id] = {"driver": 6, "dispositivo": 1, "frequenza": 48000.0, "blocco": 512}
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append(problema)
        fatto.set()
    collegamento.inizializza(audio, richiamo)
    assert fatto.wait(5)
    # Rack ha rimesso la porta come appena posata: il collegamento la riporta sulla scheda di prima.
    assert ponte.porte[audio.id] == {"driver": 6, "dispositivo": 1, "frequenza": 48000.0, "blocco": 512}
    assert audio.valori == {0: 0.0} and audio.opzioni == {"dim": False} and audio.periferiche == {}
    fatto.clear()
    ponte.richieste.clear()
    collegamento.inizializza(audio, richiamo, casuali=True)
    assert fatto.wait(5)
    # I valori casuali non toccano le porte: niente da rimettere.
    assert [c for c, _a in ponte.richieste] == ["casuali"] and audio.valori == {0: 0.75}
    assert risposte == [None, None]


def test_spegni_e_gemello(collegamento):
    griglia = g.Griglia()
    vco = _o("VCO")
    vco.spento = True
    griglia.metti(0, 0, vco)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    ponte = RackFinto.ultimo
    # Un oggetto spento rinasce spento.
    assert ("spegni", {"id": vco.id, "spento": True}) in ponte.richieste
    vco.spento = False
    collegamento.spegni(vco, False)
    gemello = vco.gemello()
    griglia.inserisci(1, 0, gemello)
    collegamento.gemello(vco, gemello, griglia)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert ("spegni", {"id": vco.id, "spento": False}) in ponte.richieste
    # Il gemello nasce dallo stato che Rack conosce dell'originale, e prende il suo posto in Rack.
    assert [a.get("json") for c, a in ponte.richieste if c == "aggiungi"] == [None, {"id": vco.id, "plugin": "Fundamental", "model": "VCO"}]
    assert gemello.id not in (None, vco.id) and ponte.posti[gemello.id][0] > ponte.posti[vco.id][0]
    # È un altro modulo: non chiede l'id dell'originale, che resta scritto nel suo stato.
    assert [a.get("id") for c, a in ponte.richieste if c == "aggiungi"] == [None, None]
    assert not [e for e, _d in collegamento.notizie if e == "errore"]


def test_incolla_tiene_le_porte(collegamento):
    ponte = RackFinto.prossimo_ponte = PonteCheInizializza()
    griglia = g.Griglia()
    audio = _o("Audio")
    griglia.metti(0, 0, audio)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    ponte.porte[audio.id] = {"driver": 6, "dispositivo": 1, "frequenza": 48000.0, "blocco": 512}
    fatto = threading.Event()
    risposte = []

    def richiamo(dati, problema):
        risposte.append(problema)
        fatto.set()
    modulo = {"plugin": "Fundamental", "model": "Audio", "params": [{"id": 0, "value": 0.25}], "data": {"dim": False}}
    collegamento.incolla(audio, modulo, richiamo)
    assert fatto.wait(5)
    # Rack, come per Initialize, rimette la porta: il collegamento la riporta sulla scheda di prima.
    assert [a["json"] for c, a in ponte.richieste if c == "incolla"] == [modulo]
    assert ponte.porte[audio.id] == {"driver": 6, "dispositivo": 1, "frequenza": 48000.0, "blocco": 512}
    assert audio.valori == {0: 0.25} and audio.opzioni == {"dim": False} and risposte == [None]
    # Annullando, dalla 2.18.0, l'oggetto continua a ricordare solo quello che ricordava.
    fatto.clear()
    collegamento.incolla(audio, {**modulo, "params": [{"id": 0, "value": 0.75}]}, richiamo, ricorda=False)
    assert fatto.wait(5) and audio.valori == {0: 0.25} and risposte == [None, None]
    # Un modulo che ricevendo lo stato fa cadere Rack: chi aspetta la risposta lo sa.
    fatto.clear()
    chiedi = ponte.chiedi

    def cade(comando, **argomenti):
        if comando == "incolla":
            raise PonteCaduto("caduto per prova")
        return chiedi(comando, **argomenti)
    ponte.chiedi = cade
    collegamento.incolla(audio, modulo, richiamo)
    assert fatto.wait(5) and risposte[2] == "caduto per prova"


class PonteCheAscolta(PonteConDati):
    """Il ponte 2.16.0: i dati dei MIDI-Map e l'ascolto di SoundClay keyboard."""

    def __init__(self):
        super().__init__()
        self.sentito = {"ascolto": False, "cc": None, "nota": None}

    def chiedi(self, cmd, **argomenti):
        if cmd == "ascolta":
            self.richieste.append((cmd, argomenti))
            self.sentito = {"ascolto": argomenti["acceso"], "cc": None, "nota": None}
            return {"ok": True, "ascoltato": dict(self.sentito)}
        if cmd == "ascoltato":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "ascoltato": dict(self.sentito)}
        return super().chiedi(cmd, **argomenti)


def test_mappature_e_ascolto(collegamento, monkeypatch):
    monkeypatch.setitem(LARGHEZZE, "MIDI-Map", 6)
    RackFinto.prossimo_ponte = PonteCheAscolta()
    griglia = g.Griglia()
    midi_map, vco = g.Oggetto("Core", "MIDI-Map", "MIDI-Map"), _o("VCO")
    griglia.metti(0, 0, midi_map)
    griglia.metti(1, 0, vco)
    griglia.mappa(midi_map, 74, vco, 2)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    ponte = RackFinto.ultimo
    # All'avvio il MIDI-Map riceve la mappatura, con l'id che il VCO ha adesso.
    assert ponte.dati[midi_map.id]["maps"] == [{"cc": 74, "moduleId": vco.id, "paramId": 2}]
    griglia.mappa(midi_map, None, vco, 3)
    collegamento.mappe(griglia)
    # Togliendo il VCO, le sue mappature se ne vanno anche da Rack.
    vecchio = vco.id
    collegamento.togli(vco, griglia)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    scritte = [a["dati"]["maps"] for c, a in ponte.richieste if c == "dati" and "maps" in a["dati"]]
    assert scritte[-2] == [{"cc": 74, "moduleId": vecchio, "paramId": 2}, {"cc": -1, "moduleId": vecchio, "paramId": 3}]
    griglia.togli(1, 0)
    collegamento.mappe(griglia)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato", 2)
    assert ponte.dati[midi_map.id]["maps"] == []
    # L'ascolto: si accende, si chiede, si spegne.
    sentiti = []
    fatto = threading.Event()
    collegamento.ascolta(True)
    collegamento.ascoltato(lambda dati, problema: (sentiti.append((dati, problema)), fatto.set()))
    assert fatto.wait(5)
    collegamento.ascolta(False)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato", 3)
    assert sentiti == [({"ascolto": True, "cc": None, "nota": None}, None)]
    assert [a for c, a in ponte.richieste if c == "ascolta"] == [{"acceso": True}, {"acceso": False}]


def test_due_mappatori_e_midi_cat(collegamento, monkeypatch):
    """Dalla 1.16.0: con due mappatori si svuotano tutti, poi si scrivono; MIDI-CAT riceve anche gli
    slot vuoti, e nasce in ascolto di SoundClay keyboard."""
    monkeypatch.setitem(LARGHEZZE, "MIDI-Map", 6)
    monkeypatch.setitem(LARGHEZZE, "MidiCat", 4)
    RackFinto.prossimo_ponte = PonteCheAscolta()
    griglia = g.Griglia()
    midi_map, cat, vco = g.Oggetto("Core", "MIDI-Map", "MIDI-Map"), g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT"), _o("VCO")
    griglia.metti(0, 0, midi_map)
    griglia.metti(1, 0, cat)
    griglia.metti(2, 0, vco)
    griglia.mappa(midi_map, 74, vco, 2)
    griglia.mappa(cat, None, vco, 3, nota=60)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    ponte = RackFinto.ultimo
    scritte = [(a["id"], a["dati"]["maps"]) for c, a in ponte.richieste if c == "dati" and "maps" in a["dati"]]
    assert scritte[:2] == [(midi_map.id, []), (cat.id, [{}] * 128)]
    assert scritte[2] == (midi_map.id, [{"cc": 74, "moduleId": vco.id, "paramId": 2}])
    assert scritte[3][0] == cat.id and scritte[3][1][0]["note"] == 60 and scritte[3][1][1:] == [{}] * 127
    # Dalla 2.17.0 chi impara ascolta SoundClay controller, dove arrivano tutti gli apparecchi.
    assert ponte.dati[cat.id]["midiInput"] == {"driver": 5371, "deviceName": "SoundClay controller", "channel": -1}
    assert cat.opzioni["midiInput"]["deviceName"] == "SoundClay controller"


def test_initialize_rimette_le_porte_di_midi_cat():
    vivo = object.__new__(dal_vivo.Collegamento)
    vivo.ponte = PonteConDati()
    cat = g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT", id=5)
    tastiera = {"driver": 5371, "deviceName": "SoundClay keyboard", "channel": -1}
    vuota = {"driver": -1, "deviceName": "", "channel": -1}
    risposta = {"prima": {"data": {"midiInput": tastiera, "midiOutput": vuota}}, "modulo": {"data": {"midiInput": vuota, "midiOutput": vuota}}}
    vivo._rimetti_le_porte_nei_dati(cat, risposta)
    assert vivo.ponte.richieste == [("dati", {"id": 5, "dati": {"midiInput": tastiera}})]
    assert risposta["modulo"]["data"]["midiInput"] == tastiera
    # Gli altri moduli non hanno porte nei dati.
    vivo.ponte.richieste.clear()
    vivo._rimetti_le_porte_nei_dati(_o("VCO"), risposta)
    assert vivo.ponte.richieste == []


class PonteConNote(PonteFinto):
    """Un modulo Notes, col campo di testo che il ponte legge e scrive dalla 2.17.0."""

    def __init__(self):
        super().__init__()
        self.testo = "vecchio"

    def chiedi(self, cmd, **argomenti):
        campo = {"indice": 0, "etichetta": "", "multiriga": True, "password": False, "testo": self.testo}
        if cmd == "campi":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "campi": [campo]}
        if cmd == "scrivi_campo":
            self.richieste.append((cmd, argomenti))
            if argomenti["indice"] != 0 or argomenti["etichetta"] != "":
                return {"ok": False, "errore": "il pannello è cambiato: il campo non c'è più"}
            prima = {"data": {"text": self.testo}, "params": []}
            self.testo = argomenti["testo"]
            return {"ok": True, "campo": dict(campo, testo=self.testo), "prima": prima,
                    "modulo": {"data": {"text": self.testo}, "params": []}}
        return super().chiedi(cmd, **argomenti)


class PonteCarico(PonteFinto):
    """Il ponte 2.18.0 col comando carico: sopra si alza a mano."""

    def __init__(self):
        super().__init__()
        self.sopra = 0

    def chiedi(self, cmd, **argomenti):
        if cmd == "carico":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "medio": 0.123, "picco": 0.181, "picco_massimo": 0.452, "finestre": 9, "sopra": self.sopra}
        return super().chiedi(cmd, **argomenti)

    def quanti(self):
        return sum(1 for cmd, _a in self.richieste if cmd == "carico")


def _aspetta_che(condizione):
    scadenza = time.monotonic() + 5
    while not condizione():
        assert time.monotonic() < scadenza
        time.sleep(0.005)


class PonteMotore(PonteFinto):
    """Il ponte 2.19.0 col comando motore: rifiuta i fili oltre 8, come un processore con 8 logici."""

    def chiedi(self, cmd, **argomenti):
        if cmd == "motore":
            self.richieste.append((cmd, argomenti))
            if argomenti.get("fili", 1) > 8:
                return {"ok": False, "errore": "numero di fili non valido"}
            return {"ok": True, "frequenza": argomenti.get("frequenza", 0.0), "fili": argomenti.get("fili", 1),
                    "frequenza_motore": argomenti.get("frequenza") or 48000.0, "massimo_fili": 8}
        return super().chiedi(cmd, **argomenti)


def test_frequenze_del_motore(monkeypatch):
    """Dalla 1.21.0: le 14 frequenze del menu Engine di Rack, coi nomi che usa Rack."""
    assert dal_vivo.FREQUENZE_DEL_MOTORE == (11025.0, 12000.0, 22050.0, 24000.0, 44100.0, 48000.0, 88200.0, 96000.0,
                                             176400.0, 192000.0, 352800.0, 384000.0, 705600.0, 768000.0)
    assert [dal_vivo.testo_frequenza(f) for f in (0, 11025.0, 44100.0, 96000.0, 705600.0)] == [
        "Automatica, come la scheda audio", "11.025 kHz", "44.1 kHz", "96 kHz", "705.6 kHz"]
    # Come Rack: due fili per core, e i core sono la metà dei processori logici.
    for logici, fili in ((16, 16), (7, 6), (1, 1), (None, 2)):
        monkeypatch.setattr(dal_vivo.os, "cpu_count", lambda logici=logici: logici)
        assert dal_vivo.massimo_fili() == fili


def test_motore_all_avvio_e_dal_menu(collegamento):
    """Dalla 1.21.0: frequenza e fili scelti vanno a Rack a ogni avvio, prima dei moduli, e
    quando si cambiano; un rifiuto all'avvio si dice, e Rack parte lo stesso."""
    ponte = PonteMotore()
    RackFinto.prossimo_ponte = ponte
    collegamento.motore_scelto = {"frequenza": 96000.0, "fili": 4}
    griglia = g.Griglia()
    griglia.metti(0, 0, _o("VCO"))
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    comandi = [cmd for cmd, _a in ponte.richieste]
    assert ("motore", {"frequenza": 96000.0, "fili": 4}) in ponte.richieste
    assert comandi.index("motore") < comandi.index("aggiungi")
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append((dati, problema))
        fatto.set()
    collegamento.motore_scelto = {"frequenza": 0, "fili": 2}
    collegamento.motore(richiamo)
    assert fatto.wait(5) and risposte[-1][0]["fili"] == 2 and risposte[-1][1] is None
    fatto.clear()
    collegamento.motore_scelto = {"frequenza": 0, "fili": 16}
    collegamento.motore(richiamo)
    assert fatto.wait(5) and risposte[-1] == (None, "numero di fili non valido")
    # Al riavvio il rifiuto si dice, e Rack parte lo stesso.
    RackFinto.prossimo_ponte = PonteMotore()
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato", 2)
    assert ("errore", "Impostazioni del motore: numero di fili non valido") in collegamento.notizie


def test_testo_del_carico():
    """Dalla 1.20.0: la prima frase sta nei 40 caratteri della barra braille."""
    dati = {"medio": 0.123, "picco": 0.181, "picco_massimo": 1.452, "sopra": 1}
    testo = dal_vivo.testo_del_carico(dati)
    assert testo == "Processore 12.3% medio, 18.1% di picco. Dall'avvio: picco 145.2%, 1 secondo sopra il 100%."
    assert len(testo.split(". ")[0]) < 40
    assert dal_vivo.testo_del_carico({"medio": None, "picco": 0.0}).endswith("picco 0.0%, 0 secondi sopra il 100%.")


def test_carico_del_processore(collegamento, monkeypatch):
    """Dalla 1.20.0: F3 chiede il carico; il filo guarda da solo se supera il 100%, e lo dice
    al massimo una volta ogni AVVISO_DEL_CARICO secondi. La prima misura fa da partenza."""
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append((dati, problema))
        fatto.set()
    collegamento.carico(richiamo)
    assert fatto.wait(5) and risposte[-1] == (None, "Rack non è in funzione")
    ponte = PonteCarico()
    RackFinto.prossimo_ponte = ponte
    collegamento.avvia(g.Griglia())
    collegamento.aspetta("avviato")
    ponte.sopra = 1
    monkeypatch.setattr(dal_vivo, "OGNI_QUANTO_IL_CARICO", 0.01)
    fatto.clear()
    collegamento.carico(richiamo)
    assert fatto.wait(5) and risposte[-1][0]["sopra"] == 1
    # Il secondo sopra il 100% già contato all'avvio non si dice.
    _aspetta_che(lambda: ponte.quanti() >= 3)
    assert not any(evento == "sovraccarico" for evento, _d in collegamento.notizie)
    ponte.sopra = 2
    assert collegamento.aspetta("sovraccarico")["sopra"] == 2
    # Entro dieci secondi non si ripete.
    ponte.sopra = 3
    visti = ponte.quanti()
    _aspetta_che(lambda: ponte.quanti() >= visti + 3)
    assert sum(1 for evento, _d in collegamento.notizie if evento == "sovraccarico") == 1
    monkeypatch.setattr(dal_vivo, "AVVISO_DEL_CARICO", 0.0)
    ponte.sopra = 4
    assert collegamento.aspetta("sovraccarico", 2)["sopra"] == 4


def test_campi_di_testo(collegamento):
    RackFinto.prossimo_ponte = PonteConNote()
    griglia = g.Griglia()
    note = _o("VCO")
    griglia.metti(0, 0, note)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    risposte = []
    fatto = threading.Event()

    def richiamo(dati, problema):
        risposte.append((dati, problema))
        fatto.set()
    collegamento.campi(note, richiamo)
    assert fatto.wait(5)
    campo = risposte[-1][0][0]
    assert campo["testo"] == "vecchio" and risposte[-1][1] is None
    fatto.clear()
    collegamento.scrivi_campo(note, campo, "nuovo\ntesto", richiamo)
    assert fatto.wait(5)
    assert risposte[-1][0]["campo"]["testo"] == "nuovo\ntesto"
    assert ("scrivi_campo", {"id": note.id, "indice": 0, "etichetta": "", "testo": "nuovo\ntesto"}) in RackFinto.ultimo.richieste
    # Come una voce del menu, il testo cambiato resta nell'oggetto.
    assert note.opzioni == {"text": "nuovo\ntesto"}
    fatto.clear()
    collegamento.scrivi_campo(note, dict(campo, etichetta="Altro"), "x", richiamo)
    assert fatto.wait(5)
    assert risposte[-1] == (None, "il pannello è cambiato: il campo non c'è più")
    assert note.opzioni == {"text": "nuovo\ntesto"}


QWERTY = {"driver": -11, "deviceName": "QWERTY keyboard (US)", "channel": 0}
TASTIERA = {"driver": 5371, "deviceName": "SoundClay keyboard", "channel": -1}
COLLEGATE = [{"driver": 4, "nome_driver": "Windows MIDI", "dispositivo": 0, "nome_dispositivo": "Arturia KeyStep 32 1"}]


def _da_preset(modello, plugin="Core", **dati):
    return g.Oggetto(plugin, modello, modello, salvato={"plugin": plugin, "model": modello, "data": dati})


CONTROLLER = {"driver": 5371, "deviceName": "SoundClay controller", "channel": -1}


def test_chi_impara_passa_al_controller():
    """Dalla 2.17.0, issue 20: aprendo un preset di prima, un MIDI Map in ascolto di SoundClay keyboard va su
    SoundClay controller, in silenzio e col suo canale; chi si suona resta sulla tastiera."""
    for modello in ("MIDI-Map", "MIDICCToCVInterface", "MIDITriggerToCVInterface"):
        mappatore = _da_preset(modello, midi={**TASTIERA, "channel": 3})
        assert not dal_vivo.passa_alla_tastiera(mappatore) and mappatore.salvato["data"]["midi"] == {**CONTROLLER, "channel": 3}
        nuovo = _da_preset(modello, midi=dict(QWERTY))
        assert dal_vivo.passa_alla_tastiera(nuovo, COLLEGATE) and nuovo.salvato["data"]["midi"] == CONTROLLER
    # Un MIDI to CV messo apposta su SoundClay controller ci resta: quel nome, prima, non c'era.
    for porta in (CONTROLLER, TASTIERA):
        suona = _da_preset("MIDIToCVInterface", midi=dict(porta))
        assert not dal_vivo.passa_alla_tastiera(suona, COLLEGATE) and suona.salvato["data"]["midi"] == porta


class PonteConApparecchi(PonteFinto):
    """Un ponte che dice gli apparecchi MIDI, come il 2.23.0."""

    def __init__(self):
        super().__init__()
        self.visti = []

    def chiedi(self, cmd, **argomenti):
        if cmd == "controller":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "controller": {"servono": True, "apparecchi": [{"nome": n, "nome_driver": "Windows MIDI", "stato": s} for n, s in self.visti]}}
        if cmd == "tastiera":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "tastiera": {"dispositivi": [{"driver": 4, "nome_driver": "Windows MIDI", "dispositivo": i, "nome_dispositivo": n}
                                                             for i, (n, _s) in enumerate(self.visti)]}}
        return super().chiedi(cmd, **argomenti)


def test_gli_apparecchi_che_vanno_e_vengono(collegamento):
    """Dalla 2.17.0, issue 20: quelli che ci sono già non si dicono; chi arriva, chi se ne va e chi è occupato sì,
    una volta sola, anche se Windows cambia il numero. La tastiera ricordata che mancava si collega."""
    ponte = RackFinto.prossimo_ponte = PonteConApparecchi()
    ponte.visti = [("nanoKONTROL2 0", "aperto")]
    collegamento.tastiera_vera = {"nome_driver": "Windows MIDI", "nome_dispositivo": "microKEY 1"}
    collegamento.controller_esclusi = ["Vecchio"]
    collegamento.avvia(g.Griglia())
    collegamento.aspetta("avviato")
    arrivate = []

    def guarda(*visti):
        ponte.visti = list(visti)
        fatto = threading.Event()
        collegamento.controller(lambda _dati, _problema: fatto.set())
        assert fatto.wait(5)
        nuove = [d for e, d in collegamento.notizie if e == "apparecchi"][len(arrivate):]
        arrivate.extend(nuove)
        return [{chiave: nomi for chiave, nomi in d.items() if nomi} for d in nuove]
    assert guarda(("nanoKONTROL2 0", "aperto")) == []
    assert ponte.richieste[-1] == ("controller", {"esclusi": ["Vecchio"]})
    assert guarda(("Altro 0", "chiuso"), ("nanoKONTROL2 1", "aperto")) == [{"nuovi": ["Altro"]}]
    assert guarda(("Altro 0", "occupato"), ("nanoKONTROL2 1", "aperto")) == [{"occupati": ["Altro"]}]
    assert guarda(("Altro 0", "occupato"), ("nanoKONTROL2 1", "aperto")) == []
    # Chiuso perché non serve non vuol dire libero, e non si ridice; sentito sì.
    assert guarda(("Altro 0", "chiuso"), ("nanoKONTROL2 1", "aperto")) == [] == guarda(("Altro 0", "occupato"), ("nanoKONTROL2 1", "aperto"))
    assert guarda(("Altro 0", "aperto"), ("nanoKONTROL2 1", "aperto")) == [{"liberi": ["Altro"]}]
    assert guarda(("nanoKONTROL2 0", "aperto"), ("microKEY 1", "aperto")) == [{"tastiere": ["microKEY"], "persi": ["Altro"]}]
    assert ("tastiera", {"driver": 4, "dispositivo": 1, "ricorda": True}) in ponte.richieste
    # Due uguali sono due: il secondo che arriva, e che se ne va, si dice.
    con_uno = ("nanoKONTROL2 0", "aperto"), ("microKEY 1", "tastiera")
    assert guarda(*con_uno) == [] and guarda(*con_uno, ("nanoKONTROL2 2", "aperto")) == [{"nuovi": ["nanoKONTROL2"]}]
    assert guarda(*con_uno, ("nanoKONTROL2 2", "occupato")) == [{"occupati": ["nanoKONTROL2"]}]
    assert guarda(*con_uno) == [{"persi": ["nanoKONTROL2"]}]
    # La tastiera e un apparecchio uguale: il secondo è un apparecchio, e non la tastiera di nuovo.
    con_due = *con_uno, ("microKEY 2", "aperto")
    assert guarda(*con_due) == [{"nuovi": ["microKEY"]}] and guarda(*con_uno) == [{"persi": ["microKEY"]}]
    # Due uguali e occupati, che si liberano uno alla volta; e uno libero che arriva accanto a uno occupato.
    assert guarda(*con_uno, ("X 2", "occupato"), ("X 3", "occupato")) == [{"occupati": ["X", "X"]}]
    assert guarda(*con_uno, ("X 2", "aperto"), ("X 3", "occupato")) == [{"liberi": ["X"]}]
    assert guarda(*con_uno, ("X 2", "aperto"), ("X 3", "aperto")) == [{"liberi": ["X"]}]
    assert guarda(*con_uno, ("X 2", "occupato")) == [{"persi": ["X"], "occupati": ["X"]}]
    assert guarda(*con_uno, ("X 2", "occupato"), ("X 3", "aperto")) == [{"nuovi": ["X"]}]
    assert guarda(*con_uno) == [{"persi": ["X", "X"]}]
    # La tastiera presa da un altro programma, quando torna, è la tastiera, e non un apparecchio che si sente.
    assert guarda(con_uno[0], ("microKEY 1", "occupato")) == [{"occupati": ["microKEY"]}] and guarda(*con_uno) == [{"tastiere": ["microKEY"]}]
    # Senza una tastiera ricordata, un apparecchio senza nome non fa danni.
    collegamento.tastiera_vera = None
    guarda(*con_uno, (" 2", "aperto"))
    assert collegamento.stato_rack == dal_vivo.IN_FUNZIONE
    guarda(*con_uno)
    # Ascoltando per imparare si aprono subito; finito, li chiude la sorveglianza, con calma.
    prima = ponte.richieste.count(("controller", {"esclusi": ["Vecchio"]}))
    collegamento.ascolta(True)
    collegamento.ascolta(False)
    guarda(*con_uno)
    assert ponte.richieste.count(("controller", {"esclusi": ["Vecchio"]})) == prima + 2
    assert [a["nome"] for a in collegamento.apparecchi] == ["nanoKONTROL2 0", "microKEY 1"]


def test_ingressi_midi_che_qui_non_sentono():
    """Dalla 2.4.0: la tastiera QWERTY, nessun dispositivo e un dispositivo che non c'è diventano
    SoundClay keyboard; una tastiera collegata resta, anche col numero di porta cambiato."""
    # QWERTY, dalla 2.3.0; gli altri dati del modulo restano.
    midi = _da_preset("MIDIToCVInterface", midi=dict(QWERTY), channels=2)
    assert dal_vivo.passa_alla_tastiera(midi, COLLEGATE) and midi.salvato["data"] == {"midi": TASTIERA, "channels": 2}
    assert not dal_vivo.passa_alla_tastiera(midi, COLLEGATE)
    for porta in ({"driver": 4, "channel": -1}, {"driver": -1, "deviceName": "", "channel": -1}, {"driver": 5371, "channel": -1},
                  {"driver": 2, "deviceName": "KeyStep Pro:KeyStep Pro MIDI 1 24:0", "channel": -1}):
        midi = _da_preset("MIDIToCVInterface", midi=dict(porta))
        assert dal_vivo.passa_alla_tastiera(midi, COLLEGATE) and midi.salvato["data"]["midi"] == TASTIERA, porta
    # Collegata, con un altro numero di porta: Rack da solo non la ritroverebbe; il canale resta.
    vera = _da_preset("MIDICCToCVInterface", midi={"driver": 4, "deviceName": "Arturia KeyStep 32 3", "channel": 2})
    assert not dal_vivo.passa_alla_tastiera(vera, COLLEGATE)
    assert vera.salvato["data"]["midi"] == {"driver": 4, "deviceName": "Arturia KeyStep 32 1", "channel": 2}
    # Se il ponte non dice le tastiere, un nome resta com'è; la QWERTY passa lo stesso.
    ignota = _da_preset("MIDIToCVInterface", midi={"driver": 4, "deviceName": "Nord Lead", "channel": -1})
    assert not dal_vivo.passa_alla_tastiera(ignota) and dal_vivo.passa_alla_tastiera(_da_preset("MIDI-Map", midi=dict(QWERTY)))
    # Le uscite, le porte audio e gli oggetti senza stato salvato non si toccano.
    cat = _da_preset("MidiCat", "Stoermelder-P1", midiInput={"driver": -1, "channel": -1}, midiOutput={"driver": -1, "channel": -1})
    assert dal_vivo.passa_alla_tastiera(cat, []) and cat.salvato["data"] == {"midiInput": CONTROLLER, "midiOutput": {"driver": -1, "channel": -1}}
    for fuori in (_da_preset("CV-MIDI", midi={"driver": 4, "channel": 0}), _da_preset("AudioInterface2", audio={"driver": 5, "deviceName": "Built-in"}),
                  g.Oggetto("Core", "MIDIToCVInterface", "MIDI to CV")):
        prima = json.dumps(fuori.salvato)
        assert not dal_vivo.passa_alla_tastiera(fuori, []) and json.dumps(fuori.salvato) == prima


class PonteConTastiere(PonteFinto):
    """Un ponte che dice le tastiere collegate, e che conosce il MIDI to CV."""

    def chiedi(self, cmd, **argomenti):
        if cmd == "tastiera":
            self.richieste.append((cmd, argomenti))
            return {"ok": True, "tastiera": {"dispositivi": [dict(c) for c in COLLEGATE]}}
        if cmd == "aggiungi" and argomenti["modello"] == "MIDIToCVInterface":
            return super().chiedi(cmd, **{**argomenti, "modello": "VCO"})
        return super().chiedi(cmd, **argomenti)


def test_preset_coi_midi_che_non_sentono(collegamento):
    """I moduli passati nascono in Rack già su SoundClay keyboard, e si dicono una volta sola:
    con Rack pronto all'avvio, da soli aprendo un preset. Il preset non risulta cambiato."""
    def griglia_nuova():
        griglia = g.Griglia()
        griglia.metti(1, 0, _da_preset("MIDIToCVInterface", midi=dict(QWERTY)))
        griglia.metti(0, 1, _da_preset("MIDIToCVInterface", midi={"driver": 4, "channel": -1}))
        griglia.metti(0, 0, _da_preset("MIDIToCVInterface", midi={"driver": 4, "deviceName": "Arturia KeyStep 32 1", "channel": -1}))
        scelta = _da_preset("MIDIToCVInterface", midi={"driver": 4, "channel": -1})
        scelta.periferiche[0] = {"canale": 3}
        griglia.metti(2, 0, scelta)
        return griglia
    attesi = [((1, 0), "MIDIToCVInterface"), ((0, 1), "MIDIToCVInterface")]
    griglia = griglia_nuova()
    impronta = griglia.impronta()
    RackFinto.prossimo_ponte = PonteConTastiere()
    collegamento.avvia(griglia)
    assert collegamento.aspetta("avviato")["passati"] == attesi
    nati = [a["json"]["data"]["midi"] for c, a in RackFinto.ultimo.richieste if c == "aggiungi"]
    assert nati.count(TASTIERA) == 2 and griglia.impronta() == impronta
    # Aprendo un altro preset.
    seconda = griglia_nuova()
    collegamento.carica(griglia.case.values(), seconda)
    assert collegamento.aspetta("tastiere_passate") == attesi
    # Rack che riparte non lo ridice.
    RackFinto.prossimo_ponte = PonteConTastiere()
    collegamento.avvia(seconda)
    assert collegamento.aspetta("avviato", 2)["passati"] == []


def test_i_moduli_tengono_il_loro_id(collegamento):
    """Dalla 2.5.1: un modulo nasce con l'id della patch, se è libero, e lo riprende dopo Ctrl+Z e
    dopo un riavvio di Rack: chi lo nomina nei suoi dati, come PatchMaster, lo ritrova."""
    griglia = g.Griglia()
    vco, vcf, nuovo = _o("VCO"), _o("VCF"), _o("Audio")
    vco.numero, vcf.numero = 5000, 1
    for x, o in enumerate((vco, vcf, nuovo)):
        griglia.metti(x, 0, o)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    # Il ponte finto sta all'id 1: il VCF ne prende uno nuovo, e tiene quello.
    assert vco.id == 5000 and vcf.id not in (None, 1)
    assert [o.numero for o in (vco, vcf, nuovo)] == [vco.id, vcf.id, nuovo.id]
    prima = [vco.id, vcf.id, nuovo.id]
    # Tolto e rimesso, come con Ctrl+Z: i file del modulo restano, come in Rack.
    griglia.togli(0, 0)
    collegamento.togli(vco, griglia)
    griglia.metti(0, 0, vco)
    collegamento.aggiungi(vco, griglia)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert vco.id == 5000 and RackFinto.ultimo.dimenticati == []
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato", 2)
    assert [vco.id, vcf.id, nuovo.id] == prima
    # Un altro preset con gli stessi id: i vecchi moduli se ne vanno coi loro file, e gli id sono liberi.
    altra = g.Griglia()
    altro = _o("VCF")
    altro.numero = 5000
    altra.metti(0, 0, altro)
    collegamento.carica([vco, vcf, nuovo], altra)
    collegamento.aspetta("caricato")
    assert altro.id == 5000 and sorted(RackFinto.ultimo.dimenticati) == sorted(prima)


def test_i_file_dei_moduli(collegamento, tmp_path):
    """Dalla 2.6.0: i file stanno al loro posto prima che il modulo nasca, tornano con l'esportazione,
    seguono le copie, e quelli lasciati da un modulo tolto non si toccano."""
    cartella = tmp_path / "rack" / "autosave" / "modules"
    griglia = g.Griglia()
    vco, vcf = _o("VCO"), _o("VCF")
    vco.numero, vco.file = 5000, {"wavetable.wav": b"onda", "sotto/a.dat": b"1"}
    visti = []

    class PonteCheGuarda(PonteFinto):
        def chiedi(self, cmd, **argomenti):
            if cmd == "aggiungi" and argomenti.get("id") is not None:
                visti.append((argomenti["id"], sorted(p.name for p in (cartella / str(argomenti["id"])).rglob("*") if p.is_file())))
            return super().chiedi(cmd, **argomenti)
    RackFinto.prossimo_ponte = PonteCheGuarda()
    griglia.metti(0, 0, vco)
    griglia.metti(1, 0, vcf)
    collegamento.avvia(griglia)
    collegamento.aspetta("avviato")
    assert visti == [(5000, ["a.dat", "wavetable.wav"])]
    # Il modulo ha caricato un'altra onda, e il VCF ha scritto un file suo.
    (cartella / "5000" / "wavetable.wav").write_bytes(b"nuova")
    (cartella / str(vcf.id)).mkdir()
    (cartella / str(vcf.id) / "b.wav").write_bytes(b"2")
    _patch, foto = collegamento.esporta_e_aspetta(griglia, 5)
    assert foto["file"] == {vco: {"wavetable.wav": b"nuova", "sotto/a.dat": b"1"}, vcf: {"b.wav": b"2"}}
    # Tolto e rimesso, ritrova i file di adesso, non quelli dell'apertura.
    collegamento.togli(vco, griglia)
    collegamento.aggiungi(vco, griglia)
    # La copia nasce coi file dell'originale, in una cartella sua.
    gemello = vco.gemello()
    griglia.inserisci(2, 0, gemello)
    collegamento.gemello(vco, gemello, griglia)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato")
    assert (cartella / "5000" / "wavetable.wav").read_bytes() == b"nuova"
    assert gemello.id not in (None, 5000) and (cartella / str(gemello.id) / "wavetable.wav").read_bytes() == b"nuova"
    # Un id già preso, qui quello del ponte: i file vanno con quello nuovo, scelto prima.
    altro = _o("VCF")
    altro.numero, altro.file = 1, {"c.wav": b"3"}
    griglia.inserisci(3, 0, altro)
    collegamento.aggiungi(altro, griglia)
    collegamento.chiedi_stato()
    collegamento.aspetta("stato", 2)
    assert altro.id != 1 and not (cartella / "1").exists() and (cartella / str(altro.id) / "c.wav").read_bytes() == b"3"
    assert not [e for e, _d in collegamento.notizie if e == "errore"]


def test_i_file_che_non_si_scrivono_si_dicono(collegamento, monkeypatch):
    """Il disco pieno, o un permesso negato: il modulo nasce lo stesso, e SoundClay lo dice."""
    griglia = g.Griglia()
    vco = _o("VCO")
    vco.numero, vco.file = 5000, {"wavetable.wav": b"onda"}
    griglia.metti(0, 0, vco)

    def negato(*_argomenti, **_altri):
        raise PermissionError("accesso negato")
    monkeypatch.setattr(dal_vivo.os, "listdir", lambda _c: [])
    monkeypatch.setattr(collegamento, "_cartella_dei_file", lambda numero: "\0")
    monkeypatch.setattr(dal_vivo.os, "makedirs", negato)
    collegamento._metti_i_file(vco)
    assert collegamento.notizie[-1] == ("errore", "VCO, i file della patch: accesso negato")


def test_gli_occupati_si_dicono_dopo_rack_pronto(collegamento, monkeypatch):
    """Dalla revisione della 2.17.0: con un mappatore nella griglia ricreata, l'avviso di un apparecchio occupato
    arriva dopo avviato, che altrimenti lo interromperebbe. E la tastiera occupata si dice occupata."""
    monkeypatch.setitem(LARGHEZZE, "MIDI-Map", 6)

    class Ponte(PonteConApparecchi):
        def chiedi(self, cmd, **argomenti):
            if cmd == "tastiera" and "dispositivo" in argomenti:
                self.richieste.append((cmd, argomenti))
                return {"ok": False, "errore": "la tastiera MIDI non si apre"}
            return super().chiedi(cmd, **argomenti)
    ponte = RackFinto.prossimo_ponte = Ponte()
    ponte.visti = [("nanoKONTROL2 0", "occupato"), ("microKEY 1", "occupato")]
    collegamento.tastiera_vera = {"nome_driver": "Windows MIDI", "nome_dispositivo": "microKEY 1"}
    griglia = g.Griglia()
    griglia.metti(0, 0, g.Oggetto("Core", "MIDI-Map", "MIDI Map"))
    collegamento.avvia(griglia)
    assert collegamento.aspetta("avviato")["tastiera"] == ("microKEY 1", dal_vivo.OCCUPATA)
    fatto = threading.Event()
    collegamento.controller(lambda _dati, _problema: fatto.set())
    assert fatto.wait(5)
    notizie = [(e, d) for e, d in collegamento.notizie if e in ("avviato", "apparecchi")]
    assert [e for e, _d in notizie] == ["avviato", "apparecchi"] and notizie[1][1]["occupati"] == ["nanoKONTROL2", "microKEY"]
    # Il ponte la tiene a mente, e non la si richiede a ogni giro.
    assert sum(cmd == "tastiera" and "dispositivo" in a for cmd, a in ponte.richieste) == 1
