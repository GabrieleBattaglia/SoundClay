"""SoundClay, un'interfaccia accessibile per VCV Rack: il programma.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 4; dalla tappa 5 apre Rack senza finestra e la griglia lo
comanda dal vivo.
"""

import wx

import percorsi
from dal_vivo import Collegamento
from finestra import Finestra


def main():
    app = wx.App()
    contenitore = {}
    vivo = Collegamento(lambda evento, dati: wx.CallAfter(_notizia, contenitore, evento, dati),
                        percorsi.cartella_rack(), percorsi.ponte_compilato())
    finestra = Finestra(vivo=vivo)
    contenitore["finestra"] = finestra
    finestra.Maximize()
    finestra.Show()
    finestra.riavvia_rack(annuncia=False)
    app.MainLoop()


def _notizia(contenitore, evento, dati):
    finestra = contenitore.get("finestra")
    if finestra:
        finestra.evento_rack(evento, dati)


if __name__ == "__main__":
    main()
