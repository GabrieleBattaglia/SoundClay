"""I LED del pannello detti a parole: "Run: LED bianco, fisso", "Fila di 8 LED, quarto: blu, lampeggia 2 volte al secondo".

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026 con la 2.24.0, chiesto da Gabriele: F9 e l'area Display del Fronte dicono di ogni LED il
colore, se è spento, fisso o lampeggia, e quante volte al secondo.

Il ponte misura ogni LED per tre secondi al massimo, e dice su quale controllo sta. Il nome di un LED è quello che gli
ha dato il suo autore, o quello del controllo su cui è disegnato; altrimenti si dice dov'è, il suo posto in una fila o
il controllo più vicino, e mai un nome indovinato.

Dalla 3.4.0, issue 25, l'area Display finisce con una riga per la barra braille, riga_braille: un segno per LED.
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
# Le luminosità sono quelle che si vedono sullo schermo.
SPENTO = 0.1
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
# Una luce che corre lungo una fila: quanti secondi il LED di prima può restare acceso con quello dopo, e quanti la
# fila può restare al buio fra l'uno e l'altro.
CODA, BUIO = 0.08, 0.1
# Quanto due LED della stessa fila possono non essere allineati, in punti del pannello.
ALLINEATI = 1.5
# La riga braille: di quanti caratteri è un blocco, e quanti blocchi al massimo; e per quanti secondi un LED spento
# resta maiuscolo, perché lo si è visto acceso. Decisi da Gabriele il 29 dicembre 2026.
BLOCCO, BLOCCHI = 40, 3
RICORDA = 30.0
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
    # Rosso e blu accesi insieme fanno un viola chiaro: fra il blu e il viola basta meno tinta per non essere bianco.
    if saturazione < (0.19 if 0.6 <= tinta < 334 / 360 else 0.25):
        return _("bianco")
    for fine, nome in ((16, _("rosso")), (44, _("arancione")), (68, _("giallo")), (165, _("verde")), (190, _("azzurro")), (255, _("blu")),
                       (308, _("viola")), (334, _("rosa"))):
        if tinta * 360 < fine:
            return nome
    return _("rosso")


def _nomi_colori(elenco):
    """I nomi dei colori, senza ripetizioni e nell'ordine in cui sono."""
    return list(dict.fromkeys(nome for nome in map(nome_colore, elenco) if nome))


def _percento(valore):
    return f"{round(valore * 100)}%"


def _volte(frequenza):
    """"2 volte al secondo", "una volta al secondo", "ogni 1.5 secondi"."""
    if 0.95 <= frequenza < 1.05:
        return _("una volta al secondo")
    if frequenza < 1:
        return _("ogni {n} secondi").format(n=leggibile(f"{1 / frequenza:.1f}"))
    return _("{n} volte al secondo").format(n=leggibile(f"{frequenza:.1f}" if frequenza < 10 else f"{frequenza:.0f}"))


def ritmo(frequenza, regolare=True, intervalli=None):
    """Ogni quanto lampeggia: "lampeggia 2 volte al secondo", "lampeggia ogni 1.5 secondi". Con un intervallo solo, cioè
    con due lampi visti, non si può sapere se è regolare, e si dice circa."""
    if frequenza > VELOCE:
        return _("lampeggia velocissimo")
    circa = intervalli == 1
    if not regolare and not circa:
        if frequenza < 0.75:
            return _("lampeggia in modo irregolare, meno di una volta al secondo")
        return plurale(max(1, round(frequenza)), "lampeggia in modo irregolare, circa una volta al secondo",
                       "lampeggia in modo irregolare, circa {n} volte al secondo")
    return (_("lampeggia circa {quanto}") if circa else _("lampeggia {quanto}")).format(quanto=_volte(frequenza))


