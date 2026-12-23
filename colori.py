"""I colori dei cavi: la tavolozza di SoundClay e i nomi da dire.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 1 del piano preso da RackAccess, chiuso con la 1.22.0.

Un colore si scrive come nelle patch di Rack, "#f3374b". La tavolozza, scelta da Gabriele il 10
dicembre 2026, ha i cinque colori di fabbrica di Rack, con i loro esadecimali, e sei in più. Dalla
1.23.0, voluta da Gabriele il 14 dicembre 2026, in cima c'è il nero, e la tavolozza è una scala:
il colore di un cavo dice quanti cavi partono dalla sua uscita, nero se è l'unico, rosso se sono
due, e così via. Dalla 2.10.1, scelto da Gabriele il 23 dicembre 2026 ora che un ingresso riceve più
cavi, conta il capo che ne ha di più, l'uscita o l'ingresso. Un colore che non è nella tavolozza si dice col nome del colore più vicino.
"""

from lingua import _

# (esadecimale, nome): dalla 1.23.0 prima il nero, il cavo unico; poi i cinque di Rack, nell'ordine
# del suo giro, e i sei di SoundClay. L'ordine è la scala: il posto più uno è il numero dei cavi.
TAVOLOZZA = (
    ("#000000", "nero"),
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
    return (_("nero"), _("rosso"), _("giallo"), _("verde"), _("blu"), _("viola"), _("arancione"), _("azzurro"), _("rosa"), _("bianco"),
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


def detto(colore, a_mano=False):
    """Dalla 1.23.0, voluto da Gabriele il 14 dicembre 2026: il nome del colore di un cavo, in
    minuscolo se gliel'ha dato la regola, TUTTO MAIUSCOLO se l'ha scelto Gabriele."""
    testo = nome(colore)
    return testo.upper() if a_mano else testo


def nomi():
    """I nomi della tavolozza, in ordine, per i menu."""
    return list(_nomi())


def per_numero(numero):
    """Dalla 1.23.0, il colore della regola per un cavo col capo più affollato di numero cavi: nero se è
    l'unico, rosso se sono due, e così via; dal dodicesimo in su, il marrone, l'ultimo."""
    return TAVOLOZZA[max(1, min(numero, len(TAVOLOZZA))) - 1][0]
