"""Prove della finestra principale, sul desktop nascosto, con i tasti mandati ai gestori."""

import pytest
import wx

import finestra as f
import griglia as g
import nomi_personali


class SintesiFinta:
    def __init__(self):
        self.detti = []

    def dici(self, testo, *argomenti, **opzioni):
        self.detti.append(testo)


CACHE = {"versione_cache": 1, "rack": "VCV Rack 2.6.4", "plugin": {
    "Fundamental": {"versione": "2.6.4", "nome": "VCV Free", "marca": "VCV", "modelli": {
        "VCO": {"nome": "VCO", "descrizione": "Oscillatore", "etichette": ["Oscillator"], "nascosto": False, "parametri": [],
                "ingressi": [{"indice": 0, "nome": "V/Oct"}, {"indice": 1, "nome": "#2"}], "uscite": [{"indice": 0, "nome": "Sine"}]},
        "Nascosto": {"nome": "Vecchio", "descrizione": "", "etichette": [], "nascosto": True, "parametri": [], "ingressi": [], "uscite": []},
    }},
    "SoundClay": {"versione": "2.1.0", "nome": "SoundClay", "marca": "", "modelli": {
        "Bridge": {"nome": "Bridge", "descrizione": "", "etichette": [], "nascosto": False, "parametri": [], "ingressi": [], "uscite": []}}},
}, "scartati": []}


def _tasto(codice, ctrl=False, alt=False, shift=False):
    evento = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
    evento.SetKeyCode(codice)
    evento.SetControlDown(ctrl)
    evento.SetAltDown(alt)
    evento.SetShiftDown(shift)
    return evento


@pytest.fixture
def finestra(app_wx, senza_avvisi, monkeypatch):
    nomi = nomi_personali.vuoti()
    nomi_personali.rinomina(nomi, "Fundamental", "VCO", "ingressi", 1, "FM")
    sintesi = SintesiFinta()
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    finestra = f.Finestra(cache=CACHE, nomi=nomi, sintesi=sintesi)
    finestra.guardia.grazia = 0
    yield finestra
    finestra.Destroy()


def _premi(finestra, codice, **modificatori):
    finestra.tasto(_tasto(codice, **modificatori))
    return finestra.ultimo_annuncio if hasattr(finestra, "ultimo_annuncio") else None


def _cursore(finestra):
    _ok, colonna, riga = finestra.area.PositionToXY(finestra.area.GetInsertionPoint())
    linea = finestra.area.GetLineText(riga)
    return linea[colonna:colonna + 3]


def _posa_vco(finestra, monkeypatch):
    class Finto:
        def __init__(self, genitore, moduli, casa):
            assert [m["modello"] for m in moduli] == ["VCO"]
            self.scelto = moduli[0]

        def ShowModal(self):
            return wx.ID_OK

        def Destroy(self):
            pass
    monkeypatch.setattr(f, "DialogoModuli", Finto)
    return _premi(finestra, wx.WXK_RETURN)


def test_movimento_e_testo(finestra):
    assert finestra.area.GetNumberOfLines() == 2
    assert _cursore(finestra) == "A1 "
    assert _premi(finestra, wx.WXK_RIGHT) == "B1 (vuota)"
    assert _cursore(finestra) == "B1 "
    assert _premi(finestra, wx.WXK_UP) == "B2 (vuota)"
    assert _premi(finestra, wx.WXK_UP).startswith("Bordo")
    assert _premi(finestra, wx.WXK_HOME, ctrl=True) == "A1 (vuota)"
    assert _premi(finestra, wx.WXK_END) == "C1 (vuota)"


def test_posa_sposta_e_togli(finestra, monkeypatch):
    assert _posa_vco(finestra, monkeypatch) == "VCO posato in A1"
    assert finestra.area.GetLineText(1).startswith("A1 VCO In 0/2 Out 0/1")
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_LEFT)
    detto = _premi(finestra, wx.WXK_RIGHT, ctrl=True)
    assert detto == "VCO in B1, spinto 1 oggetto"
    assert finestra.griglia.oggetto(2, 0) is not None
    detto = _premi(finestra, wx.WXK_RIGHT, ctrl=True)
    assert "griglia allargata a 4 per 2" in detto
    assert _cursore(finestra) == "C1 "
    assert _premi(finestra, wx.WXK_DELETE) == "VCO tolto da C1"
    assert finestra.griglia.quanti() == 1
    assert _premi(finestra, wx.WXK_RIGHT) == "D1 VCO In 0/2 Out 0/1"
    assert _premi(finestra, ord("I"), shift=True) == "Ingressi: V/Oct, FM."
    assert _premi(finestra, ord("O")) == "Nessun cavo in uscita"


def test_solleva_posa_e_annulla(finestra, monkeypatch):
    _posa_vco(finestra, monkeypatch)
    assert _premi(finestra, wx.WXK_SPACE) == "VCO sollevato da A1"
    assert _premi(finestra, wx.WXK_UP) == "A2 (vuota), in mano VCO"
    assert _premi(finestra, wx.WXK_ESCAPE) == "VCO resta in A1"
    _premi(finestra, wx.WXK_SPACE)
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, wx.WXK_SPACE) == "VCO posato in B1"
    assert finestra.griglia.oggetto(1, 0) is not None and finestra.griglia.oggetto(0, 0) is None


def test_allarga(finestra):
    assert _premi(finestra, wx.WXK_RIGHT, alt=True).startswith("Non sei sul bordo")
    detto = _premi(finestra, wx.WXK_LEFT, alt=True)
    assert detto.endswith("4 per 2, sei in B1")
    assert _cursore(finestra) == "B1 "
    assert finestra.area.GetLineText(1).startswith("A1 (vuota)")
    _premi(finestra, wx.WXK_DOWN, alt=True)
    assert finestra.griglia.righe == 3 and _cursore(finestra) == "B2 "


class VivoFinto:
    def __init__(self):
        self.chiamate = []
        self.stato_rack = "in funzione"

    def __getattr__(self, nome):
        return lambda *argomenti: self.chiamate.append(nome)


def test_la_griglia_comanda_rack(finestra, monkeypatch):
    finestra.vivo = VivoFinto()
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT, ctrl=True)
    _premi(finestra, wx.WXK_SPACE)
    _premi(finestra, wx.WXK_UP)
    _premi(finestra, wx.WXK_SPACE)
    _premi(finestra, wx.WXK_UP, alt=True)
    _premi(finestra, wx.WXK_DELETE)
    assert finestra.vivo.chiamate == ["aggiungi", "disponi", "disponi", "disponi", "togli"]
    finestra.evento_rack("caduto", "prova")
    assert finestra.ultimo_annuncio == "Rack è caduto. Riavvialo dal menu Rack"
    assert "Rack caduto." in finestra.GetStatusBar().GetStatusText()
    finestra.evento_rack("stato", {"stato": "in funzione", "frequenza": 48000.0, "moduli": 2})
    assert finestra.ultimo_annuncio == "Rack in funzione a 48000 Hz, 2 moduli"


def test_riepilogo_e_comandi(finestra, monkeypatch):
    _posa_vco(finestra, monkeypatch)
    finestra.riepilogo()
    assert finestra.ultimo_annuncio == "Griglia 3 per 2, 1 oggetto: A1 VCO"
    assert "Ctrl+frecce" in f.testo_dei_comandi()
    assert g.coordinata(finestra.colonna, finestra.riga) == "A1"
