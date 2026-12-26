"""Annulla e ripeti: la cronologia delle azioni sulla griglia e nel Fronte.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, nella 1.10.0, dalla voce 4 del piano preso da RackAccess.

Rack ha una cronologia sua, ma la griglia la tiene SoundClay, e Rack la segue: annullare in Rack
lascerebbe la griglia indietro. La cronologia la fa quindi SoundClay. Prima di ogni azione si
prende un'istantanea della griglia: gli oggetti con le loro case, la misura, i cavi coi colori, le
mappature e,
per ogni oggetto, i valori dei parametri, le porte audio e MIDI, le voci di menu, se è spento e il nome dato con F2. Gli oggetti e
i cavi sono gli stessi della griglia, non copie: un oggetto tolto e rimesso è lo stesso, e Rack lo
ricrea dal suo stato. Annullare rimette l'istantanea e manda a Rack soltanto le differenze;
l'istantanea di quel momento va fra le azioni da ripetere, e viceversa.

Le azioni di seguito con la stessa chiave, cioè sullo stesso parametro, sulla stessa riga di
scelta o sulla stessa porta, sono un passo solo, come ha scelto Gabriele: Ctrl+Z riporta il
valore di prima della serie.
"""

import copy
from dataclasses import dataclass, field

import playlist
from mappature import e_mappatore

# Quanti passi si ricordano: i più vecchi se ne vanno.
LIMITE = 200


@dataclass
class Stato:
    """Quello che di un oggetto si annulla: valori, porte, voci di menu, se è spento e, dalla
    1.19.0, il nome dato con F2."""

    valori: dict
    periferiche: dict
    opzioni: dict
    spento: bool = False
    proprio: str = ""
    # Dalla 2.18.0: il modulo intero com'era, come Rack lo scrive nella patch, per i passi che lo sostituiscono con
    # un altro, cioè i preset dei moduli e Ctrl+V sulle impostazioni, e come diventa rovesciando il rovescio. Va a
    # Rack, e l'oggetto continua a ricordare solo quello che ricordava. Guardare solo le differenze non basta: ci
    # sono moduli che, ricevuto uno stato, un attimo dopo cambiano da sé altri dati.
    intero: dict | None = None
    poi: dict | None = None
    # Dalla 2.20.0: l'interruttore di una manopola o di una presa, (voce, controllo, se era acceso). Si annulla e si ripete
    # scegliendolo di nuovo, perché qualche modulo, come quelli di Sapphire, da uno stato sa accenderlo e non spegnerlo.
    interruttore: tuple | None = None


@dataclass
class Istantanea:
    case: dict
    colonne: int
    righe: int
    # Terne (cavo, colore, a_mano): dalla 1.23.0 anche se il colore è scelto a mano.
    cavi: list
    # Per id dell'oggetto: (oggetto, Stato).
    stati: dict = field(default_factory=dict)
    # Dalla 1.15.0: le mappature, che sono immutabili; basta l'elenco.
    mappe: list = field(default_factory=list)

    def stato(self, oggetto):
        """Lo Stato dell'oggetto nell'istantanea, o None se l'oggetto non c'era: si ritocca
        prima di annotare il passo, con quello che l'oggetto non ricordava ancora."""
        coppia = self.stati.get(id(oggetto))
        return coppia[1] if coppia is not None and coppia[0] is oggetto else None


def _opzioni_di(oggetto):
    """Le opzioni da ricordare. Dalla 2.21.0 la playlist di un Player c'è sempre: chi non l'ha ancora cambiata la prende
    dalla patch, e quella dopo un salvataggio non è più la stessa."""
    opzioni = copy.deepcopy(oggetto.opzioni)
    if playlist.e_il_player(oggetto):
        opzioni[playlist.CHIAVE] = copy.deepcopy(playlist.di(oggetto))
    return opzioni


def istantanea(griglia):
    stati = {id(o): (o, Stato(dict(o.valori), copy.deepcopy(o.periferiche), _opzioni_di(o), o.spento, o.proprio))
              for o in griglia.case.values()}
    return Istantanea(dict(griglia.case), griglia.colonne, griglia.righe, [(c, c.colore, c.a_mano) for c in griglia.cavi], stati,
                      list(griglia.mappe))


