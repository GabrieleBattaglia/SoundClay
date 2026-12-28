"""Prove dei segnali e dei monitor da F8 a F12, issue 19.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
"""

import pytest
import wx

import dal_vivo
import finestra as f
import finestra_oggetto as fo
import griglia as g
import monitor
import nomi_personali
import segnali
from tests.test_finestra import CACHE, SintesiFinta, VivoFinto


def m(adesso=0.0, minimo=None, massimo=None, **altro):
    return {"adesso": adesso, "min": adesso if minimo is None else minimo, "max": adesso if massimo is None else massimo, "salite": 0, "frequenza": None,
            "due_livelli": False, **altro}


def presa(tipo, nome, *misure, collegato=True, indice=0, **altro):
    return {"tipo": tipo, "indice": indice, "nome": nome, "collegato": collegato, "attaccato": False, "canali": len(misure), "misure": list(misure), **altro}


@pytest.mark.parametrize(("nome", "misura", "atteso"), [
    ("V/Oct", m(1.25), "fissa a 1.25 V"),
    ("FM", m(0.3, -2.0, 2.0, frequenza=5.1, salite=2), "da -2 a 2 V, 5.1 Hz"),
    ("Out", m(0.3, -5.0, 5.0, frequenza=2093.4), "da -5 a 5 V, 2093 Hz"),
    ("Cutoff", m(2.1, 1.8, 2.3), "ora 2.1 V, fra 1.8 e 2.3 V"),
    # Un trigger dura un millesimo di secondo: adesso è spento, ma c'è stato.
    ("Gate", m(10.0), "acceso, 10 V"),
    ("Gate", m(0.0, 0.0, 10.0, salite=2, frequenza=5.0), "spento, 0 V, 2 impulsi"),
    ("Clock in", m(0.0), "spento, 0 V"),
    ("Reset", m(1.0), "fissa a 1 V"),
    # Un clock veloce come un suono si dice con la frequenza; e un nome che contiene gate per caso non è un gate.
    ("Clock", m(10.0, 0.0, 10.0, frequenza=110.0), "da 0 a 10 V, 110 Hz"),
    ("Propagate", m(10.0), "fissa a 10 V"),
    # Senza un nome che lo dica, due livelli restano volt.
    ("#1", m(10.0, 0.0, 10.0, due_livelli=True, salite=1), "a due livelli, 0 e 10 V, ora 10 V"),
    ("Out", {"adesso": None, "min": None, "max": None}, "segnale non valido"),
])
def test_che_cosa_dice_una_misura(nome, misura, atteso):
    assert segnali.testo_misura(misura, segnali.da_gate(nome)) == atteso


def test_una_presa():
    assert segnali.testo_presa(presa("ingresso", "FM", collegato=False), "FM") == "In FM: nessun cavo"
    assert segnali.testo_presa(presa("uscita", "Saw", m(), collegato=False), "Saw") == "Out Saw, senza cavo: ferma a 0 V, può non essere calcolata"
    assert segnali.testo_presa(presa("uscita", "Saw", m(1.0), collegato=False, attaccato=True), "Saw") == "Out Saw, senza cavo: fissa a 1 V"
    # Misurata col cavo di SoundClay, un'uscita polifonica dice i suoi canali come una collegata.
    quattro = presa("uscita", "Gate", m(0.0), m(10.0), m(10.0), m(10.0), collegato=False, attaccato=True)
    assert segnali.testo_presa(quattro, "Gate") == "Out Gate, senza cavo: 4 canali, 3 accesi"
    assert segnali.testo_canali(quattro, "Gate") == "Out Gate, senza cavo, 4 canali. 1: spento, 0 V. Da 2 a 4: acceso, 10 V."
    assert segnali.testo_presa(presa("uscita", "Saw", m(0.0, -5.0, 5.0, frequenza=100.0), collegato=False), "Saw") == "Out Saw, senza cavo: da -5 a 5 V, 100 Hz"
    assert segnali.testo_presa(presa("uscita", "Saw"), "Saw") == "Out Saw: nessun segnale"
    # Il gate lo dice il nome di Rack, o quello dato con F2.
    assert segnali.testo_presa(presa("ingresso", "Gate", m(10.0)), "Nota") == "In Nota: acceso, 10 V"
    assert segnali.testo_presa(presa("ingresso", "#3", m(10.0)), "Gate del basso") == "In Gate del basso: acceso, 10 V"
    tre = presa("uscita", "Pitch", m(0.0), m(0.0), m(0.58))
    assert segnali.testo_presa(tre, "Pitch") == "Out Pitch: 3 canali, il primo: fissa a 0 V"
    assert segnali.testo_canali(tre, "Pitch") == "Out Pitch, 3 canali. Da 1 a 2: fissa a 0 V. 3: fissa a 0.58 V."
    assert segnali.testo_canali(presa("ingresso", "FM", m(1.0)), "FM") == "In FM: fissa a 1 V."
    for accesi, atteso in ((0, "tutti spenti"), (1, "1 acceso"), (2, "2 accesi"), (3, "tutti accesi")):
        gate = presa("ingresso", "Gate", *[m(10.0 if i < accesi else 0.0) for i in range(3)])
        assert segnali.testo_presa(gate, "Gate") == f"In Gate: 3 canali, {atteso}"
    assert segnali.testo_presa(presa("ingresso", "Trig", m(0.0, 0.0, 10.0, salite=2), m()), "Trig") == "In Trig: 2 canali, tutti spenti, 2 impulsi"
    assert segnali.frasi([], None) == "Nessuna presa collegata."