def _che_fa(led):
    """(che cosa fa, i nomi dei colori) di un LED, da una lettura: lo stesso giudizio per le parole di aspetto e per i
    segni della riga braille. Se non lampeggia conta com'è adesso, col colore di adesso, e non quello che ha fatto prima."""
    adesso, minimo, massimo = (led.get(chiave) or 0 for chiave in ("adesso", "min", "max"))
    visti, cambiato_da = _nomi_colori(led.get("colori") or []), led.get("cambiato_da")
    if led.get("frequenza"):
        return "lampeggia", visti
    da_poco = massimo - minimo >= CAMBIA and cambiato_da is not None and cambiato_da < FERMO_DA
    if adesso < SPENTO:
        # Da spento un LED di un colore solo si sa di che colore è; di uno a più colori no.
        base = _nomi_colori(led.get("basi") or [])
        return "spento da poco" if da_poco else "spento", base if len(base) == 1 else []
    colore = _nomi_colori([led.get("colore")])
    colore_da = led.get("colore_da")
    ha_cambiato = len(visti) > 1 and colore_da is not None and colore_da < FERMO_DA
    # Andata e ritorno una volta sola, che sono due cambi, non è ancora alternare.
    if ha_cambiato and (led.get("cambi_di_colore") or 0) > 2:
        return "alterna" if len(visti) == 2 else "cambia colore", visti
    # Si muove ancora, e non per un cambio di adesso: è un livello che sale e scende.
    if (led.get("mosso") or 0) >= FERMO and (cambiato_da is None or cambiato_da >= 0.7):
        return "varia", colore
    if da_poco:
        return "acceso da poco", colore
    return "cambiato da poco" if ha_cambiato else "fermo", colore


def _fra(led):
    """Fra quanto e quanto varia la luminosità di chi si muove senza spegnersi."""
    return led.get("min_ora", led.get("min") or 0), led.get("max_ora", led.get("max") or 0)


def aspetto(led, completi=True):
    """(colore, stato, peso) di un LED: il colore può mancare, e il peso è 0 per chi cambia, 1 per chi è acceso e fermo,
    2 per chi è spento. Finché la misura non è completa non si dice fisso."""
    che, nomi = _che_fa(led)
    adesso, colore = led.get("adesso") or 0, nomi[0] if nomi else ""
    if che == "lampeggia":
        stato = ritmo(led["frequenza"], led.get("regolare", True), led.get("intervalli"))
        if len(nomi) > 2:
            return "", stato + ", " + _("cambiando colore"), 0
        return _elenco(nomi) if nomi else "", stato, 0
    if che == "spento da poco":
        return colore, _("spento da poco"), 0
    if che == "spento":
        return colore, _("spento"), 2
    if che == "alterna":
        return "", _("alterna {uno} e {altro}").format(uno=nomi[0], altro=nomi[1]), 0
    if che == "cambia colore":
        return "", _("cambia colore, ora {colore}").format(colore=nome_colore(led.get("colore"))), 0
    if che == "varia":
        minimo, massimo = _fra(led)
        return colore, _("varia fra {minimo} e {massimo}").format(minimo=_percento(minimo), massimo=_percento(massimo)), 0
    pieno, quanto = adesso >= PIENO, _percento(adesso)
    if che == "acceso da poco":
        return colore, _("acceso da poco") if pieno else _("al {quanto} da poco").format(quanto=quanto), 0
    if che == "cambiato da poco":
        return colore, _("cambiato da poco"), 0
    stato = _("fisso") if completi else _("acceso")
    return colore, stato if pieno else _("{stato} al {quanto}").format(stato=stato, quanto=quanto), 1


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
    """(singoli, file): i singoli sono (capo, posto, led), dove posto è vuoto se il capo è un nome; le file sono (titolo,
    led in ordine)."""
    nome = nome or (lambda _tipo, _indice, nome_rack: nome_rack)
    singoli, senza = [], []
    for led in dati.get("led") or []:
        controllo = led.get("controllo")
        if led.get("nome"):
            singoli.append((led["nome"], "", led))
        elif controllo and not nomi_personali.senza_nome(nome(controllo["tipo"], controllo["indice"], controllo.get("nome", ""))):
            singoli.append((nome(controllo["tipo"], controllo["indice"], controllo.get("nome", "")), "", led))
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
        singoli.append((capo, capo, led))
    # Due LED con lo stesso capo si contano, o non si saprebbe quale dei due è acceso.
    quanti, visti = collections.Counter(capo for capo, _p, _l in singoli), collections.Counter()
    for quale, (capo, posto, led) in enumerate(singoli):
        if quanti[capo] > 1:
            visti[capo] += 1
            # Senza virgola: in un elenco di nomi sembrerebbe un altro LED.
            singoli[quale] = (_("{nome} numero {n}").format(nome=capo, n=visti[capo]), posto, led)
    titoli, versi, contate = [], collections.Counter(verso for _t, verso in file), collections.Counter()
    for tratto, verso in file:
        contate[verso] += 1
        if versi[verso] == 1:
            testo = _("Fila di {quanti} LED") if verso == "fila" else _("Colonna di {quanti} LED")
        else:
            testo = _("Fila {n}, di {quanti} LED") if verso == "fila" else _("Colonna {n}, di {quanti} LED")
        titoli.append((testo.format(n=contate[verso], quanti=len(tratto)), tratto))
    return singoli, titoli


