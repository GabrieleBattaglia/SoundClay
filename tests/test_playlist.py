"""Prove della playlist del Player e della sua finestra, issue 17.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
"""

import json

import pytest
import wx

import finestra as f
import finestra_oggetto as fo
import griglia as g
import nomi_personali
import playlist
import storia
from tests.test_finestra import CACHE, SintesiFinta


def _player(**altro):
    return g.Oggetto("SoundClay", "Player", "Player", id=7, **altro)


def _brani(*nomi):
    return [{"id": n + 1, "file": f"C:\\Musica\\{nome}.mp3"} for n, nome in enumerate(nomi)]


def test_la_playlist_nei_dati_del_modulo():
    assert playlist.e_il_player(_player()) and not playlist.e_il_player(g.Oggetto("Core", "Notes", "Notes"))
    assert playlist.di(_player()) == []
    dalla_patch = _player(salvato={"data": {"playlist": [*_brani("Sigla"), {"id": 3}, "guasto"]}})
    assert playlist.di(dalla_patch) == _brani("Sigla")
    dalla_patch.opzioni["playlist"] = []
    assert playlist.di(dalla_patch) == []
    # Ogni brano ha un id suo, anche in una patch rovinata: la stessa regola è nel modulo.
    dalla_patch.opzioni["playlist"] = [{"id": 2, "file": "a"}, {"id": 2, "file": "b"}, {"file": "c"}, {"id": "x", "file": "d"}, {"id": 5, "file": "e"}]
    assert [b["id"] for b in playlist.di(dalla_patch)] == [2, 6, 7, 8, 5]


def test_aggiungere_e_spostare(tmp_path):
    due = playlist.con([], ["C:\\Musica\\a.mp3", "C:\\Musica\\b.m4a"])
    assert [playlist.nome(b) for b in due] == ["a", "b"] and due[1]["id"] == due[0]["id"] + 1
    # Lo stesso file due volte ha due id; e si può aggiungere in mezzo.
    tre = playlist.con(due, ["C:\\Musica\\a.mp3"], dopo=0)
    assert [playlist.nome(b) for b in tre] == ["a", "a", "b"] and len({b["id"] for b in tre}) == 3
    # L'id di un brano tolto non torna: può suonare ancora, e il nuovo non è lui. Sta in un numero di JSON.
    assert due[1]["id"] < playlist.con(due[:1], ["C:\\Musica\\c.mp3"])[1]["id"] < 2 ** 53
    quattro = _brani("a", "b", "c", "d")
    nomi = lambda brani: "".join(playlist.nome(b) for b in brani)  # noqa: E731
    for posti, verso, atteso in (([1], -1, ("bacd", [0])), ([1], 1, ("acbd", [2])), ([0], -1, ("abcd", [0])), ([3], 1, ("abcd", [3])), ([0, 1], 1, ("cabd", [1, 2])),
                                 ([1, 3], -1, ("badc", [0, 2])), ([0, 2], -1, ("abcd", [0, 2])), ([], 1, ("abcd", []))):
        nuova, nuovi = playlist.spostati(quattro, posti, verso)
        assert (nomi(nuova), nuovi) == atteso
    assert nomi(quattro) == "abcd"
    # Una cartella intera, coi numeri in ordine e senza quello che non è audio.
    for nome in ("Brano 10.MP3", "Brano 2.mp3", "copertina.jpg", "Altro/uno.flac", "Altro/due.ogg"):
        (tmp_path / nome).parent.mkdir(exist_ok=True)
        (tmp_path / nome).write_bytes(b"")
    assert [playlist.nome({"file": p}) for p in playlist.file_della_cartella(str(tmp_path))] == ["Brano 2", "Brano 10", "uno"]