def test_i_valori_e_gli_apparecchi():
    parametri = [{"indice": 0, "nome": "Freq", "valore": 1.0, "predefinito": 0.0, "min": -4.0, "max": 4.0, "testo": "523.25", "unita": " Hz"},
                 {"indice": 1, "nome": "PW", "valore": 0.500001, "predefinito": 0.5, "min": 0.0, "max": 1.0, "testo": "50", "unita": "%"},
                 {"indice": 2, "nome": "Vecchio", "valore": 1.0, "predefinito": 0.0, "min": 0.0, "max": 1.0, "testo": "1", "sul_pannello": False}]
    nome = lambda p: p["nome"]  # noqa: E731
    assert monitor.testo_dei_valori(parametri, nome) == "1 valore cambiato. Freq: 523.25 Hz."
    assert monitor.testo_dei_valori(parametri[1:], nome) == "Tutti i valori sono quelli iniziali."
    # Il passo più fine del Fronte conta.
    assert monitor.testo_dei_valori([dict(parametri[1], valore=0.5001, testo="50.01")], nome) == "1 valore cambiato. PW: 50.01%."
    assert monitor.testo_dei_valori([], nome) == "Non ha parametri."
    porta = {"tipo": "audio", "nome_dispositivo": "Altoparlanti", "frequenza": 48000.0, "blocco": 256}
    midi = [{"nome": "Tasti", "stato": "tastiera"}, {"nome": "Manopole", "stato": "aperto"}, {"nome": "Altro", "stato": "occupato"}, {"nome": "Suo", "stato": "escluso"}, {"nome": "Fermo", "stato": "chiuso"}]
    assert monitor.testo_degli_apparecchi([("E1 Audio 2", porta)], midi) == (
        "E1 Audio 2: Altoparlanti, 48000 Hz, blocchi da 256 campioni. Tastiera MIDI: Tasti. Per le mappature: Manopole. "
        "Usati da un altro programma: Altro. Lasciati agli altri programmi: Suo. Collegati, adesso non servono: Fermo.")
    assert monitor.testo_degli_apparecchi([], []) == "Nella griglia non c'è una scheda audio. Nessun apparecchio MIDI collegato."
    assert monitor.testo_degli_apparecchi([("E1 Audio 2", {})], []).startswith("E1 Audio 2: nessuna scheda audio.")


class PonteCheMisura:
    """Il ponte 2.24.0: la prima domanda comincia la misura, quelle dopo la trovano pronta o no."""

    def __init__(self, complete, durata=0.4):
        self.complete, self.durata, self.chiesti = list(complete), durata, []

    def chiedi(self, comando, **argomenti):
        self.chiesti.append((comando, argomenti))
        if comando != "segnali":
            return {"ok": True}
        completa = self.complete.pop(0)
        return {"ok": True, "prese": [{"collegato": True, "attaccato": False}], "durata": self.durata if completa else 0.0, "completa": completa}


