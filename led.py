"""I LED del pannello detti a parole: "Run: LED bianco, fisso", "Fila di 8 LED, quarto: blu, lampeggia 2 volte al secondo".

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026 con la 2.24.0, chiesto da Gabriele: F9 e l'area Display del Fronte dicono di ogni LED il
colore, se è spento, fisso o lampeggia, e quante volte al secondo.

Il ponte misura ogni LED per tre secondi al massimo, e dice su quale controllo sta. Il nome di un LED è quello che gli
ha dato il suo autore, o quello del controllo su cui è disegnato; altrimenti si dice dov'è, il suo posto in una fila o
il controllo più vicino, e mai un nome indovinato.
"""

import collections
import colorsys
import itertools
import re

import colori
import nomi_personali
from lingua import _, plurale
from numeri import leggibile

# Le stesse soglie del ponte, in led.hpp: sotto la prima un LED è spento, sotto la seconda non si accende e spegne.
SPENTO = 0.04
CAMBIA = 0.25
# Sotto questa differenza la luminosità è ferma, e da questa in su un LED è acceso del tutto.
FERMO = 0.05
PIENO = 0.9
# Più veloce di così non si contano i lampi: a occhio è un tremolio.
VELOCE = 20.0
# Una fila è di almeno tre LED; due lampeggi uguali si dicono insieme quando sono almeno tre.
FILA = 3
INSIEME = 3
# Da quanti secondi un LED dev'essere fermo perché non si dica più che ha appena cambiato.
FERMO_DA = 2.5
# Quanto due LED della stessa fila possono non essere allineati, in punti del pannello.
ALLINEATI = 1.5
# Un nome con un numero, l'ultimo che c'è: "Step 12", "Step 3 trigger".
_NUMERATO = re.compile(r"(.*?)(\d+)(\D*)")


def nome_colore(colore):
    """Il nome della tinta di una luce, da "#90c73e"; "" se non è un colore. La luminosità non conta, e per questo non è
    colori.nome, che per un cavo distingue anche il grigio e il marrone. I colori di fabbrica dei LED di Rack hanno qui
    il nome che hanno in Rack."""
    valori = colori.rgb(colore)
    if valori is None or max(valori) == 0:
        return ""
    tinta, saturazione, _valore = colorsys.rgb_to_hsv(*(v / 255 for v in valori))
    if saturazione < 0.25:
        return _("bianco")
    for fine, nome in ((16, _("rosso")), (46, _("arancione")), (68, _("giallo")), (165, _("verde")), (190, _("azzurro")), (255, _("blu")),
                       (308, _("viola")), (334, _("rosa"))):
        if tinta * 360 < fine:
            return nome
    return _("rosso")


def _nomi_colori(elenco):
    """I nomi dei colori, senza ripetizioni e nell'ordine in cui sono."""
    return list(dict.fromkeys(nome for nome in map(nome_colore, elenco) if nome))


def _percento(valore):
    return f"{round(valore * 100)}%"


def ritmo(frequenza, regolare=True):
    """Ogni quanto lampeggia: "lampeggia 2 volte al secondo", "lampeggia ogni 1.5 secondi"."""
    if frequenza > VELOCE:
        return _("lampeggia velocissimo")
    if not regolare:
        if frequenza < 0.75:
            return _("lampeggia in modo irregolare, meno di una volta al secondo")
        return plurale(max(1, round(frequenza)), "lampeggia in modo irregolare, circa una volta al secondo",
                       "lampeggia in modo irregolare, circa {n} volte al secondo")
    if 0.95 <= frequenza < 1.05:
        return _("lampeggia una volta al secondo")
    if frequenza < 1:
        return _("lampeggia ogni {n} secondi").format(n=leggibile(f"{1 / frequenza:.1f}"))
    return _("lampeggia {n} volte al secondo").format(n=leggibile(f"{frequenza:.1f}" if frequenza < 10 else f"{frequenza:.0f}"))


