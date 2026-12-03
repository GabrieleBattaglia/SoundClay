"""La lingua di SoundClay: i testi per l'utente passano da qui, per tradurli con gettext.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 3, sul modello di lingua.py di Ciechino.

SoundClay nasce in italiano, pronto per essere tradotto. Ogni testo per l'utente passa da _ e,
quando dipende da un numero, da plurale o ngettext; i segnaposto sono fra graffe, con un nome, e
si riempiono con format dopo la traduzione. La lingua la sceglie polipo di GBUtils, senza menu:
senza la cartella locales, come oggi, c'è soltanto l'italiano e polipo non si chiama nemmeno.
"""

import os

import percorsi

SORGENTE = "it"
DOMINIO = "messages"
CARTELLA = "locales"


def cartella_dei_cataloghi():
    return percorsi.percorso_risorsa(CARTELLA)


def _polipo(lingua=None):
    if not os.path.isdir(cartella_dei_cataloghi()):
        return SORGENTE, lambda testo: testo, lambda singolare, plurale_, n: singolare if n == 1 else plurale_
    from GBUtils import polipo
    return polipo(domain=DOMINIO, localedir=cartella_dei_cataloghi(), source_language=SORGENTE, config_path=percorsi.cartella_programma(),
                  interattivo=False, lingua=lingua, plurali=True)


CODICE, _gettext, _ngettext = _polipo()


def _(testo):
    """Il testo nella lingua di SoundClay."""
    return _gettext(testo)


def ngettext(singolare, plurale_, n):
    return _ngettext(singolare, plurale_, n)


def plurale(n, singolare, plurale_):
    """plurale(3, "{n} plugin installato", "{n} plugin installati") fa "3 plugin installati"."""
    return _ngettext(singolare, plurale_, n).format(n=n)
