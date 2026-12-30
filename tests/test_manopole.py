"""Le manopole della tastiera virtuale fuori dalla tastiera: le uscite del MIDI CC to CV, Ctrl+M e la patch.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
"""

import wx

import cavi
import dal_vivo
import finestra as f
import griglia as g
import manopole
import mappature
import nomi_personali
import segnali
import strumenti_ai
import tastiera
from tests.test_finestra import VivoFinto, _con_midi_map, _posa_vco, finestra  # noqa: F401 - finestra è una fixture

CELLE = [{"indice": i, "nome": f"Cell {i + 1}"} for i in range(16)]


def _manopole(**altro):
    return g.Oggetto(*manopole.MODULO, "MIDI CC to CV", uscite=[dict(c) for c in CELLE], opzioni={"ccs": list(manopole.OPZIONI["ccs"])}, **altro)


def test_i_nomi_non_sono_case_e_i_cc_sono_diversi():
    """A1, F4 e K8 sarebbero anche case: la voce le direbbe Alfa 1, Foxtrot 4, Kilo 8."""
    for n in range(5):
        assert g.testo_parlato(manopole.nome(n), 12, 9) == manopole.nome(n)
    assert g.testo_parlato("Manopola A1", 12, 9) == "Manopola Alfa 1"
    assert len(set(manopole.CC)) == 5 == len(manopole.NOMI) == len(set(manopole.NOMI))
    # Ognuna ha un tasto che alza e uno che abbassa, e nessuno è una nota.
    assert sorted(tastiera.TASTI_DELLE_MANOPOLE.values()) == [(n, verso) for n in range(5) for verso in (-1, 1)]
    assert not set(tastiera.TASTI_DELLE_MANOPOLE) & {*tastiera.RIGA_BASE, *tastiera.RIGA_SOPRA, tastiera.MODULAZIONE_SU}
    assert len(manopole.OPZIONI["ccs"]) == mappature.NUMERO_CELLE and len(set(manopole.OPZIONI["ccs"])) == 16


def test_il_nome_dell_uscita_viene_dalla_cella():
    """Dovunque la cella ascolti una manopola; F2 vince, e le altre celle restano di Rack."""
    nomi, oggetto = nomi_personali.vuoti(), _manopole()
    assert [cavi.nome_porta(nomi, oggetto, "uscite", i) for i in range(6)] == ["Manopola 1A", "Manopola 4F", "Manopola 8K", "Manopola Apice À", "Manopola Back Invio", "Cell 6"]
    # Uno posato quando erano tre resta com'era.
    di_prima = g.Oggetto(*manopole.MODULO, "MIDI CC to CV", uscite=[dict(c) for c in CELLE], opzioni={"ccs": [102, 103, 104, *range(4, 17)]})
    assert [cavi.nome_porta(nomi, di_prima, "uscite", i) for i in range(2, 5)] == ["Manopola 8K", "Cell 4", "Cell 5"]
    assert segnali.con_i_nomi(nomi, oggetto)("uscita", 1, "Cell 2") == "Manopola 4F"
    # Un modulo di una patch, coi suoi dati, e uno messo a mano su una manopola in un'altra cella.
    altro = g.Oggetto(*manopole.MODULO, "MIDI CC to CV", uscite=[dict(c) for c in CELLE], salvato={"data": {"ccs": [1, 104, *range(3, 17)]}})
    assert [cavi.nome_porta(nomi, altro, "uscite", i) for i in range(2)] == ["Cell 1", "Manopola 8K"]
    assert manopole.nome_presa(nomi, altro, "uscite", 0, "Cell 1", {"ccs": [103, *range(2, 17)]}) == "Manopola 4F"
    nomi_personali.rinomina(nomi, *manopole.MODULO, "uscite", 0, "Taglio")
    assert cavi.nome_porta(nomi, oggetto, "uscite", 0) == "Taglio"
    vco = g.Oggetto("Fundamental", "VCO", "VCO", uscite=[{"indice": 0, "nome": "Sine"}])
    assert cavi.nome_porta(nomi, vco, "uscite", 0) == "Sine"


def test_le_mappature_dicono_la_manopola():
    assert mappature.testo_cc(102) == "Manopola 1A" and mappature.testo_cc(74) == "CC 74" and mappature.testo_cc(-1) == "nessun CC"