def aspetto(led, completi=True):
    """(colore, stato, peso) di un LED: il colore può mancare, e il peso è 0 per chi cambia, 1 per chi è acceso e fermo,
    2 per chi è spento. Finché la misura non è completa non si dice fisso."""
    adesso, minimo, massimo = (led.get(chiave) or 0 for chiave in ("adesso", "min", "max"))
    if massimo < SPENTO:
        # Da spento un LED di un colore solo si sa di che colore è; di uno a più colori no.
        base = _nomi_colori(led.get("basi") or [])
        return (base[0] if len(base) == 1 else ""), _("spento"), 2
    visti = _nomi_colori(led.get("colori") or [])
    ora = nome_colore(led.get("colore")) if led.get("colore") else ""
    alterna = len(visti) > 1
    colore = ora if alterna else "".join(visti)
    frequenza = led.get("frequenza")
    escursione = massimo - minimo
    varia = _("varia fra {minimo} e {massimo}").format(minimo=_percento(minimo), massimo=_percento(massimo))
    if escursione >= CAMBIA and frequenza and minimo <= massimo / 2:
        stato = ritmo(frequenza, led.get("regolare", True))
        if len(visti) > 2:
            return "", stato + ", " + _("cambiando colore"), 0
        return _elenco(visti) if visti else "", stato, 0
    cambiato_da = led.get("cambiato_da")
    if escursione >= CAMBIA and cambiato_da is not None and minimo < 2 * SPENTO:
        acceso, colore = adesso > escursione / 2, colore or "".join(visti[:1])
        if cambiato_da < FERMO_DA:
            return colore, _("acceso da poco") if acceso else _("spento da poco"), 0
        if not acceso:
            return colore, _("spento"), 2
        return colore, _("fisso") if adesso >= PIENO else _("fisso al {quanto}").format(quanto=_percento(adesso)), 1
    if alterna:
        if len(visti) == 2:
            return "", _("alterna {uno} e {altro}").format(uno=visti[0], altro=visti[1]), 0
        return "", _("cambia colore, ora {colore}").format(colore=ora) if ora else _("cambia colore"), 0
    if escursione >= FERMO:
        return colore, varia, 0
    stato = _("fisso") if completi else _("acceso")
    if adesso < PIENO:
        stato = _("{stato} al {quanto}").format(stato=stato, quanto=_percento(adesso))
    return colore, stato, 1


def _descritto(colore, stato, con_led):
    """Lo stato di un LED: "LED bianco, fisso", o senza la parola LED, se l'ha già detta il posto."""
    if not con_led:
        return ", ".join(parte for parte in (colore, stato) if parte)
    if colore:
        return _("LED {colore}, {stato}").format(colore=colore, stato=stato)
    return _("LED {stato}").format(stato=stato)


def ordinale(n):
    """Il posto in una fila, a parole fino a sedici."""
    parole = (_("primo"), _("secondo"), _("terzo"), _("quarto"), _("quinto"), _("sesto"), _("settimo"), _("ottavo"), _("nono"), _("decimo"),
              _("undicesimo"), _("dodicesimo"), _("tredicesimo"), _("quattordicesimo"), _("quindicesimo"), _("sedicesimo"))
    return parole[n - 1] if 1 <= n <= len(parole) else _("numero {n}").format(n=n)


def _elenco(parole):
    """"primo, terzo e quinto"."""
    parole = list(parole)
    return parole[0] if len(parole) == 1 else ", ".join(parole[:-1]) + _(" e ") + parole[-1]


def _insieme(capi):
    """I nomi di più LED che fanno la stessa cosa; quelli numerati di seguito in breve: "Run, da Step 2 a Step 8"."""
    serie = {}
    for capo in capi:
        trovato = _NUMERATO.fullmatch(capo)
        chiave, numero = ((trovato[1], trovato[3]), int(trovato[2])) if trovato else ((capo, None), 0)
        serie.setdefault(chiave, []).append((numero, capo))
    parti = []
    for numerati in serie.values():
        for _passo, tratto in itertools.groupby(enumerate(sorted(numerati)), key=lambda x: x[1][0] - x[0]):
            nomi = [capo for _posto, (_numero, capo) in tratto]
            parti.extend([_("da {primo} a {ultimo}").format(primo=nomi[0], ultimo=nomi[-1])] if len(nomi) >= INSIEME else nomi)
    return ", ".join(parti)


def _tratti(led, lungo, largo):
    """I gruppi di almeno tre LED uguali, allineati e a distanza regolare, lungo un asse del pannello."""
    linee = []
    for uno in sorted(led, key=lambda x: (x[largo], x[lungo])):
        linea = next((x for x in linee if abs(x[0][largo] - uno[largo]) <= ALLINEATI and x[0].get("basi") == uno.get("basi")), None)
        if linea is None:
            linee.append([uno])
        else:
            linea.append(uno)
    trovati = []
    for linea in linee:
        linea.sort(key=lambda x: x[lungo])
        tratto = linea[:1]
        for prima, dopo in itertools.pairwise(linea):
            passo = dopo[lungo] - prima[lungo]
            if len(tratto) > 1 and abs(passo - (tratto[1][lungo] - tratto[0][lungo])) > max(2.0, 0.15 * passo):
                trovati.append(tratto)
                # L'ultimo può cominciare il tratto dopo, se quello prima è troppo corto per essere una fila.
                tratto = [prima] if len(tratto) < FILA else []
            tratto = [*tratto, dopo]
        trovati.append(tratto)
    return [tratto for tratto in trovati if len(tratto) >= FILA]


