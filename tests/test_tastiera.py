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
        finestra.modulazione.passo()
        assert finestra.bend == round(t.BEND_CENTRO + t.BEND_MASSIMO / 5) and finestra.modulazione.valore == 6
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
    assert finestra.modulazione.orologio.IsRunning() and not finestra.orologio_bend.IsRunning() and registro.messaggi == []
    # I passi arrivano quando Windows vuole: conta il tempo, e la corsa resta dritta.
    for parte, valore in ((0.25, 32), (0.51, 65)):
        orologio[0] = 100.0 + t.CORSA * parte
        finestra.modulazione.passo()
        assert registro.messaggi[-1] == (0xB0, 1, valore)
    assert registro.braille[-1] == "Modulazione 51%" and registro.detti == []
    # Una ripetizione, anche arrivata come rilascio e nuova pressione, non cambia niente.
    finestra.giu(_tasto(ord("\\")))
    finestra.su(_rilascio(ord("\\")))
    finestra.giu(_tasto(ord("\\")))
    assert finestra.modulazione.riposo is None and finestra.modulazione.spinte == [1] and registro.detti == []
    # Il rilascio vero la ferma subito, anche fra un passo e l'altro.
    orologio[0] += t.CORSA * 0.1
    finestra.su(_rilascio(ord("\\")))
    assert registro.messaggi[-1] == (0xB0, 1, 77) and not finestra.modulazione.orologio.IsRunning()
    orologio[0] += 5
    finestra.modulazione.passo()
    finestra.modulazione.riposo.Stop()
    finestra.modulazione.e_ferma()
    assert finestra.modulazione.valore == 77 and registro.detti == ["Modulazione 61%"] and suonati == []
    # Le note spente non la toccano.
    finestra.spegni_tutto()
    assert finestra.modulazione.valore == 77 and registro.messaggi[-1] == (0xB0, 1, 77)


def test_la_rotella_a_fine_corsa(finestra, orologio, suonati):
    registro = finestra.registro
    finestra.giu(_tasto(ord("\\")))
    orologio[0] += 3
    finestra.modulazione.passo()
    # In fondo si ferma, col suono e la voce, una volta sola, anche tenendo il tasto e lasciandolo.
    assert registro.messaggi == [(0xB0, 1, 127)] and not finestra.modulazione.orologio.IsRunning()
    finestra.giu(_tasto(ord("\\")))
    finestra.su(_rilascio(ord("\\")))
    finestra.giu(_tasto(ord("\\")))
    finestra.su(_rilascio(ord("\\")))
    finestra.modulazione.riposo.Stop()
    finestra.modulazione.e_ferma()
    assert registro.detti == ["Modulazione al massimo"] and suonati == ["modulazione_al_massimo"]
    # Ripremuto più tardi, lo dice di nuovo.
    finestra.giu(_tasto(ord("\\")))
    assert registro.detti == ["Modulazione al massimo"] * 2 and len(registro.messaggi) == 1
    # Tab, con la barra ancora giù: vale l'ultimo premuto, e lasciato lui si torna su.
    finestra.giu(_tasto(wx.WXK_TAB))
    orologio[0] += t.CORSA * 0.48
    finestra.modulazione.passo()
    assert finestra.modulazione.valore == 66 and finestra.modulazione.spinte == [1, -1]
    finestra.su(_rilascio(wx.WXK_TAB))
    orologio[0] += t.CORSA * 0.25
    finestra.modulazione.passo()
    assert finestra.modulazione.valore == 98
    finestra.su(_rilascio(ord("\\")))
    finestra.giu(_tasto(wx.WXK_TAB))
    orologio[0] += 3
    finestra.modulazione.passo()
    assert registro.messaggi[-1] == (0xB0, 1, 0) and registro.detti[-1] == "Modulazione a zero"
    assert suonati == ["modulazione_al_massimo"] * 2 + ["modulazione_a_zero"]
    # Col fuoco altrove si ferma in silenzio: il rilascio non arriverebbe.
    finestra.giu(_tasto(ord("\\")))
    finestra.spegni_tutto()
    assert finestra.modulazione.spinte == [] and not finestra.modulazione.orologio.IsRunning() and finestra.modulazione.riposo is None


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
    salita = finestra.modulazione.valore
    assert salita >= 25 and finestra.modulazione.spinte == [] and not finestra.modulazione.orologio.IsRunning()
    # Tab, codice 0x0F: abbassa, e il fuoco resta all'elenco.
    user32.PostMessageW(maniglia, wm_keydown, 0x09, 0x0F << 16 | 1)
    user32.PostMessageW(maniglia, wm_keyup, 0x09, 0x0F << 16 | 0xC0000001)
    smaltisci()
    assert finestra.modulazione.valore < salita and finestra.registro.messaggi[-1] == (0xB0, 1, finestra.modulazione.valore)
    assert finestra.modulazione.spinte == [] and not finestra.modulazione.orologio.IsRunning()
    finestra.ferma_le_rotelle()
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
    monkeypatch.setattr(t, "posizione_del_tasto", lambda evento: 0x1E if evento.GetKeyCode() == ord("A") else 0)
    # Una lettera che non suona e Pagina su non arrivano all'elenco; le frecce sì.
    for codice in (ord("A"), wx.WXK_PAGEUP, wx.WXK_HOME):
        evento = _tasto(codice)
        finestra.giu(evento)
        assert not evento.GetSkipped()
    evento = _tasto(wx.WXK_DOWN)
    finestra.giu(evento)
    assert evento.GetSkipped()
    finestra.al_centro()


