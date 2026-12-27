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
dove arriva: "Echo 1 Audio 2, In Left riceve da Delta 1 VCA, Out Channel, cavo nero.". Gli anelli di
ritorno, dalla 3.1.0, sono gli stessi cavi dell'altro verso. I cavi tengono il loro nome, dalla
partenza all'arrivo, e vengono nell'ordine del racconto a ritroso.

Dalla 2.5.0 un ingresso può avere più cavi, e la sua riga a ritroso dice quanti sono e li elenca:
"Echo 1 Audio 2, In Left riceve 2 cavi: da Charlie 1 VCO, Out Sine, cavo nero; da Delta 1 VCA, Out Channel, cavo
nero.".

Dalla 3.1.0, chiesto da Gabriele, le case sono in alfabeto fonetico, "Bravo 2" e non "B2": la finestra è un testo che NVDA
legge da sé, e l'alfabeto che la voce di SoundClay mette negli annunci lì non arrivava. Vale anche per il braille, che di
quel testo mostra le stesse parole. E dove il segnale si divide o si riunisce lo si dice sempre: a ritroso, arrivando a un
oggetto, prima dei suoi ingressi vengono le uscite che "si divide in 2" e poi che "riunisce 2 strade"; in avanti le strade
riunite, coi loro ingressi, vengono prima delle uscite. L'anello si guarda fra gli oggetti: quale ingresso di un modulo
agisca su quale uscita SoundClay non lo sa.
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


def _in_testa(prima, oggetti):
    """I gruppi di oggetti che non aspettano nessuno, fra questi, fuori dal loro gruppo. Chi si aspetta a vicenda, cioè un
    anello, sta nello stesso gruppo; un oggetto pronto è un gruppo da solo. È l'algoritmo di Kosaraju, in due passate."""
    dentro, dopo = set(oggetti), defaultdict(list)
    for oggetto in oggetti:
        for altro in prima[oggetto]:
            if altro in dentro:
                dopo[altro].append(oggetto)
    visti, finiti = set(), []
    for inizio in oggetti:
        if inizio in visti:
            continue
        visti.add(inizio)
        pila = [(inizio, iter(dopo[inizio]))]
        while pila:
            oggetto, altri = pila[-1]
            prossimo = next((o for o in altri if o not in visti), None)
            if prossimo is None:
                finiti.append(oggetto)
                pila.pop()
            else:
                visti.add(prossimo)
                pila.append((prossimo, iter(dopo[prossimo])))
    numero, gruppi = {}, []
    for inizio in reversed(finiti):
        if inizio in numero:
            continue
        numero[inizio], gruppo = len(gruppi), [inizio]
        for oggetto in gruppo:  # il gruppo cresce mentre lo si scorre
            for altro in prima[oggetto]:
                if altro in dentro and altro not in numero:
                    numero[altro] = len(gruppi)
                    gruppo.append(altro)
        gruppi.append(gruppo)
    return [gruppo for n, gruppo in enumerate(gruppi) if all(numero.get(altro, n) == n for oggetto in gruppo for altro in prima[oggetto])]


def _in_fila(griglia, gruppo, prima, ultimi=()):
    """Gli oggetti del gruppo in fila, ognuno dopo quelli che ha in prima; fra quelli pronti, il primo della griglia. Se
    tutti aspettano qualcuno c'è un anello, e si entra da un oggetto che ne fa parte, meglio se riceve già da uno
    raccontato. Quelli in ultimi aspettano che non ce ne siano altri pronti. Fino alla 3.0.1 si poteva entrare anche da un oggetto a valle dell'anello, e un cavo qualsiasi passava per
    un anello di ritorno."""
    raccontati, risultato = set(), []
    restanti = list(gruppo)
    while restanti:
        pronti = [o for o in restanti if all(p in raccontati for p in prima[o])]
        if not pronti:
            anelli = [o for testa in _in_testa(prima, restanti) for o in testa]
            pronti = [o for o in anelli if any(p in raccontati for p in prima[o])] or anelli
        scelto = min(pronti, key=lambda o: (o in ultimi, _posizione(griglia, o)))
        risultato.append(scelto)
        raccontati.add(scelto)
        restanti.remove(scelto)
    return risultato