@pytest.fixture
def vivo(monkeypatch):
    monkeypatch.setattr(dal_vivo, "ATTESA_MISURA", 0.02)
    monkeypatch.setattr(dal_vivo, "ATTESA_LED", 0.01)
    vivo = dal_vivo.Collegamento.__new__(dal_vivo.Collegamento)
    vivo._audio = {}
    vivo.coda, vivo._osservato, vivo._misura, vivo._lettura, vivo.risposte = dal_vivo.queue.Queue(), None, 0, 0, []
    return vivo


def _lavora(vivo, quante=1):
    while len(vivo.risposte) < quante:
        nome, *argomenti = vivo.coda.get(timeout=2)
        getattr(vivo, "_" + nome)(*argomenti)


@pytest.mark.parametrize(("complete", "attacca", "attesi"), [
    # Dalla griglia: si comincia, si legge e si smette di osservare.
    ([False, True], None, [{"comincia": True}, {}]),
    # Dal Fronte la misura c'è già.
    ([True], None, [{"comincia": True}]),
    # Un'uscita senza cavo si attacca una volta sola, e la stacca il ponte.
    ([False, False, True], 2, [{"comincia": True, "attacca": 2}, {}, {}]),
    # Un canale nuovo fa ricominciare, ma non per sempre.
    ([False] * 4, None, [{"comincia": True}, {}, {}, {"ultima": True}]),
])
def test_la_misura_non_ferma_il_filo(vivo, complete, attacca, attesi):
    vivo.ponte = PonteCheMisura(complete)
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=5)
    vivo.segnali(vco, lambda *risposta: vivo.risposte.append(risposta), attacca=attacca)
    _lavora(vivo)
    assert vivo.ponte.chiesti == [("segnali", {"id": 5, "tutte": False, **a}) for a in attesi] + [("osserva", {})]
    # Senza una misura si dice, e non si dice che le prese non sono collegate.
    assert vivo.risposte == ([([{"collegato": True, "attaccato": False}], None)] if len(attesi) < 4 else [(None, "la misura non è riuscita, riprova")])


def test_una_misura_alla_volta(vivo):
    """F8 su un oggetto e subito su un altro: la prima tace, e la seconda non se la fa rubare."""
    vivo.ponte = PonteCheMisura([False, False, True])
    vco, vcf = (g.Oggetto("Fundamental", n, n, id=i) for i, n in ((5, "VCO"), (6, "VCF")))
    vivo.segnali(vco, lambda *_risposta: vivo.risposte.append("vco"))
    vivo.segnali(vcf, lambda *_risposta: vivo.risposte.append("vcf"))
    _lavora(vivo)
    assert vivo.risposte == ["vcf"] and [a["id"] for c, a in vivo.ponte.chiesti if c == "segnali"] == [5, 6, 6]


def test_dopo_la_misura_si_osserva_di_nuovo_la_finestra(vivo):
    """Dal Retro, F8 su un cavo misura l'oggetto da cui parte: poi il Display deve ritrovare il suo."""
    vco, vcf = (g.Oggetto("Fundamental", n, n, id=i) for i, n in ((5, "VCO"), (6, "VCF")))
    for osservato, attesa in ((vcf, [("osserva", {"id": 6})]), (vco, []), (None, [("osserva", {})])):
        vivo.ponte, vivo._osservato, vivo.risposte = PonteCheMisura([True]), osservato, []
        vivo.segnali(vco, lambda *risposta: vivo.risposte.append(risposta))
        _lavora(vivo)
        assert vivo.ponte.chiesti[1:] == attesa


class PonteCheGuarda(PonteCheMisura):
    """Il ponte 2.28.0: letture dice se i LED sono stati guardati abbastanza."""

    def chiedi(self, comando, **argomenti):
        if comando != "letture":
            return super().chiedi(comando, **argomenti)
        self.chiesti.append((comando, argomenti))
        return {"ok": True, "testi": ["1.50"], "led": [], "led_completi": self.complete.pop(0), "prese": []}


