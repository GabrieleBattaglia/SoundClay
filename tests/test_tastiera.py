"""Prove della tastiera virtuale: la mappa di Chitabry, le note tenute e le ripetizioni.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import pytest
import wx

import tastiera as t


def test_mappa_e_ottave():
    # Ottava base 3: Z è la 48, Q la 60, il Do centrale.
    assert t.nota_del_tasto(t.SCANSIONE["z"], False, 3) == 48
    assert t.nota_del_tasto(t.SCANSIONE["s"], False, 3) == 49
    assert t.nota_del_tasto(t.SCANSIONE["-"], False, 3) == 64
    assert t.nota_del_tasto(t.SCANSIONE["q"], False, 3) == 60
    assert t.nota_del_tasto(t.SCANSIONE["+"], False, 3) == 79
    # Shift: un'ottava sotto sulla riga di Z, sopra sulla riga di Q.
    assert t.nota_del_tasto(t.SCANSIONE["z"], True, 3) == 36
    assert t.nota_del_tasto(t.SCANSIONE["q"], True, 3) == 72
    assert t.nota_del_tasto(0x1E, False, 3) is None
    # Le ottave restano fra 1 e 9, e le note dentro il MIDI.
    assert t.nota_del_tasto(t.SCANSIONE["z"], True, 1) == 24
    assert t.nota_del_tasto(t.SCANSIONE["q"], True, 9) == 120
    assert t.nota_del_tasto(t.SCANSIONE["+"], True, 9) is None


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


def test_posizione_del_tasto(app_wx):
    """Conta il codice di scansione che Windows dà col tasto, non il carattere."""
    import ctypes
    evento = _tasto(ord("Z"))
    evento.SetRawKeyCode(0x5A)
    # Il tasto al posto della Y italiana, 0x15: sulla tastiera tedesca porta la Z, e suona lo stesso La.
    evento.SetRawKeyFlags(0x15 << 16 | 1)
    assert t.posizione_del_tasto(evento) == t.SCANSIONE["y"] == 0x15
    assert t.nota_del_tasto(t.posizione_del_tasto(evento), False, 3) == 69
    # La barra del tastierino ha il codice del trattino, 0x35, ma è un tasto esteso: non suona.
    evento.SetRawKeyFlags(0x35 << 16 | 1 << 24 | 1)
    assert t.posizione_del_tasto(evento) == 0
    evento.SetRawKeyFlags(0x35 << 16 | 1)
    assert t.nota_del_tasto(t.posizione_del_tasto(evento), False, 3) == 64
    # Senza i dati di Windows vale il posto del tasto virtuale nella disposizione in uso; il tastierino no.
    evento.SetRawKeyFlags(0)
    assert t.posizione_del_tasto(evento) == ctypes.windll.user32.MapVirtualKeyW(0x5A, 0) & 0xFF
    evento.SetRawKeyCode(0x6F)
    assert t.posizione_del_tasto(evento) == 0
    # Ogni tasto ha un posto solo, e le due righe non si pestano i piedi.
    assert len(set(t.SCANSIONE.values())) == len(t.SCANSIONE) == len(t.RIGA_BASE) + len(t.RIGA_SOPRA)
    assert "Conta la posizione dei tasti" in t.testo_dei_comandi()


def test_il_codice_di_scansione_arriva_da_windows(finestra):
    """Un WM_KEYDOWN vero, in coda alla finestra, come lo manda una tastiera tedesca: il tasto
    virtuale Z col codice di scansione 0x15, il posto della Y italiana. Suona il La, non il Do."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    wm_keydown, wm_keyup = 0x0100, 0x0101

    def smaltisci():
        # Senza un ciclo degli eventi attivo, Yield non tocca la coda dei messaggi di Windows.
        ciclo = wx.GUIEventLoop()
        with wx.EventLoopActivator(ciclo):
            while ciclo.Pending():
                ciclo.Dispatch()
    finestra.Show()
    maniglia = finestra.area.GetHandle()
    user32.PostMessageW(maniglia, wm_keydown, 0x5A, 0x15 << 16 | 1)
    smaltisci()
    assert finestra.registro.note == [(69, 127)]
    # E il tasto virtuale Y col codice 0x2C, il posto della Z italiana: il Do dell'ottava base.
    user32.PostMessageW(maniglia, wm_keydown, 0x59, 0x2C << 16 | 1)
    smaltisci()
    assert finestra.registro.note == [(69, 127), (48, 127)]
    # La barra del tastierino, tasto esteso col codice del trattino, tace.
    user32.PostMessageW(maniglia, wm_keydown, 0x6F, 0x35 << 16 | 1 << 24 | 1)
    smaltisci()
    assert len(finestra.registro.note) == 2
    for tasto, scansione in ((0x5A, 0x15), (0x59, 0x2C)):
        user32.PostMessageW(maniglia, wm_keyup, tasto, scansione << 16 | 0xC0000001)
    smaltisci()
    finestra.Hide()


