"""File JSON scritti in modo sicuro, e messi da parte quando sono guasti.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 3.

Un file guasto non si copre col primo salvataggio: va da parte con la data nel nome, perché
dentro può esserci il lavoro di Gabriele, come i nomi dati con F2. La scrittura passa per un
file temporaneo nella stessa cartella, poi lo scambio: scrivi_sicuro è, dalla 1.0.29, la sola
scrittura sicura del programma, usata anche dalla cache dei nomi e dai preset.
"""

import datetime
import json
import os
import tempfile
import time


def metti_da_parte(percorso):
    """Rinomina un file guasto in nome.danneggiato-data; restituisce il nuovo nome, o None."""
    data = datetime.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    copia = f"{percorso}.danneggiato-{data}"
    try:
        os.replace(percorso, copia)
    except OSError:
        return None
    return copia


def leggi(percorso):
    """Il contenuto del file, e la copia messa da parte se era guasto.

    Restituisce (dati, copia): dati è None se il file manca o è guasto; copia è il percorso
    della copia guasta, o None. Gli altri errori di lettura passano al chiamante.
    """
    try:
        # utf-8-sig: un file salvato dal Blocco note porta la marca BOM, e non è guasto.
        with open(percorso, encoding="utf-8-sig") as f:
            return json.load(f), None
    except FileNotFoundError:
        return None, None
    except ValueError:
        return None, metti_da_parte(percorso)


# Windows nega per un momento lo spostamento di un file o di una cartella appena scritti, finché
# l'antivirus li sta leggendo: si riprova per un paio di secondi prima di arrendersi.
TENTATIVI_DI_SPOSTAMENTO = 10
PAUSA_FRA_I_TENTATIVI = 0.2


def sposta(da, a):
    """os.replace, che davanti a un accesso negato riprova: di solito è l'antivirus, e passa."""
    for tentativo in range(TENTATIVI_DI_SPOSTAMENTO):
        try:
            os.replace(da, a)
            return
        except PermissionError:
            if tentativo == TENTATIVI_DI_SPOSTAMENTO - 1:
                raise
            time.sleep(PAUSA_FRA_I_TENTATIVI)


def scrivi_sicuro(percorso, scrivi_in):
    """La scrittura sicura di ogni file di SoundClay, anche non JSON: scrivi_in(temporaneo) scrive
    un file temporaneo nella stessa cartella, e poi c'è lo scambio. Se qualcosa va storto il file
    di prima resta com'era, e il temporaneo sparisce."""
    cartella = os.path.dirname(os.path.abspath(percorso))
    os.makedirs(cartella, exist_ok=True)
    descrittore, temporaneo = tempfile.mkstemp(prefix=os.path.basename(percorso) + ".", suffix=".tmp", dir=cartella)
    os.close(descrittore)
    try:
        scrivi_in(temporaneo)
        sposta(temporaneo, percorso)
    except BaseException:
        if os.path.exists(temporaneo):
            os.remove(temporaneo)
        raise


def scrivi(percorso, dati):
    """Scrittura sicura di un file JSON."""
    def in_json(temporaneo):
        with open(temporaneo, "w", encoding="utf-8") as f:
            json.dump(dati, f, ensure_ascii=False, indent=1)
    scrivi_sicuro(percorso, in_json)