def _voce(capo, posto, colore, stato):
    """Un LED da solo: "Run: LED bianco, fisso", "LED vicino a Out 1: verde, fisso"."""
    if not posto:
        return f"{capo}: {_descritto(colore, stato, True)}"
    return _("LED {posto}: {stato}").format(posto=capo, stato=_descritto(colore, stato, False))


def _chi(capi):
    """Chi sono i LED che fanno la stessa cosa: i nomi, e di quelli senza nome quanti stanno in ogni posto."""
    posti = collections.Counter(posto for _capo, posto in capi if posto)
    parti = [_insieme(capo for capo, posto in capi if not posto)]
    parti.extend(f"{quanti} {posto}" if quanti > 1 else next(capo for capo, p in capi if p == posto) for posto, quanti in posti.items())
    return ", ".join(parte for parte in parti if parte)


def _luce_che_corre(tratto):
    """(posto, ritmo) della luce che si sposta lungo una fila, come i passi di un sequencer, o None. Dev'essere sempre una
    sola: in tutto il tempo guardato mai due LED accesi insieme, a parte la coda di chi si spegne piano; adesso ce n'è
    uno, e ci è arrivata da almeno altri due senza restare al buio. Nel dubbio non è lei: LED che lampeggiano ognuno per
    conto suo, come quelli di un divisore o di un misuratore di livello, vanno detti uno per uno."""
    accese = sorted(((da, a, n) for n, led in enumerate(tratto, 1) for da, a in led.get("accensioni") or []), reverse=True)
    if not accese or accese[-1][1] > 0 or any(dopo[0] > prima[1] + CODA for prima, dopo in itertools.pairwise(accese)):
        return None
    # Due che si accendono nello stesso istante, come le uscite di un divisore, non si passano la luce.
    if any(prima[2] != dopo[2] and prima[0] - dopo[0] < 0.02 and prima[0] < accese[0][0] - 0.02 for prima, dopo in itertools.pairwise(accese)):
        return None
    pieno = max(led.get("max") or 0 for led in tratto)
    if any(not led.get("accensioni") and (led.get("adesso") or 0) >= 0.7 * pieno for led in tratto):
        return None
    # All'indietro, da quella di adesso, finché la fila non è rimasta al buio.
    catena = accese[-1:]
    for prima in reversed(accese[:-1]):
        if prima[1] > catena[0][0] + BUIO:
            break
        catena.insert(0, prima)
    if len({n for _da, _a, n in catena}) < FILA:
        return None
    passi = [prima[0] - dopo[0] for prima, dopo in itertools.pairwise(catena)]
    # Il sequencer si è fermato, e la luce è lì da troppo tempo; o va tanto veloce che nessuno la vede spostarsi.
    if catena[-1][0] > 1.8 * max(passi) + 0.05 or sum(passi) < len(passi) / VELOCE:
        return None
    # Una luce già accesa quando si è cominciato a guardare può essere lì da prima, e per il ritmo non vale.
    interi = [passo for passo, (da, _a, _n) in zip(passi, catena, strict=False) if da < accese[0][0] - 0.02]
    regolari = len(interi) >= 2 and max(interi) <= 1.3 * min(interi) + 0.015
    return catena[-1][2], _volte(len(interi) / sum(interi)) if regolari else ""


