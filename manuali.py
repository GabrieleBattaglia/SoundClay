"""Il manuale di un modulo: l'indirizzo che il suo sviluppatore ha scritto nel plugin.json.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 2 del piano preso da RackAccess, docs/piano_rackaccess.md.

Come fa Rack: vale il manualUrl del modulo, e se manca quello del plugin. I plugin installati
stanno nella cartella plugin del Rack di SoundClay; Core, che è dentro Rack, ha il suo Core.json
accanto a Rack.exe. Il manuale si apre nel browser, che sa andare al capitolo indicato dopo il
cancelletto e, se si vuole, tradurlo: scelta di Gabriele del 10 dicembre 2026.
"""

import json
import os
import webbrowser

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


def indirizzo(plugin, modello, file_plugin=None):
    """L'indirizzo del manuale del modulo, o None se né il modulo né il plugin ne hanno uno."""
    percorso = file_plugin or file_del_plugin(plugin)
    if percorso is None:
        return None
    try:
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(dati, dict):
        return None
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