def entrate(griglia, gruppo):
    """Per ogni oggetto, quelli che gli mandano il segnale. Un cavo di un oggetto verso sé stesso non conta."""
    return {o: [cv.da for cv in griglia.cavi_in(o) if cv.da is not o] for o in gruppo}


def uscite(griglia, gruppo):
    """Per ogni oggetto, quelli a cui manda il segnale."""
    return {o: [cv.a for cv in griglia.cavi_out(o) if cv.a is not o] for o in gruppo}


def giro(griglia, gruppo, a_ritroso=False):
    """Gli oggetti nell'ordine del racconto, e i cavi che sono anelli di ritorno. Quali cavi tornano indietro si decide
    una volta sola, partendo dalle sorgenti: sono quelli verso un oggetto già raccontato. A ritroso sono gli stessi, e
    l'ordine li salta: ognuno viene dopo quelli a cui manda il segnale. Se in un anello il segnale entra da più punti, da
    dove comincia lo dice la griglia, e il cavo segnato può essere la mandata. Decidendolo da capo a ritroso, di un VCF col Delay
    che gli rientra era detto anello il cavo di mandata."""
    fila = _in_fila(griglia, gruppo, entrate(griglia, gruppo))
    posto = {oggetto: n for n, oggetto in enumerate(fila)}
    ritorni = {cv for oggetto in fila for cv in griglia.cavi_out(oggetto) if posto[cv.da] >= posto[cv.a]}
    if a_ritroso:
        dopo = {o: [cv.a for cv in griglia.cavi_out(o) if cv not in ritorni] for o in gruppo}
        # Un Delay che manda soltanto indietro, senza i ritorni, sembra un arrivo: si comincia dagli arrivi veri, o dagli
        # anelli dove il segnale finisce.
        arrivi = {o for testa in _in_testa(uscite(griglia, gruppo), gruppo) for o in testa}
        fila = _in_fila(griglia, gruppo, dopo, ultimi={o for o in gruppo if not dopo[o]} - arrivi)
    return fila, ritorni


def _a(meta):
    """"a Bravo 1 VCO", "ad Alfa 1 VCO"."""
    return (_("ad {meta}") if meta.startswith("A") else _("a {meta}")).format(meta=meta)


def _strade(griglia, oggetto):
    """Le strade che arrivano all'oggetto: ogni uscita che gli manda il segnale, coi cavi, in ordine di presa."""
    strade = defaultdict(list)
    for cavo in sorted(griglia.cavi_in(oggetto), key=lambda cv: (cv.ingresso, _posizione(griglia, cv.da), cv.uscita)):
        strade[cavo.da, cavo.uscita].append(cavo)
    return list(strade.values())


def riga_che_riunisce(griglia, nomi, oggetto, ritorni):
    """Dove più strade si riuniscono, dalle sorgenti all'uscita: "Charlie 1 Mix riunisce 2 strade: In Ch 1 da Bravo 1 VCO,
    Out Saw; In Ch 2 da Bravo 2 VCO, Out Saw.". Una strada è un'uscita che arriva qui, anche a due prese."""
    strade = []
    for cavi in _strade(griglia, oggetto):
        porte = _(" e ").join(_("In {porta}").format(porta=c.nome_porta(nomi, oggetto, "ingressi", cavo.ingresso)) for cavo in cavi)
        strada = _("{ingressi} da {partenza}").format(ingressi=porte, partenza=_capo(griglia, nomi, cavi[0].da, "uscite", cavi[0].uscita))
        strade.append(strada + (", " + _("anello di ritorno") if cavi[0] in ritorni else ""))
    return _("{oggetto} riunisce {n} strade: {strade}.").format(oggetto=nome_oggetto(griglia, oggetto), n=len(strade), strade="; ".join(strade))