def test_come_si_dice():
    assert [playlist.tempo(s) for s in (0, 45.4, 200, 3725)] == ["0:00", "0:45", "3:20", "1:02:05"]
    assert [playlist.durata_a_parole(s) for s in (40, 61, 2880, 3600, 3900, 7260)] == ["40 secondi", "1 minuto", "48 minuti", "1 ora", "1 ora e 5 minuti", "2 ore e 1 minuto"]
    brani = _brani("Sigla", "Coda")
    assert playlist.testo_della_riga([]) == "Playlist: vuota, Invio la apre" and playlist.testo_della_riga(brani) == "Playlist: 2 brani"
    brani[0]["durata"] = 200.0
    # La durata si dice solo se è quella giusta; gli stati di brani tolti non contano.
    assert playlist.testo_della_riga(brani, {1: "buono", 2: "ignoto"}) == "Playlist: 2 brani"
    assert playlist.testo_della_riga(brani, {1: "buono", 2: "manca", 9: "manca"}) == "Playlist: 2 brani, 3 minuti, 1 non si può suonare"
    assert playlist.testo_della_riga(brani[:1], {1: "manca"}) == "Playlist: 1 brano, 1 non si può suonare"
    assert [playlist.testo_del_brano(p, b, s) for p, (b, s) in enumerate(zip(brani, (None, "manca"), strict=True))] == ["1. Sigla, 3:20", "2. Coda, manca"]
    assert playlist.testo_del_brano(4, brani[1], "non_si_legge") == "5. Coda, non si legge"


def test_i_brani_che_mancano(tmp_path, monkeypatch):
    griglia = g.Griglia(3, 1)
    (tmp_path / "c'è.mp3").write_bytes(b"")
    con_uno = _player(opzioni={"playlist": [{"id": 1, "file": str(tmp_path / "c'è.mp3")}, {"id": 2, "file": str(tmp_path / "no.mp3")}, {"id": 3, "file": "Z:\\via\\no.mp3"}]})
    griglia.metti(0, 0, con_uno)
    griglia.metti(1, 0, _player(opzioni={"playlist": [{"id": 1, "file": str(tmp_path / "c'è.mp3")}]}))
    griglia.metti(2, 0, g.Oggetto("Core", "Notes", "Notes"))
    assert playlist.che_mancano(playlist.dei_player(griglia)) == [(con_uno, 2)]
    # Un disco che non risponde si prova una volta sola, qualunque cartella serva.
    chiesti = []
    monkeypatch.setattr(playlist.os.path, "isdir", lambda cartella: chiesti.append(cartella) and False)
    assert playlist.che_mancano([(con_uno, [f"\\\\nas\\musica\\album {n}\\brano.mp3" for n in range(12)])]) == [(con_uno, 12)] and chiesti == ["\\\\nas\\musica\\"]


class VivoColPlayer:
    stato_rack = "in funzione"

    def __init__(self):
        self.chiamate, self.stati, self.suona, self.in_pausa, self.rotto = [], {}, None, False, False
        # I brani che mancavano, e che Invio trova tornati.
        self.torna = {}

    def __getattr__(self, nome):
        return lambda *_argomenti, **_opzioni: None

    def opzioni(self, oggetto, scelte, richiamo, ricorda=True):
        assert not ricorda
        self.chiamate.append(("opzioni", [playlist.nome(b) for b in scelte["playlist"]]))
        richiamo(dict(scelte), None)

    def premi(self, _oggetto, indice, _minimo, _massimo, richiamo):
        self.chiamate.append(("premi", indice))
        self.in_pausa = indice == playlist.PULSANTI["pausa"] and not self.in_pausa
        if indice == playlist.PULSANTI["stop"]:
            self.suona = None
        richiamo({}, None)

    def player(self, oggetto, richiamo, vai=None):
        if self.rotto:
            richiamo(None, "Rack non è in funzione")
            return
        if vai is not None:
            self.chiamate.append(("vai", vai))
            self.torna.pop(vai, None) and self.stati.pop(vai, None)
            if self.stati.get(vai, "buono") == "buono":
                self.suona, self.in_pausa = vai, False
        brani = [{"id": b["id"], "file": b["file"], "durata": 60.0 * b["id"], "stato": self.stati.get(b["id"], "buono")} for b in playlist.di(oggetto)]
        richiamo({"stato": "pausa" if self.suona and self.in_pausa else "suona" if self.suona else "fermo", "brano": self.suona or -1, "posizione": 0.0, "durata": 60.0, "brani": brani}, None)


