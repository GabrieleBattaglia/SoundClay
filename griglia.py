"""La griglia: la scacchiera degli oggetti, con A1 in basso a sinistra.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 4.

Il modello non sa niente di wx: tiene le case, sposta, spinge, solleva, posa e allarga, e
scrive il testo che la finestra mostra. Le colonne si contano da 0 a sinistra, le righe da 0 in
basso; il nome di una casa è lettera e numero, come A1. Dopo la Z vengono AA, AB, fino a ZZ.

La spinta: un oggetto che entra in una casa occupata sposta di una casa, nella stessa
direzione, gli oggetti attaccati fino al primo buco. Se il buco non c'è fino al bordo, la
griglia si allarga da sola di una fila da quella parte. Allargare a sinistra o in basso sposta
tutte le coordinate di uno: A1 diventa B1.

I cavi, dalla tappa 7, vanno da un'uscita a un ingresso. Un'uscita ne manda quanti se ne vuole, e
dalla 2.5.0 anche un ingresso ne accetta più d'uno, come in Rack, che ne somma le tensioni: il cavo
nuovo si aggiunge e i vecchi restano. La stessa uscita va allo stesso ingresso una volta sola.
Spostare gli oggetti non tocca i cavi; togliere un oggetto toglie anche i suoi.
Oggetti e cavi si confrontano per identità: due VCO uguali restano due VCO.

Le mappature, dalla 1.15.0, legano un CC del controller a un parametro di un modulo, attraverso
un MIDI-Map: come i cavi stanno nella griglia, coi riferimenti agli oggetti, e se ne vanno con
il MIDI-Map o con l'oggetto del parametro. Un parametro ha una mappatura sola, come in Rack.
"""

import collections
import copy
import re
from dataclasses import dataclass, field
from typing import NamedTuple

import colori
import playlist
from lingua import _

# Il limite: ZZ, 702 colonne, e 999 righe. Abbastanza per qualunque patch.
MASSIMO_COLONNE = 702
MASSIMO_RIGHE = 999
# Gli slot di un MIDI-Map, dalla 1.15.0: Rack ne tiene al massimo 128. Dalla 1.16.0 ogni
# mappatore dice i suoi, a mappa.
MASSIMO_MAPPE = 128
COLONNE_INIZIALI = 3
RIGHE_INIZIALI = 2

# Le lettere delle colonne, nella voce, con l'alfabeto NATO: scelta di Gabriele del 4 dicembre
# 2026. Il braille resta con le lettere.
NATO = ("Alfa", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel", "India", "Juliett", "Kilo",
        "Lima", "Mike", "November", "Oscar", "Papa", "Quebec", "Romeo", "Sierra", "Tango", "Uniform",
        "Victor", "Whiskey", "X-ray", "Yankee", "Zulu")
_COORDINATA = re.compile(r"(?<![\w#])([A-Z]{1,2})([1-9][0-9]{0,2})(?![\w])( (?=\S))?")
# Il testo di una casa occupata, "In 2/8 Out 0/2", nella voce diventa due frasi.
_PRESE_DELLA_CASA = re.compile(r" In (\d+)/(\d+) Out (\d+)/(\d+)")
# Dalla 2.13.0, issue 16: il foglietto della patch, che passandoci sopra si legge da solo, e quanti
# caratteri del suo testo dice la voce.
NOTES = ("Core", "Notes")
CARATTERI_DEL_FOGLIETTO = 50

SINISTRA = (-1, 0)
DESTRA = (1, 0)
SU = (0, 1)
GIU = (0, -1)
DIREZIONI = (SINISTRA, DESTRA, SU, GIU)


class FuoriGriglia(ValueError):
    """Una mossa che porterebbe fuori, oltre il limite della griglia."""