def test_tasti_della_finestra(finestra, monkeypatch):
    monkeypatch.setattr(t, "posizione_del_tasto", lambda evento: t.SCANSIONE["q"])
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
    monkeypatch.setattr(t, "posizione_del_tasto", lambda evento: t.SCANSIONE["z"])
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


def test_pitch_bend_a_molla(finestra, monkeypatch):
    ora = [100.0]
    monkeypatch.setattr(t, "adesso", lambda: ora[0])
    messaggi = finestra.registro.messaggi
    finestra.giu(_tasto(wx.WXK_PAGEUP))
    assert finestra.orologio_bend.IsRunning()
    # Dal centro in fondo è mezza corsa: a un quarto di corsa è a metà strada.
    ora[0] += t.CORSA / 4
    finestra._passo_bend()
    assert finestra.registro.braille[-1] == "Pitch bend +50%"
    ora[0] += t.CORSA
    finestra._passo_bend()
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
    ora[0] += t.CORSA / 10
    finestra._passo_bend()
    assert finestra.bend == round(t.BEND_CENTRO - t.BEND_MASSIMO / 10)
    # Girato dall'altra parte prima che l'orologio batta: riparte da dove era arrivato.
    ora[0] += t.CORSA / 10
    finestra.piega(1)
    assert finestra.bend == round(t.BEND_CENTRO - t.BEND_MASSIMO / 5)
    ora[0] += t.CORSA / 10
    finestra._passo_bend()
    assert finestra.bend == round(t.BEND_CENTRO - t.BEND_MASSIMO / 10)
    finestra.spegni_tutto()
    assert finestra.bend == finestra.posizione_bend == t.BEND_CENTRO and finestra.verso_bend == 0


def test_le_velocita_delle_rotelle(app_wx, monkeypatch):
    """Dalla 2.8.0: ognuna la sua, in percentuale; quelle che non si capiscono valgono 100%."""
    assert [t.velocita_valida(v) for v in (None, "200", True, 9, 1001, 250.0, 10, 1000)] == [100] * 6 + [10, 1000]
    ora = [100.0]
    monkeypatch.setattr(t, "adesso", lambda: ora[0])
    monkeypatch.setattr(t, "posizione_del_tasto", lambda evento: t.MODULAZIONE_SU)
    finestra = t.FinestraTastiera(None, lambda nota, forza: None, lambda testo: None, lambda testo: None, grazia=0.001, velocita_bend=200, velocita_modulazione=50)
    try:
        finestra.piega(1)
        finestra.giu(_tasto(ord("\\")))
        ora[0] += t.CORSA / 10
        finestra._passo_bend()
        finestra._passo_rotella()
        assert finestra.bend == round(t.BEND_CENTRO + t.BEND_MASSIMO / 5) and finestra.modulazione == 6
    finally:
        finestra.chiudi()


def _rilascio(codice):
    evento = wx.KeyEvent(wx.wxEVT_KEY_UP)
    evento.SetKeyCode(codice)
    return evento


