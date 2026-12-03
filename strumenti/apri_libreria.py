"""Apre da sola la finestra della libreria dei plugin, per provarla prima della griglia.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 3.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wx

from finestre_libreria import FinestraLibreria


def main():
    app = wx.App()
    finestra = FinestraLibreria(None)
    finestra.ShowModal()
    cambiati = finestra.cambiati
    finestra.Destroy()
    app.Destroy()
    if cambiati:
        print("I plugin sono cambiati: aggiorna la cache dei nomi con strumenti/costruisci_cache.py.")


if __name__ == "__main__":
    main()