TASTI_MANOPOLE = {"1": 0x02, "A": 0x1E, "4": 0x05, "F": 0x21, "8": 0x09, "K": 0x25, "'": 0x0C, "à": 0x28, "\b": 0x0E, "\r": 0x1C}


class Mosso:
    """La finestra principale di prova: che cosa muove ogni manopola, e le corse da ricordare."""

    def __init__(self):
        self.risposte, self.chieste, self.corse = {}, [], []

    def che_cosa_muove(self, n, richiamo):
        self.chieste.append(n)
        richiamo(*self.risposte.get(n, (None, None)))


@pytest.fixture
def manopole(app_wx, monkeypatch, suonati):
    """La tastiera con le manopole, il tempo in mano alla prova e le attese che scadono con scadi()."""
    ora, attese = [100.0], []
    monkeypatch.setattr(t, "adesso", lambda: ora[0])
    monkeypatch.setattr(t, "posizione_del_tasto", lambda evento: TASTI_MANOPOLE.get(chr(evento.GetKeyCode()), 0) if evento.GetKeyCode() < 256 else 0)

    class Attesa:
        def __init__(self, _millisecondi, funzione, *argomenti):
            self.funzione, self.argomenti = funzione, argomenti
            attese.append(self)

        def Stop(self):
            if self in attese:
                attese.remove(self)
    monkeypatch.setattr(t.wx, "CallLater", Attesa)
    registro, mosso = Registro(), Mosso()
    mosso.risposte = {0: ("Frequency: 440 Hz", 64.4), 1: ("", 10)}

    def apri(corse=None):
        finestra = t.FinestraTastiera(None, lambda nota, forza: registro.note.append((nota, forza)), registro.detti.append, registro.braille.append, grazia=0.001,
                                      messaggio=lambda *byte: registro.messaggi.append(byte), corse_manopole=corse, salva_corse=mosso.corse.append, che_cosa_muove=mosso.che_cosa_muove)
        aperte.append(finestra)
        return finestra

    def scadi():
        while attese:
            attesa = attese.pop(0)
            attesa.funzione(*attesa.argomenti)

    def tasto(finestra, chiave, su=False, shift=False):
        evento = _rilascio(ord(chiave)) if su else _tasto(ord(chiave))
        evento.SetShiftDown(shift)
        (finestra.su if su else finestra.giu)(evento)
    aperte = []
    dati = type("Dati", (), {})()
    dati.apri, dati.scadi, dati.registro, dati.mosso, dati.ora, dati.suonati, dati.tasto = apri, scadi, registro, mosso, ora, suonati, tasto
    yield dati
    for finestra in aperte:
        finestra.Destroy()


def test_le_manopole_ripartono_dalla_patch_e_si_muovono(manopole):
    """Il numero alza e la lettera abbassa, finché il tasto è giù; la prima parte da dove sta il parametro."""
    m = manopole
    finestra = m.apri()
    assert [r.valore for r in finestra.manopole] == [64, 10, 0, 0, 0] and m.registro.messaggi == [] and m.mosso.chieste == [0, 1, 2, 3, 4]
    m.tasto(finestra, "1")
    m.ora[0] += 0.5
    finestra.manopole[0].passo()
    # Due secondi di corsa: in mezzo secondo un quarto, cioè 32.
    assert m.registro.messaggi == [(0xB0, 102, 96)] and m.registro.braille[-1] == "Manopola 1A 76%" and m.registro.detti == []
    m.tasto(finestra, "1", su=True)
    m.scadi()
    # Ferma, dice il valore vero del parametro.
    assert m.registro.detti == ["Frequency: 440 Hz"] and m.suonati == []
    # Le ultime quattro, dalla 3.5.0: apostrofo e à, Backspace e Invio.
    for chiave, cc, atteso in (("F", 103, 0), ("8", 104, 32), ("'", 105, 32), ("à", 105, 0), ("\b", 106, 32), ("\r", 106, 0)):
        m.tasto(finestra, chiave)
        m.ora[0] += 0.5
        m.tasto(finestra, chiave, su=True)
        assert m.registro.messaggi[-1] == (0xB0, cc, atteso)
    m.scadi()
    # Una nota non è una manopola, e una manopola non è una nota.
    assert m.registro.note == []