@pytest.fixture
def orologio(monkeypatch):
    """Il tempo della rotella in mano alla prova: orologio[0] sono i secondi."""
    ora = [100.0]
    monkeypatch.setattr(t, "adesso", lambda: ora[0])
    monkeypatch.setattr(t, "posizione_del_tasto", lambda evento: t.MODULAZIONE_SU if evento.GetKeyCode() == ord("\\") else 0)
    return ora


def test_la_rotella_si_muove_finche_il_tasto_e_giu(finestra, orologio, suonati):
    """Dalla 2.7.0: lineare nel tempo, alla velocità del pitch bend; lasciata resta dov'è, e la voce lo
    dice una volta sola, dopo la grazia."""
    registro = finestra.registro
    finestra.giu(_tasto(ord("\\")))
    assert finestra.orologio_rotella.IsRunning() and not finestra.orologio_bend.IsRunning() and registro.messaggi == []
    # I passi arrivano quando Windows vuole: conta il tempo, e la corsa resta dritta.
    for parte, valore in ((0.25, 32), (0.51, 65)):
        orologio[0] = 100.0 + t.CORSA * parte
        finestra._passo_rotella()
        assert registro.messaggi[-1] == (0xB0, 1, valore)
    assert registro.braille[-1] == "Modulazione 51%" and registro.detti == []
    # Una ripetizione, anche arrivata come rilascio e nuova pressione, non cambia niente.
    finestra.giu(_tasto(ord("\\")))
    finestra.su(_rilascio(ord("\\")))
    finestra.giu(_tasto(ord("\\")))
    assert finestra.riposo is None and finestra.spinte == [1] and registro.detti == []
    # Il rilascio vero la ferma subito, anche fra un passo e l'altro.
    orologio[0] += t.CORSA * 0.1
    finestra.su(_rilascio(ord("\\")))
    assert registro.messaggi[-1] == (0xB0, 1, 77) and not finestra.orologio_rotella.IsRunning()
    orologio[0] += 5
    finestra._passo_rotella()
    finestra.riposo.Stop()
    finestra._rotella_ferma()
    assert finestra.modulazione == 77 and registro.detti == ["Modulazione 61%"] and suonati == []
    # Le note spente non la toccano.
    finestra.spegni_tutto()
    assert finestra.modulazione == 77 and registro.messaggi[-1] == (0xB0, 1, 77)


def test_la_rotella_a_fine_corsa(finestra, orologio, suonati):
    registro = finestra.registro
    finestra.giu(_tasto(ord("\\")))
    orologio[0] += 3
    finestra._passo_rotella()
    # In fondo si ferma, col suono e la voce, una volta sola, anche tenendo il tasto e lasciandolo.
    assert registro.messaggi == [(0xB0, 1, 127)] and not finestra.orologio_rotella.IsRunning()
    finestra.giu(_tasto(ord("\\")))
    finestra.su(_rilascio(ord("\\")))
    finestra.giu(_tasto(ord("\\")))
    finestra.su(_rilascio(ord("\\")))
    finestra.riposo.Stop()
    finestra._rotella_ferma()
    assert registro.detti == ["Modulazione al massimo"] and suonati == ["modulazione_al_massimo"]
    # Ripremuto più tardi, lo dice di nuovo.
    finestra.giu(_tasto(ord("\\")))
    assert registro.detti == ["Modulazione al massimo"] * 2 and len(registro.messaggi) == 1
    # Tab, con la barra ancora giù: vale l'ultimo premuto, e lasciato lui si torna su.
    finestra.giu(_tasto(wx.WXK_TAB))
    orologio[0] += t.CORSA * 0.48
    finestra._passo_rotella()
    assert finestra.modulazione == 66 and finestra.spinte == [1, -1]
    finestra.su(_rilascio(wx.WXK_TAB))
    orologio[0] += t.CORSA * 0.25
    finestra._passo_rotella()
    assert finestra.modulazione == 98
    finestra.su(_rilascio(ord("\\")))
    finestra.giu(_tasto(wx.WXK_TAB))
    orologio[0] += 3
    finestra._passo_rotella()
    assert registro.messaggi[-1] == (0xB0, 1, 0) and registro.detti[-1] == "Modulazione a zero"
    assert suonati == ["modulazione_al_massimo"] * 2 + ["modulazione_a_zero"]
    # Col fuoco altrove si ferma in silenzio: il rilascio non arriverebbe.
    finestra.giu(_tasto(ord("\\")))
    finestra.spegni_tutto()
    assert finestra.spinte == [] and not finestra.orologio_rotella.IsRunning() and finestra.riposo is None