def test_f9_aspetta_i_led(vivo):
    """La risposta arriva quando si sa se un LED lampeggia, o quando è passato troppo tempo; poi il ponte smette."""
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=5)
    for complete in ([True], [False, False, True], [False] * (dal_vivo.LETTURE_DEI_LED + 1)):
        vivo.ponte, vivo.risposte = PonteCheGuarda(complete), []
        vivo.letture(vco, lambda *risposta: vivo.risposte.append(risposta), osserva=False)
        _lavora(vivo)
        assert len(vivo.risposte) == 1 and vivo.risposte[0][0]["testi"] == ["1.5"] and vivo.ponte.complete == []
        assert set(map(str, vivo.ponte.chiesti[:-1])) == {str(("letture", {"id": 5, "osserva": False, "led": True}))} and vivo.ponte.chiesti[-1] == ("osserva", {})
    # Dal Fronte si risponde subito con quello che c'è, e si resta a osservare.
    vivo.ponte, vivo.risposte = PonteCheGuarda([False]), []
    vivo.letture(vco, lambda *risposta: vivo.risposte.append(risposta))
    _lavora(vivo)
    assert vivo.ponte.chiesti == [("letture", {"id": 5})] and vivo._osservato is vco


def test_il_fronte_di_un_altro_oggetto_fa_tacere_f9(vivo):
    """F9 su un oggetto e subito Invio su un altro: F9 non gli ruba la misura dei LED ricominciando la sua."""
    vco, vcf = (g.Oggetto("Fundamental", n, n, id=i) for i, n in ((5, "VCO"), (6, "VCF")))
    vivo.ponte, vivo.risposte = PonteCheGuarda([False, False, True, True]), []
    vivo.letture(vco, lambda *_risposta: vivo.risposte.append("f9"), osserva=False)
    nome, *argomenti = vivo.coda.get(timeout=2)
    getattr(vivo, "_" + nome)(*argomenti)
    for volta in (1, 2):
        vivo.letture(vcf, lambda *_risposta: vivo.risposte.append("fronte"))
        _lavora(vivo, volta)
    with pytest.raises(dal_vivo.queue.Empty):
        while True:
            nome, *argomenti = vivo.coda.get(timeout=0.1)
            getattr(vivo, "_" + nome)(*argomenti)
    assert vivo.risposte == ["fronte", "fronte"] and [a["id"] for _c, a in vivo.ponte.chiesti] == [5, 6, 6]


def test_vince_l_ultimo_monitor(vivo):
    """F9 e subito F8, o il contrario: parla solo l'ultimo."""
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=5)

    def f8():
        vivo.segnali(vco, lambda *_risposta: vivo.risposte.append("f8"))

    def f9():
        vivo.letture(vco, lambda *_risposta: vivo.risposte.append("f9"), osserva=False)
    for tasti, atteso in (((f9, f8), "f8"), ((f8, f9), "f9"), ((f9, f9), "f9")):
        vivo.ponte, vivo.risposte = PonteCheGuarda([False, False, True, True]), []
        for tasto in tasti:
            tasto()
        _lavora(vivo)
        assert vivo.risposte == [atteso]
        with pytest.raises(dal_vivo.queue.Empty):
            while True:
                nome, *argomenti = vivo.coda.get(timeout=0.1)
                getattr(vivo, "_" + nome)(*argomenti)
        assert vivo.risposte == [atteso]


def test_due_misure_di_seguito_come_una(vivo):
    """Per la AI: di un'onda lenta mezzo secondo mostra un pezzo solo."""
    prima = [presa("uscita", "Sine", m(1.0, 0.0, 5.0)), presa("ingresso", "Gate", m(0.0))]
    dopo = [presa("uscita", "Sine", m(-3.0, -5.0, 1.0, frequenza=4.5), m(2.0)), presa("ingresso", "Gate", m(10.0, 0.0, 10.0, due_livelli=True)), presa("uscita", "Nuova", m(1.0), indice=3)]
    unite = segnali.unisci(prima, dopo)
    assert [(p["nome"], [(x["adesso"], x["min"], x["max"], x["frequenza"], x["due_livelli"]) for x in p["misure"]]) for p in unite] == [
        ("Sine", [(-3.0, -5.0, 5.0, 4.5, False), (2.0, 2.0, 2.0, None, False)]), ("Gate", [(10.0, 0.0, 10.0, None, True)]), ("Nuova", [(1.0, 1.0, 1.0, None, False)])]
    assert segnali.unisci([], dopo)[0]["misure"][0]["min"] == -5.0 and segnali.unisci(prima, [presa("uscita", "Sine", {"min": None})])[0]["misure"] == [{"min": None}]


