"""SoundClay, un'interfaccia accessibile per VCV Rack: il programma.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 4; dalla tappa 5 apre Rack senza finestra e la griglia lo
comanda dal vivo. Dalla 0.9.0 riapre il preset in corso alla chiusura.
"""

import wx

import istanza
import percorsi
from dal_vivo import Collegamento
from finestra import Finestra
from lingua import _


def main():
    app = wx.App()
    # Una copia sola: la seconda porta avanti la finestra della prima e si chiude.
    if not istanza.prendi():
        if not istanza.porta_avanti_la_prima():
            wx.MessageBox(_("SoundClay è già aperto."), _("SoundClay"), wx.OK | wx.ICON_INFORMATION)
        return
    contenitore = {}
    vivo = Collegamento(lambda evento, dati: wx.CallAfter(_notizia, contenitore, evento, dati),
                        percorsi.cartella_rack(), percorsi.ponte_compilato())
    finestra = Finestra(vivo=vivo, cartella_preset=percorsi.cartella_preset(), file_sessione=percorsi.file_sessione(),
                       cartella_esempi=percorsi.cartella_esempi(), file_impostazioni=percorsi.file_impostazioni())
    contenitore["finestra"] = finestra
    # Il preset in corso alla chiusura si riapre, prima di Rack: gli oggetti nascono con l'avvio.
    finestra.riprendi_sessione()
    finestra.Maximize()
    finestra.Show()
    finestra.riavvia_rack(annuncia=False)
    # Solo dall'eseguibile compilato: la release nuova su GitHub, proposta con le sue note.
    import aggiornamento
    from version import __version__
    wx.CallAfter(aggiornamento.controlla, finestra, __version__)
    app.MainLoop()


def _notizia(contenitore, evento, dati):
    finestra = contenitore.get("finestra")
    if finestra:
        finestra.evento_rack(evento, dati)


if __name__ == "__main__":
    main()