def _file(led):
    """Le file e le colonne, ognuna coi suoi LED: vince la più lunga, e un LED sta in una sola."""
    tratti = [(tratto, "fila") for tratto in _tratti(led, "x", "y")] + [(tratto, "colonna") for tratto in _tratti(led, "y", "x")]
    presi, scelte = set(), []
    for tratto, verso in sorted(tratti, key=lambda t: -len(t[0])):
        if not any(id(uno) in presi for uno in tratto):
            presi.update(id(uno) for uno in tratto)
            scelte.append((tratto, verso))
    # Prima le file, dall'alto, poi le colonne, da sinistra.
    return sorted(scelte, key=lambda s: (s[1] == "colonna", *((s[0][0]["y"], s[0][0]["x"]) if s[1] == "fila" else (s[0][0]["x"], s[0][0]["y"]))))


def _posto(led, largo, alto):
    """Dov'è sul pannello, a parole, per un LED che non è vicino a niente."""
    x, y = (led["x"] / largo if largo else 0.5), (led["y"] / alto if alto else 0.5)
    sopra = _("in alto") if y < 1 / 3 else _("in basso") if y > 2 / 3 else ""
    lato = _("a sinistra") if x < 1 / 3 else _("a destra") if x > 2 / 3 else ""
    return " ".join(parte for parte in (sopra, lato) if parte) or _("al centro")


def _disponi(dati, nome):
    """(singoli, file): i singoli sono (capo, se il capo è un nome, led), le file (titolo, led in ordine)."""
    nome = nome or (lambda _tipo, _indice, nome_rack: nome_rack)
    singoli, senza = [], []
    for led in dati.get("led") or []:
        controllo = led.get("controllo")
        if led.get("nome"):
            singoli.append((led["nome"], True, led))
        elif controllo and not nomi_personali.senza_nome(nome(controllo["tipo"], controllo["indice"], controllo.get("nome", ""))):
            singoli.append((nome(controllo["tipo"], controllo["indice"], controllo.get("nome", "")), True, led))
        elif led.get("x") is not None:
            senza.append(led)
    file = _file(senza)
    in_fila = {id(led) for tratto, _verso in file for led in tratto}
    for led in senza:
        if id(led) in in_fila:
            continue
        # Di un controllo senza nome, che si dice #5, il LED non prende il nome: si dice che ci sta sopra.
        sotto, vicino = led.get("controllo"), led.get("vicino")
        if sotto:
            capo = _("su {nome}").format(nome=nome(sotto["tipo"], sotto["indice"], sotto.get("nome", "")))
        elif vicino:
            capo = _("vicino a {nome}").format(nome=nome(vicino["tipo"], vicino["indice"], vicino.get("nome", "")))
        else:
            capo = _posto(led, dati.get("largo"), dati.get("alto"))
        singoli.append((capo, False, led))
    # Due LED con lo stesso capo si contano, o non si saprebbe quale dei due è acceso.
    quanti, visti = collections.Counter(capo for capo, _n, _l in singoli), collections.Counter()
    for posto, (capo, con_nome, led) in enumerate(singoli):
        if quanti[capo] > 1:
            visti[capo] += 1
            # Senza virgola: in un elenco di nomi sembrerebbe un altro LED.
            singoli[posto] = (_("{nome} numero {n}").format(nome=capo, n=visti[capo]), con_nome, led)
    titoli, versi, contate = [], collections.Counter(verso for _t, verso in file), collections.Counter()
    for tratto, verso in file:
        contate[verso] += 1
        if versi[verso] == 1:
            testo = _("Fila di {quanti} LED") if verso == "fila" else _("Colonna di {quanti} LED")
        else:
            testo = _("Fila {n}, di {quanti} LED") if verso == "fila" else _("Colonna {n}, di {quanti} LED")
        titoli.append((testo.format(n=contate[verso], quanti=len(tratto)), tratto))
    return singoli, titoli


