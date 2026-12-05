"""Prove della tastiera virtuale: la mappa di Chitabry, le note tenute e le ripetizioni.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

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
        self.note, self.detti, self.braille, self.messaggi, self.volume = [], [], [], [], []


@pytest.fixture
def finestra(app_wx):
    registro = Registro()
    finestra = t.FinestraTastiera(None, lambda nota, forza: registro.note.append((nota, forza)),
                                  registro.detti.append, registro.braille.append, grazia=0.001,
                                  messaggio=lambda *byte: registro.messaggi.append(byte), volume=registro.volume.append)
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


def test_level_dopo_e_bend():
    assert t.level_dopo(1.0, 3.0) == pytest.approx(10 ** (3 / 40))
    assert t.level_dopo(1.0, -3.0) == pytest.approx(10 ** (-3 / 40))
    assert t.level_dopo(1.9, 3.0) == t.LEVEL_MASSIMO
    assert t.level_dopo(2.0, 3.0) is None
    assert t.level_dopo(0.0, -3.0) is None
    assert t.level_dopo(0.0, 3.0) == pytest.approx(10 ** (t.VOLUME_MINIMO_DB / 40))
    assert t.level_dopo(10 ** (t.VOLUME_MINIMO_DB / 40), -3.0) == 0.0
    assert t.byte_del_bend(8192) == (0xE0, 0, 64)
    assert t.byte_del_bend(16383) == (0xE0, 127, 127)
    assert t.byte_del_bend(0) == (0xE0, 0, 0)


def test_pedale(finestra, monkeypatch):
    monkeypatch.setattr(t, "carattere_del_tasto", lambda evento: "z")
    finestra.giu(_tasto(wx.WXK_CONTROL))
    finestra.giu(_tasto(wx.WXK_CONTROL))
    assert finestra.registro.messaggi == [(0xB0, 64, 127)]
    # Con Ctrl giù si suona lo stesso.
    evento = _tasto(ord("Z"))
    evento.SetControlDown(True)
    finestra.giu(evento)
    assert finestra.registro.note == [(48, 127)]
    su = wx.KeyEvent(wx.wxEVT_KEY_UP)
    su.SetKeyCode(wx.WXK_CONTROL)
    finestra.su(su)
    assert finestra.registro.messaggi[-1] == (0xB0, 64, 0)
    assert finestra.registro.braille[-1] == "Pedale su"


def test_pitch_bend_a_molla(finestra):
    messaggi = finestra.registro.messaggi
    finestra.giu(_tasto(wx.WXK_PAGEUP))
    assert finestra.orologio_bend.IsRunning()
    for _passo in range(40):
        finestra._passo_bend()
    assert finestra.bend == t.BEND_MASSIMO and messaggi[-1] == (0xE0, 127, 127)
    assert finestra.registro.braille[-1] == "Pitch bend +100%"
    assert not finestra.orologio_bend.IsRunning()
    # Lasciato il tasto, la molla aspetta la grazia; un ritorno giù la ferma.
    su = wx.KeyEvent(wx.wxEVT_KEY_UP)
    su.SetKeyCode(wx.WXK_PAGEUP)
    finestra.su(su)
    assert finestra.molla is not None
    finestra.giu(_tasto(wx.WXK_PAGEUP))
    assert finestra.molla is None and finestra.bend == t.BEND_MASSIMO
    finestra.su(su)
    finestra.al_centro()
    assert finestra.bend == t.BEND_CENTRO and messaggi[-1] == (0xE0, 0, 64)
    assert finestra.registro.braille[-1] == "Pitch bend al centro"
    finestra.piega(-1)
    finestra._passo_bend()
    assert finestra.bend == t.BEND_CENTRO - t.PASSO_BEND
    finestra.spegni_tutto()
    assert finestra.bend == t.BEND_CENTRO and finestra.verso_bend == 0


def test_modulazione_e_volume(finestra):
    finestra.giu(_tasto(wx.WXK_PAGEUP, shift=True))
    assert finestra.registro.messaggi == [(0xB0, 1, 8)]
    assert finestra.registro.detti[-1] == "Modulazione 6%"
    assert not finestra.orologio_bend.IsRunning()
    finestra.giu(_tasto(wx.WXK_PAGEDOWN, shift=True))
    finestra.giu(_tasto(wx.WXK_PAGEDOWN, shift=True))
    assert finestra.registro.messaggi[-1] == (0xB0, 1, 0)
    assert finestra.registro.detti[-1] == "Modulazione a zero"
    finestra.giu(_tasto(wx.WXK_HOME))
    finestra.giu(_tasto(wx.WXK_END))
    assert finestra.registro.volume == [3.0, -3.0]


def test_trasposizione(finestra, monkeypatch):
    monkeypatch.setattr(t, "carattere_del_tasto", lambda evento: "z")
    finestra.giu(_tasto(wx.WXK_F12))
    finestra.giu(_tasto(wx.WXK_F12))
    assert finestra.registro.detti[-1] == "Trasposizione +2"
    finestra.giu(_tasto(ord("Z")))
    assert finestra.registro.note == [(50, 127)]
    for _volta in range(30):
        finestra.trasponi(-1)
    assert finestra.trasposizione == -12
    assert finestra.registro.detti[-1] == "Trasposizione al limite, -12 semitoni"


def test_latch(finestra, suonati):
    note = finestra.registro.note
    finestra.premi(90, 48)
    finestra.giu(_tasto(wx.WXK_F9))
    assert finestra.latch and finestra.registro.detti[-1] == "Latch acceso"
    # La nota giù prima del latch resta accesa al rilascio; una nuova pure.
    finestra.rilascia(90)
    finestra.premi(88, 50)
    finestra.rilascia(88)
    assert note == [(48, 127), (50, 127)]
    assert finestra.bloccate == {48, 50}
    # Ripremuta, la nota si spegne, e il suo rilascio non fa niente.
    finestra.premi(88, 50)
    finestra.rilascia(88)
    assert note[-1] == (50, 0) and finestra.bloccate == {48}
    # Una nota tenuta mentre si spegne il latch resta accesa fino al rilascio.
    finestra.premi(67, 52)
    finestra.cambia_latch()
    assert (48, 0) in note and (52, 0) not in note
    finestra.rilascia(67)
    assert note[-1] == (52, 0)
    assert finestra.registro.detti[-1] == "Latch spento" and not finestra.accese
    assert suonati == ["latch_acceso", "latch_spento"]


def test_elenco_dei_comandi(finestra, monkeypatch):
    assert isinstance(finestra.area, wx.ListBox) and finestra.area.GetCount() == len(t.testo_dei_comandi().splitlines())
    monkeypatch.setattr(t, "carattere_del_tasto", lambda evento: "a")
    # Una lettera che non suona e Pagina su non arrivano all'elenco; le frecce sì.
    for codice in (ord("A"), wx.WXK_PAGEUP, wx.WXK_HOME):
        evento = _tasto(codice)
        finestra.giu(evento)
        assert not evento.GetSkipped()
    evento = _tasto(wx.WXK_DOWN)
    finestra.giu(evento)
    assert evento.GetSkipped()
    finestra.al_centro()


def test_f10_registra(app_wx):
    registrazioni = []
    finestra = t.FinestraTastiera(None, lambda nota, forza: None, lambda testo: None, lambda testo: None, grazia=0.001,
                                  registra=lambda: registrazioni.append(True))
    try:
        finestra.giu(_tasto(wx.WXK_F10))
        assert registrazioni == [True]
        assert any("F10" in riga for riga in t.testo_dei_comandi().split("\n"))
    finally:
        finestra.Destroy()
