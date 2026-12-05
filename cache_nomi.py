"""La cache dei nomi: parametri e prese di tutti i moduli installati.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 2.

Nelle patch le manopole sono solo numeri. Nomi, intervalli, unità, interruttori e descrizioni
li conosce Rack quando crea il modulo: il ponte crea per un istante ogni modulo installato, lo
descrive e lo cancella, e la cache lo scrive in un file JSON. La libreria e la finestra
dell'oggetto leggono la cache senza dover chiedere a Rack.

La cache si aggiorna per plugin: un plugin con la stessa versione si tiene com'è, uno nuovo o
cambiato si descrive di nuovo, uno disinstallato sparisce. Si descrive un modulo per richiesta:
se un costruttore fa cadere Rack, si sa quale stava nascendo, lo si scarta con il motivo, si
riavvia Rack e si prosegue.

Forma del file:
    {"versione_cache": 2, "rack": "VCV Rack 2.6.6", "aggiornata": "2026-12-03T22:10:00+01:00",
     "plugin": {slug: {"versione", "nome", "marca", "modelli": {slug: descrizione}}},
     "scartati": [{"plugin", "modello", "motivo"}]}
"""

import datetime
import json
import os

from rack import PonteCaduto

# La 2, dal ponte 2.3.0, sa quali parametri hanno un controllo sul pannello e quali sono pulsanti.
VERSIONE_CACHE = 2
NOME_FILE = "soundclay_nomi.json"
PLUGIN_PROPRIO = "SoundClay"


def vuota():
    return {"versione_cache": VERSIONE_CACHE, "rack": "", "aggiornata": "", "plugin": {}, "scartati": []}


def carica(percorso):
    """La cache su disco, o una vuota se manca, è illeggibile o è di un'altra versione."""
    try:
        with open(percorso, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        return vuota()
    if not isinstance(cache, dict) or cache.get("versione_cache") != VERSIONE_CACHE:
        return vuota()
    return cache


def salva(percorso, cache):
    """Scrittura sicura: prima un file temporaneo, poi lo scambio."""
    temporaneo = percorso + ".tmp"
    with open(temporaneo, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=1)
    os.replace(temporaneo, percorso)


def _modello(risposta):
    """Dalla risposta di descrivi, quello che la cache conserva di un modello."""
    return {chiave: risposta[chiave] for chiave in ("nome", "descrizione", "etichette", "nascosto", "parametri", "ingressi", "uscite")}


def aggiorna(rack, patch, cache, avanzamento=None):
    """Aggiorna la cache coi plugin installati e la restituisce, nuova.

    rack è un oggetto con avvia(patch), che restituisce il ponte, e chiudi(); la patch deve
    contenere il modulo del ponte. avanzamento, se c'è, riceve (fatti, da_fare, plugin, modello)
    dopo ogni modello. Restituisce anche il resoconto: plugin tenuti, descritti, tolti.
    """
    ponte = rack.avvia(patch)
    try:
        nome_rack = ponte.esigi("ping")["rack"]
        catalogo = ponte.esigi("catalogo")["plugin"]
        stesso_rack = cache.get("rack") == nome_rack
        nuova = vuota()
        nuova["rack"] = nome_rack
        resoconto = {"tenuti": [], "descritti": [], "tolti": []}
        da_fare = []
        for p in catalogo:
            if p["slug"] == PLUGIN_PROPRIO:
                continue
            vecchio = cache["plugin"].get(p["slug"])
            if stesso_rack and vecchio and vecchio.get("versione") == p["versione"]:
                nuova["plugin"][p["slug"]] = vecchio
                nuova["scartati"] += [s for s in cache["scartati"] if s["plugin"] == p["slug"]]
                resoconto["tenuti"].append(p["slug"])
                continue
            nuova["plugin"][p["slug"]] = {"versione": p["versione"], "nome": p["nome"], "marca": p["marca"], "modelli": {}}
            resoconto["descritti"].append(p["slug"])
            da_fare += [(p["slug"], m["slug"]) for m in p["modelli"]]
        resoconto["tolti"] = sorted(set(cache["plugin"]) - set(nuova["plugin"]))
        for fatti, (plugin, modello) in enumerate(da_fare, 1):
            # Prima con l'interfaccia del modulo, che dice quali parametri hanno un controllo sul
            # pannello; se Rack cade, di nuovo senza, perché qualche interfaccia non nasce fuori
            # dal motore. Solo se cade anche così il modulo si scarta.
            risposta = None
            for pannello in (True, False):
                try:
                    risposta = ponte.chiedi("descrivi", plugin=plugin, modello=modello, pannello=pannello)
                    break
                except PonteCaduto as problema:
                    caduta = problema
                    rack.chiudi()
                    ponte = rack.avvia(patch)
            if risposta is None:
                nuova["scartati"].append({"plugin": plugin, "modello": modello, "motivo": f"Rack è caduto descrivendolo: {caduta}"})
                continue
            if risposta.get("ok"):
                nuova["plugin"][plugin]["modelli"][modello] = _modello(risposta)
            else:
                nuova["scartati"].append({"plugin": plugin, "modello": modello, "motivo": risposta.get("errore", "")})
            if avanzamento:
                avanzamento(fatti, len(da_fare), plugin, modello)
    finally:
        rack.chiudi()
    nuova["aggiornata"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    return nuova, resoconto


def aggiorna_cartella(cartella, ponte_compilato, da_capo=False, avanzamento=None, versione_rack=None):
    """Il giro completo su una cartella utente di Rack: installa il ponte, aggiorna la cache e
    la salva. Restituisce (nuova, resoconto); RackGiaAperto, PonteCaduto e RuntimeError passano."""
    import patch_vcv
    from rack import Rack, controlla_ponte, installa_ponte, versione_installata, versione_ponte
    versione_rack = versione_rack or versione_installata()
    controlla_ponte(ponte_compilato)
    installa_ponte(cartella, ponte_compilato)
    patch = os.path.join(cartella, "ponte_solo.vcv")
    patch_vcv.scrivi(patch, patch_vcv.patch_col_ponte(versione_rack, versione_ponte(ponte_compilato)))
    percorso = os.path.join(cartella, NOME_FILE)
    cache = vuota() if da_capo else carica(percorso)
    nuova, resoconto = aggiorna(Rack(cartella), patch, cache, avanzamento)
    salva(percorso, nuova)
    return nuova, resoconto


def elenco_moduli(cache):
    """I moduli che si possono posare, in ordine di nome: senza quelli nascosti e senza il ponte.

    Ogni voce è un dizionario con plugin, nome_plugin, modello, nome, descrizione, etichette,
    ingressi e uscite, questi due come nella cache.
    """
    voci = []
    for slug, plugin in cache["plugin"].items():
        if slug == PLUGIN_PROPRIO:
            continue
        for modello, descrizione in plugin["modelli"].items():
            if descrizione.get("nascosto"):
                continue
            voci.append({
                "plugin": slug, "nome_plugin": plugin.get("nome") or slug, "modello": modello,
                "nome": descrizione.get("nome") or modello, "descrizione": descrizione.get("descrizione") or "",
                "etichette": list(descrizione.get("etichette") or []),
                "ingressi": descrizione.get("ingressi") or [], "uscite": descrizione.get("uscite") or [],
            })
    voci.sort(key=lambda v: (v["nome"].casefold(), v["nome_plugin"].casefold()))
    return voci


def cerca_modello(cache, plugin, modello):
    """La descrizione di un modello, o None se la cache non lo conosce."""
    voce = cache["plugin"].get(plugin)
    if not voce:
        return None
    return voce["modelli"].get(modello)