def righe(dati, nome=None):
    """Tutti i LED, uno per riga, per l'area Display: anche quelli spenti."""
    completi = dati.get("led_completi", True)
    singoli, file = _disponi(dati, nome)
    elenco = [_voce(capo, posto, *aspetto(led, completi)[:2]) for capo, posto, led in singoli]
    for titolo, tratto in file:
        elenco.extend(f"{titolo}, {ordinale(n)}: {_descritto(*aspetto(led, completi)[:2], False)}" for n, led in enumerate(tratto, 1))
    return elenco


def frasi(dati, nome=None):
    """I LED come li dice la voce: prima quelli che cambiano, poi quelli accesi e fermi, e quanti sono gli spenti."""
    completi = dati.get("led_completi", True)
    singoli, file = _disponi(dati, nome)
    tutti = len(singoli) + sum(len(tratto) for _t, tratto in file)
    pesate, spenti, uguali = [], [], collections.defaultdict(list)
    for capo, posto, led in singoli:
        colore, stato, peso = aspetto(led, completi)
        if peso == 2:
            spenti.append(_voce(capo, posto, colore, stato))
        else:
            uguali[(peso, colore, stato)].append((capo, posto))
    for (peso, colore, stato), capi in uguali.items():
        if len(capi) >= INSIEME:
            pesate.append((peso, f"{_descritto(colore, stato, True)}: {_chi(capi)}"))
        else:
            pesate.extend((peso, _voce(capo, posto, colore, stato)) for capo, posto in capi)
    in_file_spente = 0
    for titolo, tratto in file:
        corre = _luce_che_corre(tratto)
        if corre is not None:
            dove, quanto = corre
            colore = nome_colore(tratto[dove - 1].get("colore") or "")
            testo = (_("{fila}, la luce si sposta {quanto}, ora al posto {n}") if quanto else _("{fila}, la luce si sposta, ora al posto {n}")).format(
                fila=titolo, quanto=quanto, n=dove)
            testo = f"{testo}: {colore}" if colore else testo
            # Gli altri possono restare accesi più deboli, come i passi attivi: si guarda il minimo, perché su quello di
            # prima la luce è appena passata.
            restano = collections.defaultdict(list)
            for n, led in enumerate(tratto, 1):
                if n != dove and (led.get("min") or 0) >= SPENTO:
                    restano[_percento(led["min"])].append(n)
            for quanto, posti in restano.items():
                chi = _("gli altri") if len(posti) == len(tratto) - 1 else _elenco(ordinale(n) for n in posti)
                testo += "; " + _("{chi}: sempre al {quanto}").format(chi=chi, quanto=quanto)
            pesate.append((0, testo))
            continue
        gruppi = collections.defaultdict(list)
        for n, led in enumerate(tratto, 1):
            colore, stato, peso = aspetto(led, completi)
            gruppi[(peso, colore if peso < 2 else "", stato)].append(n)
        accesi = sorted(((chiave, posti) for chiave, posti in gruppi.items() if chiave[0] < 2), key=lambda g: (g[0][0], g[1]))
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


# La riga braille, issue 25 di Gabriele: un segno per LED, nell'ordine delle righe del Display.


def lettere_dei_colori():
    """La lettera di ogni colore: una sola per colore, e sempre una di quelle del suo nome."""
    return {_("bianco"): "B", _("rosso"): "R", _("arancione"): "A", _("giallo"): "G", _("verde"): "V", _("azzurro"): "Z", _("blu"): "U",
            _("viola"): "L", _("rosa"): "S"}


def _lettere(nomi):
    """La lettera di un colore, o le due di chi ne ha due, sempre nello stesso ordine perché la riga non balli; X se sono
    di più, o se il colore non si sa."""
    lettere = lettere_dei_colori()
    return "".join(sorted(lettere[nome] for nome in nomi)) if 1 <= len(nomi) <= 2 else "X"


def _decimi(minimo, massimo):
    """La luminosità in decimi, da mettere dopo il segno: "4", "2-8", o niente per chi è al massimo."""
    da, a = round(minimo * 10), round(massimo * 10)
    if da != a:
        return f"{da}-{a}"
    return "" if a >= 10 else str(a)