@dataclass(eq=False)
class Oggetto:
    """Un modulo di Rack nella griglia.

    ingressi e uscite sono le prese, dalla cache dei nomi, con indice e nome; i cavi li tiene
    la griglia. id è l'identificativo del modulo in Rack, quando c'è, e larghezza
    la sua larghezza in HP, che Rack dice quando lo crea. valori tiene i parametri cambiati,
    per indice: se Rack riparte, il modulo rinasce con quei valori. salvato è il modulo come stava
    nel preset aperto, in JSON: Rack lo ricrea da lì, coi parametri e i dati, poi coi valori.
    periferiche tiene, dalla 0.12.0, le porte audio e MIDI scelte nel Fronte, per indice di
    porta: driver, dispositivo e il resto, che il modulo riprende quando rinasce. opzioni tiene,
    dalla 0.16.0, le voci del menu del modulo scelte nel Fronte, come Polyphony channels del MIDI
    to CV, con le chiavi dei suoi dati in Rack. spento, dalla 1.11.0, dice che il modulo è
    escluso senza essere tolto, il bypass di Rack: non calcola, e la casa dice spento.
    proprio, dalla 1.19.0, è il nome dato con F2, come Basso: detto lo mette prima del nome del
    modulo, "Basso, VCO", ed è quello che SoundClay dice dell'oggetto. Rack non lo conosce.
    numero, dalla 2.5.1, è l'id che il modulo vuole in Rack: quello della patch da cui viene, poi
    quello che Rack gli ha dato. Resta quando il modulo si toglie o Rack si ferma, così rinascendo
    lo riprende, e i moduli che lo nominano nei loro dati, come PatchMaster, lo ritrovano.
    file, dalla 2.6.0, sono i file del modulo dentro la patch, come i campioni e le wavetable, per
    nome: vengono dal preset aperto, poi da Rack a ogni salvataggio. Il contenuto non si modifica
    mai, si sostituisce: così le copie lo dividono senza rifarlo.
    """

    plugin: str
    modello: str
    nome: str
    ingressi: list = field(default_factory=list)
    uscite: list = field(default_factory=list)
    id: int | None = None
    larghezza: int = 0
    valori: dict = field(default_factory=dict)
    salvato: dict | None = None
    periferiche: dict = field(default_factory=dict)
    opzioni: dict = field(default_factory=dict)
    spento: bool = False
    proprio: str = ""
    numero: int | None = None
    file: dict = field(default_factory=dict)

    @property
    def detto(self):
        """Il nome che SoundClay dice: "Basso, VCO" con un nome dato con F2, se no "VCO"."""
        return f"{self.proprio}, {self.nome}" if self.proprio else self.nome

    def gemello(self):
        """Un altro oggetto uguale, da posare in un'altra casa: lo stesso modulo, coi valori, le
        porte, le voci di menu e il nome dato con F2 di questo, e con lo stato del preset da cui viene. Non ha id
        né numero, perché è un altro modulo e Rack gliene dà uno nuovo, e non ha cavi, che stanno nella griglia."""
        return Oggetto(self.plugin, self.modello, self.nome, ingressi=copy.deepcopy(self.ingressi), uscite=copy.deepcopy(self.uscite),
                       larghezza=self.larghezza, valori=dict(self.valori), salvato=copy.deepcopy(self.salvato),
                       periferiche=copy.deepcopy(self.periferiche), opzioni=copy.deepcopy(self.opzioni), spento=self.spento,
                       proprio=self.proprio, file=dict(self.file))


@dataclass(eq=False)
class Cavo:
    """Un cavo da un'uscita a un ingresso, per indice di presa. id è quello di Rack, quando c'è."""

    da: Oggetto
    uscita: int
    a: Oggetto
    ingresso: int
    id: int | None = None
    # Come nelle patch di Rack, "#f3374b"; lo dà collega. Dalla 1.23.0 segue la regola: il colore
    # del numero di cavi del suo capo che ne ha di più. Se a_mano, l'ha scelto Gabriele, e la regola
    # non lo tocca.
    colore: str = colori.PRIMO
    a_mano: bool = False


class Mappa(NamedTuple):
    """Dalla 1.15.0, voce 9 del piano preso da RackAccess: una mappatura, cioè un controllo che
    muove un parametro. mappatore è l'oggetto che la tiene, come MIDI-Map, bersaglio l'oggetto
    del parametro, parametro il suo indice; cc è None se lo slot ha il parametro ma non ancora
    il CC. Dalla 1.16.0, per i mappatori di stoermelder: nota, quella di MIDI-CAT; canale, da 0
    a 31, l'ingresso di CV-MAP o l'uscita di CV-PAM; impostazioni, le altre chiavi dello slot
    come Rack le scrive, (chiave, valore) in ordine, solo quelle cambiate. È immutabile:
    cambiarla vuol dire metterne un'altra."""

    mappatore: object
    cc: int | None
    bersaglio: object
    parametro: int
    nota: int | None = None
    canale: int | None = None
    impostazioni: tuple = ()


@dataclass(eq=False)
class Gruppo:
    """Più oggetti copiati insieme, dalla 1.13.0: per ognuno il posto rispetto all'angolo in basso a
    sinistra del gruppo e il gemello, (colonna, riga, oggetto); e i cavi fra loro, come (indice
    dell'oggetto da, uscita, indice dell'oggetto a, ingresso, colore, a_mano)."""

    oggetti: list = field(default_factory=list)
    cavi: list = field(default_factory=list)


def nome_colonna(colonna):
    """0 diventa A, 25 Z, 26 AA: la numerazione dei fogli di calcolo."""
    if colonna < 0:
        raise ValueError(colonna)
    nome = ""
    colonna += 1
    while colonna:
        colonna, resto = divmod(colonna - 1, 26)
        nome = chr(ord("A") + resto) + nome
    return nome


def coordinata(colonna, riga):
    return f"{nome_colonna(colonna)}{riga + 1}"


