"""L'aggiornamento automatico di SoundClay: all'avvio, il controllo dell'ultima release su GitHub.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la 1.0.0, sul modello di aggiornamento.py di Ciechino, più semplice.

Lo conduce gestisci_aggiornamento di GBUtils: se la release è più nuova la propone con le sue note;
se si accetta la scarica, chiude SoundClay, che salva il lavoro e chiude Rack, sostituisce i file e
lo riapre. Solo dall'eseguibile compilato: da sorgente non si fa niente. Il controllo gira in un
filo; la proposta e gli avvisi si portano nel filo della finestra, e il filo aspetta la risposta.
La finestra ha tre metodi: proponi_l_aggiornamento(versione_attuale, versione_nuova, note), che
risponde vero o falso; avvisa_dell_aggiornamento(testo), che torna quando l'avviso è chiuso; e
chiudi_per_aggiornare().
"""

import sys
import threading

from lingua import _

APP = "SoundClay"
API = "https://api.github.com/repos/GabrieleBattaglia/SoundClay/releases/latest"
# Le frasi di GBUtils, con l'apostrofo al posto dell'accento, come SoundClay le dice.
FRASI = {
    "Controllo aggiornamenti.": _("Controllo gli aggiornamenti."),
    "Hai gia' l'ultima versione,": _("Hai già l'ultima versione,"),
    "Controllo non riuscito, si prosegue.": _("Controllo degli aggiornamenti non riuscito, si prosegue."),
    "Disponibile la versione": _("Disponibile la versione"),
    "ma il pacchetto non e' ancora pronto.": _("ma il pacchetto non è ancora pronto: te la ripropongo a un prossimo avvio."),
    "Scarico l'aggiornamento.": _("Scarico l'aggiornamento."),
    "Aggiornamento pronto, il programma si chiude per applicarlo.":
        _("Aggiornamento scaricato: SoundClay salva il lavoro, si chiude per installarlo e si riapre da solo."),
    "Aggiornamento non riuscito, si prosegue con questa versione.":
        _("Aggiornamento non riuscito: continui con questa versione, e te lo ripropongo al prossimo avvio."),
}
# Le parole con l'apostrofo nelle frasi di GBUtils che non stanno in FRASI; il verbo e' per ultimo.
_ACCENTI = (("perche'", "perché"), ("gia'", "già"), ("Novita'", "Novità"), ("piu'", "più"), ("puo'", "può"), ("e' ", "è "))


def traduci(testo):
    """Una frase di GBUtils com'è detta in SoundClay."""
    if testo in FRASI:
        return FRASI[testo]
    for apostrofo, accento in _ACCENTI:
        testo = testo.replace(apostrofo, accento)
    return testo


def controlla(finestra, versione, chiama_dopo=None):
    """All'avvio, solo dall'eseguibile compilato, il controllo in un filo. Restituisce il filo, o None."""
    if not getattr(sys, "frozen", False):
        return None
    try:
        from GBUtils import gestisci_aggiornamento
    except ImportError:
        return None
    if chiama_dopo is None:
        import wx
        chiama_dopo = wx.CallAfter

    def nella_finestra(funzione, *argomenti):
        """Esegue funzione nel filo della finestra e ne aspetta il valore; None se la finestra non c'è più."""
        esito, fatto = [], threading.Event()

        def lavoro():
            try:
                if finestra:
                    esito.append(funzione(*argomenti))
            finally:
                fatto.set()

        chiama_dopo(lavoro)
        fatto.wait()
        return esito[0] if esito else None

    def proponi(versione_attuale, versione_nuova, note, attesa=None):
        return bool(nella_finestra(finestra.proponi_l_aggiornamento, versione_attuale, versione_nuova, note))

    def avvisa(testo):
        nella_finestra(finestra.avvisa_dell_aggiornamento, testo)

    def lavoro():
        if gestisci_aggiornamento(APP, versione, API, proponi=proponi, avvisa=avvisa, avanzamento=lambda _presi, _totale: None,
                                  traduci=traduci):
            chiama_dopo(finestra.chiudi_per_aggiornare)

    filo = threading.Thread(target=lavoro, name="SoundClay, aggiornamento", daemon=True)
    filo.start()
    return filo
