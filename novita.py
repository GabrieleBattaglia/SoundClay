"""Le novità di SoundClay: il CHANGELOG.md in una forma da leggere, una riga per frase o voce.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
Nato il 5 dicembre 2026, nella 1.1.0, dal rilievo B20 della revisione 1, scelto da Gabriele: il
changelog viaggiava nel pacchetto, ma il programma non lo apriva mai. Ora lo mostra la voce Novità
del menu Aiuto, come in Ciechino. Il changelog di SoundClay ha una forma sola, e qui si tratta
quella: il titolo del file, i titoli delle versioni, come «## [1.0.42] - 2026-12-05», paragrafi
e punti elenco. Il titolo del file si salta, perché la finestra ha già il suo; i titoli delle
versioni diventano frasi, con la data detta per esteso; i segni del markdown se ne vanno.
"""

import datetime
import re

from lingua import _

GIORNI = ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica")
MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre",
        "dicembre")
_TITOLO_DI_VERSIONE = re.compile(r"^\[([^\]]+)\](?:\s*-\s*(\d{4})-(\d{2})-(\d{2}))?\s*$")
_PUNTO_ELENCO = re.compile(r"^[-*+]\s+")
_FINE_DI_FRASE = (".", ":", ";", "!", "?")


def data_lunga(anno, mese, giorno):
    """Una data come sabato 5 dicembre 2026; None se non è una data."""
    try:
        data = datetime.date(int(anno), int(mese), int(giorno))
    except ValueError:
        return None
    return f"{GIORNI[data.weekday()]} {data.day} {MESI[data.month - 1]} {data.year}"


def _titolo(testo):
    versione = _TITOLO_DI_VERSIONE.match(testo)
    if versione:
        data = data_lunga(*versione.groups()[1:]) if versione.group(2) else None
        if data:
            return _("Versione {versione}, {data}.").format(versione=versione.group(1).strip(), data=data)
        return _("Versione {versione}.").format(versione=versione.group(1).strip())
    return testo if testo.endswith(_FINE_DI_FRASE) else testo + "."


def leggibile(testo_del_changelog):
    """Il changelog da leggere: niente righe vuote, niente cancelletti, trattini degli elenchi,
    accenti gravi e asterischi."""
    righe = []
    for grezza in str(testo_del_changelog or "").splitlines():
        riga = grezza.strip()
        livello = len(riga) - len(riga.lstrip("#"))
        if livello:
            # Il titolo del file, di primo livello, lo dice già la finestra.
            riga = _titolo(riga[livello:].strip()) if livello > 1 and riga[livello:].strip() else ""
        else:
            riga = _PUNTO_ELENCO.sub("", riga).replace("`", "").replace("**", "").strip()
        if riga:
            righe.append(riga)
    return "\n".join(righe)
