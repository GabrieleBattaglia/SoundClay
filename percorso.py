"""Il racconto del percorso del segnale: i collegamenti della griglia detti a parole.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 11.

Il racconto va dalle sorgenti all'uscita, una frase per riga, da leggere con le frecce e col
braille. Gli oggetti collegati fra loro formano un percorso; due gruppi che non si toccano sono
due percorsi, detti uno dopo l'altro. Dentro un percorso ogni oggetto si racconta dopo quelli che
gli mandano il segnale: per ogni sua uscita collegata, una riga dice dove va, sempre con le prese.
Un cavo che torna a un oggetto già raccontato è un anello di ritorno, e lo si dice. Se tutti gli
oggetti rimasti aspettano qualcuno, c'è un anello, e si riprende da un oggetto che ne fa parte. Il
racconto dice solo i collegamenti: i valori dei parametri stanno nella finestra dell'oggetto.

Dalla 0.18.0, scelta di Gabriele, in testa c'è l'elenco dei cavi, che tratta i cavi come oggetti:
ognuno si chiama con le case di partenza e d'arrivo, in quest'ordine, separate da un trattino, e
ha una riga, come "Alfa 1-Bravo 1: MIDI to CV (Out 1V/octave pitch) verso VCO (In 1V/octave pitch).". I
cavi vengono nell'ordine del racconto: per oggetto, per uscita, per arrivo. Poi il racconto.

Dalla 1.25.0, issue 10 di Gabriele del 21 dicembre 2026, il racconto va anche a ritroso, come si
legge una patch per capire perché non suona: dagli arrivi alle partenze. Ogni oggetto si racconta
prima di quelli che gli mandano il segnale, e per ogni suo ingresso collegato una riga dice da
dove arriva: "Echo 1 Audio 2, In Left riceve da Delta 1 VCA, Out Channel, cavo nero.". Un cavo che viene da
un oggetto già raccontato, cioè più vicino all'uscita, è l'anello di ritorno. I cavi tengono il
loro nome, dalla partenza all'arrivo, e vengono nell'ordine del racconto a ritroso.

Dalla 2.5.0 un ingresso può avere più cavi, e la sua riga a ritroso dice quanti sono e li elenca:
"Echo 1 Audio 2, In Left riceve 2 cavi: da Charlie 1 VCO, Out Sine, cavo nero; da Delta 1 VCA, Out Channel, cavo
nero.".

Dalla 3.1.0, chiesto da Gabriele, le case sono in alfabeto fonetico, "Bravo 2" e non "B2": la finestra è un testo che NVDA
legge da sé, e l'alfabeto che la voce di SoundClay mette negli annunci lì non arrivava. Vale anche per il braille, che di
quel testo mostra le stesse parole. E dove il segnale si divide o si riunisce lo si dice sempre: a ritroso, arrivando a un
oggetto, prima dei suoi ingressi viene la riga delle uscite che "si divide in 2"; in avanti, prima delle sue uscite, quella
dell'oggetto che "riunisce 2 strade".
"""

from collections import defaultdict

import cavi as c
import griglia as g
from lingua import _, plurale

# Un oggetto che non è nella griglia, cosa che non dovrebbe capitare, va in fondo.
_LONTANO = (10**9, 10**9)


def _posizione(griglia, oggetto):
    """Per ordinare come la griglia: per colonna, poi per riga."""
    return griglia.dove(oggetto) or _LONTANO


def nome_oggetto(griglia, oggetto):
    """"Alfa 1 MIDI to CV": la casa e il nome."""
    casa = griglia.dove(oggetto)
    return f"{g.casa_parlata(*casa)} {oggetto.detto}" if casa is not None else oggetto.detto


def _capo(griglia, nomi, oggetto, tipo, indice):
    """"Bravo 2 VCO, Out Sine": come nei cavi, con la casa in alfabeto fonetico."""
    return c.capo(griglia, nomi, oggetto, tipo, indice, scrivi_casa=g.casa_parlata)


def percorsi(griglia):
    """I gruppi di oggetti collegati fra loro, ognuno in ordine di griglia, e i gruppi in ordine
    del loro primo oggetto."""
    vicini = defaultdict(set)
    for cavo in griglia.cavi:
        vicini[cavo.da].add(cavo.a)
        vicini[cavo.a].add(cavo.da)
    visti, gruppi = set(), []
    for oggetto in sorted(vicini, key=lambda o: _posizione(griglia, o)):
        if oggetto in visti:
            continue
        gruppo, pila = [], [oggetto]
        visti.add(oggetto)
        while pila:
            corrente = pila.pop()
            gruppo.append(corrente)
            for altro in vicini[corrente]:
                if altro not in visti:
                    visti.add(altro)
                    pila.append(altro)
        gruppi.append(sorted(gruppo, key=lambda o: _posizione(griglia, o)))
    return gruppi