def righe_dell_oggetto_a_ritroso(griglia, nomi, oggetto, ritorni):
    """Una riga per ogni ingresso collegato: "Echo 1 Audio 2, In Left riceve da Delta 1 VCA, Out Channel,
    cavo nero.". Prima, se le strade che arrivano sono più d'una, "Charlie 1 Mix riunisce 2 strade."."""
    per_ingresso = defaultdict(list)
    for cavo in griglia.cavi_in(oggetto):
        testo = _("da {partenza}, {colore}").format(partenza=_capo(griglia, nomi, cavo.da, "uscite", cavo.uscita), colore=c.colore(cavo))
        if cavo in ritorni:
            testo += ", " + _("anello di ritorno")
        per_ingresso[cavo.ingresso].append(testo)
    righe, quante = [], len(_strade(griglia, oggetto))
    if quante > 1:
        righe.append(_("{oggetto} riunisce {n} strade.").format(oggetto=nome_oggetto(griglia, oggetto), n=quante))
    for ingresso, partenze in per_ingresso.items():
        arrivo = _capo(griglia, nomi, oggetto, "ingressi", ingresso)
        if len(partenze) == 1:
            righe.append(_("{arrivo} riceve {partenza}.").format(arrivo=arrivo, partenza=partenze[0]))
        else:
            righe.append(_("{arrivo} riceve {n} cavi: {partenze}.").format(arrivo=arrivo, n=len(partenze), partenze="; ".join(partenze)))
    return righe


def _destinazione(griglia, nomi, cavi, ritorni):
    """I cavi verso uno stesso oggetto: "a Echo 1 Audio 2, In Left, cavo rosso, e In Right, cavo giallo"."""
    arrivo = cavi[0].a
    testo = _a(_capo(griglia, nomi, arrivo, "ingressi", cavi[0].ingresso)) + ", " + c.colore(cavi[0])
    for cavo in cavi[1:]:
        testo += ", " + _("e In {porta}, {colore}").format(porta=c.nome_porta(nomi, arrivo, "ingressi", cavo.ingresso), colore=c.colore(cavo))
    return testo + (", " + _("anello di ritorno") if cavi[0] in ritorni else "")


def righe_dell_oggetto(griglia, nomi, oggetto, ritorni, solo_con_piu_cavi=False):
    """Una riga per ogni uscita collegata: "Alfa 1 MIDI to CV, Out Gate va a Delta 2 ADSR, In Gate.", o,
    verso più oggetti, "si divide in 2: a ...; a ...". Con solo_con_piu_cavi, per il racconto a ritroso, che i cavi li
    dice già dagli ingressi, ci sono soltanto le uscite che prendono più strade."""
    per_uscita = defaultdict(list)
    for cavo in griglia.cavi_out(oggetto):
        per_uscita[cavo.uscita].append(cavo)
    righe = []
    for uscita in sorted(per_uscita):
        if solo_con_piu_cavi and len(per_uscita[uscita]) == 1:
            continue
        per_arrivo = defaultdict(list)
        for cavo in sorted(per_uscita[uscita], key=lambda cv: (_posizione(griglia, cv.a), cv.ingresso)):
            per_arrivo[cavo.a].append(cavo)
        partenza = _capo(griglia, nomi, oggetto, "uscite", uscita)
        mete = [_destinazione(griglia, nomi, cavi, ritorni) for cavi in per_arrivo.values()]
        if len(mete) == 1:
            righe.append(_("{partenza} va {meta}.").format(partenza=partenza, meta=mete[0]))
        else:
            righe.append(_("{partenza} si divide in {n}: {mete}.").format(partenza=partenza, n=len(mete), mete="; ".join(mete)))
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


def cavi_in_ordine(griglia, giri, a_ritroso=False):
    """I cavi nell'ordine del racconto: percorso per percorso, oggetto per oggetto, poi per
    uscita e per casa e presa d'arrivo. A ritroso, per oggetto d'arrivo e per presa."""
    risultato = []
    for fila, _ritorni in giri:
        for oggetto in fila:
            if a_ritroso:
                risultato.extend(sorted(griglia.cavi_in(oggetto), key=lambda cv: cv.ingresso))
            else:
                risultato.extend(sorted(griglia.cavi_out(oggetto), key=lambda cv: (cv.uscita, _posizione(griglia, cv.a), cv.ingresso)))
    return risultato


def _elenco(griglia, oggetti):
    return "; ".join(nome_oggetto(griglia, o) for o in oggetti)


def _anelli_in_testa(griglia, gruppo, prima):
    """Gli anelli che non aspettano nessuno, come "Alfa 1 VCO e Bravo 1 VCF", in ordine di griglia."""
    anelli = sorted((sorted(testa, key=lambda o: _posizione(griglia, o)) for testa in _in_testa(prima, gruppo) if len(testa) > 1),
                    key=lambda testa: _posizione(griglia, testa[0]))
    return [_("{primi} e {ultimo}").format(primi=_elenco(griglia, testa[:-1]), ultimo=nome_oggetto(griglia, testa[-1])) for testa in anelli]


