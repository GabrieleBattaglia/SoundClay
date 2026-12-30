"""Il manuale deve avere tutti i tasti attivi, finestra per finestra: l'ha chiesto Gabriele il 26 dicembre 2026.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).

Ogni finestra riceve tutti i tasti, con tutti i modificatori, al posto delle sue azioni c'è chi le annota, e un
tasto che ne chiama una deve stare nelle tabelle di quella finestra, nel capitolo Tasti rapidi.
"""

import ast
import html
import itertools
import os
import re

import pytest
import wx

import finestra as f
import finestra_oggetto as fo
import finestra_playlist
import finestre_libreria
import griglia as g
import manuali
import nomi_personali
import percorsi
import tastiera
from tests.test_finestra import CACHE, SintesiFinta

FRECCE = {wx.WXK_LEFT: "Sinistra", wx.WXK_RIGHT: "Destra", wx.WXK_UP: "Su", wx.WXK_DOWN: "Giù"}
SPECIALI = {**FRECCE, wx.WXK_HOME: "Home", wx.WXK_END: "Fine", wx.WXK_PAGEUP: "Pagina su", wx.WXK_PAGEDOWN: "Pagina giù", wx.WXK_RETURN: "Invio",
            wx.WXK_SPACE: "Spazio", wx.WXK_DELETE: "Canc", wx.WXK_BACK: "Backspace", wx.WXK_ESCAPE: "Esc", wx.WXK_TAB: "Tab", wx.WXK_INSERT: "Ins",
            ord("\\"): "Barra rovesciata", **{wx.WXK_F1 + i: f"F{i + 1}" for i in range(12)}}