@pytest.fixture
def fronte(app_wx, senza_avvisi, monkeypatch):
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    principale = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta())
    player = _player()
    principale.griglia.metti(0, 0, player)
    vivo = principale.vivo = VivoColPlayer()
    descrizione = {"parametri": [{"indice": 0, "nome": "Play", "min": 0.0, "max": 1.0, "predefinito": 0.0, "pulsante": True}], "ingressi": [], "uscite": []}
    aperta = fo.FinestraOggetto(None, player, "A1", descrizione, principale.nomi, vivo=vivo, griglia=principale.griglia, annota=principale.annota,
                                istantanea=principale.istantanea, annulla=principale.annulla, principale=principale)
    aperta.guardia.grazia = 0
    yield aperta
    aperta.orologio.Stop()
    aperta.Destroy()
    principale.Destroy()
    wx.SafeYield(None, True)


def test_la_riga_del_fronte(fronte, monkeypatch):
    """La playlist sta in cima, sopra i parametri, che restano al loro posto."""
    assert fronte.lista.GetStrings()[:2] == ["Playlist: vuota, Invio la apre", "Play, pulsante"] and fronte.lista.GetSelection() == 0
    assert fronte.scelta_scelta() == {"playlist": True} and fronte.parametro_scelto() is None and fronte.riga_menu_scelta() is None
    fronte.lista.SetSelection(1)
    assert fronte.parametro_scelto()["nome"] == "Play" and fronte.scelta_scelta() is None
    fronte.lista.SetSelection(2)
    assert fronte.scelta_scelta() == {"preset": True}
    fronte.mostra_parametri()
    assert fronte.lista.GetSelection() == 2
    fronte.parti_dal_parametro(0)
    assert fronte.lista.GetSelection() == 1
    aperte = []
    monkeypatch.setattr(fronte, "apri_la_playlist", lambda: aperte.append(1))
    evento = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
    evento.SetKeyCode(wx.WXK_RETURN)
    fronte.lista.SetSelection(0)
    fronte.tasto_lista(evento)
    assert aperte == [1]


def _tasto(dialogo, codice, ctrl=False, alt=False, shift=False, altrove=False):
    evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
    evento.SetKeyCode(codice)
    evento.SetControlDown(ctrl)
    evento.SetAltDown(alt)
    evento.SetShiftDown(shift)
    evento.SetEventObject(dialogo if altrove else dialogo.lista)
    dialogo._gancio(evento)
    return dialogo.padrone.ultimo_annuncio


