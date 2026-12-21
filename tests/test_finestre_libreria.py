"""Prove della libreria dei plugin, sul desktop nascosto, senza rete: le funzioni di libreria.py
che parlano col server sono sostituite.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
Nate il 5 dicembre 2026 con la revisione 1."""

import threading
import time

import wx

import finestre_libreria as fl
import libreria


def _aspetta(condizione, attesa=5.0):
    """Fa girare gli eventi di wx finché la condizione è vera, o scade l'attesa."""
    fine = time.monotonic() + attesa
    while not condizione() and time.monotonic() < fine:
        wx.SafeYield()
        time.sleep(0.01)
    return condizione()


def test_nel_filo_riporta_ogni_errore(app_wx):
    """Rilievo M1: un errore qualunque del lavoro arriva ad alla_fine, non uccide il filo in silenzio."""
    arrivi = []

    def col_disco_rotto():
        raise PermissionError("accesso negato")

    def con_risposta_strana():
        return [].chiave

    def errore_della_libreria():
        raise libreria.ErroreLibreria("il server dice di no")
    for lavoro in (col_disco_rotto, con_risposta_strana, errore_della_libreria, lambda: 7):
        fl._nel_filo(lavoro, lambda risultato, errore: arrivi.append((risultato, errore)))
        assert _aspetta(lambda: bool(arrivi))
        risultato, errore = arrivi.pop()
        if lavoro is col_disco_rotto:
            assert risultato is None and str(errore) == "PermissionError: accesso negato"
        elif lavoro is con_risposta_strana:
            assert risultato is None and str(errore).startswith("AttributeError")
        elif lavoro is errore_della_libreria:
            assert risultato is None and isinstance(errore, libreria.ErroreLibreria)
        else:
            assert (risultato, errore) == (7, None)


def test_chiudere_durante_lo_scaricamento_aspetta_il_filo(app_wx, monkeypatch, tmp_path):
    """Rilievo M4: chiudendo a scaricamento in corso la finestra si chiude solo quando il filo ha
    finito, e il plugin già installato conta: cambiati è vero."""
    in_corso, avvisi = threading.Event(), []
    monkeypatch.setattr(libreria, "carica_token", lambda percorso: "gettone")
    monkeypatch.setattr(libreria, "manifesti", lambda *a, **o: {})
    monkeypatch.setattr(libreria, "utente", lambda token: {})
    monkeypatch.setattr(libreria, "nome_utente", lambda dati: "Prova")
    monkeypatch.setattr(libreria, "posseduti", lambda token: None)
    monkeypatch.setattr(fl, "_avviso", lambda genitore, testo, *a, **o: avvisi.append(testo) or wx.YES)

    def installa(token, slug, versione, cartella, avanzamento=None, fermata=None):
        if slug == "Primo":
            (tmp_path / "Primo").mkdir()
            return str(tmp_path / "Primo")
        in_corso.set()
        assert fermata.wait(5)
        raise libreria.ErroreLibreria("fermato")
    monkeypatch.setattr(libreria, "installa", installa)
    finestra = fl.FinestraLibreria(None, cartella=str(tmp_path), segreti=str(tmp_path / "segreti.json"))
    try:
        voci = [libreria.Voce(slug, slug, "", "", "", "2.0.0", "", False, True, libreria.DA_SCARICARE) for slug in ("Primo", "Secondo")]
        finestra._lavora(voci)
        assert _aspetta(in_corso.is_set)
        finestra.Close()
        # La domanda è arrivata, il filo lavora ancora: la finestra è viva e aspetta.
        assert avvisi == ["C'è uno scaricamento in corso. Fermarlo e chiudere?"]
        assert finestra and finestra._chiusura_chiesta
        assert _aspetta(lambda: not finestra)
        assert finestra.cambiati
        # Nessun resoconto modale per chi ha chiesto di chiudere.
        assert len(avvisi) == 1
    finally:
        if finestra:
            finestra.Destroy()


def _libreria_finta(monkeypatch, avvisi, risposta=wx.YES):
    """La libreria senza rete: un account collegato, il catalogo vuoto, gli avvisi raccolti."""
    monkeypatch.setattr(libreria, "carica_token", lambda percorso: "gettone")
    monkeypatch.setattr(libreria, "manifesti", lambda *a, **o: {})
    monkeypatch.setattr(libreria, "utente", lambda token: {})
    monkeypatch.setattr(libreria, "nome_utente", lambda dati: "Prova")
    monkeypatch.setattr(libreria, "posseduti", lambda token: None)
    monkeypatch.setattr(fl, "_avviso", lambda genitore, testo, *a, **o: avvisi.append(testo) or risposta)


def _voce(slug, stato=libreria.DA_SCARICARE, installata=""):
    return libreria.Voce(slug, slug, "", "", "", "2.0.0", installata, False, True, stato)