def test_unire_non_perde_gli_impulsi_ne_le_misure():
    """Un trigger visto solo nella prima lettura, e un'ultima lettura rimasta senza misure."""
    prima = [presa("uscita", "Clock", m(0.0, 0.0, 10.0, salite=1)), presa("ingresso", "FM", m(2.0))]
    unite = segnali.unisci(prima, [presa("uscita", "Clock", m(0.0)), presa("ingresso", "FM")])
    assert [segnali.testo_presa(p, p["nome"]) for p in unite] == ["Out Clock: spento, 0 V, 1 impulso", "In FM: fissa a 2 V"]


def test_le_letture_dicono_che_rack_e_caduto(vivo):
    """Il Fronte legge due volte al secondo: se nessuno gli risponde, il Display resta fermo all'ultima lettura."""
    class Cade:
        def chiedi(self, _comando, **_argomenti):
            raise dal_vivo.PonteCaduto("caduto per prova")
    vivo.ponte = Cade()
    with pytest.raises(dal_vivo.PonteCaduto):
        vivo._letture(g.Oggetto("Fundamental", "VCO", "VCO", id=5), lambda *risposta: vivo.risposte.append(risposta))
    assert vivo.risposte == [(None, "caduto per prova")]


def test_un_interruttore_gia_a_posto_non_si_tocca(vivo, monkeypatch):
    """Ctrl+Z mentre Rack riparte: il modulo rinasce già spento, e sceglierlo lo riaccenderebbe."""
    monkeypatch.setattr(dal_vivo, "permetti_il_primo_piano", lambda _rack: None)
    vivo.rack, chiesti, acceso = None, [], [False]

    class Ponte:
        def chiedi(self, comando, **argomenti):
            chiesti.append(comando)
            if comando == "scegli_menu":
                acceso[0] = not acceso[0]
            return {"ok": True, "prima": {}, "modulo": {}, "voci": [{"tipo": "voce", "testo": "Flip", "posto": 1, "spuntata": acceso[0]}]}
    vivo.ponte = Ponte()
    frolic, voce = g.Oggetto("CosineKitty-Sapphire", "Frolic", "Frolic", id=5), {"tipo": "voce", "testo": "Flip", "percorso": [1]}
    for voluta, atteso in ((False, ["menu"]), (True, ["menu", "scegli_menu"]), (True, ["menu"]), (None, ["scegli_menu"])):
        chiesti.clear()
        vivo.scegli_menu(frolic, voce, lambda *risposta: vivo.risposte.append(risposta), controllo=("uscita", 0), voluta=voluta)
        _lavora(vivo, len(vivo.risposte) + 1)
        assert chiesti == atteso
    assert acceso == [False]


class VivoCheMisura(VivoFinto):
    def __init__(self):
        super().__init__()
        self.richieste, self.pronte = [], []

    def segnali(self, oggetto, richiamo, tutte=False, attacca=None):
        self.richieste.append((oggetto.detto, tutte, attacca))
        self.pronte.append(richiamo)

    def letture(self, _oggetto, richiamo, osserva=True):
        self.richieste.append(("letture", osserva))
        richiamo({"testi": ["C4"], "led": [{"nome": "Phase", "basi": ["#90c73e"], "adesso": 1.0, "min": 1.0, "max": 1.0, "colori": ["#90c73e"], "colore": "#90c73e"}], "prese": []}, None)

    def info(self, _oggetto, richiamo):
        # Per un interruttore senza etichette Rack non manda un testo.
        richiamo({"parametri": [{"indice": 2, "nome": "Freq", "valore": 1.0, "predefinito": 0.0, "min": -4.0, "max": 4.0, "testo": "C5", "unita": ""},
                                {"indice": 3, "nome": "Invert", "valore": 1.0, "predefinito": 0.0, "min": 0.0, "max": 1.0, "testo": "", "unita": "", "posizioni": []},
                                {"indice": 4, "nome": "Vecchio", "valore": 1.0, "predefinito": 0.0, "min": 0.0, "max": 2.0, "testo": "1", "unita": "", "sul_pannello": False}]}, None)

    def apparecchi_in_uso(self, griglia, richiamo):
        richiamo(([(o, {"nome_dispositivo": "Altoparlanti"}) for o in griglia.case.values()], [{"nome": "Tasti 1", "stato": "tastiera"}]), None)