def test_la_finestra_della_playlist(fronte, monkeypatch, tmp_path, suonati):
    from finestra_playlist import DialogoPlaylist
    vivo, dialogo = fronte.vivo, DialogoPlaylist(fronte)
    dialogo.guardia.grazia = 0
    try:
        assert dialogo.lista.GetStrings() == ["Nessun brano: Alt+F aggiunge dei file, Alt+C una cartella"]
        assert _tasto(dialogo, wx.WXK_RETURN) == "Nessun brano scelto" == _tasto(dialogo, wx.WXK_DELETE)
        scelti = [["C:\\Musica\\Uno.mp3"], ["C:\\Musica\\Due C4.m4a", "C:\\Musica\\Tre.wav"]]

        class Scelta:
            def __init__(self, *_argomenti, **_opzioni):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *_argomenti):
                return False

            def ShowModal(self):
                return wx.ID_OK

            def GetPaths(self):
                return scelti.pop(0)

            def GetPath(self):
                return str(tmp_path)
        monkeypatch.setattr(wx, "FileDialog", Scelta)
        monkeypatch.setattr(wx, "DirDialog", Scelta)
        assert _tasto(dialogo, wx.WXK_INSERT) == "Aggiunto Uno" and suonati[-1] == "voce_cambiata"
        assert _tasto(dialogo, wx.WXK_INSERT, altrove=True) == "Aggiunti 2 brani"
        dialogo.chiedi()
        # Le durate le misura il modulo; il cursore sta sull'ultimo aggiunto. Qui gli id si vogliono piccoli.
        for numero, brano in enumerate(fronte.oggetto.opzioni["playlist"], 1):
            brano["id"] = numero
        dialogo.chiedi()
        assert dialogo.lista.GetStrings() == ["1. Uno, 1:00", "2. Due C4, 2:00", "3. Tre, 3:00"] and dialogo.scelti() == [2]
        assert _tasto(dialogo, wx.WXK_UP, alt=True) == "Posto 2, Tre" and dialogo.scelti() == [1]
        assert _tasto(dialogo, wx.WXK_UP, alt=True) == "Posto 1, Tre" and _tasto(dialogo, wx.WXK_UP, alt=True) == "È già il primo"
        assert vivo.chiamate[-1] == ("opzioni", ["Tre", "Uno", "Due C4"])
        # Gli spostamenti di seguito sono un passo solo.
        assert _tasto(dialogo, ord("Z"), ctrl=True).startswith("Annullato: Playlist di Player")
        assert [playlist.nome(b) for b in fronte.brani()] == ["Uno", "Due C4", "Tre"] and len(dialogo.lista.GetStrings()) == 3
        _tasto(dialogo, ord("Y"), ctrl=True)
        assert [playlist.nome(b) for b in fronte.brani()] == ["Tre", "Uno", "Due C4"]
        # Invio suona il brano scelto, e l'elenco lo dice; Pausa e Stop premono i pulsanti del modulo.
        dialogo.mostra([1])
        assert _tasto(dialogo, wx.WXK_RETURN) == "Suona Uno" and vivo.chiamate[-1] == ("vai", 1)
        vivo.stati[2] = "manca"
        dialogo.chiedi()
        assert dialogo.lista.GetStrings() == ["1. Tre, 3:00", "2. Uno, 1:00, suona", "3. Due C4, manca"] and dialogo.scelti() == [1]
        # Un brano che manca non parte, e la voce lo dice.
        dialogo.mostra([2])
        monkeypatch.setattr(wx, "CallLater", lambda _tempo, funzione, *argomenti: funzione(*argomenti))
        assert _tasto(dialogo, wx.WXK_RETURN) == "Due C4 manca" and suonati[-1] == "azione_impossibile" and vivo.suona == 1
        # Se intanto è tornato, parte.
        vivo.torna[2] = True
        assert _tasto(dialogo, wx.WXK_RETURN) == "Suona Due C4" and vivo.suona == 2
        vivo.stati[2] = "manca"
        dialogo.mostra([1])
        assert _tasto(dialogo, wx.WXK_RETURN) == "Suona Uno"
        fronte.premi_il_player("pausa")
        assert fronte.ultimo_annuncio == "In pausa"
        dialogo.chiedi()
        assert dialogo.lista.GetString(1) == "2. Uno, 1:00, in pausa"
        fronte.premi_il_player("pausa")
        assert fronte.ultimo_annuncio == "Suona Uno"
        fronte.premi_il_player("stop")
        assert vivo.chiamate[-1] == ("premi", 2) and fronte.ultimo_annuncio == "Fermo"
        # Rack caduto con la finestra aperta: non si dice Suona, e nessuna riga resta accesa.
        _tasto(dialogo, wx.WXK_RETURN)
        dialogo.chiedi()
        assert dialogo.lista.GetString(1).endswith("suona")
        vivo.rotto = True
        assert _tasto(dialogo, wx.WXK_RETURN).startswith("Rack non ha preso il comando")
        dialogo.chiedi()
        assert dialogo.lista.GetString(1) == "2. Uno, 1:00"
        vivo.rotto = False
        fronte.premi_il_player("stop")
        # I monitor valgono anche qui.
        chiesti = []
        monkeypatch.setattr(fronte, "monitor", chiesti.append)
        _tasto(dialogo, wx.WXK_F9)
        assert chiesti == [wx.WXK_F9]
        assert _tasto(dialogo, ord("A"), ctrl=True) == "3 brani scelti" and _tasto(dialogo, wx.WXK_DOWN, alt=True) == "È già l'ultimo"
        dialogo.mostra([0, 2])
        assert _tasto(dialogo, wx.WXK_DELETE) == "Tolti 2 brani" and [playlist.nome(b) for b in fronte.brani()] == ["Uno"]
        # Una cartella senza audio lo dice; una con dei brani li aggiunge tutti.
        assert _tasto(dialogo, wx.WXK_INSERT, shift=True).endswith("non ci sono file audio")
        (tmp_path / "Coda.flac").write_bytes(b"")
        assert _tasto(dialogo, wx.WXK_INSERT, shift=True) == "Aggiunto Coda"
    finally:
        dialogo.orologio.Stop()
        dialogo.Destroy()
    fronte.stati_dei_brani = {}
    assert fronte.testo_scelta({"playlist": True}).startswith("Playlist: 2 brani")


