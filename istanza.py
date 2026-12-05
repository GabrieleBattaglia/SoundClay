"""SoundClay, l'istanza unica: la seconda copia porta la prima in primo piano e si chiude.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
Nasce il 5 dicembre 2026 con la revisione 1 del codice, rilievo M3.

Due copie aperte insieme si contenderebbero Rack, perché la seconda troverebbe quello della prima
e direbbe che c'è già un VCV Rack aperto, e scriverebbero lo stesso preset e la stessa sessione,
così che una cancellerebbe il lavoro dell'altra. La prima copia tiene un mutex con nome, lo stesso
che l'installatore di Inno Setup cerca con AppMutex di SoundClay.iss per sapere se il programma è
aperto. La seconda lo trova, cerca la finestra della prima dal titolo, la porta in primo piano e
si chiude. La variabile d'ambiente SOUNDCLAY_ISTANZA cambia il nome del mutex, per le prove: così
non incontrano il SoundClay che magari è aperto.
"""

import ctypes
import os
import re
from ctypes import wintypes

NOME = "SoundClay"
# La variabile d'ambiente delle prove, che dà al mutex un nome tutto suo.
VARIABILE_DI_PROVA = "SOUNDCLAY_ISTANZA"
# Il titolo della finestra principale: SoundClay, la versione, i due punti e il nome del preset.
TITOLO = re.compile(r"^SoundClay \d+\.\d+\.\d+: ")
_GIA_ESISTE = 183
_RIPRISTINA = 9
# La maniglia del mutex, tenuta finché il processo vive: chiusa, il mutex sparirebbe.
_mutex = None


def nome_del_mutex():
    """Il mutex di SoundClay aperto: lo stesso nome di AppMutex in SoundClay.iss; con
    SOUNDCLAY_ISTANZA, uno di prova."""
    proprio = os.environ.get(VARIABILE_DI_PROVA)
    return f"{NOME}-{proprio}" if proprio else NOME


def prendi():
    """Prende il mutex. Vero se questa è la prima copia; falso se ce n'è già una, o se questa
    l'ha già preso. Se Windows non dà il mutex si va avanti come prima copia: meglio due copie
    che nessuna."""
    global _mutex
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    maniglia = kernel32.CreateMutexW(None, False, nome_del_mutex())
    if not maniglia:
        return True
    if ctypes.get_last_error() == _GIA_ESISTE:
        kernel32.CloseHandle(maniglia)
        return False
    _mutex = maniglia
    return True


def lascia():
    """Lascia il mutex preso da prendi: serve alle prove, il programma lo tiene fino all'uscita."""
    global _mutex
    if _mutex:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle(_mutex)
        _mutex = None


def finestra_della_prima():
    """La maniglia della finestra principale di un altro SoundClay, cercata dal titolo, o None."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    trovate = []
    proprio = os.getpid()
    tipo = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def guarda(finestra, _dato):
        if not user32.IsWindowVisible(finestra):
            return True
        lunghezza = user32.GetWindowTextLengthW(finestra)
        if not lunghezza:
            return True
        testo = ctypes.create_unicode_buffer(lunghezza + 1)
        user32.GetWindowTextW(finestra, testo, lunghezza + 1)
        processo = wintypes.DWORD()
        user32.GetWindowThreadProcessId(finestra, ctypes.byref(processo))
        if processo.value != proprio and TITOLO.match(testo.value):
            trovate.append(finestra)
            return False
        return True
    user32.EnumWindows.argtypes = [tipo, wintypes.LPARAM]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.EnumWindows(tipo(guarda), 0)
    return trovate[0] if trovate else None


def porta_avanti_la_prima():
    """Porta in primo piano la finestra della prima copia, togliendola dall'icona se serve. Vero
    se l'ha trovata."""
    finestra = finestra_della_prima()
    if finestra is None:
        return False
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    if user32.IsIconic(finestra):
        user32.ShowWindow(finestra, _RIPRISTINA)
    user32.SetForegroundWindow(finestra)
    return True