def casa_parlata(colonna, riga):
    """"Bravo 12": la casa con le lettere della colonna in alfabeto NATO."""
    return " ".join(NATO[ord(lettera) - ord("A")] for lettera in nome_colonna(colonna)) + f" {riga + 1}"


def testo_parlato(testo, colonne, righe):
    """Il testo da dire alla sintesi: le case in alfabeto NATO, coi due punti prima di quello che
    contengono, e i dati della casa in frasi staccate. "B12 VCO In 2/8 Out 0/2" diventa
    "Bravo 12: VCO. In 2/8. Out 0/2". La punteggiatura mette le pause fra i dati: richiesta di
    Gabriele del 4 dicembre 2026, per tutta l'app; il braille resta col testo scritto.

    Si cambiano solo le case che stanno nella griglia, scritte in maiuscolo e staccate: così un
    nome di modulo come "MS20" resta com'è, a meno che la griglia arrivi alla colonna MS.
    """
    testo = testo.replace("(vuota)", _("vuota"))
    testo = _PRESE_DELLA_CASA.sub(r". In \1/\2. Out \3/\4", testo)

    def parlata(trovata):
        seguito = trovata.group(3)
        colonna, riga = leggi_coordinata(trovata.group(1) + trovata.group(2))
        if colonna >= colonne or riga >= righe:
            return trovata.group(0)
        return casa_parlata(colonna, riga) + (": " if seguito else "")
    return _COORDINATA.sub(parlata, testo)


def leggi_coordinata(testo):
    """"B3" diventa (1, 2); solleva ValueError se il testo non è una casa."""
    testo = testo.strip().upper()
    lettere = ""
    while testo and testo[0].isalpha() and testo[0].isascii():
        lettere += testo[0]
        testo = testo[1:]
    if not lettere or not testo.isdigit() or int(testo) < 1:
        raise ValueError(testo)
    colonna = 0
    for lettera in lettere:
        colonna = colonna * 26 + ord(lettera) - ord("A") + 1
    return colonna - 1, int(testo) - 1


def testo_del_foglietto(oggetto):
    """Il testo di un modulo Notes, o None se l'oggetto non è un Notes. Viene dai dati che l'oggetto
    tiene, senza chiederlo a Rack: prima le opzioni, dove finisce un testo cambiato nel Fronte e che
    Ctrl+Z rimette, poi lo stato salvato. Le patch di Rack 0.x lo tenevano fuori dai dati."""
    if (oggetto.plugin, oggetto.modello) != NOTES:
        return None
    salvato = oggetto.salvato or {}
    dati = salvato.get("data") if isinstance(salvato.get("data"), dict) else {}
    for fonte in (oggetto.opzioni, dati, salvato):
        if isinstance(fonte.get("text"), str):
            return fonte["text"]
    return ""


def testo_oggetto(oggetto, collegati_in=0, collegati_out=0):
    """Il nome e le prese, come "VCO In 2/8 Out 0/2": prese collegate su prese. Un oggetto spento
    lo dice in fondo, alla voce e in braille, come ha scelto Gabriele."""
    testo = _("{nome} In {cavi_in}/{ingressi} Out {cavi_out}/{uscite}").format(
        nome=oggetto.detto, cavi_in=collegati_in, ingressi=len(oggetto.ingressi),
        cavi_out=collegati_out, uscite=len(oggetto.uscite))
    return f"{testo} {_('spento')}" if oggetto.spento else testo


class CavoCopiato(NamedTuple):
    """Dalla 2.15.0, issue 18: un cavo in entrata preso con Ctrl+Shift+C, da rifare sulla copia. da è
    l'oggetto da cui parte, o None se è l'oggetto copiato stesso, e allora parte dalla copia; indice è
    il posto dell'oggetto d'arrivo fra quelli copiati."""

    da: object
    uscita: int
    indice: int
    ingresso: int
    colore: str
    a_mano: bool


