"""Le cartelle e i file di SoundClay, calcolati a ogni chiamata.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 3.

Il programma tiene le sue impostazioni accanto a sé, in settings, come Orologic. I dati di
Rack per SoundClay stanno invece in %LOCALAPPDATA%\\SoundClay: la cartella utente di Rack, con
i plugin, e i nomi dati da Gabriele. La cartella del Rack normale, %LOCALAPPDATA%\\Rack2, si
legge soltanto: SoundClay non la modifica mai.
"""

import os


def cartella_programma():
    """La cartella del programma, da sorgente o compilato."""
    from GBUtils import cartella_applicazione
    return cartella_applicazione()


def percorso_risorsa(nome):
    """Un file o una cartella che viaggia col programma, come locales."""
    from GBUtils import percorso_risorsa as risorsa
    return risorsa(nome)


def cartella_esempi():
    """I preset d'esempio, che viaggiano col programma."""
    return percorso_risorsa("examples")


def cartella_componente_nvda():
    """Il componente di NVDA per SoundClay, che viaggia col programma."""
    return percorso_risorsa("nvda_addon")


def ponte_compilato():
    """Il plugin del ponte compilato, la cartella da copiare fra i plugin di Rack: da sorgente in
    bridge\\dist, nel pacchetto fra le risorse, dove lo mette lo spec."""
    return percorso_risorsa(os.path.join("bridge", "dist", "SoundClay"))


def file_segreti():
    """Il token di VCV: un file escluso da git, con le sue copie."""
    return os.path.join(cartella_programma(), "settings", "secrets.json")


def _dati_locali():
    return os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")


def cartella_soundclay():
    """I dati di SoundClay che non stanno nel programma."""
    return os.path.join(_dati_locali(), "SoundClay")


def cartella_rack():
    """La cartella utente di Rack per SoundClay, passata a Rack con -u."""
    return os.path.join(cartella_soundclay(), "Rack2")


def cartella_plugin():
    """Dove Rack cerca i plugin della cartella utente di SoundClay."""
    return os.path.join(cartella_rack(), "plugins-win-x64")


def file_cache_nomi():
    """La cache dei nomi di parametri e prese, scritta da cache_nomi."""
    from cache_nomi import NOME_FILE
    return os.path.join(cartella_rack(), NOME_FILE)


def file_nomi_personali():
    """I nomi dati da Gabriele con F2 a parametri e prese."""
    return os.path.join(cartella_soundclay(), "nomi_personali.json")


def cartella_documenti():
    """I Documenti dell'utente, anche quando Windows li ha spostati, per esempio in OneDrive."""
    try:
        import ctypes
        import uuid
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]
        codice = uuid.UUID("FDD39AD0-238F-46AF-ADB4-6C85480369C7")  # FOLDERID_Documents
        guid = GUID(codice.fields[0], codice.fields[1], codice.fields[2], (ctypes.c_ubyte * 8)(*codice.bytes[8:]))
        risultato = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(risultato)) == 0:
            cartella = risultato.value
            ctypes.windll.ole32.CoTaskMemFree(risultato)
            if cartella:
                return cartella
    except (AttributeError, OSError):
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def cartella_preset():
    """La cartella dei preset di Gabriele, con le sue tre sottocartelle: lo spiega preset.py."""
    from preset import CARTELLA
    return os.path.join(cartella_documenti(), CARTELLA)


# Le registrazioni del VCV Recorder, nei Documenti: la cartella e il file di partenza.
CARTELLA_REGISTRAZIONI = "My SoundClay Recordings"
FILE_REGISTRAZIONE = "Registrazione.wav"


def file_registrazione():
    """Il file con cui nasce un Recorder: il Recorder vi aggiunge -001, -002 se c'è già."""
    return os.path.join(cartella_documenti(), CARTELLA_REGISTRAZIONI, FILE_REGISTRAZIONE)


def file_impostazioni():
    """Le scelte di SoundClay che valgono per ogni preset, come la tastiera MIDI vera."""
    return os.path.join(cartella_soundclay(), "impostazioni.json")


def file_sessione():
    """Il preset in corso alla chiusura, da riaprire all'avvio."""
    return os.path.join(cartella_soundclay(), "sessione.json")


def cartella_rack_normale():
    """La cartella utente del Rack di tutti i giorni: solo in lettura."""
    return os.path.join(_dati_locali(), "Rack2")