def _monte(prima, oggetto, fuori):
    """Tutti gli oggetti che, un passo dopo l'altro, vengono prima di questo; fuori sono quelli da non contare."""
    visti, pila = set(), [oggetto]
    while pila:
        for altro in prima[pila.pop()]:
            if altro not in visti and altro not in fuori:
                visti.add(altro)
                pila.append(altro)
    return visti


def _in_fila(griglia, gruppo, prima):
    """Gli oggetti del gruppo in fila, ognuno dopo quelli che ha in prima; fra quelli pronti, il primo della griglia. Se
    tutti aspettano qualcuno c'è un anello, e si entra da lì: da chi aspetta soltanto oggetti che a loro volta aspettano
    lui, e meglio se riceve già da uno raccontato. Fino alla 3.0.1 si poteva entrare anche da un oggetto fuori
    dall'anello, che ne riceveva soltanto, e un cavo qualsiasi passava per un anello di ritorno."""
    raccontati, risultato = set(), []
    restanti = list(gruppo)
    while restanti:
        pronti = [o for o in restanti if all(p in raccontati for p in prima[o])]
        if not pronti:
            monte = {o: _monte(prima, o, raccontati) for o in restanti}
            anelli = [o for o in restanti if all(o in monte[altro] for altro in monte[o])]
            pronti = [o for o in anelli if any(p in raccontati for p in prima[o])] or anelli
        scelto = min(pronti, key=lambda o: _posizione(griglia, o))
        risultato.append(scelto)
        raccontati.add(scelto)
        restanti.remove(scelto)
    return risultato


def ordine(griglia, gruppo):
    """Gli oggetti del gruppo nell'ordine del racconto: ognuno dopo quelli che gli mandano il segnale. Un cavo di un
    oggetto verso sé stesso non conta."""
    return _in_fila(griglia, gruppo, {o: [cv.da for cv in griglia.cavi_in(o) if cv.da is not o] for o in gruppo})


def ordine_a_ritroso(griglia, gruppo):
    """Gli oggetti del gruppo nell'ordine del racconto a ritroso: ognuno dopo quelli a cui manda il segnale."""
    return _in_fila(griglia, gruppo, {o: [cv.a for cv in griglia.cavi_out(o) if cv.a is not o] for o in gruppo})


def riga_che_riunisce(griglia, nomi, oggetto, gia_raccontati):
    """Dove più strade si riuniscono, dalle sorgenti all'uscita: "Charlie 1 Mix riunisce 2 strade: In Ch 1 da Bravo 1 VCO,
    Out Saw; In Ch 2 da Bravo 2 VCO, Out Saw.". Una strada è un'uscita che arriva qui, anche a due prese. None se è una
    sola."""
    prese = defaultdict(list)
    for cavo in sorted(griglia.cavi_in(oggetto), key=lambda cv: (cv.ingresso, _posizione(griglia, cv.da), cv.uscita)):
        prese[cavo.da, cavo.uscita].append(c.nome_porta(nomi, oggetto, "ingressi", cavo.ingresso))
    if len(prese) < 2:
        return None
    strade = []
    for (partenza, uscita), porte in prese.items():
        strada = _("{ingressi} da {partenza}").format(ingressi=_(" e ").join(_("In {porta}").format(porta=porta) for porta in porte),
                                                      partenza=_capo(griglia, nomi, partenza, "uscite", uscita))
        if partenza is oggetto or partenza not in gia_raccontati:
            strada += ", " + _("anello di ritorno")
        strade.append(strada)
    return _("{oggetto} riunisce {n} strade: {strade}.").format(oggetto=nome_oggetto(griglia, oggetto), n=len(strade), strade="; ".join(strade))


def righe_dell_oggetto_a_ritroso(griglia, nomi, oggetto, gia_raccontati):
    """Una riga per ogni ingresso collegato: "Echo 1 Audio 2, In Left riceve da Delta 1 VCA, Out Channel,
    cavo nero.". gia_raccontati sono gli oggetti detti prima, più vicini all'uscita."""
    per_ingresso = defaultdict(list)
    for cavo in griglia.cavi_in(oggetto):
        testo = _("da {partenza}, {colore}").format(partenza=_capo(griglia, nomi, cavo.da, "uscite", cavo.uscita), colore=c.colore(cavo))
        if cavo.da is oggetto or cavo.da in gia_raccontati:
            testo += ", " + _("anello di ritorno")
        per_ingresso[cavo.ingresso].append(testo)
    righe = []
    for ingresso, partenze in per_ingresso.items():
        arrivo = _capo(griglia, nomi, oggetto, "ingressi", ingresso)
        if len(partenze) == 1:
            righe.append(_("{arrivo} riceve {partenza}.").format(arrivo=arrivo, partenza=partenze[0]))
        else:
            righe.append(_("{arrivo} riceve {n} cavi: {partenze}.").format(arrivo=arrivo, n=len(partenze), partenze="; ".join(partenze)))
    return righe