@pytest.fixture
def finestra(app_wx, senza_avvisi, monkeypatch):
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    finestra = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta())
    finestra.guardia.grazia = 0
    yield finestra
    finestra.Destroy()


def test_i_monitor_nella_griglia(finestra):
    finestra.ripeti_l_annuncio()
    for azione in (finestra.di_i_segnali, finestra.di_il_display, finestra.di_i_valori):
        azione()
        assert finestra.ultimo_annuncio == "Casa vuota"
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=5, proprio="Basso")
    finestra.griglia.metti(0, 0, vco)
    finestra.disegna()
    for azione in (finestra.di_i_segnali, finestra.di_il_display, finestra.di_gli_apparecchi_in_uso):
        azione()
        assert finestra.ultimo_annuncio == "Rack non è in funzione"
    # Senza Rack valgono i valori della patch da cui l'oggetto viene; di un modulo non installato non si sa niente.
    finestra.cache = {"plugin": {"Fundamental": {"modelli": {"VCO": {"parametri": [{"indice": 2, "nome": "Freq", "min": 0.0, "max": 1.0, "predefinito": 0.5}]}}}}}
    finestra.di_i_valori()
    assert finestra.ultimo_annuncio == f"A1: {vco.detto}. Tutti i valori sono quelli iniziali."
    vco.salvato = {"params": [{"id": 2, "value": 0.9}]}
    finestra.di_i_valori()
    assert finestra.ultimo_annuncio == f"A1: {vco.detto}. 1 valore cambiato. Freq: 0.9."
    finestra.griglia.metti(1, 0, g.Oggetto("Manca", "Manca", "Manca", id=None))
    finestra.colonna = 1
    finestra.di_i_valori()
    assert finestra.ultimo_annuncio == "B1: Manca. I suoi parametri non si conoscono: il modulo non è installato"
    finestra.griglia.togli(1, 0)
    finestra.colonna = 0
    vivo = finestra.vivo = VivoCheMisura()
    finestra.di_i_segnali()
    vivo.pronte.pop()([presa("ingresso", "V/Oct", m(1.0)), presa("uscita", "Sine", m(0.0, -5.0, 5.0, frequenza=440.0))], None)
    assert finestra.ultimo_annuncio == f"A1: {vco.detto}. In V/Oct: fissa a 1 V. Out Sine: da -5 a 5 V, 440 Hz."
    # Il testo dei moduli va alla voce com'è scritto: C4 lì è una nota.
    assert [come for _testo, come in finestra._pezzi] == [False, True]
    finestra.di_i_segnali(canali=True)
    assert vivo.richieste == [(vco.detto, False, None), (vco.detto, True, None)]
    # Il cursore se n'è andato prima della risposta: la voce sta già dicendo un'altra casa.
    detto = finestra.ultimo_annuncio
    finestra.colonna = 1
    vivo.pronte.pop()([], None)
    assert finestra.ultimo_annuncio == detto
    finestra.colonna = 0
    finestra.di_i_segnali()
    vivo.pronte.pop()(None, "caduto")
    assert finestra.ultimo_annuncio == f"A1: {vco.detto}. Segnali non letti: caduto"
    finestra.di_il_display()
    assert finestra.ultimo_annuncio == f"A1: {vco.detto}. C4. Phase: LED verde, fisso." and vivo.richieste[-1] == ("letture", False)
    finestra.di_i_valori()
    assert finestra.ultimo_annuncio == f"A1: {vco.detto}. 2 valori cambiati. Freq: C5. Invert: acceso."
    # Uno nascosto conta se Gabriele ha scelto di vederlo sul Fronte.
    nomi_personali.mostra(finestra.nomi, "Fundamental", "VCO", [4])
    finestra.di_i_valori()
    assert finestra.ultimo_annuncio.endswith("3 valori cambiati. Freq: C5. Invert: acceso. Vecchio: 1.")
    # F12 ripete per intero, anche i pezzi com'erano scritti.
    pezzi = list(finestra._pezzi)
    finestra.ripeti_l_annuncio()
    assert finestra._pezzi == pezzi
    # Anche quello detto in coda, come un cambio della AI, quando la voce era libera.
    finestra._annuncio.Stop()
    finestra.accoda("Un cambio della AI: posato LFO in C1")
    finestra.ripeti_l_annuncio()
    assert finestra.ultimo_annuncio == "Un cambio della AI: posato LFO in C1"
    finestra.di_gli_apparecchi_in_uso()
    assert finestra.ultimo_annuncio == f"A1 {vco.detto}: Altoparlanti. Tastiera MIDI: Tasti."


