"""Le patch di VCV Rack 2: leggere e scrivere i file .vcv.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 2.

Un .vcv di Rack 2 è un archivio tar, compresso con zstd, che contiene ./patch.json e a volte
la cartella ./modules con i dati dei moduli. Le patch di Rack 1 erano invece JSON in chiaro, e
Rack 2 le apre ancora: le legge anche questo modulo.
"""

import io
import json
import tarfile

from compression import zstd

from lingua import _

# Il modulo che porta il ponte: sta in ogni patch lanciata da SoundClay.
PLUGIN_PONTE = "SoundClay"
MODELLO_PONTE = "Bridge"
# L'id del ponte in Rack. Dalla 2.5.1 i moduli dei preset tengono il loro, e tante patch hanno id
# piccoli, da uno in su: il ponte prende il più alto di quelli di Rack, che ne usa 53 bit.
ID_DEL_PONTE = 2**53 - 1


def leggi(percorso):
    """Restituisce il contenuto di patch.json come dizionario."""
    with open(percorso, "rb") as f:
        dati = f.read()
    if dati.lstrip()[:1] == b"{":
        return json.loads(dati)
    grezzo = zstd.decompress(dati)
    with tarfile.open(fileobj=io.BytesIO(grezzo)) as tar:
        membro = next((n for n in tar.getnames() if n.rsplit("/", 1)[-1] == "patch.json"), None)
        if membro is None:
            raise ValueError(_("{percorso}: nell'archivio manca patch.json").format(percorso=percorso))
        return json.load(tar.extractfile(membro))


def scrivi(percorso, patch):
    """Scrive una patch come la scrive Rack 2: tar con ./patch.json, compresso con zstd."""
    contenuto = json.dumps(patch, indent=1, ensure_ascii=False).encode("utf-8")
    tampone = io.BytesIO()
    with tarfile.open(fileobj=tampone, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        cartella = tarfile.TarInfo(".")
        cartella.type = tarfile.DIRTYPE
        cartella.mode = 0o755
        tar.addfile(cartella)
        voce = tarfile.TarInfo("./patch.json")
        voce.size = len(contenuto)
        voce.mode = 0o644
        tar.addfile(voce, io.BytesIO(contenuto))
    with open(percorso, "wb") as f:
        f.write(zstd.compress(tampone.getvalue()))


def patch_col_ponte(versione_rack, versione_ponte):
    """Una patch vuota, col solo modulo del ponte."""
    return {
        "version": versione_rack,
        "modules": [{"id": ID_DEL_PONTE, "plugin": PLUGIN_PONTE, "model": MODELLO_PONTE, "version": versione_ponte, "params": [], "pos": [0, 0]}],
        "cables": [],
    }


def e_il_ponte(modulo):
    """Vero per il modulo del ponte, in una patch letta da file."""
    return modulo.get("plugin") == PLUGIN_PONTE and modulo.get("model") == MODELLO_PONTE