def test_ctrl_m_sceglie_una_manopola(app_wx):
    """Nel dialogo che ascolta i tasti 1, 4 e 8 scrivono il CC: le manopole sono pulsanti. Per una nota non ci sono."""
    for tipo, atteso in (("cc", 103), ("cc_o_nota", ("cc", 103))):
        dialogo = mappature.DialogoAscolto(None, "Mappa Frequency", tipo)
        try:
            esiti = []
            dialogo.EndModal = esiti.append
            pulsanti = [c for c in dialogo.GetChildren()[0].GetChildren() if isinstance(c, wx.Button)]
            assert [p.GetLabelText() for p in pulsanti][:5] == [f"Manopola {n} della tastiera virtuale" for n in ("1A", "4F", "8K", "Apice À", "Back Invio")]
            # I tasti Alt: 1, 4, 8, A e B, tutti diversi.
            assert [p.GetLabel()[p.GetLabel().index("&") + 1] for p in pulsanti[:5]] == list("148AB")
            pulsanti[1].Command(wx.CommandEvent(wx.EVT_BUTTON.typeId, pulsanti[1].GetId()))
            assert dialogo.valore == atteso and esiti == [wx.ID_OK]
        finally:
            dialogo.Destroy()
    dialogo = mappature.DialogoAscolto(None, "Cella", "nota")
    try:
        assert not any("Manopola" in c.GetLabel() for c in dialogo.GetChildren()[0].GetChildren())
    finally:
        dialogo.Destroy()


def test_dalla_libreria_nasce_pronto(finestra, monkeypatch):  # noqa: F811 - la fixture
    """In cima alla libreria, col nome Manopole, sulle prime cinque celle; la AI lo posa allo stesso modo."""
    finestra.cache = _con_midi_map()
    prima = finestra.moduli_della_libreria()[0]
    assert (prima["nome"], prima["nome_plugin"]) == ("Manopole della tastiera", "SoundClay")

    class Scelta:
        def __init__(self, *_argomenti):
            self.scelto = prima

        def ShowModal(self):
            return wx.ID_OK

        def Destroy(self):
            pass
    monkeypatch.setattr(f, "DialogoModuli", Scelta)
    finestra.invio()
    oggetto = finestra.griglia.oggetto(0, 0)
    assert oggetto.detto == "Manopole, MIDI CC to CV" and oggetto.opzioni == manopole.OPZIONI and oggetto.opzioni["ccs"] is not manopole.OPZIONI["ccs"]
    monkeypatch.setattr(strumenti_ai, "PAUSA_CAMBIO", 0)
    esecutore = strumenti_ai.Esecutore(finestra, lambda funzione: funzione())
    trovati = esecutore.esegui("cerca_moduli", {"testo": "manopole tastiera"})["moduli"]
    assert (trovati[0]["plugin"], trovati[0]["modello"]) == ("SoundClay", "Manopole")
    esecutore._fai_aggiungi("SoundClay", "Manopole", "B1")
    assert finestra.griglia.oggetto(1, 0).opzioni == manopole.OPZIONI and finestra.griglia.oggetto(1, 0).proprio == "Manopole"


class VivoCheInforma(VivoFinto):
    """Rack che risponde a info coi dati che gli si danno, per oggetto."""

    def __init__(self):
        super().__init__()
        self.dati, self.mandati = {}, []

    def info(self, oggetto, richiamo):
        richiamo(self.dati.get(id(oggetto)), None)

    def messaggio(self, *byte):
        self.mandati.append(byte)


def test_che_cosa_muove_una_manopola(finestra, monkeypatch):  # noqa: F811 - la fixture
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    _posa_vco(finestra, monkeypatch)
    vco, vivo, griglia = finestra.griglia.oggetto(0, 0), VivoCheInforma(), finestra.griglia
    finestra.vivo, vco.id = vivo, 5
    esiti = []

    def chiedi(n):
        esiti.clear()
        finestra._che_cosa_muove(n, lambda *esito: esiti.append(esito))
        return esiti
    assert chiedi(0) == [(None, None)]
    # Un'uscita senza cavo non muove niente; col cavo si sa dove sta la manopola, dai valori che Rack ricorda.
    celle, mappa = _manopole(id=6), g.Oggetto("Core", "MIDI-Map", "MIDI Map", id=7)
    griglia.metti(1, 0, celle)
    griglia.metti(2, 0, mappa)
    assert chiedi(0) == [(None, None)]
    griglia.collega(celle, 0, vco, 0)
    vivo.dati[id(celle)] = {"dati": {"values": [0] * 102 + [77, 5, 6] + [0] * 23}}
    assert chiedi(0) == [("", 77)] and chiedi(1) == [(None, None)]
    # Con Ctrl+M il valore vero, e la posizione dal parametro.
    griglia.mappa(mappa, 103, vco, 2)
    vivo.dati[id(vco)] = {"parametri": [{"indice": 2, "nome": "Frequency", "valore": 0.0, "min": -54.0, "max": 54.0, "testo": "261.63", "unita": " Hz"}]}
    assert chiedi(1) == [("Frequency: 261.63 Hz", 63.5)]
    griglia.mappa(mappa, 103, vco, 3)
    vivo.dati[id(vco)]["parametri"].append({"indice": 3, "nome": "Pulse width", "valore": 1.0, "min": 0.0, "max": 1.0, "testo": "100", "unita": "%"})
    assert chiedi(1) == [(f"Frequency di {vco.detto}: 261.63 Hz, Pulse width di {vco.detto}: 100%", 63.5)]
    # Un modulo spento non manda niente, e Rack che non risponde nemmeno: i volt non si inventano.
    celle.spento = True
    assert chiedi(0) == [("MIDI CC to CV è spento", 77)]
    vivo.dati.clear()
    assert chiedi(1) == [("Rack non risponde", None)] and chiedi(0) == [("Rack non risponde", None)]


