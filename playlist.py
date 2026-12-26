"""La playlist dell'oggetto Player: i brani da aggiungere, spostare e togliere, e come si dicono.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026 con la 2.21.0, per la issue 17 di Gabriele. Senza wx: la finestra è in
finestra_playlist.py, e a suonare è il modulo Player del ponte.

Una playlist è un elenco di dizionari {"id", "file", "durata"}, e sta nei dati del modulo, sotto playlist: così va
nella patch, si annulla con Ctrl+Z e torna quando Rack riparte. L'id distingue due volte lo stesso file; la durata,
in secondi, la misura il modulo. Lo stato di un brano, buono, manca o non_si_legge, lo dice il ponte e non si salva.
"""

import os

from lingua import _, plurale
from numeri import ordine_naturale
from patch_vcv import PLAYER

CHIAVE = "playlist"
# I formati che i lettori di Windows aprono, provati uno per uno; l'ogg no.
# I parametri del modulo che la finestra della playlist preme, coi loro numeri.
PULSANTI = {"pausa": 1, "stop": 2}
ESTENSIONI = (".mp3", ".m4a", ".aac", ".wav", ".flac", ".wma", ".mp4")


def e_il_player(oggetto):
    return (oggetto.plugin, oggetto.modello) == PLAYER


def di(oggetto):
    """La playlist come la ricorda l'oggetto, o la patch da cui viene."""
    for dati in (oggetto.opzioni, (oggetto.salvato or {}).get("data")):
        if isinstance(dati, dict) and isinstance(dati.get(CHIAVE), list):
            return [b for b in dati[CHIAVE] if isinstance(b, dict) and isinstance(b.get("file"), str)]
    return []


def nome(brano):
    """Il nome del file, senza cartella e senza estensione."""
    return os.path.splitext(os.path.basename(brano["file"].replace("/", os.sep)))[0]


def si_legge(percorso):
    return os.path.splitext(percorso)[1].casefold() in ESTENSIONI


def file_della_cartella(cartella):
    """I file audio di una cartella e delle sue sottocartelle, nell'ordine che ci si aspetta: 2 prima di 10."""
    trovati = []
    for qui, sotto, nomi in os.walk(cartella):
        sotto.sort(key=ordine_naturale)
        trovati += [os.path.join(qui, n) for n in sorted(nomi, key=ordine_naturale) if si_legge(n)]
    return trovati


def con(brani, percorsi, dopo=None):
    """La playlist coi file aggiunti in fondo, o dopo quel posto."""
    prossimo = max([b.get("id", 0) for b in brani if isinstance(b.get("id"), int)], default=0) + 1
    nuovi = [{"id": prossimo + n, "file": os.path.abspath(p)} for n, p in enumerate(percorsi)]
    dove = len(brani) if dopo is None else dopo + 1
    return [*brani[:dove], *nuovi, *brani[dove:]]


def spostati(brani, posti, verso):
    """La playlist coi brani in quei posti spostati di uno, su con -1 e giù con 1, e i loro posti nuovi. Al bordo un
    gruppo si ferma tutto insieme."""
    posti = sorted(posti)
    if not posti or (verso < 0 and posti[0] == 0) or (verso > 0 and posti[-1] == len(brani) - 1):
        return list(brani), posti
    nuova = list(brani)
    for posto in posti if verso < 0 else reversed(posti):
        nuova[posto], nuova[posto + verso] = nuova[posto + verso], nuova[posto]
    return nuova, [p + verso for p in posti]


def tempo(secondi):
    """Il tempo di un brano: "3:20", o "1:02:05" se passa l'ora."""
    s = round(secondi)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def durata_a_parole(secondi):
    """La durata di tutta la playlist: "48 minuti", "1 ora e 5 minuti", "40 secondi"."""
    if secondi < 60:
        return plurale(round(secondi), "{n} secondo", "{n} secondi")
    ore, minuti = divmod(round(secondi / 60), 60)
    detti = plurale(minuti, "{n} minuto", "{n} minuti")
    if not ore:
        return detti
    return plurale(ore, "{n} ora", "{n} ore") + (" " + _("e") + " " + detti if minuti else "")


def testo_del_brano(posto, brano, stato=None):
    """Una riga dell'elenco: "3. Sigla, 0:45", e se il file non c'è "3. Sigla, manca"."""
    testo = f"{posto + 1}. {nome(brano)}"
    if stato == "manca":
        return testo + ", " + _("manca")
    if stato == "non_si_legge":
        return testo + ", " + _("non si legge")
    return testo + (", " + tempo(brano["durata"]) if brano.get("durata") else "")


def testo_della_riga(brani, stati=None):
    """La riga del Fronte: "Playlist: 12 brani, 48 minuti", e quanti non si possono suonare."""
    if not brani:
        return _("Playlist: vuota, Invio aggiunge i brani")
    testo = _("Playlist: {brani}").format(brani=plurale(len(brani), "{n} brano", "{n} brani"))
    secondi = sum(b.get("durata") or 0 for b in brani)
    if secondi:
        testo += ", " + durata_a_parole(secondi)
    persi = sum(stato in ("manca", "non_si_legge") for stato in (stati or {}).values())
    return testo + (", " + plurale(persi, "{n} non si può suonare", "{n} non si possono suonare") if persi else "")


def che_mancano(griglia):
    """Per ogni Player della griglia coi file che non ci sono più, (oggetto, quanti): una patch può arrivare da un
    altro computer, o una cartella può essere stata spostata."""
    cartelle, mancano = {}, []
    for oggetto in griglia.case.values():
        if not e_il_player(oggetto):
            continue
        quanti = 0
        for brano in di(oggetto):
            cartella = os.path.dirname(brano["file"])
            # Una cartella di rete spenta fa aspettare: la si chiede una volta sola.
            if cartella not in cartelle:
                cartelle[cartella] = os.path.isdir(cartella)
            quanti += not (cartelle[cartella] and os.path.isfile(brano["file"]))
        if quanti:
            mancano.append((oggetto, quanti))
    return mancano
