"""Le voci del menu contestuale dei moduli, che in Rack si scelgono col tasto destro.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026, nella 0.16.0.

Rack non le espone come parametri: stanno nei dati del modulo, quelli che dataToJson scrive nella
patch. Qui si descrivono, modello per modello, con la chiave dei dati, il nome che Rack dà alla
voce e le scelte, coi testi di Rack. Il Fronte le mostra come righe dopo i parametri, e le cambia
col comando opzioni del collegamento dal vivo. Per ora c'è il MIDI to CV del Core, letto nei
sorgenti di Rack 2.6.6, src/core/MIDI_CV.cpp e include/dsp/midi.hpp.
"""

from lingua import _


def _intervallo_bend(semitoni):
    if semitoni == 0:
        return "Off"
    if semitoni % 12 == 0:
        ottave = semitoni // 12
        return f"{ottave} octave" + ("" if ottave == 1 else "s")
    return f"{semitoni} semitone" + ("" if semitoni == 1 else "s")


MIDI_TO_CV = (
    {"chiave": "channels", "nome": "Polyphony channels",
     "scelte": [("Monophonic", 1)] + [(str(c), c) for c in range(2, 17)]},
    {"chiave": "monoMode", "nome": "Monophonic priority",
     "scelte": list(zip(("Last", "First", "Lowest", "Highest"), range(4), strict=True))},
    {"chiave": "polyMode", "nome": "Polyphony allocation",
     "scelte": list(zip(("Rotate", "Reuse", "Reset", "MPE"), range(4), strict=True))},
    {"chiave": "pwRange", "nome": "Pitch bend range",
     "scelte": [(_intervallo_bend(s), float(s)) for s in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 24, 36, 48)]},
    {"chiave": "smooth", "nome": "Smooth pitch/mod wheel", "scelte": [("Off", False), ("On", True)]},
)

OPZIONI = {("Core", "MIDIToCVInterface"): MIDI_TO_CV}


def opzioni_del_modello(plugin, modello):
    """Le voci del menu del modello, o un elenco vuoto."""
    return list(OPZIONI.get((plugin, modello), ()))


def testo_opzione(opzione, valore):
    """Il testo della scelta in uso, come "8" o "2 semitones"; un valore fuori elenco si dice com'è."""
    for testo, scelta in opzione["scelte"]:
        if scelta == valore:
            return testo
    return _("non letto") if valore is None else str(valore)