CODICI = {**SPECIALI, ord("'"): "Apostrofo", ord("à"): "à", **{ord(c): c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"}}


def _nome(codice, ctrl, alt, shift):
    return "+".join([*(m for m, giu in (("Ctrl", ctrl), ("Alt", alt), ("Shift", shift)) if giu), CODICI[codice]])


def _nel_manuale(*titoli):
    """I tasti delle tabelle del manuale con quei titoli, uno per uno: Da F3 a F6 sono quattro."""
    with open(percorsi.percorso_risorsa("manuale.html"), encoding="utf-8") as manuale:
        testo = manuale.read()
    tasti = set()
    for titolo in titoli:
        tabella = re.search(rf"<caption>{re.escape(titolo)}</caption>(.*?)</table>", testo, re.DOTALL)
        assert tabella, titolo
        for casella in re.findall(r"<tr><td>(.*?)</td>", tabella.group(1), re.DOTALL):
            trovati = [html.unescape(t) for t in re.findall(r"<kbd>(.*?)</kbd>", casella)]
            nudo = html.unescape(re.sub(r"<[^>]*>", "", casella))
            if nudo.startswith("Da ") and len(trovati) == 2 and all(re.fullmatch(r"F\d+", t) for t in trovati):
                primo, ultimo = (int(t[1:]) for t in trovati)
                trovati = [f"F{n}" for n in range(primo, ultimo + 1)]
            if "frecce" in nudo.lower():
                prima = [t + "+" for t in trovati if t in ("Ctrl", "Alt", "Shift")] or [""]
                trovati += [p + freccia for p in prima for freccia in FRECCE.values()]
            if "Barra rovesciata" in nudo or "\\" in trovati:
                trovati.append("Barra rovesciata")
            tasti.update(trovati)
    return tasti


class Annota:
    """Al posto della finestra principale: ogni sua azione si annota."""

    def __init__(self, chiamate):
        self.chiamate = chiamate

    def __getattr__(self, nome):
        return lambda *a, **k: self.chiamate.append(_chiamata(nome, a, k))


def _chiamata(nome, argomenti, opzioni):
    """Un'azione e che cosa le si chiede: un passo con Shift non è lo stesso passo senza."""
    return (nome, *(a for a in argomenti if isinstance(a, (bool, int, str))), *sorted(opzioni.items()))


def _attivi(finestra, classe, gestori, controllo=None, dentro=()):
    """I tasti che, dati ai gestori della finestra, chiamano una sua azione. Le azioni sono tutti gli altri metodi
    della classe, tranne quelli in dentro, a cui i gestori passano il tasto. Un tasto che con un modificatore in più fa
    esattamente lo stesso, come Shift+Home per Home, non è un tasto da imparare."""
    chiamate = []
    if classe is fo.FinestraOggetto:
        # Anche la finestra principale e il manuale annotano, e non fanno: niente dialoghi e niente browser.
        finestra.principale = Annota(chiamate)
    tieni = {*gestori, *dentro, "__init__", "_e_mio", "_scrivi_la_casa", "_annulla_casa_scritta"}
    for nome, valore in vars(classe).items():
        if callable(valore) and nome not in tieni and not isinstance(valore, (staticmethod, classmethod)) and nome not in finestra.__dict__:
            setattr(finestra, nome, lambda *a, nome=nome, **k: chiamate.append(_chiamata(nome, a, k)))
    trovati = {}
    for codice, *giu in itertools.product(CODICI, (False, True), (False, True), (False, True)):
        for gestore in gestori:
            evento = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
            evento.SetKeyCode(codice)
            for metti, valore in zip((evento.SetControlDown, evento.SetAltDown, evento.SetShiftDown), giu, strict=True):
                metti(valore)
            if controllo is not None:
                evento.SetEventObject(controllo)
            chiamate.clear()
            getattr(finestra, gestore)(evento)
            # Un tasto che dice soltanto che lì non si può fare niente non è attivo.
            if any(("suono", "azione_impossibile") not in c for c in chiamate):
                trovati[codice, *giu] = list(chiamate)

    def di_piu(codice, *giu):
        return any(giu[i] and trovati.get((codice, *giu[:i], False, *giu[i + 1:])) == trovati[codice, *giu] for i in range(3))
    return {_nome(*tasto): chiamate for tasto, chiamate in trovati.items() if not di_piu(*tasto)}


GRIGLIA = ("Muoversi nella griglia", "Gli oggetti", "I cavi", "Menu, preset e finestre")
OGGETTO = "In tutta la finestra, sul Fronte e sul Retro"


@pytest.fixture
def griglia(app_wx, senza_avvisi, monkeypatch):
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    finestra = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta())
    finestra.guardia.grazia = 0
    yield finestra
    finestra._annulla_casa_scritta()
    finestra.Destroy()


def test_i_tasti_della_griglia(griglia):
    manuale = _nel_manuale(*GRIGLIA)
    griglia.cavo_in_mano = object()
    attivi = _attivi(griglia, f.Finestra, ("tasto",))
    # Le lettere e le cifre da sole scrivono una casa, e in tabella stanno in una riga di parole.
    mancano = {t for t in attivi if len(t) > 1} - manuale
    assert not mancano, {t: attivi[t] for t in mancano}
    # E le voci dei menu: quelle con un tasto vero, dopo la tabulazione, e quelle che lo dicono fra parentesi.
    nei_menu = set()

    def voci(menu):
        for voce in menu.GetMenuItems():
            if voce.GetSubMenu():
                voci(voce.GetSubMenu())
            elif not voce.IsSeparator():
                etichetta = voce.GetItemLabel()
                nei_menu.update(re.findall(r"\t(.+)$", etichetta) or re.findall(r"\(([^()]+)\)$", etichetta))
    for menu, _titolo in griglia.GetMenuBar().GetMenus():
        voci(menu)
    # Ogni menu si apre con Alt e la sua lettera.
    lettere = {"Alt+" + re.search("&(.)", griglia.GetMenuBar().GetMenuLabel(i)).group(1).upper() for i in range(griglia.GetMenuBar().GetMenuCount())}
    assert len(lettere) == 7 and lettere - manuale == set()
    a_parole = {"barra": "Barra", "barra rovesciata": "Barra rovesciata"}
    assert len(nei_menu) > 50
    assert {a_parole.get(t, t) for t in nei_menu} - manuale - {"Barra"} == set()


@pytest.fixture
def aperta(griglia, monkeypatch):
    monkeypatch.setattr(manuali, "cerca", lambda *_a: None)
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=5)
    griglia.griglia.metti(0, 0, vco)
    descrizione = {"parametri": [{"indice": 2, "nome": "Freq", "min": 0.0, "max": 1.0, "predefinito": 0.5}], "ingressi": [], "uscite": []}
    finestra = fo.FinestraOggetto(None, vco, "A1", descrizione, griglia.nomi, griglia=griglia.griglia, principale=griglia)
    finestra.guardia.grazia = 0
    yield finestra
    finestra.Destroy()
    wx.SafeYield(None, True)