def righe_delle_partenze(griglia, gruppo):
    """Da dove nasce il segnale: gli oggetti che non ne ricevono, e gli anelli che non ne ricevono da fuori."""
    prima = entrate(griglia, gruppo)
    partenze = [o for o in gruppo if not prima[o]]
    righe = [_("Partenze: {oggetti}.").format(oggetti=_elenco(griglia, partenze))] if partenze else []
    for anello in _anelli_in_testa(griglia, gruppo, prima):
        righe.append((_("Il percorso comincia anche da un anello fra {oggetti}.") if righe else
                      _("Nessuna partenza: il percorso comincia da un anello fra {oggetti}.")).format(oggetti=anello))
    return righe


def righe_degli_arrivi(griglia, gruppo):
    """Dove finisce il segnale: gli oggetti che non ne mandano, e gli anelli che non ne mandano fuori."""
    dopo = uscite(griglia, gruppo)
    arrivi = [o for o in gruppo if not dopo[o]]
    righe = [_("Arrivi: {oggetti}.").format(oggetti=_elenco(griglia, arrivi))] if arrivi else []
    for anello in _anelli_in_testa(griglia, gruppo, dopo):
        righe.append((_("Il percorso finisce anche in un anello fra {oggetti}.") if righe else
                      _("Nessun arrivo: il percorso finisce in un anello fra {oggetti}.")).format(oggetti=anello))
    return righe


def righe_del_percorso(griglia, nomi, gruppo, il_giro, a_ritroso=False):
    """Il racconto di un percorso: partenze, una riga per uscita collegata, arrivi. A ritroso:
    arrivi, una riga per ingresso collegato, partenze. Dalla 3.1.0, chiesto da Gabriele, dice in tutti e due i versi dove
    il segnale si divide e dove più strade si riuniscono: prima a ritroso le divisioni non si sentivano."""
    fila, ritorni = il_giro
    righe = righe_degli_arrivi(griglia, gruppo) if a_ritroso else righe_delle_partenze(griglia, gruppo)
    for oggetto in fila:
        if a_ritroso:
            righe.extend(righe_dell_oggetto(griglia, nomi, oggetto, ritorni, solo_con_piu_cavi=True))
            righe.extend(righe_dell_oggetto_a_ritroso(griglia, nomi, oggetto, ritorni))
            continue
        if len(_strade(griglia, oggetto)) > 1:
            righe.append(riga_che_riunisce(griglia, nomi, oggetto, ritorni))
        righe.extend(righe_dell_oggetto(griglia, nomi, oggetto, ritorni))
    return righe + (righe_delle_partenze(griglia, gruppo) if a_ritroso else righe_degli_arrivi(griglia, gruppo))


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
        giri = [giro(griglia, gruppo, a_ritroso) for gruppo in gruppi]
        righe.extend(riga_del_cavo(griglia, nomi, cavo) for cavo in cavi_in_ordine(griglia, giri, a_ritroso))
        intestazione = _("Percorso del segnale, dall'uscita alle sorgenti: {oggetti}, {cavi}.") if a_ritroso else \
            _("Percorso del segnale: {oggetti}, {cavi}.")
        righe.append(intestazione.format(
            oggetti=plurale(len(collegati), "{n} oggetto collegato", "{n} oggetti collegati"), cavi=plurale(len(griglia.cavi), "{n} cavo", "{n} cavi")))
        if len(gruppi) > 1:
            righe.append(_("I percorsi sono {n}, separati fra loro.").format(n=len(gruppi)))
        for numero, (gruppo, il_giro) in enumerate(zip(gruppi, giri, strict=True), 1):
            if len(gruppi) > 1:
                quanti = sum(len(griglia.cavi_out(o)) for o in gruppo)
                righe.append(_("Percorso {numero}: {oggetti}, {cavi}.").format(
                    numero=numero, oggetti=plurale(len(gruppo), "{n} oggetto", "{n} oggetti"), cavi=plurale(quanti, "{n} cavo", "{n} cavi")))
            righe.extend(righe_del_percorso(griglia, nomi, gruppo, il_giro, a_ritroso))
    if senza:
        righe.append(_("Senza cavi: {oggetti}.").format(oggetti=_elenco(griglia, senza)))
    return righe
