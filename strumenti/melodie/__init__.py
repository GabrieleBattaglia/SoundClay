"""I progetti dei generatori di melodie casuali, nella cartella examples: uno per file.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nati il 25 dicembre 2026 con la 2.11.0, chiesti da Gabriele: complessi, e concentrati sui generatori
casuali di melodie. Ogni file ha in testa l'idea e i conti, letti nei sorgenti dei moduli, e un
dizionario ESEMPIO: oggetti, nomi, dati, cavi, le voci da ascoltare con la loro scala, le misure da fare
e la guida, che finisce in Guida alle melodie casuali.txt. strumenti/crea_esempi.py li costruisce nel Rack
vero. Il 26 dicembre 2026 Gabriele li ha messi fra gli altri esempi: 08, 10, 12, 14 e 16.
"""

from . import albero, attrattore, orchestra, passeggiata, turing


def _per_il_generatore(progetto):
    """Le prove dei progetti sono (che cosa, case, secondi, che cosa ci si aspetta); il generatore le vuole
    col messaggio MIDI da mandare, che qui non c'è, l'attesa e la durata della lettura."""
    prove = [(f"{che_cosa}; atteso: {atteso}", (), case, 0.1, min(float(secondi), 3.0)) for che_cosa, case, secondi, atteso in progetto["prove"]]
    return {**progetto, "descrizione": progetto["guida"][1:3], "prove": prove}


MELODIE = [_per_il_generatore(modulo.ESEMPIO) for modulo in (turing, passeggiata, attrattore, albero, orchestra)]
