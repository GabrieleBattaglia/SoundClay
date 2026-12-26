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
                 {"indice": 1, "nome": "PW", "valore": 0.50001, "predefinito": 0.5, "min": 0.0, "max": 1.0, "testo": "50", "unita": "%"},
                 {"indice": 2, "nome": "Vecchio", "valore": 1.0, "predefinito": 0.0, "min": 0.0, "max": 1.0, "testo": "1", "sul_pannello": False}]
    nome = lambda p: p["nome"]  # noqa: E731
    assert monitor.testo_dei_valori(parametri, nome) == "1 valore cambiato. Freq: 523.25 Hz."
    assert monitor.testo_dei_valori(parametri[1:], nome) == "Tutti i valori sono quelli iniziali."
    assert monitor.testo_dei_valori([], nome) == "Non ha parametri."
    porta = {"tipo": "audio", "nome_dispositivo": "Altoparlanti", "frequenza": 48000.0, "blocco": 256}
    midi = [{"nome": "Tasti", "stato": "tastiera"}, {"nome": "Manopole", "stato": "aperto"}, {"nome": "Altro", "stato": "occupato"}, {"nome": "Suo", "stato": "escluso"}]
    assert monitor.testo_degli_apparecchi([("E1 Audio 2", porta)], midi) == (
        "E1 Audio 2: Altoparlanti, 48000 Hz, blocchi da 256 campioni. Tastiera MIDI: Tasti. Per le mappature: Manopole. "
        "Usati da un altro programma: Altro. Lasciati agli altri programmi: Suo.")
    assert monitor.testo_degli_apparecchi([], []) == "Nella griglia non c'è una scheda audio. Nessun apparecchio MIDI collegato."
    assert monitor.testo_degli_apparecchi([("E1 Audio 2", {})], []).startswith("E1 Audio 2: nessuna scheda audio.")


class PonteCheMisura:
    """Il ponte 2.24.0: la prima domanda comincia la misura, quella dopo la trova pronta."""

    def __init__(self, durate, osservava):
        self.durate, self.osservava, self.chiesti = list(durate), list(osservava), []

    def chiedi(self, comando, **argomenti):
        self.chiesti.append((comando, {k: v for k, v in argomenti.items() if k != "id"}))
        if comando != "segnali":
            return {"ok": True}
        return {"ok": True, "prese": ["le prese"], "durata": self.durate.pop(0), "osservava": self.osservava.pop(0)}


@pytest.mark.parametrize(("durate", "osservava", "attacca", "attesi"), [
    # Dalla griglia: si comincia, si legge e si smette di osservare.
    ([0.0, 0.4], [False, True], None, [("segnali", {"tutte": False}), ("segnali", {"tutte": False}), ("osserva", {})]),
    # Dal Fronte la misura c'è già, e continua.
    ([0.5], [True], None, [("segnali", {"tutte": False})]),
    # Un'uscita senza cavo si attacca una volta sola.
    ([0.0, 0.4], [True, True], 2, [("segnali", {"tutte": False, "attacca": 2}), ("segnali", {"tutte": False})]),
    # La finestra si è chiusa mentre si aspettava: si smette. E un canale nuovo fa ricominciare, ma non per sempre.
    ([0.0, 0.1, 0.1, 0.1], [True, False, True, True], None, [("segnali", {"tutte": False})] * 4 + [("osserva", {})]),
])
def test_la_misura_non_ferma_il_filo(monkeypatch, durate, osservava, attacca, attesi):
    monkeypatch.setattr(dal_vivo, "ATTESA_MISURA", 0.01)
    vivo = dal_vivo.Collegamento.__new__(dal_vivo.Collegamento)
    vivo.ponte, vivo.coda, risposte = PonteCheMisura(durate, osservava), dal_vivo.queue.Queue(), []
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=5)
    vivo.segnali(vco, lambda prese, problema: risposte.append((prese, problema)), attacca=attacca)
    while not risposte:
        nome, *argomenti = vivo.coda.get(timeout=2)
        getattr(vivo, "_" + nome)(*argomenti)
    assert risposte == [(["le prese"], None)] and vivo.ponte.chiesti == attesi


class VivoCheMisura(VivoFinto):
    def __init__(self):
        super().__init__()
        self.richieste, self.pronte = [], []

    def segnali(self, oggetto, richiamo, tutte=False, attacca=None):
        self.richieste.append((oggetto.detto, tutte, attacca))
        self.pronte.append(richiamo)

    def letture(self, _oggetto, richiamo, osserva=True):
        self.richieste.append(("letture", osserva))
        richiamo({"testi": ["C4"], "luci": [{"indice": 0, "nome": "Phase", "valore": 1.0}], "prese": []}, None)

    def info(self, _oggetto, richiamo):
        richiamo({"parametri": [{"indice": 2, "nome": "Freq", "valore": 1.0, "predefinito": 0.0, "min": -4.0, "max": 4.0, "testo": "C5", "unita": ""}]}, None)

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
    finestra.di_i_valori()
    assert finestra.ultimo_annuncio.startswith(f"A1: {vco.detto}. ")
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
    assert finestra.ultimo_annuncio == f"A1: {vco.detto}. C4. Phase: accesa." and vivo.richieste[-1] == ("letture", False)
    finestra.di_i_valori()
    assert finestra.ultimo_annuncio == f"A1: {vco.detto}. 1 valore cambiato. Freq: C5."
    # F12 ripete per intero, anche i pezzi com'erano scritti.
    pezzi = list(finestra._pezzi)
    finestra.ripeti_l_annuncio()
    assert finestra._pezzi == pezzi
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