class Memoria:
    """Quando ogni LED di un modulo è stato visto acceso l'ultima volta, e di che colore: il ponte ricorda pochi secondi,
    e la riga braille ne vuole trenta. La tiene la finestra dell'oggetto, finché è aperta."""

    def __init__(self):
        self._visti = []

    def guarda(self, elenco, ora):
        """Aggiunge una lettura, fatta all'istante ora, in secondi."""
        if len(elenco) != len(self._visti):
            self._visti = [(None, "") for _led in elenco]
        for n, led in enumerate(elenco):
            quando, colore = self._visti[n]
            if (led.get("adesso") or 0) >= SPENTO:
                quando = ora
                colore = next(iter(_nomi_colori([led.get("colore")])), colore)
            elif (led.get("max") or 0) - (led.get("min") or 0) >= CAMBIA:
                # Un lampo fra una lettura e l'altra: è spento adesso, ma il ponte l'ha visto acceso.
                lampo = ora - (led.get("cambiato_da") or 0)
                quando = lampo if quando is None else max(quando, lampo)
                colore = colore or next(iter(_nomi_colori(led.get("colori") or [])), "")
            self._visti[n] = quando, colore

    def di(self, n, ora):
        """(visto acceso negli ultimi trenta secondi, il suo ultimo colore) del LED n."""
        quando, colore = self._visti[n]
        return quando is not None and ora - quando <= RICORDA, colore


def _segno(led, visto, ultimo_colore):
    """Un LED in pochi caratteri. Lo schema è di Gabriele, e sta nel manuale: g spento, G spento ma visto acceso, <G>
    spento da poco, >G< acceso o cambiato da poco, [G] fisso, {G} lampeggia o alterna, (G)3 lampeggia a 3 Hz."""
    che, nomi = _che_fa(led)
    if che in ("spento", "spento da poco"):
        lettera = _lettere(nomi or ([ultimo_colore] if ultimo_colore else []))
        if che == "spento da poco":
            return f"<{lettera}>"
        return lettera if visto else lettera.lower()
    lettere, adesso = _lettere(nomi), led.get("adesso") or 0
    if che == "lampeggia":
        frequenza = led["frequenza"]
        # Velocissimo o irregolare, i lampi non si contano; con due soli lampi la frequenza è circa quella.
        if frequenza > VELOCE or not (led.get("regolare", True) or led.get("intervalli") == 1):
            return f"{{{lettere}}}"
        return f"({lettere}){leggibile(f'{frequenza:.1f}')}"
    if che in ("alterna", "cambia colore"):
        return f"{{{lettere}}}"
    if che == "varia":
        return f"[{lettere}]{_decimi(*_fra(led))}"
    quanto = "" if adesso >= PIENO else _decimi(adesso, adesso)
    return f"[{lettere}]{quanto}" if che == "fermo" else f">{lettere}<{quanto}"


def _in_blocchi(segni):
    """I segni in blocchi da 40 caratteri, senza spezzarne uno fra due."""
    blocchi = [""]
    for segno in segni:
        if len(blocchi[-1]) + len(segno) > BLOCCO:
            blocchi.append("")
        blocchi[-1] += segno
    return blocchi


def riga_braille(dati, nome, memoria, ora):
    """L'ultima riga del Display, per la barra braille: tutti i LED da sinistra a destra, nell'ordine delle loro righe, in
    uno, due o tre blocchi da 40 caratteri. Se non ci stanno tutti, in fondo c'è quanti ne restano fuori, come "+12".
    Vuota se il modulo non ha LED. memoria è quella del modulo, e ora l'istante della lettura, in secondi."""
    elenco = dati.get("led") or []
    memoria.guarda(elenco, ora)
    ricordi = {id(led): memoria.di(n, ora) for n, led in enumerate(elenco)}
    singoli, file = _disponi(dati, nome)
    in_ordine = [led for _capo, _dove, led in singoli] + [led for _titolo, tratto in file for led in tratto]
    segni = [_segno(led, *ricordi[id(led)]) for led in in_ordine]
    blocchi, fuori = _in_blocchi(segni), max(0, len(segni) - BLOCCO * BLOCCHI)
    while len(blocchi) > BLOCCHI:
        fuori += 1
        blocchi = _in_blocchi([*segni[:-fuori], f"+{fuori}"])
    return "".join(blocco.ljust(BLOCCO) for blocco in blocchi[:-1]) + blocchi[-1]