class Griglia:
    """Le case della scacchiera e il loro contenuto."""

    def __init__(self, colonne=COLONNE_INIZIALI, righe=RIGHE_INIZIALI):
        self.colonne = colonne
        self.righe = righe
        self.case = {}
        self.cavi = []
        # Le mappature dei mappatori, dalla 1.15.0: Mappa, nell'ordine degli slot.
        self.mappe = []
        # Gli oggetti selezionati, per id, dalla 1.13.0: non vanno nel preset né nella cronologia.
        self.selezionati = {}
        # Dalla 2.16.0, issue 22: gli id degli espansori che non toccano il loro modulo. Li mette la finestra
        # prima di scrivere la griglia, perché chi è un espansore lo sa la cache dei nomi.
        self.soli = set()

    # Lettura

    def dentro(self, colonna, riga):
        return 0 <= colonna < self.colonne and 0 <= riga < self.righe

    def oggetto(self, colonna, riga):
        return self.case.get((colonna, riga))

    def testo_casa(self, colonna, riga):
        oggetto = self.oggetto(colonna, riga)
        if oggetto is None:
            return _("{casa} (vuota)").format(casa=coordinata(colonna, riga))
        collegati_in = len({c.ingresso for c in self.cavi_in(oggetto)})
        collegati_out = len({c.uscita for c in self.cavi_out(oggetto)})
        testo = f"{coordinata(colonna, riga)} {testo_oggetto(oggetto, collegati_in, collegati_out)}"
        if id(oggetto) in self.soli:
            testo += " " + _("da solo")
        # Dalla 1.13.0 la casa dice selezionato in fondo, come ha scelto Gabriele.
        return f"{testo} {_('selezionato')}" if self.selezionato(oggetto) else testo

    def voce_della_casa(self, colonna, riga):
        """Quello che la voce dice arrivando su una casa: (casa, foglietto). Per tutti gli oggetti la
        casa è testo_casa, e il foglietto è vuoto. Dalla 2.13.0, issue 16, un Notes dice nota al posto
        del nome e delle prese, che non ha, e il foglietto è l'inizio del suo testo, da dire subito
        dopo com'è scritto: "C5, Istruzioni, nota:" e "Basso acido". La riga della griglia, e quindi
        il braille, resta testo_casa."""
        oggetto = self.oggetto(colonna, riga)
        testo = testo_del_foglietto(oggetto) if oggetto is not None else None
        if testo is None:
            return self.testo_casa(colonna, riga), ""
        foglietto = " ".join(testo.split())[:CARATTERI_DEL_FOGLIETTO].rstrip()
        pezzi = [coordinata(colonna, riga)]
        if oggetto.proprio:
            pezzi.append(oggetto.proprio)
        pezzi.append(_("nota") if foglietto else _("nota vuota"))
        if oggetto.spento:
            pezzi.append(_("spento"))
        if self.selezionato(oggetto):
            pezzi.append(_("selezionato"))
        return ", ".join(pezzi) + (":" if foglietto else ""), foglietto

    def larghezze(self):
        """La larghezza in caratteri di ogni colonna, per allineare le case in verticale."""
        return [max(len(self.testo_casa(c, r)) for r in range(self.righe)) for c in range(self.colonne)]

    def righe_di_testo(self, separatore="  "):
        """Le righe del testo della griglia, dalla più alta alla riga 1.

        Restituisce (righe, inizi): inizi[(colonna, riga)] è (numero della riga di testo,
        carattere dove comincia la casa). Le case di una colonna sono allineate.
        """
        # Il testo di ogni casa si calcola una volta sola: serve alle larghezze e alle righe.
        testi = {(c, r): self.testo_casa(c, r) for c in range(self.colonne) for r in range(self.righe)}
        larghezze = [max(len(testi[(c, r)]) for r in range(self.righe)) for c in range(self.colonne)]
        righe, inizi = [], {}
        for numero, riga in enumerate(range(self.righe - 1, -1, -1)):
            pezzi, posizione = [], 0
            for colonna in range(self.colonne):
                testo = testi[(colonna, riga)]
                inizi[(colonna, riga)] = (numero, posizione)
                ultima = colonna == self.colonne - 1
                pezzi.append(testo if ultima else testo.ljust(larghezze[colonna]))
                posizione += larghezze[colonna] + len(separatore)
            righe.append(separatore.join(pezzi))
        return righe, inizi

    def quanti(self):
        return len(self.case)

    # Selezione, dalla 1.13.0

    def selezionato(self, oggetto):
        return id(oggetto) in self.selezionati

    def seleziona(self, oggetto, si=True):
        if si:
            self.selezionati[id(oggetto)] = oggetto
        else:
            self.selezionati.pop(id(oggetto), None)

    def selezione(self):
        """Gli oggetti selezionati che stanno nella griglia, dalla riga 1 in su e da sinistra a
        destra. Uno tolto da Ctrl+Z resta ricordato, e torna selezionato se Ctrl+Y lo rimette."""
        return [o for (_c, _r), o in sorted(self.case.items(), key=lambda voce: (voce[0][1], voce[0][0])) if id(o) in self.selezionati]

    def gruppo(self, oggetti):
        """Il Gruppo dei gemelli degli oggetti, che devono stare nella griglia, nello stesso ordine,
        coi posti rispetto all'angolo in basso a sinistra e i cavi fra loro."""
        case = [self.dove(o) for o in oggetti]
        prima_colonna, prima_riga = min(c for c, _r in case), min(r for _c, r in case)
        indici = {id(o): indice for indice, o in enumerate(oggetti)}
        gemelli = [(c - prima_colonna, r - prima_riga, o.gemello()) for o, (c, r) in zip(oggetti, case, strict=True)]
        cavi = [(indici[id(c.da)], c.uscita, indici[id(c.a)], c.ingresso, c.colore, c.a_mano) for c in self.cavi
                if id(c.da) in indici and id(c.a) in indici]
        return Gruppo(gemelli, cavi)

    def posa_gruppo(self, gruppo, colonna, riga):
        """Posa un gemello di ogni oggetto del gruppo con la sua disposizione, l'angolo in basso a
        sinistra nella casa, e rifà i cavi fra loro. Chi c'è viene spinto a destra, scelta di
        Gabriele, e la griglia si allarga a destra e in alto quanto serve: le coordinate non
        cambiano. Restituisce (posati, cavi, spinti, allargata): posati nell'ordine del gruppo.
        FuoriGriglia oltre il limite, e allora la griglia resta com'era."""
        posati = [oggetto.gemello() for _dc, _dr, oggetto in gruppo.oggetti]
        spinti, allargata = self._posa_insieme([(dc, dr, posato) for (dc, dr, _o), posato in zip(gruppo.oggetti, posati, strict=True)], colonna, riga)
        cavi = [self.collega(posati[da], uscita, posati[a], ingresso, colore=colore, a_mano=a_mano)[0]
                for da, uscita, a, ingresso, colore, a_mano in gruppo.cavi]
        return posati, cavi, spinti, allargata

    def _posa_insieme(self, posti, colonna, riga):
        """Mette gli oggetti di posti, terne (colonna, riga, oggetto) rispetto alla casa, spingendo a
        destra chi c'è e allargando a destra e in alto. Restituisce (spinti, allargata). FuoriGriglia
        oltre il limite, e allora la griglia resta com'era."""
        salvate = dict(self.case), self.colonne, self.righe
        spinti, allargata = [], False
        try:
            while self.colonne <= colonna + max(dc for dc, _dr, _o in posti):
                self.allarga(DESTRA)
                allargata = True
            while self.righe <= riga + max(dr for _dc, dr, _o in posti):
                self.allarga(SU)
                allargata = True
            # Riga per riga, da sinistra: la spinta va a destra, e non tocca chi è già posato.
            for dc, dr, oggetto in sorted(posti, key=lambda posto: (posto[1], posto[0])):
                _c, _r, spinti_qui, allargata_qui = self.inserisci(colonna + dc, riga + dr, oggetto)
                spinti.extend(o for o in spinti_qui if not any(o is s for s in spinti))
                allargata = allargata or allargata_qui
        except FuoriGriglia:
            self.case, self.colonne, self.righe = salvate
            raise
        return spinti, allargata

    def sposta_gruppo(self, oggetti, colonna, riga):
        """Dalla 2.15.0, issue 18: sposta gli oggetti, che devono stare nella griglia, con la loro
        disposizione, l'angolo in basso a sinistra nella casa. Sono gli stessi oggetti: tengono cavi,
        mappature e selezione. Chi c'è viene spinto a destra, come in posa_gruppo. Restituisce (spinti,
        allargata). FuoriGriglia oltre il limite, e allora la griglia resta com'era."""
        case = [self.dove(o) for o in oggetti]
        prima_colonna, prima_riga = min(c for c, _r in case), min(r for _c, r in case)
        prima = dict(self.case)
        for casa in case:
            del self.case[casa]
        try:
            return self._posa_insieme([(c - prima_colonna, r - prima_riga, o) for o, (c, r) in zip(oggetti, case, strict=True)], colonna, riga)
        except FuoriGriglia:
            self.case = prima
            raise

    def impronta(self):
        """Quello che un salvataggio scriverebbe di diverso: la misura, gli oggetti con la casa
        e i valori, le porte e le voci di menu scelti nel Fronte, i cavi fra le case. Due
        impronte uguali dicono che il preset non è cambiato; id e larghezza, che dà Rack, no.
        Dalla 1.19.0 anche il nome dato con F2, i colori dei cavi e le mappature, con le case al
        posto degli oggetti: prima, cambiare soltanto un colore o una mappatura non chiedeva di
        salvare. Dalla 1.23.0 anche quali colori sono scelti a mano. Dalla 2.21.0 di un Player conta la playlist
        che ha davvero, e non se l'oggetto o la patch la ricordano, né le durate, che misura da sé."""
        dove = {id(o): casa for casa, o in self.case.items()}
        oggetti = {casa: (o.plugin, o.modello, dict(o.valori), copy.deepcopy(o.periferiche),
                          copy.deepcopy({chiave: valore for chiave, valore in o.opzioni.items() if not (chiave == playlist.CHIAVE and playlist.e_il_player(o))}),
                          o.spento, o.proprio, [(b["id"], b["file"]) for b in playlist.di(o)] if playlist.e_il_player(o) else None)
                   for casa, o in self.case.items()}
        cavi = sorted((dove[id(c.da)], c.uscita, dove[id(c.a)], c.ingresso, c.colore, c.a_mano) for c in self.cavi)
        mappe = [m._replace(mappatore=dove.get(id(m.mappatore)), bersaglio=dove.get(id(m.bersaglio))) for m in self.mappe]
        return self.colonne, self.righe, oggetti, cavi, mappe

    # Cambiamenti semplici

    def metti(self, colonna, riga, oggetto):
        if not self.dentro(colonna, riga):
            raise FuoriGriglia(coordinata(max(colonna, 0), max(riga, 0)))
        if (colonna, riga) in self.case:
            raise ValueError(_("{casa} è occupata").format(casa=coordinata(colonna, riga)))
        self.case[(colonna, riga)] = oggetto

    def togli(self, colonna, riga):
        """Toglie l'oggetto, con i suoi cavi e le sue mappature, e lo restituisce, o None se la
        casa è vuota."""
        oggetto = self.case.pop((colonna, riga), None)
        if oggetto is not None:
            self.cavi = [c for c in self.cavi if c.da is not oggetto and c.a is not oggetto]
            self.mappe = [m for m in self.mappe if m.mappatore is not oggetto and m.bersaglio is not oggetto]
            self.selezionati.pop(id(oggetto), None)
        return oggetto

    # Mappature, dalla 1.15.0

    def mappe_di(self, mappatore):
        """Le mappature di un mappatore, nell'ordine in cui sono nate."""
        return [m for m in self.mappe if m.mappatore is mappatore]

    def mappa_del_controllo(self, bersaglio, parametro):
        """La mappatura del parametro, o None: un parametro ne ha una sola."""
        return next((m for m in self.mappe if m.bersaglio is bersaglio and m.parametro == parametro), None)

    def mappa(self, mappatore, cc, bersaglio, parametro, al_posto=None, massimo=None, **altro):
        """Mappa il parametro col CC nel mappatore. Restituisce (nuova, tolta): tolta è la
        mappatura che il parametro aveva prima, in questo o in un altro mappatore, o None.

        Con al_posto, una mappatura che c'è, la nuova ne prende lo slot; senza, prende quello del
        parametro se lo stesso mappatore lo aveva già, altrimenti uno nuovo in fondo, se il
        mappatore ha ancora posto: massimo è il numero dei suoi slot. altro sono gli altri campi
        di Mappa, dalla 1.16.0: nota, canale e impostazioni."""
        for oggetto in (mappatore, bersaglio):
            if self.dove(oggetto) is None:
                raise ValueError(_("{nome} non è nella griglia").format(nome=oggetto.detto))
        mappe = list(self.mappe)
        tolta = self.mappa_del_controllo(bersaglio, parametro)
        if al_posto is None and tolta is not None and tolta.mappatore is mappatore:
            al_posto = tolta
        posto = mappe.index(al_posto) if al_posto is not None and al_posto in mappe else None
        doppia = mappe.index(tolta) if tolta is not None else None
        nuova = Mappa(mappatore, cc, bersaglio, parametro, **altro)
        massimo = MASSIMO_MAPPE if massimo is None else massimo
        if posto is None:
            if len(self.mappe_di(mappatore)) >= massimo:
                raise ValueError(_("{nome} ha già {numero} mappature, il massimo").format(nome=mappatore.detto, numero=massimo))
            mappe.append(nuova)
        else:
            mappe[posto] = nuova
        if doppia is not None and doppia != posto:
            del mappe[doppia]
        self.mappe = mappe
        return nuova, tolta

    def smappa(self, mappa):
        """Toglie la mappatura; restituisce False se non c'era."""
        if mappa not in self.mappe:
            return False
        mappe = list(self.mappe)
        del mappe[mappe.index(mappa)]
        self.mappe = mappe
        return True

    # Cavi

    def cavi_in(self, oggetto):
        """I cavi che entrano nell'oggetto, in ordine di ingresso."""
        return sorted((c for c in self.cavi if c.a is oggetto), key=lambda c: c.ingresso)

    def cavi_out(self, oggetto):
        """I cavi che escono dall'oggetto, in ordine di uscita."""
        return sorted((c for c in self.cavi if c.da is oggetto), key=lambda c: c.uscita)

    def cavi_nell_ingresso(self, oggetto, ingresso):
        """I cavi che entrano in quell'ingresso, nell'ordine in cui sono nati."""
        return [c for c in self.cavi if c.a is oggetto and c.ingresso == ingresso]

    def cavo_fra(self, da, uscita, a, ingresso):
        """Il cavo che unisce già le due porte, o None."""
        return next((c for c in self.cavi_nell_ingresso(a, ingresso) if c.da is da and c.uscita == uscita), None)

    def colore_della_regola(self, cavo):
        """Dalla 1.23.0 il colore di un numero di cavi; dalla 2.10.1 conta il capo che ne ha di più,
        l'uscita da cui il cavo parte o l'ingresso dove arriva."""
        dalla_uscita = sum(1 for c in self.cavi if c.da is cavo.da and c.uscita == cavo.uscita)
        return colori.per_numero(max(dalla_uscita, len(self.cavi_nell_ingresso(cavo.a, cavo.ingresso))))

    def ricolora(self):
        """Dà a ogni cavo che non ha un colore scelto a mano quello della regola. Restituisce i
        cavi cambiati, da colorare anche in Rack: la finestra la chiama a ogni azione annotata, e
        il preset aprendo una patch."""
        # I conti si fanno una volta sola: una patch può avere centinaia di cavi.
        uscite = collections.Counter((id(c.da), c.uscita) for c in self.cavi)
        ingressi = collections.Counter((id(c.a), c.ingresso) for c in self.cavi)
        cambiati = []
        for cavo in self.cavi:
            if cavo.a_mano:
                continue
            colore = colori.per_numero(max(uscite[id(cavo.da), cavo.uscita], ingressi[id(cavo.a), cavo.ingresso]))
            if cavo.colore != colore:
                cavo.colore = colore
                cambiati.append(cavo)
        return cambiati

    def collega(self, da, uscita, a, ingresso, colore=None, a_mano=False):
        """Collega l'uscita all'ingresso. Il colore dato vale solo con a_mano, cioè scelto da
        Gabriele; altrimenti il cavo prende quello della regola, e gli altri cavi dei suoi due capi
        li ricolora ricolora. Restituisce (cavo, altri): altri sono i cavi che l'ingresso aveva già,
        e che restano. Se le due porte erano già collegate, cavo è quello che c'è, com'è."""
        for oggetto in (da, a):
            if self.dove(oggetto) is None:
                raise ValueError(_("{nome} non è nella griglia").format(nome=oggetto.detto))
        altri = self.cavi_nell_ingresso(a, ingresso)
        esistente = self.cavo_fra(da, uscita, a, ingresso)
        if esistente is not None:
            return esistente, [c for c in altri if c is not esistente]
        colore = colori.normale(colore) if a_mano else None
        cavo = Cavo(da, uscita, a, ingresso, a_mano=colore is not None)
        self.cavi.append(cavo)
        cavo.colore = colore or self.colore_della_regola(cavo)
        return cavo, altri

    def scollega(self, cavo):
        """Toglie il cavo; vero se c'era."""
        if any(c is cavo for c in self.cavi):
            self.cavi = [c for c in self.cavi if c is not cavo]
            return True
        return False

    def sposta_capo(self, cavo, da, uscita, a, ingresso):
        """Dalla 1.14.0: rifà il cavo coi capi nuovi, al suo posto nell'elenco e col suo colore, se
        l'ha scelto Gabriele; altrimenti con quello della regola, e gli altri cavi dei suoi capi, vecchi
        e nuovi, li ricolora ricolora. Restituisce (nuovo, altri): altri
        sono gli altri cavi dell'ingresso d'arrivo, che restano. ValueError se un altro cavo unisce
        già le due porte: chi chiama guarda prima con cavo_fra."""
        for oggetto in (da, a):
            if self.dove(oggetto) is None:
                raise ValueError(_("{nome} non è nella griglia").format(nome=oggetto.detto))
        if self.cavo_fra(da, uscita, a, ingresso) not in (None, cavo):
            raise ValueError(_("le due porte sono già collegate"))
        altri = [c for c in self.cavi_nell_ingresso(a, ingresso) if c is not cavo]
        nuovo = Cavo(da, uscita, a, ingresso, colore=cavo.colore, a_mano=cavo.a_mano)
        self.cavi = [nuovo if c is cavo else c for c in self.cavi]
        if not nuovo.a_mano:
            nuovo.colore = self.colore_della_regola(nuovo)
        return nuovo, altri

    def allarga(self, direzione):
        """Aggiunge una fila dalla parte della direzione. A sinistra e in basso le coordinate
        crescono di uno. FuoriGriglia oltre il limite."""
        dc, dr = direzione
        if (dc and self.colonne >= MASSIMO_COLONNE) or (dr and self.righe >= MASSIMO_RIGHE):
            raise FuoriGriglia(_("la griglia è già alla misura massima"))
        if dc:
            self.colonne += 1
        else:
            self.righe += 1
        if direzione in (SINISTRA, GIU):
            self.case = {(c - dc, r - dr): o for (c, r), o in self.case.items()}

    def stringi(self, anche_in_mezzo=False):
        """Toglie le file vuote: le colonne e le righe senza oggetti che stanno sui bordi, e con
        anche_in_mezzo anche quelle fra un oggetto e l'altro. Chi stava nella stessa riga o nella
        stessa colonna ci resta, e l'ordine non cambia; i cavi vanno da oggetto a oggetto, e
        restano com'erano. Restituisce (colonne, righe): per ogni fila rimasta, il numero che
        aveva prima. Una griglia senza oggetti resta com'è."""
        if not self.case:
            return list(range(self.colonne)), list(range(self.righe))
        colonne = sorted({colonna for colonna, _riga in self.case})
        righe = sorted({riga for _colonna, riga in self.case})
        if not anche_in_mezzo:
            colonne = list(range(colonne[0], colonne[-1] + 1))
            righe = list(range(righe[0], righe[-1] + 1))
        nuova_colonna = {vecchia: nuova for nuova, vecchia in enumerate(colonne)}
        nuova_riga = {vecchia: nuova for nuova, vecchia in enumerate(righe)}
        self.case = {(nuova_colonna[c], nuova_riga[r]): o for (c, r), o in self.case.items()}
        self.colonne, self.righe = len(colonne), len(righe)
        return colonne, righe

    # Spinta

    def _primo_buco(self, colonna, riga, direzione):
        """La prima casa vuota da (colonna, riga) nella direzione, o None se si esce."""
        dc, dr = direzione
        while self.dentro(colonna, riga):
            if (colonna, riga) not in self.case:
                return colonna, riga
            colonna, riga = colonna + dc, riga + dr
        return None

    def _fai_posto(self, colonna, riga, direzione):
        """Libera la casa spingendo nella direzione; allarga se serve.

        Restituisce (colonna, riga) della casa liberata, che cambia se la griglia si è
        allargata a sinistra o in basso, gli oggetti spinti e se la griglia si è allargata.
        """
        allargata = False
        if not self.dentro(colonna, riga):
            self.allarga(direzione)
            allargata = True
            if direzione in (SINISTRA, GIU):
                colonna, riga = colonna - direzione[0], riga - direzione[1]
        buco = self._primo_buco(colonna, riga, direzione)
        if buco is None:
            self.allarga(direzione)
            allargata = True
            if direzione in (SINISTRA, GIU):
                colonna, riga = colonna - direzione[0], riga - direzione[1]
            buco = self._primo_buco(colonna, riga, direzione)
        dc, dr = direzione
        spinti = []
        bc, br = buco
        while (bc, br) != (colonna, riga):
            precedente = (bc - dc, br - dr)
            oggetto = self.case.pop(precedente)
            self.case[(bc, br)] = oggetto
            spinti.append(oggetto)
            bc, br = precedente
        return (colonna, riga), spinti, allargata

    def inserisci(self, colonna, riga, oggetto, direzione=DESTRA):
        """Mette l'oggetto nella casa, spingendo chi c'è nella direzione e allargando se serve,
        come Ctrl+frecce. Restituisce (colonna, riga, spinti, allargata): la casa può cambiare
        se la griglia si allarga a sinistra o in basso."""
        (colonna, riga), spinti, allargata = self._fai_posto(colonna, riga, direzione)
        self.case[(colonna, riga)] = oggetto
        return colonna, riga, spinti, allargata

    def sposta(self, colonna, riga, direzione):
        """Sposta l'oggetto di una casa, spingendo e allargando se serve.

        Restituisce (nuova colonna, nuova riga, spinti, allargata).
        """
        oggetto = self.case.pop((colonna, riga), None)
        if oggetto is None:
            raise ValueError(_("{casa} è vuota").format(casa=coordinata(colonna, riga)))
        try:
            arrivo = (colonna + direzione[0], riga + direzione[1])
            (nc, nr), spinti, allargata = self._fai_posto(*arrivo, direzione)
        except FuoriGriglia:
            self.case[(colonna, riga)] = oggetto
            raise
        self.case[(nc, nr)] = oggetto
        return nc, nr, spinti, allargata

    def posa(self, origine, colonna, riga, direzione):
        """Posa nella casa l'oggetto sollevato da origine. Se la casa è occupata spinge nella
        direzione dell'ultimo movimento; senza direzione, verso destra.

        Restituisce (colonna, riga, spinti, allargata): la casa può cambiare se la griglia si
        allarga a sinistra o in basso.
        """
        oggetto = self.case.pop(origine, None)
        if oggetto is None:
            raise ValueError(_("{casa} è vuota").format(casa=coordinata(*origine)))
        if (colonna, riga) not in self.case:
            self.case[(colonna, riga)] = oggetto
            return colonna, riga, [], False
        try:
            (nc, nr), spinti, allargata = self._fai_posto(colonna, riga, direzione or DESTRA)
        except FuoriGriglia:
            self.case[origine] = oggetto
            raise
        self.case[(nc, nr)] = oggetto
        return nc, nr, spinti, allargata

    def dove(self, oggetto):
        """La casa dell'oggetto, cercato per identità, o None."""
        return next((casa for casa, o in self.case.items() if o is oggetto), None)


def fila_dopo(rimaste, fila):
    """Dove finisce una fila dopo stringi: rimaste è l'elenco che stringi restituisce, coi numeri
    di prima. Una fila tolta va sulla prima rimasta dopo di lei, o sull'ultima."""
    if fila in rimaste:
        return rimaste.index(fila)
    return min(sum(1 for vecchia in rimaste if vecchia < fila), len(rimaste) - 1)


def nome_direzione(direzione):
    return {SINISTRA: _("sinistra"), DESTRA: _("destra"), SU: _("su"), GIU: _("giù")}[direzione]
