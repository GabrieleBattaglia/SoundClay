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


def test_aggiungere_e_spostare(tmp_path):
    due = playlist.con([], ["C:\\Musica\\a.mp3", "C:\\Musica\\b.m4a"])
    assert [(b["id"], playlist.nome(b)) for b in due] == [(1, "a"), (2, "b")]
    # Lo stesso file due volte ha due id; e si può aggiungere in mezzo.
    tre = playlist.con(due, ["C:\\Musica\\a.mp3"], dopo=0)
    assert [(b["id"], playlist.nome(b)) for b in tre] == [(1, "a"), (3, "a"), (2, "b")]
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
    assert playlist.testo_della_riga([]) == "Playlist: vuota, Invio aggiunge i brani" and playlist.testo_della_riga(brani) == "Playlist: 2 brani"
    brani[0]["durata"] = 200.0
    assert playlist.testo_della_riga(brani, {1: "buono", 2: "manca"}) == "Playlist: 2 brani, 3 minuti, 1 non si può suonare"
    assert [playlist.testo_del_brano(p, b, s) for p, (b, s) in enumerate(zip(brani, (None, "manca"), strict=True))] == ["1. Sigla, 3:20", "2. Coda, manca"]
    assert playlist.testo_del_brano(4, brani[1], "non_si_legge") == "5. Coda, non si legge"


def test_i_brani_che_mancano(tmp_path):
    griglia = g.Griglia(3, 1)
    (tmp_path / "c'è.mp3").write_bytes(b"")
    con_uno = _player(opzioni={"playlist": [{"id": 1, "file": str(tmp_path / "c'è.mp3")}, {"id": 2, "file": str(tmp_path / "no.mp3")}, {"id": 3, "file": "Z:\\via\\no.mp3"}]})
    griglia.metti(0, 0, con_uno)
    griglia.metti(1, 0, _player(opzioni={"playlist": [{"id": 1, "file": str(tmp_path / "c'è.mp3")}]}))
    griglia.metti(2, 0, g.Oggetto("Core", "Notes", "Notes"))
    assert playlist.che_mancano(griglia) == [(con_uno, 2)]


class VivoColPlayer:
    stato_rack = "in funzione"

    def __init__(self):
        self.chiamate, self.stati, self.suona, self.in_pausa = [], {}, None, False

    def __getattr__(self, nome):
        return lambda *_argomenti, **_opzioni: None

    def opzioni(self, oggetto, scelte, richiamo):
        self.chiamate.append(("opzioni", [playlist.nome(b) for b in scelte["playlist"]]))
        richiamo(dict(scelte), None)

    def premi(self, _oggetto, indice, _minimo, _massimo, richiamo):
        self.chiamate.append(("premi", indice))
        self.in_pausa = indice == playlist.PULSANTI["pausa"] and not self.in_pausa
        if indice == playlist.PULSANTI["stop"]:
            self.suona = None
        richiamo({}, None)

    def player(self, oggetto, richiamo, vai=None):
        if vai is not None:
            self.chiamate.append(("vai", vai))
            self.suona = vai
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
    assert fronte.lista.GetStrings()[:2] == ["Playlist: vuota, Invio aggiunge i brani", "Play, pulsante"] and fronte.lista.GetSelection() == 0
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
        assert dialogo.lista.GetStrings() == ["Nessun brano: Ins aggiunge dei file, Shift+Ins una cartella"]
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
        # Le durate le misura il modulo; il cursore sta sull'ultimo aggiunto.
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
        assert _tasto(dialogo, wx.WXK_RETURN) == "Due C4 manca" and suonati[-1] == "azione_impossibile" and vivo.suona == 1
        fronte.premi_il_player("pausa")
        assert fronte.ultimo_annuncio == "In pausa"
        dialogo.chiedi()
        assert dialogo.lista.GetString(1) == "2. Uno, 1:00, in pausa"
        fronte.premi_il_player("pausa")
        assert fronte.ultimo_annuncio == "Suona Uno"
        fronte.premi_il_player("stop")
        assert vivo.chiamate[-1] == ("premi", 2) and fronte.ultimo_annuncio == "Fermo"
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


def test_senza_rack_la_playlist_si_prepara_lo_stesso(fronte):
    fronte.vivo = None
    fronte.metti_i_brani(_brani("Sigla"), "Aggiunto Sigla")
    assert fronte.oggetto.opzioni["playlist"] == _brani("Sigla")
    fronte.suona_il_brano(_brani("Sigla")[0])
    assert fronte.ultimo_annuncio == fronte._perche_no()
    assert storia.istantanea(fronte.griglia).stato(fronte.oggetto).opzioni["playlist"] == _brani("Sigla")