def test_volume(finestra):
    finestra.giu(_tasto(wx.WXK_HOME))
    finestra.giu(_tasto(wx.WXK_END))
    assert finestra.registro.volume == [3.0, -3.0]


def test_shift_tab_porta_a_chiudi(finestra, monkeypatch):
    mosse = []
    monkeypatch.setattr(finestra.area, "Navigate", lambda verso: mosse.append(verso))
    finestra.giu(_tasto(wx.WXK_TAB, shift=True))
    assert mosse == [wx.NavigationKeyEvent.IsBackward] and not finestra.registro.messaggi
    # Shift+Pagina su non muove più la modulazione: piega la nota come Pagina su.
    finestra.giu(_tasto(wx.WXK_PAGEUP, shift=True))
    assert finestra.orologio_bend.IsRunning() and not finestra.registro.messaggi
    finestra.al_centro()


def test_rotella_da_windows(finestra, monkeypatch):
    """Tab e il tasto a sinistra dell'1 come li manda Windows, in coda alla finestra: Tab passa dalla
    navigazione del dialogo, e senza WANTS_CHARS sposterebbe il fuoco invece di arrivare all'elenco."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    wm_keydown, wm_keyup = 0x0100, 0x0101

    def smaltisci():
        ciclo = wx.GUIEventLoop()
        with wx.EventLoopActivator(ciclo):
            while ciclo.Pending():
                ciclo.Dispatch()
    finestra.Show()
    finestra.area.SetFocus()
    maniglia = finestra.area.GetHandle()
    # A ogni sguardo all'orologio passa un decimo della corsa: due sguardi per ogni pressione.
    ora = [100.0]

    def adesso():
        ora[0] += t.CORSA / 10
        return ora[0]
    monkeypatch.setattr(t, "adesso", adesso)
    # VK_OEM_5, la barra rovesciata italiana, col codice di scansione 0x29: alza finché non si lascia.
    user32.PostMessageW(maniglia, wm_keydown, 0xDC, 0x29 << 16 | 1)
    user32.PostMessageW(maniglia, wm_keyup, 0xDC, 0x29 << 16 | 0xC0000001)
    smaltisci()
    salita = finestra.modulazione
    assert salita >= 25 and finestra.spinte == [] and not finestra.orologio_rotella.IsRunning()
    # Tab, codice 0x0F: abbassa, e il fuoco resta all'elenco.
    user32.PostMessageW(maniglia, wm_keydown, 0x09, 0x0F << 16 | 1)
    user32.PostMessageW(maniglia, wm_keyup, 0x09, 0x0F << 16 | 0xC0000001)
    smaltisci()
    assert finestra.modulazione < salita and finestra.registro.messaggi[-1] == (0xB0, 1, finestra.modulazione)
    assert finestra.spinte == [] and not finestra.orologio_rotella.IsRunning()
    finestra.ferma_rotella()
    assert wx.Window.FindFocus() is finestra.area
    assert not finestra.registro.note
    finestra.Hide()


def test_trasposizione(finestra, monkeypatch):
    monkeypatch.setattr(t, "posizione_del_tasto", lambda evento: t.SCANSIONE["z"])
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
    monkeypatch.setattr(t, "posizione_del_tasto", lambda evento: 0x1E)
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