def test_catalogo_che_non_si_legge(app_wx, monkeypatch, tmp_path):
    """Rilievo M14: senza rete la finestra lo dice e resta usabile."""
    _libreria_finta(monkeypatch, [])

    def senza_rete(*a, **o):
        raise libreria.ErroreLibreria("rete assente")
    monkeypatch.setattr(libreria, "manifesti", senza_rete)
    finestra = fl.FinestraLibreria(None, cartella=str(tmp_path), segreti=str(tmp_path / "segreti.json"))
    try:
        assert _aspetta(lambda: finestra.lista.GetString(0) == "Catalogo non disponibile")
        assert finestra.testo_lavoro.GetValue() == "Catalogo non letto: rete assente"
    finally:
        finestra.Destroy()


def test_resoconto_con_un_plugin_riuscito_e_uno_no(app_wx, monkeypatch, tmp_path):
    avvisi = []
    _libreria_finta(monkeypatch, avvisi)

    def installa(token, slug, versione, cartella, avanzamento=None, fermata=None):
        if slug == "Rotto":
            raise PermissionError("disco protetto")
        (tmp_path / slug).mkdir()
        (tmp_path / slug / "plugin.dll").write_bytes(b"x" * 2048)
        avanzamento(1024, 2048)
    monkeypatch.setattr(libreria, "installa", installa)
    finestra = fl.FinestraLibreria(None, cartella=str(tmp_path), segreti=str(tmp_path / "segreti.json"))
    try:
        finestra._lavora([_voce("Buono"), _voce("Rotto")])
        assert _aspetta(lambda: bool(avvisi))
        righe = avvisi[0].split("\n")
        assert righe[0].startswith("1 plugin installato, ")
        assert righe[1:] == ["1 non riuscito:", "Rotto: disco protetto"]
        assert finestra.cambiati and finestra.fermata is None and finestra.barra.GetValue() == 0
    finally:
        finestra.Destroy()


def test_rimuovere_un_plugin(app_wx, monkeypatch, tmp_path):
    avvisi = []
    _libreria_finta(monkeypatch, avvisi)
    esiti = iter([False, libreria.ErroreLibreria("il ponte di SoundClay non si rimuove dal gestore"), True])

    def rimuovi(slug, cartella, finestra=None):
        esito = next(esiti)
        if isinstance(esito, Exception):
            raise esito
        return esito
    monkeypatch.setattr(libreria, "rimuovi", rimuovi)
    finestra = fl.FinestraLibreria(None, cartella=str(tmp_path), segreti=str(tmp_path / "segreti.json"))
    try:
        assert _aspetta(lambda: finestra.testo_lavoro.GetValue() == "Pronto.")

        def scegli():
            finestra.visibili = [_voce("Vecchio", libreria.INSTALLATO, installata="2.0.0")]
            finestra.lista.Set(["Vecchio"])
            finestra.lista.SetSelection(0)
        # Non va nel cestino; poi la libreria rifiuta; poi riesce.
        scegli()
        finestra.rimuovi_scelto()
        assert avvisi[-1] == "Vecchio non è andato nel cestino: forse Rack è aperto." and not finestra.cambiati
        scegli()
        finestra.rimuovi_scelto()
        assert avvisi[-1] == "il ponte di SoundClay non si rimuove dal gestore" and not finestra.cambiati
        scegli()
        finestra.rimuovi_scelto()
        assert finestra.cambiati and finestra.testo_lavoro.GetValue() == "Vecchio è nel cestino."
        # Ogni volta la domanda è stata fatta prima.
        assert avvisi.count("Mandare Vecchio nel cestino? Le patch che lo usano non lo troveranno più.") == 3
    finally:
        finestra.Destroy()


def test_installare_i_plugin_di_una_patch(app_wx, monkeypatch, tmp_path):
    """Dalla 1.27.0, issue 9: aperta coi plugin mancanti di una patch, la libreria installa da sola
    quelli che si possono installare, appena letto il catalogo."""
    avvisi, iscritti, installati = [], [], []
    _libreria_finta(monkeypatch, avvisi)
    monkeypatch.setattr(libreria, "manifesti", lambda *a, **o: {
        "Libero": {"name": "Libero", "version": "2.0.0", "arches": ["win-x64"]},
        "Altro": {"name": "Altro", "version": "2.0.0", "arches": ["win-x64"]},
        "Caro": {"name": "Caro", "version": "2.0.0", "arches": ["win-x64"], "premium": True}})
    monkeypatch.setattr(libreria, "iscrivi", lambda token, slug: iscritti.append(slug))

    def installa(token, slug, versione, cartella, avanzamento=None, fermata=None):
        installati.append(slug)
        (tmp_path / slug).mkdir()
    monkeypatch.setattr(libreria, "installa", installa)
    finestra = fl.FinestraLibreria(None, cartella=str(tmp_path), segreti=str(tmp_path / "segreti.json"), installa=["Libero", "Caro"])
    try:
        assert _aspetta(lambda: bool(avvisi))
        assert installati == ["Libero"] and iscritti == ["Libero"] and finestra.cambiati
        assert avvisi[0].startswith("1 plugin installato, ")
    finally:
        finestra.Destroy()