def completa_dal_modulo(stato, oggetto, prima):
    """Dopo una scelta del menu del modulo, mette nello Stato di prima i valori di prima delle
    chiavi dei dati e dei parametri che la scelta ha fatto ricordare all'oggetto per la prima
    volta: annullare la scelta li rimette. prima è il modulo come Rack lo scrive nella patch."""
    if stato is None or not isinstance(prima, dict):
        return
    dati = prima.get("data") if isinstance(prima.get("data"), dict) else {}
    for chiave in oggetto.opzioni:
        if chiave not in stato.opzioni and chiave in dati:
            stato.opzioni[chiave] = copy.deepcopy(dati[chiave])
    valori = {p.get("id"): p.get("value") for p in prima.get("params", []) if isinstance(p, dict)}
    for indice in oggetto.valori:
        if indice not in stato.valori and valori.get(indice) is not None:
            stato.valori[indice] = valori[indice]


@dataclass
class Passo:
    """Un'azione da annullare o da ripetere: il nome da dire, l'istantanea da rimettere, la casa
    dove va il cursore e quella dove andrà quando il passo si rovescia."""

    nome: str
    stato: Istantanea
    casa: tuple
    casa_altro: tuple
    chiave: tuple | None = None


class Storia:
    def __init__(self, limite=LIMITE):
        self.limite = limite
        self.indietro = []
        self.avanti = []
        # L'ultimo passo annotato, finché nient'altro succede: un'azione con la stessa chiave si
        # unisce a lui.
        self._unibile = None

    def registra(self, nome, prima, casa_prima, casa_dopo, chiave=None):
        """Annota un'azione appena fatta, con l'istantanea di prima. Le azioni da ripetere se ne
        vanno, come in ogni programma."""
        self.avanti.clear()
        ultimo = self.indietro[-1] if self.indietro else None
        if chiave is not None and ultimo is not None and ultimo is self._unibile and ultimo.chiave == chiave:
            ultimo.nome, ultimo.casa_altro = nome, casa_dopo
            return
        passo = Passo(nome, prima, casa_prima, casa_dopo, chiave)
        self.indietro.append(passo)
        del self.indietro[:-self.limite]
        self._unibile = passo

    def chiudi_serie(self):
        """La prossima azione è un passo nuovo anche con la stessa chiave: per esempio dopo
        aver chiuso la finestra dell'oggetto."""
        self._unibile = None

    def prossimo(self, ripeti=False):
        """Il passo che Ctrl+Z, o con ripeti Ctrl+Y, rovescerebbe, o None."""
        pila = self.avanti if ripeti else self.indietro
        return pila[-1] if pila else None

    def _rovescia(self, da, verso, griglia):
        if not da:
            return None
        passo = da.pop()
        adesso = istantanea(griglia)
        for oggetto, stato in passo.stato.stati.values():
            opposto = adesso.stato(oggetto)
            if stato.intero is not None and opposto is not None:
                opposto.intero, opposto.poi = stato.poi, stato.intero
            if stato.interruttore is not None and opposto is not None:
                voce, controllo, acceso = stato.interruttore
                opposto.interruttore = (voce, controllo, not acceso)
        verso.append(Passo(passo.nome, adesso, passo.casa_altro, passo.casa, passo.chiave))
        self._unibile = None
        return passo

    def annulla(self, griglia):
        """Il passo da annullare, o None; l'istantanea di adesso va fra quelli da ripetere. Chi
        chiama rimette passo.stato con ripristina."""
        return self._rovescia(self.indietro, self.avanti, griglia)

    def ripeti(self, griglia):
        return self._rovescia(self.avanti, self.indietro, griglia)

    def svuota(self):
        self.indietro.clear()
        self.avanti.clear()
        self._unibile = None


def _niente(*_argomenti):
    pass


def _rimetti(oggetto, stato):
    """Lo Stato nell'oggetto, negli stessi dizionari: chi li tiene in mano vede il cambio."""
    for nome in ("valori", "periferiche", "opzioni"):
        dizionario = getattr(oggetto, nome)
        dizionario.clear()
        dizionario.update(copy.deepcopy(getattr(stato, nome)))
    oggetto.spento = stato.spento
    oggetto.proprio = stato.proprio


