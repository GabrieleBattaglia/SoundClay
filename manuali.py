"""Il manuale di un modulo: l'indirizzo che il suo sviluppatore ha scritto nel plugin.json.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 2 del piano preso da RackAccess, chiuso con la 1.22.0.

Come fa Rack: vale il manualUrl del modulo, e se manca quello del plugin. I plugin installati
stanno nella cartella plugin del Rack di SoundClay; Core, che è dentro Rack, ha il suo Core.json
accanto a Rack.exe. Il manuale si apre nel browser, che sa andare al capitolo indicato dopo il
cancelletto e, se si vuole, tradurlo: scelta di Gabriele del 10 dicembre 2026.
"""

import json
import os
import webbrowser
from urllib.parse import quote

import percorsi
import rack
from lingua import _


def file_del_plugin(plugin):
    """Il plugin.json del plugin, o None se non si trova."""
    if plugin == "Core":
        percorso = os.path.join(os.path.dirname(rack.RACK_PREDEFINITO), "Core.json")
    else:
        percorso = os.path.join(percorsi.cartella_plugin(), plugin, "plugin.json")
    return percorso if os.path.isfile(percorso) else None


def _dati_del_plugin(plugin, file_plugin=None):
    """Quello che dice il plugin.json, o un dizionario vuoto se non c'è o è guasto."""
    percorso = file_plugin or file_del_plugin(plugin)
    if percorso is None:
        return {}
    try:
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
    except (OSError, ValueError):
        return {}
    return dati if isinstance(dati, dict) else {}


def _testo(dati, chiave):
    valore = dati.get(chiave)
    return valore.strip() if isinstance(valore, str) else ""


def informazioni(plugin, modello, file_plugin=None):
    """Dalla 2.18.0, issue 21: quello che Rack mostra sotto Info nel menu del modulo, da (righe, pagine): le righe
    da leggere, e le pagine come coppie (titolo, indirizzo). Si mostrano solo quelle che ci sono, e fra gli
    indirizzi solo le pagine web: li ha scritti lo sviluppatore del plugin."""
    dati = _dati_del_plugin(plugin, file_plugin)
    modulo = next((m for m in dati.get("modules") or [] if isinstance(m, dict) and m.get("slug") == modello), {})
    etichette = [e for e in modulo.get("tags") or [] if isinstance(e, str)]
    righe = [testo.format(valore=valore) for testo, valore in (
        (_("Che cos'è: {valore}"), _testo(modulo, "description")), (_("Plugin: {valore}"), _testo(dati, "name")),
        (_("Versione: {valore}"), _testo(dati, "version")), (_("Autore: {valore}"), _testo(dati, "author")),
        (_("Licenza: {valore}"), _testo(dati, "license")), (_("Categorie: {valore}"), ", ".join(etichette))) if valore]
    pagine = [(_("Manuale"), _testo(modulo, "manualUrl") or _testo(dati, "manualUrl")), (_("Sito del plugin"), _testo(dati, "pluginUrl")),
              (_("Libreria di VCV"), f"https://library.vcvrack.com/{quote(plugin)}/{quote(modello)}" if dati and plugin not in ("Core", "SoundClay") else ""),
              (_("Novità delle versioni"), _testo(dati, "changelogUrl")), (_("Codice sorgente"), _testo(dati, "sourceUrl")),
              (_("Sito dell'autore"), _testo(dati, "authorUrl")), (_("ModularGrid"), _testo(modulo, "modularGridUrl")),
              (_("Donazione all'autore"), _testo(dati, "donateUrl"))]
    return righe, [(titolo, url) for titolo, url in pagine if url.startswith(("https://", "http://"))]


def indirizzo(plugin, modello, file_plugin=None):
    """L'indirizzo del manuale del modulo, o None se né il modulo né il plugin ne hanno uno."""
    dati = _dati_del_plugin(plugin, file_plugin)
    for m in dati.get("modules") or []:
        if isinstance(m, dict) and m.get("slug") == modello and isinstance(m.get("manualUrl"), str) and m["manualUrl"].strip():
            return m["manualUrl"].strip()
    url = dati.get("manualUrl")
    return url.strip() if isinstance(url, str) and url.strip() else None


def apri(url):
    """Apre l'indirizzo nel browser predefinito; vero se Windows lo ha preso."""
    return webbrowser.open(url)


def apri_manuale(plugin, modello, nome):
    """Ctrl+F1: apre il manuale del modulo. Restituisce (testo da dire, riuscito)."""
    url = indirizzo(plugin, modello)
    if url is None:
        return _("{nome} non ha un manuale").format(nome=nome), False
    try:
        aperto = apri(url)
    except OSError:
        aperto = False
    if not aperto:
        return _("Non riesco ad aprire il manuale di {nome}: {indirizzo}").format(nome=nome, indirizzo=url), False
    return _("Apro il manuale di {nome} nel browser").format(nome=nome), True