def test_i_tasti_di_tutta_la_finestra_dell_oggetto(aperta):
    attivi = _attivi(aperta, fo.FinestraOggetto, ("_gancio",), aperta.albero)
    mancano = set(attivi) - _nel_manuale(OGGETTO)
    assert not mancano, {t: attivi[t] for t in mancano}


PORTE = "Il Fronte, sulle porte audio e MIDI, sui campi di testo e sul menu del modulo"
MAPPATURE = "Il Fronte, sulle mappature dei mappatori e sulle celle"


@pytest.mark.parametrize(("riga", "scelta", "parametro", "tabella"), [
    (None, None, {"indice": 2}, "Il Fronte, sui parametri"),
    (None, {"campo": "driver"}, None, PORTE),
    (None, {"campo_testo": 0}, None, PORTE),
    (None, {"preset": True}, None, PORTE),
    (None, {"playlist": True}, None, PORTE),
    ({"tipo": "scelta"}, None, None, PORTE),
    ({"tipo": "voce"}, None, None, PORTE),
    (None, {"mappa": 1}, None, MAPPATURE),
    (None, {"cella": 1}, None, MAPPATURE),
    (None, {"intero": True}, None, MAPPATURE),
])
def test_i_tasti_del_fronte(aperta, riga, scelta, parametro, tabella):
    aperta.riga_menu_scelta, aperta.scelta_scelta, aperta.parametro_scelto = lambda: riga, lambda: scelta, lambda: parametro
    aperta.preset_moduli = []
    dentro = ("tasto_menu", "tasto_scelta", "_tasto_preset", "_tasto_playlist", "_tasto_campo", "_tasto_mappatura")
    attivi = _attivi(aperta, fo.FinestraOggetto, ("_gancio", "tasto_lista"), aperta.lista, dentro)
    mancano = set(attivi) - _nel_manuale(OGGETTO, tabella)
    assert not mancano, {t: attivi[t] for t in mancano}


def test_i_tasti_della_playlist(aperta):
    aperta.oggetto = g.Oggetto("SoundClay", "Player", "Player", id=6, opzioni={"playlist": [{"id": 1, "file": "C:\\a.mp3"}]})
    dialogo = finestra_playlist.DialogoPlaylist(aperta)
    dialogo.guardia.grazia = 0
    try:
        dialogo.orologio.Stop()
        chiamate = []
        dialogo.padrone = Annota(chiamate)
        attivi = {}
        for nome in ("aggiungi_file", "aggiungi_cartella", "togli", "sposta", "suona_il_brano", "annulla"):
            setattr(dialogo, nome, lambda *a, nome=nome: chiamate.append((nome, *a)))
        for codice, *giu in itertools.product(CODICI, (False, True), (False, True), (False, True)):
            evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
            evento.SetKeyCode(codice)
            for metti, valore in zip((evento.SetControlDown, evento.SetAltDown, evento.SetShiftDown), giu, strict=True):
                metti(valore)
            evento.SetEventObject(dialogo.lista)
            chiamate.clear()
            dialogo.scelti = lambda: [0]
            dialogo._gancio(evento)
            if chiamate:
                attivi[_nome(codice, *giu)] = list(chiamate)
    finally:
        dialogo.Destroy()
    assert {"Invio", "Ins", "Shift+Ins", "Canc", "Alt+Su", "Alt+Giù", "Ctrl+A", "Ctrl+Z", "F9"} <= set(attivi)
    # Ctrl+Shift+Y fa come Ctrl+Y: non è un tasto da imparare.
    assert set(attivi) - _nel_manuale("La playlist di un Player") - {"Ctrl+Shift+Y"} == set()