def test_aprendo_una_patch_si_dice_che_cosa_manca(app_wx, senza_avvisi, tmp_path, monkeypatch):
    """I brani che mancano, detti una volta; e il modulo non installato, già detto lì, non ci passa sopra quando
    Rack non riesce a crearlo."""
    principale = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta())
    monkeypatch.setattr(principale, "_controlla_i_mancanti", lambda _mancanti: None)
    try:
        def modulo(numero, plugin, modello, x, **dati):
            return {"id": numero, "plugin": plugin, "model": modello, "version": "2.0.0", "params": [], "pos": [x, 0], "data": dati}
        patch = {"version": "2.6.6", "modules": [modulo(1, "SoundClay", "Player", 0, playlist=_brani("Persa", "Persa2")), modulo(2, "Ignoto", "Assente", 20)], "cables": []}
        percorso = tmp_path / "Con la musica.json"
        percorso.write_text(json.dumps(patch), encoding="utf-8")
        monkeypatch.setitem(principale.cache["plugin"], "SoundClay", {"nome": "SoundClay", "modelli": {"Player": {"nome": "Player", "parametri": [], "ingressi": [], "uscite": []}}})
        assert principale.apri_file(str(percorso))
        detto = principale.ultimo_annuncio
        assert "Moduli non installati: Ignoto Assente." in detto and detto.endswith("Nella playlist di Player, in A1, mancano 2 brani.")
        assente = next(o for o in principale.griglia.case.values() if o.plugin == "Ignoto")
        principale.evento_rack("non_creato", (assente, "Assente: modulo non installato"))
        assert principale.ultimo_annuncio == detto
        # Al riavvio di Rack, invece, si ridice.
        principale.evento_rack("non_creato", (assente, "Assente: modulo non installato"))
        assert principale.ultimo_annuncio == "Errore di Rack: Assente: modulo non installato"
    finally:
        principale.Destroy()
        wx.SafeYield(None, True)


def _aspetta(cosa):
    import time
    fine = time.monotonic() + 5
    while not cosa() and time.monotonic() < fine:
        wx.SafeYield(None, True)
        wx.MilliSleep(5)
    return cosa()


def test_il_cursore_resta_dov_era(fronte):
    """Quando passa il brano Windows, a riscrivere una riga, sposterebbe il cursore, e le frecce salterebbero."""
    import ctypes

    import finestra_playlist
    fronte.metti_i_brani(_brani("a", "b", "c", "d", "e"), "")
    dialogo = finestra_playlist.DialogoPlaylist(fronte)
    try:
        def dove(messaggio):
            return ctypes.windll.user32.SendMessageW(ctypes.c_void_p(dialogo.lista.GetHandle()), messaggio, None, None)
        dialogo.mostra([1, 2, 3])
        for messaggio, posto in ((finestra_playlist.LB_SETANCHORINDEX, 1), (finestra_playlist.LB_SETCARETINDEX, 3)):
            ctypes.windll.user32.SendMessageW(ctypes.c_void_p(dialogo.lista.GetHandle()), messaggio, ctypes.c_void_p(posto), None)
        cima = dove(finestra_playlist.LB_GETTOPINDEX)
        for brano in (2, 3, 4):
            fronte.vivo.suona = brano
            dialogo.chiedi()
            assert dove(finestra_playlist.LB_GETTOPINDEX) == cima
            assert dialogo.lista.GetString(brano - 1).endswith("suona") and list(dialogo.lista.GetSelections()) == [1, 2, 3]
            assert (dove(finestra_playlist.LB_GETANCHORINDEX), dove(finestra_playlist.LB_GETCARETINDEX)) == (1, 3)
    finally:
        dialogo.orologio.Stop()
        dialogo.Destroy()