def test_i_segnali_nella_finestra_dell_oggetto(finestra):
    vco, vcf = (g.Oggetto("Fundamental", n, n, id=i, ingressi=[{"indice": 0, "nome": "In"}], uscite=[{"indice": 0, "nome": "Sine"}, {"indice": 1, "nome": "Saw"}])
                for i, n in ((5, "VCO"), (6, "VCF")))
    finestra.griglia.metti(0, 0, vco)
    finestra.griglia.metti(1, 0, vcf)
    cavo, _altri = finestra.griglia.collega(vcf, 0, vco, 0)
    vivo = finestra.vivo = VivoCheMisura()
    finestra.vivo.stato_rack = "in funzione"
    aperta = fo.FinestraOggetto(None, vco, "A1", {"parametri": [], "ingressi": vco.ingressi, "uscite": vco.uscite}, finestra.nomi, griglia=finestra.griglia, principale=finestra)
    aperta.di_i_segnali()
    assert aperta.ultimo_annuncio == "Rack non è in funzione"
    # Rack c'è, ma non ha questo modulo: riavviarlo non serve.
    aperta.collegamento = vivo
    aperta.di_i_segnali()
    assert aperta.ultimo_annuncio == "In Rack VCO non c'è"
    aperta.vivo, braille = vivo, []
    aperta.braille = braille.append
    prese = [presa("ingresso", "In", m(1.0)), presa("uscita", "Sine", collegato=False), presa("uscita", "Saw", m(2.0), collegato=False, attaccato=True, indice=1)]
    # Sul Fronte tutte; sul Retro la presa, il ramo, o l'uscita da cui parte il cavo, col testo anche in braille.
    for dove, richiesta, detto in ((None, ("VCO", False, None), "In In: fissa a 1 V. Out Sine: nessun cavo. Out Saw, senza cavo: fissa a 2 V."),
                                   ((None, "ingressi", None), ("VCO", False, None), "In In: fissa a 1 V."),
                                   ((None, "ingressi", 0), ("VCO", True, None), "In In: fissa a 1 V."),
                                   ((None, "uscite", 1), ("VCO", True, 1), "Out Saw, senza cavo: fissa a 2 V."),
                                   ((cavo, "ingressi", 0), ("VCF", True, None), "Out Sine: nessun cavo.")):
        aperta._presa_del_retro = lambda dove=dove: dove
        aperta.di_i_segnali()
        assert vivo.richieste[-1] == richiesta
        vivo.pronte.pop()(prese, None)
        assert aperta.ultimo_annuncio == detto
    assert braille == ["In In: fissa a 1 V.", "Out Saw, senza cavo: fissa a 2 V.", "Out Sine: nessun cavo."]
    aperta.di_i_segnali(canali=True)
    vivo.pronte.pop()(None, "caduto")
    assert vivo.richieste[-1][1] is True and aperta.ultimo_annuncio == "Segnali non letti: caduto"
    aperta.Destroy()
    wx.SafeYield(None, True)
