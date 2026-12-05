"""Prove della libreria dei plugin, sul desktop nascosto, senza rete: le funzioni di libreria.py
che parlano col server sono sostituite.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
Nate il 5 dicembre 2026 con la revisione 1."""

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