def test_nvda_non_rilegge_la_riga_del_cursore(fronte):
    """Quando cambia un'altra riga, Windows non deve mandare la notizia del focus: NVDA rileggerebbe quella del cursore a
    ogni passaggio di brano."""
    import ctypes
    from ctypes import wintypes

    import finestra_playlist
    fronte.metti_i_brani(_brani("a", "b", "c", "d", "e"), "")
    dialogo = finestra_playlist.DialogoPlaylist(fronte)
    arrivati = []
    tipo = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG, wintypes.DWORD, wintypes.DWORD)
    richiamo = tipo(lambda _gancio, _evento, finestra, _oggetto, figlio, _filo, _tempo: arrivati.append(figlio) if finestra == dialogo.lista.GetHandle() else None)
    user32 = ctypes.WinDLL("user32")
    user32.SetWinEventHook.restype = wintypes.HANDLE
    user32.SetWinEventHook.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, tipo, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD]
    user32.UnhookWinEvent.argtypes = [wintypes.HANDLE]
    evento_focus = 0x8005
    gancio = user32.SetWinEventHook(evento_focus, evento_focus, None, richiamo, 0, ctypes.windll.kernel32.GetCurrentThreadId(), 0)

    def focus():
        # Le notizie arrivano a chi smista davvero i messaggi: SafeYield qui non basta.
        ciclo = wx.GUIEventLoop()
        attivo = wx.EventLoopActivator(ciclo)
        for _giro in range(8):
            while ciclo.Pending():
                ciclo.Dispatch()
            wx.MilliSleep(4)
        del attivo
        avuti = list(arrivati)
        arrivati.clear()
        return avuti
    try:
        dialogo.Show()
        dialogo.lista.SetFocus()
        dialogo.mostra([2])
        ctypes.windll.user32.SendMessageW(ctypes.c_void_p(dialogo.lista.GetHandle()), finestra_playlist.LB_SETCARETINDEX, ctypes.c_void_p(2), None)
        if not focus():
            pytest.skip("qui Windows non manda le notizie del focus")
        for brano in (1, 2, 4, 5):
            fronte.vivo.suona = brano
            dialogo.chiedi()
            assert dialogo.lista.GetString(brano - 1).endswith("suona") and list(dialogo.lista.GetSelections()) == [2]
            assert focus() == [], brano
        # Quando cambia proprio la sua riga, una volta sola.
        fronte.vivo.suona = 3
        dialogo.chiedi()
        assert focus() == [3]
    finally:
        user32.UnhookWinEvent(gancio)
        dialogo.orologio.Stop()
        dialogo.Destroy()


def test_un_invio_superato_non_parla_piu(fronte, monkeypatch):
    """Invio su un brano lento, e subito un altro comando: l'esito del primo non interessa più."""
    fronte.metti_i_brani(_brani("Sigla", "Stacco"), "")
    rimandati, detti = [], []
    monkeypatch.setattr(wx, "CallLater", lambda _tempo, funzione, *argomenti: rimandati.append(lambda: funzione(*argomenti)) or type("Finto", (), {"IsRunning": lambda _io: True})())
    monkeypatch.setattr(fronte, "annuncia", lambda testo, **_opzioni: detti.append(testo))
    risposta = {"stato": "fermo", "brano": 1, "posizione": 0.0, "durata": 0.0, "brani": [{"id": n, "file": "x", "durata": 1.0, "stato": "buono"} for n in (1, 2)]}
    fronte.vivo.player = lambda _oggetto, richiamo, vai=None: richiamo(dict(risposta), None)

    def finisci():
        while rimandati:
            rimandati.pop(0)()
    sigla, stacco = fronte.brani()
    fronte.suona_il_brano(sigla)
    risposta.update(stato="suona", brano=2)
    fronte.suona_il_brano(stacco)
    finisci()
    assert detti == ["Suona Stacco"]
    risposta.update(stato="fermo", brano=1)
    fronte.suona_il_brano(sigla)
    fronte.premi_il_player("stop")
    finisci()
    assert detti == ["Suona Stacco", "Fermo"]
    # Un effetto cortissimo, partito e finito fra due domande: niente da dire. Uno che proprio non parte, invece, sì.
    fronte.suona_il_brano(sigla)
    risposta.update(brano=2)
    finisci()
    assert detti == ["Suona Stacco", "Fermo"]
    risposta["brani"][0]["durata"] = 0.1
    fronte.suona_il_brano(sigla)
    finisci()
    assert detti == ["Suona Stacco", "Fermo"]
    risposta["brani"][0]["durata"] = 200.0
    fronte.suona_il_brano(sigla)
    finisci()
    assert detti[-1] == "Sigla si sta aprendo"