def _voce(capo, con_nome, colore, stato):
    """Un LED da solo: "Run: LED bianco, fisso", "LED vicino a Out 1: verde, fisso"."""
    if con_nome:
        return f"{capo}: {_descritto(colore, stato, True)}"
    return _("LED {posto}: {stato}").format(posto=capo, stato=_descritto(colore, stato, False))


def _luce_che_corre(tratto):
    """Il posto della luce che si sposta lungo una fila, come i passi di un sequencer: almeno tre LED hanno cambiato da
    poco, nessuno lampeggia per conto suo, e adesso ce n'è acceso uno solo. None se non è così."""
    cambiati = [led for led in tratto if led.get("cambiato_da") is not None and (led.get("min") or 0) < 2 * SPENTO]
    accesi = [n for n, led in enumerate(tratto, 1) if (led.get("adesso") or 0) > max(SPENTO, (led.get("max") or 0) / 2)]
    if len(cambiati) < FILA or len(accesi) != 1 or tratto[accesi[0] - 1] not in cambiati:
        return None
    # Se si accendono tutti insieme, a lampeggiare è la fila, e la luce non va da nessuna parte.
    momenti = sorted(led["cambiato_da"] for led in cambiati)
    return accesi[0] if momenti[-1] - momenti[0] > 0.02 else None


def righe(dati, nome=None):
    """Tutti i LED, uno per riga, per l'area Display: anche quelli spenti."""
    completi = dati.get("led_completi", True)
    singoli, file = _disponi(dati, nome)
    elenco = [_voce(capo, con_nome, *aspetto(led, completi)[:2]) for capo, con_nome, led in singoli]
    for titolo, tratto in file:
        elenco.extend(f"{titolo}, {ordinale(n)}: {_descritto(*aspetto(led, completi)[:2], False)}" for n, led in enumerate(tratto, 1))
    return elenco


def frasi(dati, nome=None):
    """I LED come li dice la voce: prima quelli che cambiano, poi quelli accesi e fermi, e quanti sono gli spenti."""
    completi = dati.get("led_completi", True)
    singoli, file = _disponi(dati, nome)
    tutti = len(singoli) + sum(len(tratto) for _t, tratto in file)
    pesate, spenti, uguali = [], [], collections.defaultdict(list)
    for capo, con_nome, led in singoli:
        colore, stato, peso = aspetto(led, completi)
        if peso == 2:
            spenti.append(_voce(capo, con_nome, colore, stato))
        else:
            uguali[(peso, colore, stato)].append((capo, con_nome))
    for (peso, colore, stato), capi in uguali.items():
        if len(capi) >= INSIEME:
            pesate.append((peso, f"{_descritto(colore, stato, True)}: {_insieme(capo for capo, _n in capi)}"))
        else:
            pesate.extend((peso, _voce(capo, con_nome, colore, stato)) for capo, con_nome in capi)
    in_file_spente = 0
    for titolo, tratto in file:
        dove = _luce_che_corre(tratto)
        if dove is not None:
            colore = nome_colore(tratto[dove - 1].get("colore") or "")
            testo = _("{fila}, la luce si sposta, ora al posto {n}").format(fila=titolo, n=dove)
            pesate.append((0, f"{testo}: {colore}" if colore else testo))
            continue
        gruppi = collections.defaultdict(list)
        for n, led in enumerate(tratto, 1):
            colore, stato, peso = aspetto(led, completi)
            gruppi[(peso, colore if peso < 2 else "", stato)].append(n)
        accesi = sorted((chiave, posti) for chiave, posti in gruppi.items() if chiave[0] < 2)
        if not accesi:
            in_file_spente += len(tratto)
            continue
        pezzi = []
        for (_peso, colore, stato), posti in accesi:
            chi = _("tutti") if len(posti) == len(tratto) else _elenco(ordinale(n) for n in posti)
            pezzi.append(f"{chi}: {_descritto(colore, stato, False)}")
        restano = len(tratto) - sum(len(posti) for _c, posti in accesi)
        if restano:
            pezzi.append(_("gli altri spenti") if restano > 1 else _("l'altro spento"))
        pesate.append((accesi[0][0][0], f"{titolo}, {'; '.join(pezzi)}"))
    elenco = [testo for _peso, testo in sorted(pesate, key=lambda p: p[0])]
    quanti = len(spenti) + in_file_spente
    if quanti == 1:
        elenco.extend(spenti)
    elif quanti and quanti == tutti:
        elenco.append(_("{n} LED, tutti spenti").format(n=quanti))
    elif quanti:
        elenco.append(_("Altri {n} LED spenti").format(n=quanti))
    return elenco
