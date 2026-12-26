"""I numeri dei testi mostrati, senza gli zeri che non dicono niente.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026, nella 0.19.2, chiesto da Gabriele: certi moduli scrivono i valori con
un numero fisso di decimali, come il Rate dell'LFO di Surge XT, 3.000 Hz, che NVDA in italiano
legge tremila, perché prende il punto per il separatore delle migliaia. Gli zeri in fondo ai
decimali si tolgono, e il punto con loro se non resta niente: 3.000 diventa 3, 2.500 diventa
2.5, 261.63 resta com'è. I decimali che contano restano tutti. Si toccano solo i numeri con un
punto solo, così un numero di versione come 2.6.6 resta intero.
"""

import re

_DECIMALE = re.compile(r"(?<![\w.])([-+]?\d+)\.(\d+)(?![\d.])")


def _accorcia(trovato):
    intero, decimali = trovato.group(1), trovato.group(2).rstrip("0")
    if decimali:
        return f"{intero}.{decimali}"
    # Un -0.000 è zero, senza segno.
    return "0" if intero.lstrip("+-").strip("0") == "" else intero


def ordine_naturale(testo):
    """La chiave per ordinare i nomi come ci si aspetta: Basso 2 prima di Basso 10."""
    return [(0, int(pezzo), "") if pezzo.isdecimal() else (1, 0, pezzo) for pezzo in re.split(r"(\d+)", testo.casefold()) if pezzo]


def leggibile(testo):
    """Il testo con i numeri decimali senza gli zeri finali; il resto com'è."""
    if not isinstance(testo, str) or "." not in testo:
        return testo
    return _DECIMALE.sub(_accorcia, testo)