def test_i_tasti_del_retro(aperta):
    attivi = _attivi(aperta, fo.FinestraOggetto, ("tasto_albero",), aperta.albero)
    mancano = set(attivi) - _nel_manuale(OGGETTO, "Il Retro, sui cavi e sulle prese")
    assert not mancano, {t: attivi[t] for t in mancano}


def test_i_tasti_della_tastiera_virtuale(app_wx, monkeypatch):
    finestra = type("Finta", (), {})()
    chiamate = []
    for nome, valore in vars(tastiera.FinestraTastiera).items():
        if callable(valore) and nome not in ("giu", "__init__"):
            setattr(finestra, nome, lambda *_a, nome=nome, **_k: chiamate.append(nome))
    finestra.area = type("Area", (), {"Navigate": staticmethod(lambda *_a: chiamate.append("naviga"))})()
    finestra.ottava, finestra.trasposizione, finestra.dici = 4, 0, lambda *_a, **_k: chiamate.append("dici")
    finestra.modulazione = type("Rotella", (), {"spingi": staticmethod(lambda _verso: chiamate.append("modulazione"))})()
    manuale, attivi = _nel_manuale("La tastiera virtuale"), set()
    # Un evento di prova non ha la posizione del tasto: la danno i caratteri della tastiera italiana.
    posizioni = {ord("1"): 0x02, ord("A"): 0x1E, ord("4"): 0x05, ord("F"): 0x21, ord("8"): 0x09, ord("K"): 0x25,
                 ord("'"): 0x0C, ord("à"): 0x28, wx.WXK_BACK: 0x0E, wx.WXK_RETURN: 0x1C}
    manopole, vera = list(posizioni), tastiera.posizione_del_tasto
    monkeypatch.setattr(tastiera, "posizione_del_tasto", lambda evento: posizioni.get(evento.GetKeyCode()) or vera(evento))
    for codice, shift in itertools.product((*SPECIALI, *manopole), (False, True)):
        evento = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        evento.SetKeyCode(codice)
        evento.SetShiftDown(shift)
        chiamate.clear()
        tastiera.FinestraTastiera.giu(finestra, evento)
        if chiamate and not (shift and codice not in (wx.WXK_TAB, *manopole)):
            attivi.add(_nome(codice, False, False, shift))
    assert attivi - manuale == set() and {"F9", "F10", "Shift+Tab", "Esc", "1", "K", "Shift+4", "Shift+F", "Apostrofo", "Shift+à", "Backspace", "Shift+Invio"} <= attivi