def test_la_posizione_da_uno_slot_di_midi_cat(finestra, monkeypatch):  # noqa: F811 - la fixture
    """L'etichetta e lo slew non c'entrano, l'intervallo si rovescia, una curva no; e si chiede anche a patch in arrivo."""
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    _posa_vco(finestra, monkeypatch)
    vco, vivo, griglia = finestra.griglia.oggetto(0, 0), VivoCheInforma(), finestra.griglia
    finestra.vivo, vco.id, cat = vivo, None, g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT")
    griglia.metti(1, 0, cat)
    vivo.dati[id(vco)] = {"parametri": [{"indice": 2, "nome": "Level", "valore": 0.25, "min": 0.0, "max": 1.0, "testo": "25", "unita": "%"}]}
    for impostazioni, posizione in (((), 31.75), ((("label", "Taglio"),), 31.75), ((("slew", 2.0),), 31.75), ((("max", 0.0), ("min", 1.0)), 95.25), ((("max", 0.5),), 63.5), ((("curve", 1.0),), None)):
        griglia.mappa(cat, 102, vco, 2, impostazioni=impostazioni)
        esiti = []
        finestra._che_cosa_muove(0, lambda *esito, esiti=esiti: esiti.append(esito))
        assert esiti == [("Level: 25%", posizione)], impostazioni


def test_dove_il_cc_si_manda_serve_il_numero(app_wx):
    """CV to MIDI CC manda, non ascolta: niente nomi di manopole, né pulsanti."""
    assert mappature.testo_valore("cc", 102) == "Manopola 1A" and mappature.testo_valore("cc", 102, False) == "CC 102" and mappature.testo_valore("cc", -1, False) == "nessun CC"
    dialogo = mappature.DialogoAscolto(None, "Cella", "cc", ascolta=False)
    try:
        assert not any("Manopola" in c.GetLabel() for c in dialogo.GetChildren()[0].GetChildren())
    finally:
        dialogo.Destroy()


class PonteCheRicorda:
    def __init__(self):
        self.chiesti = []

    def chiedi(self, comando, **argomenti):
        self.chiesti.append((comando, argomenti))
        return {"ok": True}


def test_un_modulo_che_rinasce_ha_le_posizioni_di_adesso(monkeypatch):
    """Canc e Ctrl+Z, o Rack che riparte: il modulo torna dall'ultimo salvataggio, e la manopola va rimandata. Un'altra
    patch invece ha le sue."""
    vivo = dal_vivo.Collegamento.__new__(dal_vivo.Collegamento)
    vivo.ponte, vivo._cc_manopole, vivo._audio = PonteCheRicorda(), {}, {}
    for nome in ("_crea", "_disponi", "_scrivi_mappe", "_svuota"):
        monkeypatch.setattr(vivo, nome, lambda *_a: None)
    monkeypatch.setattr(vivo, "_passa_alla_tastiera", lambda _foto: [])
    vivo.notifica = lambda *_a: None
    for byte in ([0xB0, 102, 40], [0xB0, 1, 9], [0xB0, 102, 110], [0x90, 60, 100]):
        vivo._messaggio(byte)
    vivo.ponte.chiesti.clear()
    vivo._aggiungi(_manopole(), {"case": []})
    vivo._ricrea({"case": []})
    assert vivo.ponte.chiesti == [("messaggio", {"byte": [0xB0, 102, 110]})] * 2
    vivo.ponte.chiesti.clear()
    vivo._carica([], {"case": []})
    assert vivo.ponte.chiesti == [] and vivo._cc_manopole == {}


def test_muovere_una_manopola_cambia_la_patch(finestra, monkeypatch):  # noqa: F811 - la fixture
    """Il valore lo salva Rack: SoundClay deve proporre di salvare, ma solo se la manopola va da qualche parte."""
    _posa_vco(finestra, monkeypatch)
    finestra.vivo, celle = VivoCheInforma(), _manopole(id=6)
    finestra.griglia.metti(1, 0, celle)
    finestra.ricorda_salvata()
    finestra._messaggio_della_tastiera(0xB0, 102, 30)
    finestra._messaggio_della_tastiera(0xB0, 1, 30)
    assert not finestra.modificato()
    finestra.griglia.collega(celle, 0, finestra.griglia.oggetto(0, 0), 0)
    finestra.ricorda_salvata()
    finestra._messaggio_della_tastiera(0xB0, 1, 31)
    assert not finestra.modificato()
    finestra._messaggio_della_tastiera(0xB0, 102, 31)
    assert finestra.modificato() and finestra.vivo.mandati == [(0xB0, 102, 30), (0xB0, 1, 30), (0xB0, 1, 31), (0xB0, 102, 31)]
