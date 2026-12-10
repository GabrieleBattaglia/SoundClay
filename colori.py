"""I colori dei cavi: la tavolozza di SoundClay e i nomi da dire.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 1 del piano preso da RackAccess, docs/piano_rackaccess.md.

Un colore si scrive come nelle patch di Rack, "#f3374b". La tavolozza, scelta da Gabriele il 10
dicembre 2026, ha i cinque colori di fabbrica di Rack, con i loro esadecimali, e sei in più; i
cavi nuovi la percorrono in ordine, e un cavo prende il colore che segue quello dell'ultimo cavo
fatto. Un colore che non è nella tavolozza, come quelli delle patch altrui, si dice col nome del
colore della tavolozza più vicino.
"""

from lingua import _

# (esadecimale, nome): i primi cinque sono quelli di Rack, nell'ordine del suo giro.
TAVOLOZZA = (
    ("#f3374b", "rosso"),
    ("#ffb437", "giallo"),
    ("#00b56e", "verde"),
    ("#3695ef", "blu"),
    ("#8b4ade", "viola"),
    ("#ff7f1e", "arancione"),
    ("#35d4e8", "azzurro"),
    ("#ff6fb5", "rosa"),
    ("#f2f2f2", "bianco"),
    ("#8e8e8e", "grigio"),
    ("#8b5a2b", "marrone"),
)
PRIMO = TAVOLOZZA[0][0]
# Sotto questa differenza fra la componente più forte e la più debole un colore è neutro.
NEUTRO = 40


def _nomi():
    """I nomi tradotti, nello stesso ordine della tavolozza: si traducono quando servono, perché
    la lingua la sceglie polipo all'avvio."""
    return (_("rosso"), _("giallo"), _("verde"), _("blu"), _("viola"), _("arancione"), _("azzurro"), _("rosa"), _("bianco"),
            _("grigio"), _("marrone"))


def rgb(colore):
    """(r, g, b) da "#f3374b", o None se il testo non è un colore; la trasparenza si ignora."""
    if not isinstance(colore, str) or not colore.startswith("#") or len(colore) not in (7, 9):
        return None
    try:
        return tuple(int(colore[i:i + 2], 16) for i in (1, 3, 5))
    except ValueError:
        return None


def normale(colore):
    """Il colore in minuscolo, senza trasparenza: "#F3374BFF" diventa "#f3374b"; None se non è un colore."""
    return colore[:7].lower() if rgb(colore) is not None else None


def _distanza(a, b):
    """La distanza fra due colori, pesata come l'occhio: il rosso conta di più dove il colore è
    rosso, il blu dove non lo è ("redmean")."""
    media_rosso = (a[0] + b[0]) / 2
    dr, dg, db = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return (2 + media_rosso / 256) * dr * dr + 4 * dg * dg + (2 + (255 - media_rosso) / 256) * db * db


def indice(colore):
    """Il posto del colore nella tavolozza, o del più vicino; None se non è un colore."""
    valori = rgb(colore)
    if valori is None:
        return None
    esatto = normale(colore)
    for posto, (esadecimale, _nome) in enumerate(TAVOLOZZA):
        if esadecimale == esatto:
            return posto
    # Un colore quasi senza tinta, come il nero, si confronta solo coi neutri: altrimenti il nero
    # risulterebbe marrone, che gli sta più vicino come numeri.
    candidati = range(len(TAVOLOZZA))
    if max(valori) - min(valori) < NEUTRO:
        candidati = [posto for posto, (esadecimale, _n) in enumerate(TAVOLOZZA) if max(rgb(esadecimale)) - min(rgb(esadecimale)) < NEUTRO]
    return min(candidati, key=lambda posto: _distanza(valori, rgb(TAVOLOZZA[posto][0])))


def nome(colore):
    """Il nome da dire: "rosso", o il nome del colore più vicino della tavolozza."""
    posto = indice(colore)
    return _nomi()[posto] if posto is not None else _("di colore sconosciuto")


def nomi():
    """I nomi della tavolozza, in ordine, per i menu."""
    return list(_nomi())


def dopo(colore):
    """Il colore che segue nella tavolozza: quello di un cavo nuovo, dopo l'ultimo fatto. Senza un
    colore, o con uno che non si legge, il primo."""
    posto = indice(colore)
    return TAVOLOZZA[(posto + 1) % len(TAVOLOZZA)][0] if posto is not None else PRIMO
