"""Prove dell'istanza unica: come SoundClay si presenta, con IstanzaUnica di GBUtils, e l'accordo con l'installatore.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
Nate il 5 dicembre 2026 con la revisione 1; dalla 1.4.2, issue 2, provano soundclay.presentati al
posto di istanza.py, che non c'è più."""

import ctypes
import os
import time
from ctypes import wintypes

from GBUtils import IstanzaUnica

import soundclay


def _aspetta(condizione, secondi=3.0):
    fine = time.monotonic() + secondi
    while time.monotonic() < fine:
        if condizione():
            return True
        time.sleep(0.02)
    return bool(condizione())


def test_la_seconda_copia_chiama_la_prima(monkeypatch):
    monkeypatch.setenv("SOUNDCLAY_ISTANZA", f"prova-{os.getpid()}")
    prima, seconda = IstanzaUnica(soundclay.NOME), IstanzaUnica(soundclay.NOME)
    assert prima.nome_del_mutex() == f"SoundClay-prova-{os.getpid()}"
    ricevuti = []
    try:
        assert not soundclay.mutex_preso(prima.nome_del_mutex())
        assert soundclay.presentati(prima, ricevuti.append) == "prima"
        assert prima.attiva and soundclay.mutex_preso(prima.nome_del_mutex())
        # Chi arriva dopo chiama la prima e non ascolta.
        assert soundclay.presentati(seconda, ricevuti.append) == "avanti"
        assert not seconda.attiva
        assert _aspetta(lambda: ricevuti == [{"mostra": True}])
    finally:
        prima.ferma()
        seconda.ferma()
    # Chiusa la prima, il posto torna libero.
    assert not soundclay.mutex_preso(prima.nome_del_mutex())
    terza = IstanzaUnica(soundclay.NOME)
    try:
        assert soundclay.presentati(terza, ricevuti.append) == "prima"
    finally:
        terza.ferma()


def test_una_prima_copia_che_non_ascolta(monkeypatch):
    """Un SoundClay prima della 1.4.2 tiene il mutex ma non ascolta: la copia nuova non parte."""
    monkeypatch.setenv("SOUNDCLAY_ISTANZA", f"muta-{os.getpid()}")
    unica = IstanzaUnica(soundclay.NOME)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    vecchia = kernel32.CreateMutexW(None, False, unica.nome_del_mutex())
    try:
        assert soundclay.presentati(unica, lambda _messaggio: None) == "muta"
        assert not unica.attiva
    finally:
        kernel32.CloseHandle(vecchia)
        unica.ferma()


def test_il_nome_e_quello_dell_installatore(monkeypatch):
    monkeypatch.delenv("SOUNDCLAY_ISTANZA", raising=False)
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(radice, "SoundClay.iss"), encoding="utf-8") as file:
        righe = file.read().splitlines()
    unica = IstanzaUnica(soundclay.NOME)
    assert unica.variabile_di_prova == "SOUNDCLAY_ISTANZA"
    assert [riga for riga in righe if riga.startswith("AppMutex=")] == [f"AppMutex={unica.nome_del_mutex()}"]


def test_la_finestra_viene_avanti():
    class Finta:
        avanti = 0

        def porta_in_primo_piano(self):
            self.avanti += 1
    finestra = Finta()
    # Prima che la finestra ci sia, la chiamata non fa niente.
    soundclay._vieni_avanti({})
    soundclay._vieni_avanti({"finestra": finestra})
    assert finestra.avanti == 1
