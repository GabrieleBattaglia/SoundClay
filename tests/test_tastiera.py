"""Prove della tastiera virtuale: la mappa di Chitabry, le note tenute e le ripetizioni."""

import pytest
import wx

import tastiera as t


def test_mappa_e_ottave():
    # Ottava base 3: Z è la 48, Q la 60, il Do centrale.
    assert t.nota_del_tasto("z", False, 3) == 48
    assert t.nota_del_tasto("s", False, 3) == 49
    assert t.nota_del_tasto("-", False, 3) == 64
    assert t.nota_del_tasto("q", False, 3) == 60
    assert t.nota_del_tasto("+", False, 3) == 79
    # Shift: un'ottava sotto sulla riga di Z, sopra sulla riga di Q.
    assert t.nota_del_tasto("z", True, 3) == 36
    assert t.nota_del_tasto("q", True, 3) == 72
    assert t.nota_del_tasto("a", False, 3) is None
    # Le ottave restano fra 1 e 9, e le note dentro il MIDI.
    assert t.nota_del_tasto("z", True, 1) == 24
    assert t.nota_del_tasto("q", True, 9) == 120
    assert t.nota_del_tasto("+", True, 9) is None


def test_nomi_e_frequenze():
    assert t.nome_nota(60) == "Do4"
    assert t.nome_nota(69) == "La4"
    assert t.nome_nota(49) == "Do#3"
    assert t.frequenza(69) == pytest.approx(440.0)
    assert t.frequenza(60) == pytest.approx(261.63, abs=0.01)


class Registro:
    def __init__(self):
        self.note, self.detti, self.braille = [], [], []


@pytest.fixture
def finestra(app_wx):
    registro = Registro()
    finestra = t.FinestraTastiera(None, lambda nota, forza: registro.note.append((nota, forza)),
                                  registro.detti.append, registro.braille.append, grazia=0.001)
    finestra.registro = registro
    yield finestra
    finestra.Destroy()


def test_nota_tenuta_e_ripetizioni(finestra):
    note = finestra.registro.note
    assert finestra.premi(90, 48) == 48
    assert note == [(48, 127)]
    assert finestra.registro.braille == ["Do3, 130.8 Hz, ottava 3"]
    # L'auto-ripetizione e il tasto ancora giù non riaccendono niente.
    assert finestra.premi(90, 48, ripetizione=True) is None
    assert finestra.premi(90, 48) is None
    # Una ripetizione che arriva come rilascio e nuova pressione: la nota continua.
    assert finestra.lascia(90)
    assert finestra.premi(90, 48) is None
    assert 90 not in finestra.sospesi
    assert note == [(48, 127)]
    # Il rilascio vero, dopo la grazia.
    finestra.lascia(90)
    finestra.rilascia(90)
    assert note == [(48, 127), (48, 0)]
    assert not finestra.lascia(90)


def test_stessa_nota_da_due_tasti(finestra):
    note = finestra.registro.note
    finestra.premi(188, 60)
    finestra.premi(81, 60)
    finestra.lascia(188)
    finestra.rilascia(188)
    assert note == [(60, 127)]
    finestra.lascia(81)
    finestra.rilascia(81)
    assert note == [(60, 127), (60, 0)]


def test_spegni_tutto_e_ottava(finestra):
    note = finestra.registro.note
    finestra.premi(90, 48)
    finestra.premi(88, 50)
    finestra.lascia(88)
    finestra.spegni_tutto()
    assert sorted(note[2:]) == [(48, 0), (50, 0)]
    assert not finestra.sospesi and not finestra.accese and not finestra.tasti
    finestra.cambia_ottava(5)
    assert finestra.ottava == 5 and finestra.registro.detti == ["Ottava base 5"]


def _tasto(codice, shift=False):
    evento = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
    evento.SetKeyCode(codice)
    evento.SetShiftDown(shift)
    return evento


def test_carattere_del_tasto(app_wx):
    evento = _tasto(ord("Z"))
    evento.SetRawKeyCode(0x5A)
    assert t.carattere_del_tasto(evento) == "z"


def test_tasti_della_finestra(finestra, monkeypatch):
    monkeypatch.setattr(t, "carattere_del_tasto", lambda evento: "q")
    finestra.giu(_tasto(ord("Q"), shift=True))
    assert finestra.registro.note == [(72, 127)]
    finestra.giu(_tasto(wx.WXK_F3))
    assert finestra.ottava == 4
    finestra.giu(_tasto(wx.WXK_SPACE))
    assert finestra.registro.note[-1] == (72, 0)
    assert finestra.registro.detti[-1] == "Note spente"