def test_con_la_registrazione_solo_i_player_accesi(fronte):
    """Un Player spento con Ctrl+E non sente i pulsanti: non lo si fa partire, e non si dice che si sta aprendo."""
    principale, chieste = fronte.principale, []
    altro = g.Oggetto("SoundClay", "Player", "Player", id=8, spento=True)
    principale.griglia.metti(1, 0, altro)
    principale.griglia.metti(0, 1, g.Oggetto("VCV-Recorder", "Recorder", "Recorder", id=9))
    principale.vivo.registra = lambda oggetti, _richiamo, player=(): chieste.append(([o.id for o in oggetti], [o.id for o in player]))
    principale.registra()
    assert chieste == [([9], [7])]


def test_annullare_non_segna_la_patch_come_cambiata():
    griglia = g.Griglia(3, 1)
    player = _player(salvato={"data": {"playlist": _brani("Uno")}})
    griglia.metti(0, 0, player)
    prima = griglia.impronta()
    vecchia = storia.istantanea(griglia)
    player.valori[5] = 0.5
    assert griglia.impronta() != prima
    storia.ripristina(griglia, vecchia)
    assert griglia.impronta() == prima and player.opzioni == {"playlist": _brani("Uno")}
    # Le durate le misura il modulo, e non sono un cambio; un brano in più sì.
    player.opzioni["playlist"][0]["durata"] = 60.0
    assert griglia.impronta() == prima
    player.opzioni["playlist"] = playlist.con(player.opzioni["playlist"], ["C:\\Musica\\Due.mp3"])
    assert griglia.impronta() != prima


def test_un_brano_tolto_e_lo_stop_che_sfuma(fronte):
    fronte.metti_i_brani(_brani("a"), "")
    risposta = {"stato": "suona", "brano": -1, "posizione": 1.0, "durata": 60.0, "brani": []}
    fronte.vivo.player = lambda _oggetto, richiamo, vai=None: richiamo(dict(risposta), None)
    fronte.premi_il_player("pausa")
    assert fronte.ultimo_annuncio == "Suona un brano tolto dalla playlist"
    risposta["stato"] = "si_ferma"
    fronte.premi_il_player("stop")
    assert fronte.ultimo_annuncio == "Si ferma"


def test_annulla_dopo_un_salvataggio(fronte):
    """Il salvataggio cambia lo stato salvato dell'oggetto: annullando più indietro, un Player che non aveva ancora
    toccato la playlist ne ripescava una sbagliata, diversa da quella di Rack."""
    principale, player = fronte.principale, fronte.oggetto
    player.salvato = {"data": {"playlist": _brani("Uno")}}
    prima = principale.istantanea()
    player.valori[5] = 0.5
    principale.annota("Volume", prima)
    fronte.metti_i_brani(_brani("Uno", "Due"), "")
    player.salvato = {"data": {"playlist": _brani("Uno", "Due")}}
    fronte.annulla_o_ripeti()
    fronte.annulla_o_ripeti()
    assert [playlist.nome(b) for b in fronte.brani()] == ["Uno"] and fronte.vivo.chiamate[-1] == ("opzioni", ["Uno"])


def test_le_durate_si_richiedono_finche_mancano(fronte, monkeypatch):
    fronte.metti_i_brani(_brani("a", "b"), "")
    monkeypatch.setattr(wx, "CallLater", lambda _tempo, funzione, *argomenti: rimandati.append((funzione, argomenti)) or type("Finto", (), {"IsRunning": lambda _io: False})())
    rimandati = []
    fronte.vivo.stati[2] = "ignoto"
    fronte.chiedi_al_player()
    assert len(rimandati) == 1
    fronte.vivo.stati.clear()
    funzione, argomenti = rimandati.pop()
    funzione(*argomenti)
    assert rimandati == [] and fronte.lista.GetString(0) == "Playlist: 2 brani, 3 minuti"


