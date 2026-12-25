"""Il prototipo della issue 15: registra in un WAV l'audio di un solo programma di Windows.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 25 dicembre 2026, prima di scrivere l'oggetto Sorgente app della 2.14.0, per rispondere alle
domande della issue. NVDA si cattura bene, con IBM TTS. Silenziando il programma nel mixer di Windows tace
anche la copia, che segue pure il suo volume. La copia arriva circa 46 ms dopo l'originale. SoundClay non
lo usa.

La strada è quella documentata da Microsoft dalla build 20348 di Windows: ActivateAudioInterfaceAsync
sul dispositivo finto VAD\\Process_Loopback, coi parametri che dicono il processo e se prendere anche i
suoi figli. Dà un IAudioClient come quello di una scheda, da cui si leggono i campioni. È una copia: il
programma continua a sentirsi come prima. Tutto con ctypes, senza librerie da installare.

Uso: python strumenti/prova_cattura_app.py PROGRAMMA SECONDI FILE.wav, per esempio
python strumenti/prova_cattura_app.py nvda.exe 10 nvda.wav; al posto del nome va bene il numero del processo.
"""

import ctypes
import os
import subprocess
import sys
import threading
import time
import wave
from array import array
from ctypes import wintypes

FREQUENZA = 48000
CANALI = 2
_BUFFER = 200_000  # 20 ms, in unità di 100 ns
_PROCESSO_COI_FIGLI = 0
_CATTURA_DI_PROCESSO = 1
_VT_BLOB = 65
_LOOPBACK, _A_EVENTI, _CONVERTI = 0x00020000, 0x00040000, 0x80000000
_SILENZIO = 2
_E_NOINTERFACE = -2147467262
HRESULT = ctypes.c_long


class GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    @classmethod
    def da(cls, testo):
        import uuid
        return cls.from_buffer_copy(uuid.UUID(testo).bytes_le)


IID_IUNKNOWN = GUID.da("00000000-0000-0000-C000-000000000046")
IID_AGILE = GUID.da("94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90")
IID_COMPLETAMENTO = GUID.da("41D949AB-9862-444A-80F6-C261334DA5EB")
IID_CLIENTE = GUID.da("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2")
IID_CATTURA = GUID.da("C8ADBD64-E71E-48A0-A4DE-185C395CD317")


class _Parametri(ctypes.Structure):
    """AUDIOCLIENT_ACTIVATION_PARAMS, col ramo della cattura di un processo."""
    _fields_ = [("tipo", ctypes.c_int), ("processo", wintypes.DWORD), ("modo", ctypes.c_int)]


class _Variante(ctypes.Structure):
    """PROPVARIANT con un blob dentro."""
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("misura", ctypes.c_ulong), ("dati", ctypes.c_void_p)]


class _Formato(ctypes.Structure):
    """WAVEFORMATEX."""
    _pack_ = 1
    _layout_ = "ms"
    _fields_ = [("tipo", ctypes.c_ushort), ("canali", ctypes.c_ushort), ("frequenza", ctypes.c_ulong), ("byte_al_secondo", ctypes.c_ulong),
                ("blocco", ctypes.c_ushort), ("bit", ctypes.c_ushort), ("altro", ctypes.c_ushort)]


def _uguali(a, b):
    return ctypes.string_at(a, 16) == bytes(b)


def _metodo(oggetto, indice, *tipi):
    """Il metodo numero indice della tabella di un oggetto COM, che alza OSError se non riesce."""
    tabella = ctypes.cast(oggetto, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    funzione = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, *tipi)(tabella[indice])

    def chiama(*argomenti):
        esito = funzione(oggetto, *argomenti)
        if esito < 0:
            raise ctypes.WinError(esito)
        return esito
    return chiama


class _Completamento:
    """IActivateAudioInterfaceCompletionHandler, agile come lo vuole Windows: il risultato arriva in un
    filo suo."""

    def __init__(self):
        self.pronto = threading.Event()
        qi = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
        conta = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)
        fatto = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.c_void_p)

        class Tabella(ctypes.Structure):
            _fields_ = [("qi", qi), ("aggiungi", conta), ("lascia", conta), ("fatto", fatto)]

        def interroga(io, iid, esce):
            if any(_uguali(iid, noto) for noto in (IID_IUNKNOWN, IID_AGILE, IID_COMPLETAMENTO)):
                esce[0] = io
                return 0
            esce[0] = None
            return _E_NOINTERFACE

        def completato(_io, _operazione):
            self.pronto.set()
            return 0
        # Vive quanto l'oggetto Python: il conto dei riferimenti non serve.
        self._tabella = Tabella(qi(interroga), conta(lambda _io: 2), conta(lambda _io: 1), fatto(completato))
        self._oggetto = ctypes.pointer(ctypes.pointer(self._tabella))
        self.puntatore = ctypes.cast(self._oggetto, ctypes.c_void_p)


