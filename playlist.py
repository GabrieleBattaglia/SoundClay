"""La playlist dell'oggetto Player: i brani da aggiungere, spostare e togliere, e come si dicono.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026 con la 2.21.0, per la issue 17 di Gabriele. Senza wx: la finestra è in
finestra_playlist.py, e a suonare è il modulo Player del ponte.

Una playlist è un elenco di dizionari {"id", "file", "durata"}, e sta nei dati del modulo, sotto playlist: così va
nella patch, si annulla con Ctrl+Z e torna quando Rack riparte. L'id distingue due volte lo stesso file, e non si
riusa mai, perché un brano tolto può suonare ancora; la durata, in secondi, la misura il modulo. Lo stato di un
brano, buono, manca o non_si_legge, lo dice il ponte e non si salva.
"""

import os
import time

from lingua import _, plurale
from numeri import ordine_naturale
from patch_vcv import PLAYER

CHIAVE = "playlist"
# I formati che i lettori di Windows aprono, provati uno per uno; l'ogg no.
# I pulsanti del modulo che SoundClay preme da sé, coi loro numeri, e altri due parametri che legge: quanto dura la
# dissolvenza, e se il Player parte con la registrazione.
PULSANTI = {"play": 0, "pausa": 1, "stop": 2}
DISSOLVENZA, CON_LA_REGISTRAZIONE = 6, 9
# Dalla 3.3.0, il ducking: di quanti secondi ritardano le uscite Ducking sinistra e Ducking destra, e i loro numeri.
ANTICIPO, USCITE_DUCKING = 13, (2, 3)
ESTENSIONI = (".mp3", ".m4a", ".aac", ".wav", ".flac", ".wma", ".mp4")


def e_il_player(oggetto):
    return (oggetto.plugin, oggetto.modello) == PLAYER


def di(oggetto):
    """La playlist come la ricorda l'oggetto, o la patch da cui viene."""
    for dati in (oggetto.opzioni, (oggetto.salvato or {}).get("data")):
        if isinstance(dati, dict) and isinstance(dati.get(CHIAVE), list):
            return _con_gli_id([b for b in dati[CHIAVE] if isinstance(b, dict) and isinstance(b.get("file"), str)])
    return []


def _con_gli_id(brani):
    """A un brano senza id, o con lo stesso id di un altro, se ne dà uno, con la stessa regola del modulo."""
    def buono(numero):
        return isinstance(numero, int) and not isinstance(numero, bool)
    massimo, visti, tutti = max([b["id"] for b in brani if buono(b.get("id"))] + [0]), set(), []
    for brano in brani:
        numero = brano["id"] if buono(brano.get("id")) else 0
        if numero <= 0 or numero in visti:
            massimo += 1
            numero = massimo
            brano = {**brano, "id": numero}
        visti.add(numero)
        tutti.append(brano)
    return tutti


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
    # I microsecondi non tornano indietro, e stanno in un numero di JSON.
    prossimo = max([b["id"] + 1 for b in brani] + [time.time_ns() // 1000])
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
    """La riga del Fronte: "Playlist: 12 brani, 48 minuti", e quanti non si possono suonare. La durata si dice quando si
    conosce quella di tutti i brani che si suonano."""
    if not brani:
        return _("Playlist: vuota, Invio la apre")
    testo = _("Playlist: {brani}").format(brani=plurale(len(brani), "{n} brano", "{n} brani"))
    buoni = [b for b in brani if (stati or {}).get(b.get("id")) not in ("manca", "non_si_legge")]
    if buoni and all(b.get("durata") for b in buoni):
        testo += ", " + durata_a_parole(sum(b["durata"] for b in buoni))
    persi = len(brani) - len(buoni)
    return testo + (", " + plurale(persi, "{n} non si può suonare", "{n} non si possono suonare") if persi else "")


def dei_player(griglia):
    """Per ogni Player della griglia che ha dei brani, (oggetto, i suoi file)."""
    return [(o, [b["file"] for b in di(o)]) for o in griglia.case.values() if e_il_player(o) and di(o)]


def che_mancano(elenco):
    """Di un elenco come lo dà dei_player, (oggetto, quanti file non ci sono più), per chi ne ha: una patch può arrivare
    da un altro computer, o una cartella può essere stata spostata. Un disco di rete spento fa aspettare parecchio: va
    chiamata da un filo a parte, e ogni disco si prova una volta sola."""
    cartelle = {}

    def c_e(cartella):
        if cartella not in cartelle:
            radice = os.path.join(os.path.splitdrive(cartella)[0], os.sep)
            cartelle[cartella] = (cartella == radice or c_e(radice)) and os.path.isdir(cartella)
        return cartelle[cartella]
    contati = [(oggetto, sum(not (c_e(os.path.dirname(file)) and os.path.isfile(file)) for file in elenco_dei_file)) for oggetto, elenco_dei_file in elenco]
    return [(oggetto, quanti) for oggetto, quanti in contati if quanti]
