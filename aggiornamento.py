"""L'aggiornamento automatico di SoundClay: all'avvio, il controllo dell'ultima release su GitHub.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la 1.0.0, sul modello di aggiornamento.py di Ciechino, più semplice.

Lo conduce gestisci_aggiornamento di GBUtils: se la release è più nuova la propone con le sue note;
se si accetta la scarica, chiude SoundClay, che salva il lavoro e chiude Rack, sostituisce i file e
lo riapre. Solo dall'eseguibile compilato: da sorgente non si fa niente. Il controllo gira in un
filo; la proposta e gli avvisi si portano nel filo della finestra, e il filo aspetta la risposta.
La finestra ha tre metodi: proponi_l_aggiornamento(versione_attuale, versione_nuova, note, attesa),
che risponde vero o falso, e allo scadere dell'attesa chiude la domanda come Non adesso;
avvisa_dell_aggiornamento(testo), che torna quando l'avviso è chiuso; e chiudi_per_aggiornare().
"""

import re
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
# Le parole con l'apostrofo nelle frasi di GBUtils che non stanno in FRASI. Le parole in che', come
# perche' e finche', vogliono l'accento acuto; il verbo e' è solo la parola intera, e viene per ultimo.
_ACCENTI = (
    (re.compile(r"che'"), "ché"), (re.compile(r"\b([Nn])e'"), r"\1é"), (re.compile(r"gia'"), "già"),
    (re.compile(r"([Nn])ovita'"), r"\1ovità"), (re.compile(r"piu'"), "più"), (re.compile(r"puo'"), "può"),
    (re.compile(r"cosi'"), "così"), (re.compile(r"cioe'"), "cioè"), (re.compile(r"\bE'"), "È"), (re.compile(r"\be'"), "è"),
)
# Ogni quanto il filo dell'aggiornamento guarda se la finestra c'è ancora, mentre aspetta una risposta.
PASSO_DELL_ATTESA = 0.5


def traduci(testo):
    """Una frase di GBUtils com'è detta in SoundClay."""
    if testo in FRASI:
        return FRASI[testo]
    for apostrofo, accento in _ACCENTI:
        testo = apostrofo.sub(accento, testo)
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
        # La risposta può farsi aspettare quanto vuole chi legge; ma se intanto la finestra è stata
        # distrutta, e il lavoro in coda non partirà più, il filo non resta ad aspettarlo.
        while not fatto.wait(PASSO_DELL_ATTESA):
            if not finestra:
                return None
        return esito[0] if esito else None

    def proponi(versione_attuale, versione_nuova, note, attesa=None):
        # GBUtils dà il tempo della domanda a chi dichiara attesa: allo scadere la finestra risponde no.
        return bool(nella_finestra(finestra.proponi_l_aggiornamento, versione_attuale, versione_nuova, note, attesa))

    def avvisa(testo):
        nella_finestra(finestra.avvisa_dell_aggiornamento, testo)

    def lavoro():
        if gestisci_aggiornamento(APP, versione, API, proponi=proponi, avvisa=avvisa, avanzamento=lambda _presi, _totale: None,
                                  traduci=traduci):
            chiama_dopo(finestra.chiudi_per_aggiornare)

    filo = threading.Thread(target=lavoro, name="SoundClay, aggiornamento", daemon=True)
    filo.start()
    return filo