def test_senza_rack_la_playlist_si_prepara_lo_stesso(fronte):
    # Mentre Rack si avvia la richiesta resta in coda, dopo quelle di annulla: vince l'ultima.
    fronte.vivo = None
    fronte.metti_i_brani(_brani("Prima"), "")
    assert fronte.collegamento.chiamate[-1] == ("opzioni", ["Prima"])
    fronte.collegamento = None
    fronte.metti_i_brani(_brani("Sigla"), "Aggiunto Sigla")
    assert fronte.oggetto.opzioni["playlist"] == _brani("Sigla")
    fronte.suona_il_brano(_brani("Sigla")[0])
    assert fronte.ultimo_annuncio == fronte._perche_no()
    assert storia.istantanea(fronte.griglia).stato(fronte.oggetto).opzioni["playlist"] == _brani("Sigla")


@pytest.mark.parametrize("tardi", [False, True])
def test_i_brani_che_mancano_all_avvio(app_wx, senza_avvisi, tmp_path, monkeypatch, tardi):
    """La sessione riaperta da sola non dice niente, perché la finestra non c'è ancora: lo dice Rack pronto. E un disco
    di rete che risponde tardi non ferma la finestra."""
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: arrivati.append((funzione, argomenti)))
    arrivati, via = [], __import__("threading").Event()
    if tardi:
        vero = playlist.che_mancano
        monkeypatch.setattr(playlist, "che_mancano", lambda elenco: via.wait(10) and vero(elenco))
        monkeypatch.setattr(f, "ATTESA_DEI_BRANI", 0.01)
    principale = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta())
    try:
        principale.griglia.metti(0, 0, _player(opzioni={"playlist": _brani("Persa")}))
        percorso = tmp_path / "Sessione.json"
        patch = {"version": "2.6.6", "modules": [{"id": 1, "plugin": "SoundClay", "model": "Player", "version": "2.0.0", "params": [], "pos": [0, 0], "data": {"playlist": _brani("Persa")}}], "cables": []}
        percorso.write_text(json.dumps(patch), encoding="utf-8")
        monkeypatch.setitem(principale.cache["plugin"], "SoundClay", {"nome": "SoundClay", "modelli": {"Player": {"nome": "Player", "parametri": [], "ingressi": [], "uscite": []}, "SorgenteApp": {"nome": "Sorgente app", "parametri": [], "ingressi": [], "uscite": []}}})
        assert principale.apri_file(str(percorso), in_avvio=True) and not hasattr(principale, "ultimo_annuncio")
        principale.vivo = type("Vivo", (), {"stato_rack": f.IN_AVVIO, "__getattr__": lambda _io, _nome: lambda *_a, **_k: None})()
        principale._sorveglia_l_avvio()
        if tardi:
            assert principale._brani_da_dire[1] == ""
            via.set()
            assert _aspetta(lambda: arrivati)
            for funzione, argomenti in arrivati:
                funzione(*argomenti)
        principale.evento_rack("avviato", {"moduli": 1})
        assert principale.ultimo_annuncio == "Rack pronto, 1 oggetto ricreato. Nella playlist di Player, in A1, manca 1 brano."
        principale.evento_rack("avviato", {"moduli": 1})
        assert principale.ultimo_annuncio == "Rack pronto, 1 oggetto ricreato"
        # Se Rack non parte, si dicono dopo il suo avviso.
        principale._brani_da_dire = principale.griglia, "Nella playlist di Player, in A1, manca 1 brano."
        arrivati.clear()
        principale._sorveglia_l_avvio()
        durante = []
        monkeypatch.setattr(wx, "MessageBox", lambda *_argomenti, **_opzioni: durante.append(principale._brani_da_dire[1]) or wx.OK)
        principale.evento_rack("non_avviato", "è già aperto")
        assert durante == ["Nella playlist di Player, in A1, manca 1 brano."] and not arrivati
        assert principale.ultimo_annuncio == "Nella playlist di Player, in A1, manca 1 brano." and principale._brani_da_dire == (None, "")
        # E se la risposta arriva a Rack pronto, subito.
        principale._brani_cercati(principale.griglia, [(next(iter(principale.griglia.case.values())), 2)])
        assert principale.ultimo_annuncio == "Nella playlist di Player, in A1, mancano 2 brani."
        principale._brani_cercati(g.Griglia(), [])
    finally:
        via.set()
        principale.vivo = None
        principale.Destroy()
        wx.SafeYield(None, True)