def _attiva(processo):
    """L'IAudioClient che dà l'audio del processo e dei suoi figli."""
    parametri = _Parametri(_CATTURA_DI_PROCESSO, processo, _PROCESSO_COI_FIGLI)
    variante = _Variante(vt=_VT_BLOB, misura=ctypes.sizeof(parametri), dati=ctypes.cast(ctypes.pointer(parametri), ctypes.c_void_p))
    completamento, operazione = _Completamento(), ctypes.c_void_p()
    attiva = ctypes.WinDLL("Mmdevapi").ActivateAudioInterfaceAsync
    attiva.restype = HRESULT
    attiva.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    esito = attiva("VAD\\Process_Loopback", ctypes.byref(IID_CLIENTE), ctypes.byref(variante), completamento.puntatore, ctypes.byref(operazione))
    if esito < 0:
        raise ctypes.WinError(esito)
    if not completamento.pronto.wait(5):
        raise TimeoutError("Windows non ha risposto all'attivazione")
    riuscita, cliente = HRESULT(), ctypes.c_void_p()
    _metodo(operazione, 3, ctypes.POINTER(HRESULT), ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(riuscita), ctypes.byref(cliente))
    if riuscita.value < 0:
        raise ctypes.WinError(riuscita.value)
    return cliente


def cattura(processo, secondi, a_ogni_blocco=None):
    """I campioni del processo, 16 bit stereo a FREQUENZA, in un array. a_ogni_blocco, se c'è, riceve
    per ogni blocco l'istante in cui è arrivato, quello che Windows gli dà, e i campioni."""
    ole = ctypes.WinDLL("ole32")
    ole.CoInitializeEx(None, 0)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateEventW.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    cliente = _attiva(processo)
    formato = _Formato(1, CANALI, FREQUENZA, FREQUENZA * CANALI * 2, CANALI * 2, 16, 0)
    _metodo(cliente, 3, ctypes.c_int, wintypes.DWORD, ctypes.c_longlong, ctypes.c_longlong, ctypes.c_void_p, ctypes.c_void_p)(
        0, _LOOPBACK | _A_EVENTI | _CONVERTI, _BUFFER, 0, ctypes.byref(formato), None)
    evento = kernel.CreateEventW(None, False, False, None)
    _metodo(cliente, 13, wintypes.HANDLE)(evento)
    lettore = ctypes.c_void_p()
    _metodo(cliente, 14, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(IID_CATTURA), ctypes.byref(lettore))
    prendi = _metodo(lettore, 3, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(wintypes.DWORD),
                     ctypes.POINTER(ctypes.c_ulonglong), ctypes.POINTER(ctypes.c_ulonglong))
    rendi, prossimo = _metodo(lettore, 4, ctypes.c_uint), _metodo(lettore, 5, ctypes.POINTER(ctypes.c_uint))
    campioni, dati, quanti = array("h"), ctypes.c_void_p(), ctypes.c_uint()
    segni, posizione, istante = wintypes.DWORD(), ctypes.c_ulonglong(), ctypes.c_ulonglong()
    _metodo(cliente, 10)()
    fine = time.perf_counter() + secondi
    try:
        while time.perf_counter() < fine:
            kernel.WaitForSingleObject(evento, 100)
            prossimo(ctypes.byref(quanti))
            while quanti.value:
                prendi(ctypes.byref(dati), ctypes.byref(quanti), ctypes.byref(segni), ctypes.byref(posizione), ctypes.byref(istante))
                byte = quanti.value * CANALI * 2
                blocco = array("h", bytes(byte) if segni.value & _SILENZIO else ctypes.string_at(dati, byte))
                rendi(quanti.value)
                campioni.extend(blocco)
                if a_ogni_blocco is not None:
                    a_ogni_blocco(time.perf_counter(), istante.value / 1e7, blocco)
                prossimo(ctypes.byref(quanti))
    finally:
        _metodo(cliente, 11)()
        for oggetto in (lettore, cliente):
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(
                ctypes.cast(oggetto, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents[2])(oggetto)
        kernel.CloseHandle(evento)
    return campioni


def processo_di(nome):
    """Il numero del processo: quello scritto, o il primo con quel nome."""
    if nome.isdigit():
        return int(nome)
    elenco = subprocess.run(["tasklist", "/fo", "csv", "/nh", "/fi", f"imagename eq {nome}"],  # noqa: S603, S607 - tasklist di Windows
                            capture_output=True, text=True, check=False).stdout
    for riga in elenco.splitlines():
        pezzi = riga.strip('"').split('","')
        if len(pezzi) > 1 and pezzi[0].casefold() == nome.casefold():
            return int(pezzi[1])
    raise LookupError(f"{nome} non è in esecuzione")


def main():
    if len(sys.argv) != 4:
        sys.exit("Uso: python strumenti/prova_cattura_app.py PROGRAMMA SECONDI FILE.wav")
    nome, secondi, percorso = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    processo = processo_di(nome)
    print(f"Registro {nome}, processo {processo}, per {secondi:g} secondi.")
    campioni = cattura(processo, secondi)
    with wave.open(percorso, "wb") as file:
        file.setnchannels(CANALI)
        file.setsampwidth(2)
        file.setframerate(FREQUENZA)
        file.writeframes(campioni.tobytes())
    picco = max((abs(c) for c in campioni), default=0) / 32768
    print(f"Scritto {os.path.abspath(percorso)}: {len(campioni) / CANALI / FREQUENZA:.2f} secondi, picco {picco:.3f}.")
    if not picco:
        print("Solo silenzio: il programma in questi secondi non ha suonato, o Windows non ne dà l'audio.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, LookupError, ValueError) as problema:
        sys.exit(f"Non riuscito: {problema}")
