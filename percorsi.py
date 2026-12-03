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


def ponte_compilato():
    """Il plugin del ponte compilato, la cartella da copiare fra i plugin di Rack."""
    return os.path.join(cartella_programma(), "bridge", "dist", "SoundClay")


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


def cartella_rack_normale():
    """La cartella utente del Rack di tutti i giorni: solo in lettura."""
    return os.path.join(_dati_locali(), "Rack2")
