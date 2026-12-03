"""Costruisce o aggiorna la cache dei nomi, tappa 2.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nata il 3 dicembre 2026.

Lancia Rack senza finestra nella cartella utente indicata, col ponte appena compilato, e
descrive tutti i moduli installati. A schermo una riga per plugin descritto; nel file della
cache il dettaglio, e in fondo i moduli scartati con il motivo.

Uso: python strumenti/costruisci_cache.py [--cartella CARTELLA_UTENTE] [--da-capo]
"""

import argparse
import os
import sys
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)

import cache_nomi  # noqa: E402
import patch_vcv  # noqa: E402
import percorsi  # noqa: E402
from rack import PonteCaduto, Rack, RackGiaAperto, installa_ponte, versione_ponte  # noqa: E402

PONTE_COMPILATO = os.path.join(RADICE, "bridge", "dist", "SoundClay")


class Avanzamento:
    """Una riga per plugin, quando si passa al successivo, con i moduli e il tempo."""

    def __init__(self):
        self.plugin = None
        self.moduli = 0
        self.inizio = time.monotonic()

    def __call__(self, fatti, da_fare, plugin, modello):
        if plugin != self.plugin:
            self.chiudi_riga()
            self.plugin = plugin
            self.moduli = 0
        self.moduli += 1
        self.fatti, self.da_fare = fatti, da_fare

    def chiudi_riga(self):
        if self.plugin:
            print(f"{self.plugin}: {self.moduli} moduli, {self.fatti} di {self.da_fare}, {time.monotonic() - self.inizio:.1f} s", flush=True)


def principale():
    analizzatore = argparse.ArgumentParser(description="Costruisce la cache dei nomi di SoundClay")
    analizzatore.add_argument("--cartella", default=percorsi.cartella_rack(), help="cartella utente di Rack, di serie quella di SoundClay")
    analizzatore.add_argument("--da-capo", action="store_true", help="ignora la cache esistente e descrive tutto")
    argomenti = analizzatore.parse_args()
    cartella = os.path.abspath(argomenti.cartella)
    if not os.path.isdir(PONTE_COMPILATO):
        sys.exit("Manca il ponte compilato: make dist nella cartella bridge.")
    installa_ponte(cartella, PONTE_COMPILATO)
    patch = os.path.join(cartella, "ponte_solo.vcv")
    patch_vcv.scrivi(patch, patch_vcv.patch_col_ponte("2.6.4", versione_ponte(PONTE_COMPILATO)))
    percorso = os.path.join(cartella, cache_nomi.NOME_FILE)
    cache = cache_nomi.vuota() if argomenti.da_capo else cache_nomi.carica(percorso)
    avanzamento = Avanzamento()
    inizio = time.monotonic()
    try:
        nuova, resoconto = cache_nomi.aggiorna(Rack(cartella), patch, cache, avanzamento)
    except (RackGiaAperto, PonteCaduto, RuntimeError) as problema:
        sys.exit(f"Cache non aggiornata: {problema}")
    avanzamento.chiudi_riga()
    cache_nomi.salva(percorso, nuova)
    moduli = sum(len(p["modelli"]) for p in nuova["plugin"].values())
    parametri = sum(len(m["parametri"]) for p in nuova["plugin"].values() for m in p["modelli"].values())
    print(f"Cache in {time.monotonic() - inizio:.1f} s: {len(nuova['plugin'])} plugin, {moduli} moduli, {parametri} parametri.")
    print(f"Plugin tenuti {len(resoconto['tenuti'])}, descritti {len(resoconto['descritti'])}, tolti {len(resoconto['tolti'])}.")
    print(f"Scartati {len(nuova['scartati'])}" + (": " + "; ".join(f"{s['plugin']} {s['modello']}: {s['motivo']}" for s in nuova["scartati"]) if nuova["scartati"] else "."))
    print(f"File: {percorso}, {os.path.getsize(percorso) / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(principale())