def test_le_manopole_in_fondo_e_i_suoni(manopole):
    """Gli stessi due bip della modulazione, e la voce che dice il valore, i volt o che non è collegata."""
    m = manopole
    finestra = m.apri()
    for chiave, atteso, suono in (("1", "Frequency: 440 Hz, Manopola 1A al massimo", "modulazione_al_massimo"), ("A", "Frequency: 440 Hz, Manopola 1A a zero", "modulazione_a_zero"),
                                  ("4", "Manopola 4F al massimo, 10 V", "modulazione_al_massimo"), ("F", "Manopola 4F a zero, 0 V", "modulazione_a_zero"),
                                  ("8", "Manopola 8K al massimo, non è collegata", "modulazione_al_massimo"), ("K", "Manopola 8K a zero, non è collegata", "modulazione_a_zero")):
        m.tasto(finestra, chiave)
        m.ora[0] += 5
        finestra.manopole["1A4F8K".index(chiave) // 2].passo()
        m.tasto(finestra, chiave, su=True)
        m.scadi()
        assert m.registro.detti[-1] == atteso and m.suonati[-1] == suono, chiave
    # Una volta sola per corsa, anche lasciando il tasto dopo.
    assert len(m.registro.detti) == len(m.suonati) == 6
    m.tasto(finestra, "4")
    m.ora[0] += 0.9
    m.tasto(finestra, "4", su=True)
    m.scadi()
    assert m.registro.detti[-1] == "Manopola 4F 45%, 4.49 V"


def test_il_tasto_tenuto_in_fondo_non_fa_tacere_la_voce(manopole):
    """Il gesto normale: tenerlo finché si sente il bip, e un po' di più. Windows continua a ripeterlo."""
    m = manopole
    finestra = m.apri()
    m.tasto(finestra, "1")
    m.ora[0] += 3
    finestra.manopole[0].passo()
    for _ripetizione in range(9):
        finestra.tasto_della_manopola(0, 1, False, True)
    m.scadi()
    assert m.registro.detti == ["Frequency: 440 Hz, Manopola 1A al massimo"] and m.suonati == ["modulazione_al_massimo"]
    m.tasto(finestra, "1", su=True)
    m.scadi()
    assert len(m.registro.detti) == 1


def test_due_manopole_insieme(manopole):
    """Si dicono tutte e due, in una frase; e una ferma parla anche se l'altra corre ancora."""
    m = manopole
    finestra = m.apri()
    for chiave in "14":
        m.tasto(finestra, chiave)
    m.ora[0] += 0.3
    for chiave in "14":
        m.tasto(finestra, chiave, su=True)
    m.scadi()
    assert m.registro.detti == ["Frequency: 440 Hz. Manopola 4F 23%, 2.28 V"]
    m.tasto(finestra, "1")
    m.tasto(finestra, "4")
    m.ora[0] += 0.2
    m.tasto(finestra, "1", su=True)
    finestra.manopole[1].passo()
    m.scadi()
    assert m.registro.detti[-1] == "Frequency: 440 Hz" and len(m.registro.detti) == 2
    # Di due chieste insieme una riparte prima della risposta: l'altra si dice lo stesso.
    m.tasto(finestra, "4", su=True)
    m.tasto(finestra, "1")
    m.ora[0] += 0.1
    m.tasto(finestra, "1", su=True)
    risposte = {}
    finestra.che_cosa_muove = lambda n, richiamo: risposte.setdefault(n, richiamo)
    m.scadi()
    assert set(risposte) == {0, 1}
    risposte[0]("Frequency: 500 Hz", None)
    m.tasto(finestra, "4")
    m.ora[0] += 0.1
    finestra.manopole[1].passo()
    assert m.registro.detti[-1] == "Frequency: 500 Hz"
    risposte[1]("", None)
    assert m.registro.detti[-1] == "Frequency: 500 Hz"


def test_cambiare_velocita_vince_sul_valore(manopole):
    m = manopole
    finestra = m.apri()
    m.tasto(finestra, "1")
    m.ora[0] += 0.2
    m.tasto(finestra, "1", su=True)
    finestra.manopole[0].e_ferma()
    m.tasto(finestra, "A", shift=True)
    finestra._chiedi_i_valori()
    assert m.registro.detti == ["Manopola 1A, corsa in 5 secondi"]


def test_un_altro_tocco_fa_tacere_il_valore(manopole):
    """Il valore si chiede dopo un quarto di secondo: se intanto la manopola riparte, parla solo quello nuovo."""
    m = manopole
    finestra = m.apri()
    risposte = []
    finestra.che_cosa_muove = lambda _n, richiamo: risposte.append(richiamo)
    for _volta in range(2):
        m.tasto(finestra, "1")
        m.ora[0] += 0.1
        m.tasto(finestra, "1", su=True)
        m.scadi()
    assert len(risposte) == 2
    risposte[0]("Frequency: 100 Hz", None)
    assert m.registro.detti == []
    risposte[1]("Frequency: 200 Hz", None)
    assert m.registro.detti == ["Frequency: 200 Hz"]
    # Con la finestra che si chiude non parla più nessuno.
    m.tasto(finestra, "1")
    m.tasto(finestra, "1", su=True)
    m.scadi()
    finestra.chiudi()
    risposte[2]("Frequency: 300 Hz", None)
    assert len(m.registro.detti) == 1


def test_la_velocita_delle_manopole(manopole):
    """Shift col numero corre di più, con la lettera di meno, un gradino per colpo; in fondo gli stessi bip."""
    m = manopole
    finestra = m.apri([2, 40, "5"])
    # Chi ne aveva salvate tre le ritrova, e le due nuove partono da due secondi.
    assert [r.corsa for r in finestra.manopole] == [2, 40, 2, 2, 2]
    detti = []
    for chiave in "1111AAAAAAA":
        m.tasto(finestra, chiave, shift=True)
        m.tasto(finestra, chiave, su=True, shift=True)
        detti.append(m.registro.detti[-1])
    assert detti == [f"Manopola 1A, corsa in {s}" for s in ("1 secondo", "mezzo secondo, la più veloce", "mezzo secondo, la più veloce", "mezzo secondo, la più veloce", "1 secondo",
                                                            "2 secondi", "5 secondi", "10 secondi", "20 secondi", "40 secondi, la più lenta", "40 secondi, la più lenta")]
    assert m.suonati == ["modulazione_al_massimo"] * 3 + ["modulazione_a_zero"] * 2 and m.registro.messaggi == []
    assert m.mosso.corse[0] == [1, 40, 2, 2, 2] and m.mosso.corse[-1] == [40, 40, 2, 2, 2]
    # Shift vale anche sulle due nuove.
    for chiave, frase in (("'", "Manopola Apice À, corsa in 1 secondo"), ("à", "Manopola Apice À, corsa in 2 secondi"),
                          ("\b", "Manopola Back Invio, corsa in 1 secondo"), ("\r", "Manopola Back Invio, corsa in 2 secondi"), ("\r", "Manopola Back Invio, corsa in 5 secondi")):
        m.tasto(finestra, chiave, shift=True)
        m.tasto(finestra, chiave, su=True, shift=True)
        assert m.registro.detti[-1] == frase
    assert m.mosso.corse[-1] == [40, 40, 2, 2, 5] and m.registro.messaggi == []
    # Cambiandola in corsa, quello che ha già fatto resta fatto alla velocità di prima.
    finestra.manopole[2].metti(0)
    m.tasto(finestra, "8")
    m.ora[0] += 0.5
    finestra.cambia_corsa(2, 1)
    m.ora[0] += 0.25
    finestra.manopole[2].passo()
    assert finestra.manopole[2].valore == 64
    assert t.corse_valide(None) == [2] * 5 == t.corse_valide([3, True, None]) and t.corse_valide([0.5, 20]) == [0.5, 20, 2, 2, 2]


def test_shift_lasciato_prima_del_tasto(manopole):
    """Windows ripete il tasto ancora giù: né un altro gradino, né una spinta."""
    m = manopole
    finestra = m.apri()
    finestra.tasto_della_manopola(0, 1, True, False)
    finestra.tasto_della_manopola(0, 1, True, True)
    finestra.tasto_della_manopola(0, 1, False, True)
    assert finestra.manopole[0].corsa == 1 and finestra.manopole[0].spinte == [] and m.registro.messaggi == []
    # Una spinta vera invece continua, e col fuoco altrove si ferma in silenzio.
    finestra.tasto_della_manopola(0, 1, False, False)
    finestra.tasto_della_manopola(0, 1, False, True)
    assert finestra.manopole[0].spinte == [1]
    finestra.spegni_tutto()
    m.scadi()
    assert finestra.manopole[0].spinte == [] and len(m.registro.detti) == 1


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