def _destinazione(griglia, nomi, cavi, di_ritorno):
    """I cavi verso uno stesso oggetto: "Echo 1 Audio 2, In Left, cavo rosso, e In Right, cavo giallo"."""
    arrivo = cavi[0].a
    testo = _capo(griglia, nomi, arrivo, "ingressi", cavi[0].ingresso) + ", " + c.colore(cavi[0])
    for cavo in cavi[1:]:
        testo += ", " + _("e In {porta}, {colore}").format(porta=c.nome_porta(nomi, arrivo, "ingressi", cavo.ingresso), colore=c.colore(cavo))
    if arrivo is cavi[0].da or arrivo in di_ritorno:
        testo += ", " + _("anello di ritorno")
    return testo


def righe_dell_oggetto(griglia, nomi, oggetto, di_ritorno, solo_divise=False):
    """Una riga per ogni uscita collegata: "Alfa 1 MIDI to CV, Out Gate va a Delta 2 ADSR, In Gate.", o,
    verso più oggetti, "si divide in 2: a ...; a ...". di_ritorno sono gli oggetti a cui un cavo torna indietro. Con
    solo_divise, per il racconto a ritroso, ci sono soltanto le uscite che si dividono."""
    per_uscita = defaultdict(list)
    for cavo in griglia.cavi_out(oggetto):
        per_uscita[cavo.uscita].append(cavo)
    righe = []
    for uscita in sorted(per_uscita):
        per_arrivo = defaultdict(list)
        for cavo in sorted(per_uscita[uscita], key=lambda cv: (_posizione(griglia, cv.a), cv.ingresso)):
            per_arrivo[cavo.a].append(cavo)
        partenza = _capo(griglia, nomi, oggetto, "uscite", uscita)
        mete = [_destinazione(griglia, nomi, cavi, di_ritorno) for cavi in per_arrivo.values()]
        if len(mete) == 1 and solo_divise:
            continue
        if len(mete) == 1:
            righe.append(_("{partenza} va a {meta}.").format(partenza=partenza, meta=mete[0]))
        else:
            righe.append(_("{partenza} si divide in {n}: {mete}.").format(
                partenza=partenza, n=len(mete), mete="; ".join(_("a {meta}").format(meta=m) for m in mete)))
    return righe


def nome_cavo(griglia, cavo):
    """"Alfa 1-Bravo 1": la casa di partenza e quella d'arrivo."""
    casa_da, casa_a = griglia.dove(cavo.da), griglia.dove(cavo.a)
    da = g.casa_parlata(*casa_da) if casa_da is not None else "?"
    a = g.casa_parlata(*casa_a) if casa_a is not None else "?"
    return f"{da}-{a}"


def riga_del_cavo(griglia, nomi, cavo):
    """"Alfa 1-Bravo 1, cavo rosso: MIDI to CV (Out 1V/octave pitch) verso VCO (In 1V/octave pitch)."."""
    return _("{cavo}, {colore}: {da} (Out {uscita}) verso {a} (In {ingresso}).").format(
        cavo=nome_cavo(griglia, cavo), colore=c.colore(cavo), da=cavo.da.detto, uscita=c.nome_porta(nomi, cavo.da, "uscite", cavo.uscita),
        a=cavo.a.detto, ingresso=c.nome_porta(nomi, cavo.a, "ingressi", cavo.ingresso))


def cavi_in_ordine(griglia, gruppi, a_ritroso=False):
    """I cavi nell'ordine del racconto: percorso per percorso, oggetto per oggetto, poi per
    uscita e per casa e presa d'arrivo. A ritroso, per oggetto d'arrivo e per presa."""
    risultato = []
    for gruppo in gruppi:
        if a_ritroso:
            for oggetto in ordine_a_ritroso(griglia, gruppo):
                risultato.extend(sorted(griglia.cavi_in(oggetto), key=lambda cv: cv.ingresso))
            continue
        for oggetto in ordine(griglia, gruppo):
            risultato.extend(sorted(griglia.cavi_out(oggetto), key=lambda cv: (cv.uscita, _posizione(griglia, cv.a), cv.ingresso)))
    return risultato


