"""SoundClay, un'interfaccia accessibile per VCV Rack: il programma.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 4; dalla tappa 5 apre Rack senza finestra e la griglia lo
comanda dal vivo. Dalla 0.9.0 riapre il preset in corso alla chiusura.

Una copia sola per volta, dalla revisione 1: due copie si contenderebbero Rack e scriverebbero lo
stesso preset e la stessa sessione. Dalla 1.4.2 lo fa IstanzaUnica di GBUtils, al posto di
istanza.py: la prima copia tiene il mutex che l'installatore cerca con AppMutex di SoundClay.iss, e
ascolta su una pipe; la seconda le chiede di venire in primo piano e si chiude. La variabile
d'ambiente SOUNDCLAY_ISTANZA dà a mutex e pipe un nome di prova.
"""

import wx

import percorsi
from dal_vivo import Collegamento
from finestra import Finestra
from lingua import _

# Il nome per IstanzaUnica: lo stesso di AppMutex in SoundClay.iss.
NOME = "SoundClay"
# OpenMutexW col solo diritto di aspettare il mutex: basta per sapere se c'è.
_SYNCHRONIZE = 0x00100000


def mutex_preso(nome):
    """Vero se un processo tiene già il mutex con quel nome."""
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenMutexW.restype = wintypes.HANDLE
    kernel32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    maniglia = kernel32.OpenMutexW(_SYNCHRONIZE, False, nome)
    if not maniglia:
        return False
    kernel32.CloseHandle(maniglia)
    return True


def presentati(unica, ricevi):
    """Questa copia si presenta. "prima": non ce n'è un'altra, e da ora ascolta, con ricevi
    chiamata per ogni copia che arriva dopo. "avanti": un SoundClay è già aperto, e gli è stato
    chiesto di venire in primo piano. "muta": un SoundClay è già aperto ma non risponde, perché è
    una versione che non ascoltava ancora, prima della 1.4.2, o perché è bloccato."""
    messaggio = {"mostra": True}
    if unica.manda(messaggio):
        return "avanti"
    if mutex_preso(unica.nome_del_mutex()):
        return "muta"
    if unica.ascolta(ricevi):
        return "prima"
    # La pipe è già presa: un'altra copia è partita nello stesso istante, e ascolta lei.
    return "avanti" if unica.manda(messaggio) else "muta"


def main():
    from GBUtils import IstanzaUnica
    app = wx.App()
    contenitore = {}
    unica = IstanzaUnica(NOME)
    # ricevi gira nel filo dell'ascolto: il lavoro passa a quello della finestra.
    esito = presentati(unica, lambda _messaggio: wx.CallAfter(_vieni_avanti, contenitore))
    if esito != "prima":
        if esito == "muta":
            wx.MessageBox(_("SoundClay è già aperto."), _("SoundClay"), wx.OK | wx.ICON_INFORMATION)
        return
    try:
        vivo = Collegamento(lambda evento, dati: wx.CallAfter(_notizia, contenitore, evento, dati),
                            percorsi.cartella_rack(), percorsi.ponte_compilato())
        finestra = Finestra(vivo=vivo, cartella_preset=percorsi.cartella_preset(), file_sessione=percorsi.file_sessione(),
                           cartella_esempi=percorsi.cartella_esempi(), file_impostazioni=percorsi.file_impostazioni(),
                           controlla_i_mancanti=True)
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
    finally:
        unica.ferma()


def _notizia(contenitore, evento, dati):
    finestra = contenitore.get("finestra")
    if finestra:
        finestra.evento_rack(evento, dati)


def _vieni_avanti(contenitore):
    """Un altro SoundClay si è aperto e ha chiamato questo: la finestra, se c'è già, viene avanti."""
    finestra = contenitore.get("finestra")
    if finestra:
        finestra.porta_in_primo_piano()


if __name__ == "__main__":
    main()