# Dove stanno le lettere sottolineate, che col tasto Alt sono tasti rapidi: per ogni pezzo di codice che ne ha, la
# tabella del manuale. None è per i menu a comparsa, dove le lettere valgono solo a menu aperto.
LETTERE = {
    ("finestra.py", "DialogoModuli"): "La libreria dei moduli",
    ("finestra.py", "DialogoAggiornamento"): "L'avviso di una versione nuova",
    ("finestra.py", "SetOKCancelLabels"): "L'avviso di un Rack nuovo e Offrimi un caffè",
    # La barra dei menu la controlla la prova della griglia, dai menu veri.
    ("finestra.py", "Finestra"): None,
    ("finestra_oggetto.py", "FinestraOggetto"): (OGGETTO, "Il Fronte, sui parametri"),
    ("finestre_libreria.py", "DialogoAccesso"): "L'accesso all'account VCV",
    ("finestre_libreria.py", "FinestraLibreria"): "La libreria dei plugin",
    ("finestre_ai.py", "DialogoAI"): "Il dialogo con la AI",
    ("finestre_ai.py", "DialogoConfiguraAI"): "La configurazione della AI",
    ("finestre_impostazioni.py", "DialogoImpostazioni"): "Le impostazioni",
    ("cavi.py", "DialogoScelta"): "Gli elenchi ad albero",
    ("finestra_playlist.py", "DialogoPlaylist"): "La playlist di un Player",
    ("cavi.py", "_tavolozza"): None,
    ("cavi.py", "menu_del_cavo"): None,
    ("pub.py", "PULSANTI"): "I messaggi al PUB",
}


def _lettere_nel_codice():
    """Per ogni file, e per ogni classe, funzione o costante, le lettere dopo la e commerciale nei testi da tradurre."""
    trovate = {}
    radice = os.path.dirname(percorsi.percorso_risorsa("manuale.html"))
    for nome in sorted(os.listdir(radice)):
        if not nome.endswith(".py"):
            continue
        with open(os.path.join(radice, nome), encoding="utf-8") as f_:
            albero = ast.parse(f_.read())
        for pezzo in albero.body:
            chi = getattr(pezzo, "name", None) or getattr(getattr(pezzo, "targets", [None])[0], "id", "")
            dei_dialoghi = {id(n) for c in ast.walk(pezzo) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "SetOKCancelLabels" for n in ast.walk(c)}
            for chiamata in ast.walk(pezzo):
                if not (isinstance(chiamata, ast.Call) and getattr(chiamata.func, "id", "") == "_" and chiamata.args and isinstance(chiamata.args[0], ast.Constant)):
                    continue
                lettera = re.search(r"(?<!&)&(\w)", str(chiamata.args[0].value))
                if lettera:
                    dove = "SetOKCancelLabels" if id(chiamata) in dei_dialoghi else chi
                    trovate.setdefault((nome, dove), set()).add(f"Alt+{lettera.group(1).upper()}")
    return trovate


def test_le_lettere_con_alt():
    trovate = _lettere_nel_codice()
    # Una finestra nuova con una lettera sottolineata va aggiunta qui sopra, con la sua tabella nel manuale.
    assert set(trovate) == set(LETTERE)
    mancano = {}
    for dove, lettere in trovate.items():
        tabelle = LETTERE[dove]
        if tabelle is not None:
            mancano[dove] = lettere - _nel_manuale(*([tabelle] if isinstance(tabelle, str) else tabelle))
    assert not any(mancano.values()), mancano


def test_l_invio_sulla_lista_dei_plugin():
    """Il dialogo si tiene l'Invio di un elenco: lo passa _gancio, come nella finestra dell'oggetto."""
    lista, arrivati = object(), []
    finta = type("Finta", (), {"lista": lista, "tasto_lista": lambda _io, evento: arrivati.append(evento.GetKeyCode())})()

    class Evento:
        def __init__(self, codice, chi):
            self.codice, self.chi, self.passato = codice, chi, False

        def GetKeyCode(self):
            return self.codice

        def GetEventObject(self):
            return self.chi

        def Skip(self):
            self.passato = True
    for codice, chi, preso in ((wx.WXK_RETURN, lista, True), (wx.WXK_DELETE, lista, False), (wx.WXK_RETURN, object(), False)):
        evento = Evento(codice, chi)
        finestre_libreria.FinestraLibreria._gancio(finta, evento)
        assert evento.passato is not preso
    assert arrivati == [wx.WXK_RETURN]
