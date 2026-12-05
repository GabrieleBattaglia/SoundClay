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
