"""Le manopole della tastiera virtuale: come si chiamano, che cosa mandano e da dove escono.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 27 dicembre 2026 con la 3.1.0, chiesto da Gabriele. In tastiera.py stanno i tasti e la corsa. Erano tre; dalla
3.5.0, issue 27, sono cinque.

Ogni manopola manda un CC suo, che arriva a SoundClay controller. Da lì ci sono due strade, e tutte e due usano
moduli di Rack, così le patch restano sue: il MIDI CC to CV, che ne fa delle uscite da collegare coi cavi, e il
MIDI Map, che muove un parametro anche se non ha un ingresso. Il MIDI CC to CV si posa dalla libreria già pronto,
col nome Manopole; dovunque una sua cella ascolti una manopola, l'uscita prende il nome della manopola. Ricorda da
sé i valori nella patch, e la tastiera, aprendosi, riparte da lì.
"""

import nomi_personali
from lingua import _

# I nomi vengono dai tasti: il numero alza, la lettera abbassa. Non A1, F4 e K8, che sono anche case della griglia, e
# la voce le direbbe in alfabeto NATO.
# Le ultime due, apostrofo e à, Backspace e Invio, hanno il nome scelto da Gabriele.
NOMI = ("1A", "4F", "8K", "Apice À", "Back Invio")
# Fra i CC che il MIDI lascia liberi, e che nessun controller manda di solito.
CC = (102, 103, 104, 105, 106)
MASSIMO = 127
MODULO = ("Core", "MIDICCToCVInterface")
# Come nasce il MIDI CC to CV posato dalla libreria: le prime celle sono le manopole, le altre quelle di
# Rack. Quelli posati prima della 3.5.0 ne hanno tre, e restano così: la patch è di chi l'ha fatta.
OPZIONI = {"ccs": [*CC, *range(len(CC) + 1, 17)]}


def nome(n):
    return _("Manopola {nome}").format(nome=NOMI[n])


def nome_del_cc(cc):
    """Il nome della manopola che manda quel CC, o None."""
    return nome(CC.index(cc)) if cc in CC else None


def nome_presa(nomi, oggetto, tipo, indice, nome_rack, dati_modulo=None):
    """Il nome di una presa dell'oggetto: quello dato con F2, quello della manopola che la cella ascolta, o quello di
    Rack. tipo è "ingressi" o "uscite"; dati_modulo sono i dati di Rack, se si hanno."""
    if (oggetto.plugin, oggetto.modello) == MODULO and tipo == "uscite" and not nomi_personali.nome(nomi, *MODULO, tipo, indice):
        from mappature import valori_celle
        celle = valori_celle(oggetto, dati_modulo)
        manopola = nome_del_cc(celle[indice]) if 0 <= indice < len(celle) else None
        if manopola:
            return manopola
    return nomi_personali.nome_presa(nomi, oggetto.plugin, oggetto.modello, tipo, indice, nome_rack)


def le_ascolta(oggetto):
    """Vero per un MIDI CC to CV con almeno una cella su una manopola della tastiera."""
    if (oggetto.plugin, oggetto.modello) != MODULO:
        return False
    from mappature import valori_celle
    return any(cc in CC for cc in valori_celle(oggetto))


def uscite(griglia, n):
    """Le uscite della manopola n che hanno un cavo, come coppie (oggetto, indice)."""
    from mappature import valori_celle
    collegate = {(id(c.da), c.uscita) for c in griglia.cavi}
    return [(o, i) for o in griglia.case.values() if (o.plugin, o.modello) == MODULO
            for i, cc in enumerate(valori_celle(o)) if cc == CC[n] and (id(o), i) in collegate]
