"""Le patch di VCV Rack 2: leggere e scrivere i file .vcv.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 2.

Un .vcv di Rack 2 è un archivio tar, compresso con zstd, che contiene ./patch.json e a volte
la cartella ./modules con i dati dei moduli. Le patch di Rack 1 erano invece JSON in chiaro, e
Rack 2 le apre ancora: le legge anche questo modulo.

Dalla 2.6.0 si leggono e si scrivono anche i file dei moduli, come i campioni e le wavetable: stanno
in ./modules/ID/nome, con l'id del modulo nella patch. Qui sono dizionari: per id, il nome del file,
con la barra dritta se sta in una sottocartella, e il suo contenuto. I nomi vengono da un file di
chiunque e diventano percorsi sul disco: si accettano solo quelli semplici. Il resto dell'archivio,
come i file ._ dei Mac e gli avanzi degli editor, non è della patch.
"""

import io
import json
import re
import tarfile

from compression import zstd

from lingua import _

# Il modulo che porta il ponte: sta in ogni patch lanciata da SoundClay.
PLUGIN_PONTE = "SoundClay"
MODELLO_PONTE = "Bridge"
# Dalla 2.14.0, issue 15: l'altro modulo del plugin, l'audio di un programma di Windows. È un modulo come
# gli altri: sta nella libreria, nella griglia e nelle patch.
SORGENTE_APP = (PLUGIN_PONTE, "SorgenteApp")
# Dalla 2.21.0, issue 17: una playlist di file audio.
PLAYER = (PLUGIN_PONTE, "Player")
# Nell'ordine in cui stanno in cima alla libreria dei moduli.
MODULI_DI_SOUNDCLAY = (SORGENTE_APP, PLAYER)
# L'id del ponte in Rack. Dalla 2.5.1 i moduli dei preset tengono il loro, e tante patch hanno id
# piccoli, da uno in su: il ponte prende il più alto di quelli di Rack, che ne usa 53 bit.
ID_DEL_PONTE = 2**53 - 1


# Un pezzo di percorso che Windows non accetta, o che non è un nome: caratteri vietati, il punto o lo
# spazio in fondo, che comprende . e .., i nomi dei dispositivi, i file ._ dei Mac.
_NOME_SCOMODO = re.compile(r'[<>:"/\\|?*\x00-\x1f]|[. ]$|^\._|^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\.|$)', re.IGNORECASE)
_FILE_DI_UN_MODULO = re.compile(r"(?:\./)?modules/([0-9]{1,19})/(.+)")


def nome_di_un_file(nome):
    """Vero se nome, con le barre dritte, può stare nella cartella di un modulo senza uscirne."""
    return all(pezzo and not _NOME_SCOMODO.search(pezzo) for pezzo in nome.split("/"))


def leggi_tutto(percorso):
    """La patch e i file dei suoi moduli: (patch, {id: {nome: contenuto}})."""
    with open(percorso, "rb") as f:
        dati = f.read()
    if dati.lstrip()[:1] == b"{":
        return json.loads(dati), {}
    grezzo = zstd.decompress(dati)
    with tarfile.open(fileobj=io.BytesIO(grezzo)) as tar:
        membri = tar.getmembers()
        membro = next((m for m in membri if m.name.rsplit("/", 1)[-1] == "patch.json"), None)
        if membro is None:
            raise ValueError(_("{percorso}: nell'archivio manca patch.json").format(percorso=percorso))
        file = {}
        for voce in membri:
            trovato = _FILE_DI_UN_MODULO.fullmatch(voce.name)
            if trovato and voce.isfile() and nome_di_un_file(trovato[2]):
                file.setdefault(int(trovato[1]), {})[trovato[2]] = tar.extractfile(voce).read()
        return json.load(tar.extractfile(membro)), file


def leggi(percorso):
    """Restituisce il contenuto di patch.json come dizionario."""
    return leggi_tutto(percorso)[0]


def scrivi(percorso, patch, file=None):
    """Scrive una patch come la scrive Rack 2: tar con ./patch.json, compresso con zstd, e dalla
    2.6.0 coi file dei moduli, {id: {nome: contenuto}}."""
    contenuto = json.dumps(patch, indent=1, ensure_ascii=False).encode("utf-8")
    tampone = io.BytesIO()
    # Il formato pax, come Rack: per i nomi corti è uguale a ustar, e ne tiene anche di lunghi.
    with tarfile.open(fileobj=tampone, mode="w", format=tarfile.PAX_FORMAT) as tar:
        cartelle = set()

        def aggiungi_cartella(nome):
            if nome in cartelle:
                return
            cartelle.add(nome)
            cartella = tarfile.TarInfo(nome)
            cartella.type = tarfile.DIRTYPE
            cartella.mode = 0o755
            tar.addfile(cartella)

        def aggiungi_file(nome, dati):
            voce = tarfile.TarInfo(nome)
            voce.size = len(dati)
            voce.mode = 0o644
            tar.addfile(voce, io.BytesIO(dati))
        aggiungi_cartella(".")
        for numero, dei_moduli in sorted((file or {}).items()):
            for nome, dati in sorted(dei_moduli.items()):
                pezzi = f"./modules/{numero}/{nome}".split("/")
                for quanti in range(2, len(pezzi)):
                    aggiungi_cartella("/".join(pezzi[:quanti]))
                aggiungi_file("/".join(pezzi), dati)
        aggiungi_file("./patch.json", contenuto)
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