def _elenco(griglia, oggetti):
    return "; ".join(nome_oggetto(griglia, o) for o in oggetti)


def righe_del_percorso(griglia, nomi, gruppo, a_ritroso=False):
    """Il racconto di un percorso: partenze, una riga per uscita collegata, arrivi. A ritroso:
    arrivi, una riga per ingresso collegato, partenze. Dalla 3.1.0, chiesto da Gabriele, dice in tutti e due i versi dove
    il segnale si divide e dove più strade si riuniscono: prima a ritroso le divisioni non si sentivano."""
    cavi = [cv for cv in griglia.cavi if cv.da in gruppo]
    righe = []
    partenze = [o for o in gruppo if not any(cv.da is not o for cv in griglia.cavi_in(o))]
    # Dalla 1.25.0, come le partenze, un cavo verso sé stesso non toglie un oggetto dagli arrivi.
    arrivi = [o for o in gruppo if not any(cv.a is not o for cv in griglia.cavi_out(o))]
    if a_ritroso:
        if arrivi:
            righe.append(_("Arrivi: {oggetti}.").format(oggetti=_elenco(griglia, arrivi)))
        else:
            righe.append(_("Nessun arrivo: il percorso finisce in un anello."))
        raccontati = set()
        for oggetto in ordine_a_ritroso(griglia, gruppo):
            righe.extend(righe_dell_oggetto(griglia, nomi, oggetto, set(gruppo) - raccontati, solo_divise=True))
            righe.extend(righe_dell_oggetto_a_ritroso(griglia, nomi, oggetto, raccontati))
            raccontati.add(oggetto)
        if partenze:
            righe.append(_("Partenze: {oggetti}.").format(oggetti=_elenco(griglia, partenze)))
        return righe, len(cavi)
    if partenze:
        righe.append(_("Partenze: {oggetti}.").format(oggetti=_elenco(griglia, partenze)))
    else:
        righe.append(_("Nessuna partenza: il percorso comincia da un anello."))
    raccontati = set()
    for oggetto in ordine(griglia, gruppo):
        riunisce = riga_che_riunisce(griglia, nomi, oggetto, raccontati)
        if riunisce is not None:
            righe.append(riunisce)
        righe.extend(righe_dell_oggetto(griglia, nomi, oggetto, raccontati))
        raccontati.add(oggetto)
    if arrivi:
        righe.append(_("Arrivi: {oggetti}.").format(oggetti=_elenco(griglia, arrivi)))
    return righe, len(cavi)


def racconto(griglia, nomi, a_ritroso=False):
    """Il racconto intero, come elenco di righe; a_ritroso dagli arrivi alle partenze."""
    gruppi = percorsi(griglia)
    oggetti = [o for _casa, o in sorted(griglia.case.items(), key=lambda voce: voce[0])]
    collegati = {o for gruppo in gruppi for o in gruppo}
    senza = [o for o in oggetti if o not in collegati]
    if not gruppi:
        righe = [_("Nessun cavo: il segnale non ha ancora un percorso. I cavi si fanno con Ctrl+Invio e Shift+Invio.")]
    else:
        righe = [_("Elenco dei cavi: {n}.").format(n=len(griglia.cavi))]
        righe.extend(riga_del_cavo(griglia, nomi, cavo) for cavo in cavi_in_ordine(griglia, gruppi, a_ritroso))
        intestazione = _("Percorso del segnale, dall'uscita alle sorgenti: {oggetti} collegati, {cavi}.") if a_ritroso else \
            _("Percorso del segnale: {oggetti} collegati, {cavi}.")
        righe.append(intestazione.format(
            oggetti=plurale(len(collegati), "{n} oggetto", "{n} oggetti"), cavi=plurale(len(griglia.cavi), "{n} cavo", "{n} cavi")))
        if len(gruppi) > 1:
            righe.append(_("I percorsi sono {n}, separati fra loro.").format(n=len(gruppi)))
        for numero, gruppo in enumerate(gruppi, 1):
            corpo, quanti = righe_del_percorso(griglia, nomi, gruppo, a_ritroso)
            if len(gruppi) > 1:
                righe.append(_("Percorso {numero}: {oggetti}, {cavi}.").format(
                    numero=numero, oggetti=plurale(len(gruppo), "{n} oggetto", "{n} oggetti"), cavi=plurale(quanti, "{n} cavo", "{n} cavi")))
            righe.extend(corpo)
    if senza:
        righe.append(_("Senza cavi: {oggetti}.").format(oggetti=_elenco(griglia, senza)))
    return righe