def ripristina(griglia, verso, vivo=None):
    """Rimette la griglia com'era nell'istantanea verso, e manda a Rack, se c'è, solo quello che
    cambia: i moduli da togliere e da ricreare, la disposizione, i cavi, i colori, i valori, le
    porte, le voci di menu, i moduli spenti e le mappature. Restituisce il numero di cose cambiate."""
    ora = istantanea(griglia)
    tolti = [o for k, (o, _stato) in ora.stati.items() if k not in verso.stati]
    rimessi = [o for k, (o, _stato) in verso.stati.items() if k not in ora.stati]
    cavi_ora = {id(c): c for c, _colore, _a_mano in ora.cavi}
    cavi_verso = {id(c): (c, colore, a_mano) for c, colore, a_mano in verso.cavi}
    disposizione_ora = ({casa: id(o) for casa, o in ora.case.items()}, ora.colonne, ora.righe)
    disposizione_verso = ({casa: id(o) for casa, o in verso.case.items()}, verso.colonne, verso.righe)
    cambiate = len(tolti) + len(rimessi) + (disposizione_ora != disposizione_verso)
    # Dalla 1.15.0 le mappature: togliere e aggiungere un modulo le riscrive da sé in Rack.
    mappe_cambiate = ora.mappe != verso.mappe
    if mappe_cambiate:
        cambiate += max(1, len([m for m in verso.mappe if m not in ora.mappe]) + len([m for m in ora.mappe if m not in verso.mappe]))
    # Prima i cavi che se ne vanno; quelli che se ne vanno con il loro modulo li toglie Rack da sé.
    for k, cavo in cavi_ora.items():
        if k not in cavi_verso:
            cambiate += 1
            if vivo is not None and cavo.da not in tolti and cavo.a not in tolti:
                vivo.scollega(cavo)
    griglia.case = dict(verso.case)
    griglia.colonne, griglia.righe = verso.colonne, verso.righe
    griglia.cavi = [c for c, _colore, _a_mano in verso.cavi]
    griglia.mappe = list(verso.mappe)
    for oggetto in tolti:
        if vivo is not None:
            vivo.togli(oggetto, griglia)
    # Gli stati: un oggetto rimesso rinasce col suo; uno che resta riceve le differenze.
    for k, (oggetto, stato) in verso.stati.items():
        _rimetti(oggetto, stato)
        if k not in ora.stati:
            continue
        attuale = ora.stati[k][1]
        if stato.intero is not None and vivo is not None:
            cambiate += 1
            vivo.incolla(oggetto, stato.intero, _niente, ricorda=False)
            # Incollando, Rack svuota le mappature del mappatore: restano quelle della griglia.
            mappe_cambiate = mappe_cambiate or e_mappatore(oggetto)
        if stato.interruttore is not None and vivo is not None:
            cambiate += 1
            voce, controllo, acceso = stato.interruttore
            vivo.scegli_menu(oggetto, voce, _niente, controllo=controllo, voluta=acceso)
        differenze = (stato.intero is None and stato.interruttore is None) or vivo is None
        for indice, valore in stato.valori.items() if differenze else ():
            if attuale.valori.get(indice) != valore:
                cambiate += 1
                if vivo is not None:
                    vivo.param(oggetto, indice, _niente, valore=valore)
        diverse = {chiave: valore for chiave, valore in stato.opzioni.items() if attuale.opzioni.get(chiave) != valore} if differenze else {}
        if diverse:
            cambiate += len(diverse)
            if vivo is not None:
                vivo.opzioni(oggetto, copy.deepcopy(diverse), _niente, ricorda=False)
        for indice, scelte in stato.periferiche.items():
            if attuale.periferiche.get(indice) != scelte:
                cambiate += 1
                if vivo is not None:
                    vivo.rimetti_porta(oggetto, indice, copy.deepcopy(scelte))
        if attuale.spento != stato.spento:
            cambiate += 1
            if vivo is not None:
                vivo.spegni(oggetto, stato.spento)
        # Il nome dato con F2 sta solo nella griglia: Rack non lo conosce.
        if attuale.proprio != stato.proprio:
            cambiate += 1
    for oggetto in rimessi:
        if vivo is not None:
            vivo.aggiungi(oggetto, griglia)
    # Togliere e aggiungere dispongono già i moduli.
    if vivo is not None and not (tolti or rimessi) and disposizione_ora != disposizione_verso:
        vivo.disponi(griglia)
    for k, (cavo, colore, a_mano) in cavi_verso.items():
        if k not in cavi_ora:
            cavo.colore, cavo.a_mano = colore, a_mano
            cavo.id = None
            cambiate += 1
            if vivo is not None:
                vivo.collega(cavo)
        elif cavo.colore != colore or cavo.a_mano != a_mano:
            cambiate += 1
            cavo.a_mano = a_mano
            if cavo.colore != colore:
                cavo.colore = colore
                if vivo is not None:
                    vivo.colora(cavo)
    if vivo is not None and mappe_cambiate and not (tolti or rimessi):
        vivo.mappe(griglia)
    return cambiate
