"""Le mappature: MIDI-Map del Core, i mappatori di stoermelder, e le celle di MIDI-CC, MIDI-Gate,
CV-CC e CV-Gate.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, nella 1.15.0, dalla voce 9 del piano preso da RackAccess.

MIDI-Map lega i CC di un controller MIDI ai parametri dei moduli, e in Rack tiene le mappature
nei suoi dati, sotto "maps", con l'id del modulo e l'indice del parametro. Gli id cambiano ogni
volta che SoundClay fa rinascere i moduli, così le mappature stanno nella griglia, come i cavi,
coi riferimenti agli oggetti: griglia.Mappa. Il collegamento dal vivo le riscrive nei dati del
mappatore con gli id del momento, e il preset con quelli del file; lo stato salvato di un
mappatore non le porta, perché valgono quelle della griglia. In Rack un parametro ha una
mappatura sola, di qualunque mappatore.

Dalla 1.16.0 ci sono anche i mappatori di PackOne, di stoermelder, che scrivono "maps" allo
stesso modo, ciascuno con qualcosa in più. MIDI-CAT e MIDI-CAT XL, lo stesso modulo con due
pannelli, mappano CC e note, e ogni slot ha le sue impostazioni, come il modo del CC. CV-MAP
muove i parametri coi canali dei suoi due ingressi polifonici. CV-PAM fa il contrario: manda i
valori dei parametri sui canali delle sue due uscite, uno per slot. µMAP muove un parametro
solo. Tipo dice come è fatto ciascuno.

Le celle di MIDI-CC, MIDI-Gate, CV-CC e CV-Gate, sedici CC o sedici note, sono invece dati come
gli altri, sotto "ccs" e "notes", e stanno nelle opzioni dell'oggetto.

Decisioni di Gabriele del 10 dicembre 2026: la mappatura si crea dal controllo, con Ctrl+M nel
Fronte, e dagli slot del Fronte del mappatore; il CC o la nota si imparano muovendo il controller
o suonando, attraverso SoundClay keyboard, oppure si scrivono; un controllo mappato lo dice nel
Fronte, sempre. Per la 1.16.0: gli slot di MIDI-CAT e di CV-MAP hanno le impostazioni che hanno
in Rack, tranne i LED e il CLK; CV-MAP prende il primo canale libero, che poi si cambia dallo
slot; MIDI-CAT e CV-MAP mappano anche un modulo intero, un parametro per slot.
"""

import collections
import re
from typing import NamedTuple

import wx

import cavi as testi_cavi
import espressioni
import griglia as g
import manopole
import nomi_personali
from lingua import _

MIDI_MAP = ("Core", "MIDI-Map")
MIDI_CAT = ("Stoermelder-P1", "MidiCat")
MIDI_CAT_XL = ("Stoermelder-P1", "MidiCatXl")
CV_MAP = ("Stoermelder-P1", "CVMap")
CV_PAM = ("Stoermelder-P1", "CVPam")
MICRO_MAP = ("Stoermelder-P1", "CVMapMicro")
MASSIMO_MAPPE = g.MASSIMO_MAPPE
NUMERO_CELLE = 16
# Ogni quanto il dialogo chiede al ponte se ha sentito qualcosa, in millisecondi.
INTERVALLO_ASCOLTO = 150


class Tipo(NamedTuple):
    """Com'è fatto un mappatore. nome è quello della libreria; slot, quanti ne ha; impara è "cc",
    "cc_o_nota", o None se il parametro non si muove dal controller; canali è "ingresso" per
    CV-MAP, "uscita" per CV-PAM, o None; partenza sono le impostazioni di uno slot nuovo, come
    Rack le scrive; da_capo dice se Rack, rileggendo "maps", svuota prima tutti gli slot: MIDI-CAT
    no, e gli slot che non riceve restano come sono; intero, se il suo Fronte mappa anche un
    modulo intero."""

    nome: str
    slot: int
    impara: str | None
    canali: str | None
    partenza: tuple
    da_capo: bool
    intero: bool


# Lo slot nuovo di MIDI-CAT, letto nel sorgente di PackOne, MidiCat.cpp: le chiavi che mancano
# lasciano lo slot com'era, così si scrivono tutte. Il bit 0 di midiOptions è Send "note on,
# velocity 0".
PARTENZA_MIDI_CAT = (("cc14bit", False), ("ccMode", 0), ("clockMode", 0), ("clockSource", 0), ("curve", 0.0), ("label", ""),
                     ("lightFirstId", -1), ("lightNumColors", 0), ("max", 1.0), ("midiOptions", 0), ("min", 0.0), ("noteMode", 0),
                     ("slew", 0.0))
PARTENZA_CV_MAP = (("max", 1.0), ("min", 0.0), ("slew", 0.0))
TIPI = {MIDI_MAP: Tipo("MIDI Map", 128, "cc", None, (), True, False),
        MIDI_CAT: Tipo("MIDI-CAT", 128, "cc_o_nota", None, PARTENZA_MIDI_CAT, False, True),
        MIDI_CAT_XL: Tipo("MIDI-CAT XL", 128, "cc_o_nota", None, PARTENZA_MIDI_CAT, False, True),
        CV_MAP: Tipo("CV-MAP", 32, None, "ingresso", PARTENZA_CV_MAP, True, True),
        CV_PAM: Tipo("CV-PAM", 32, None, "uscita", (), True, False),
        MICRO_MAP: Tipo("µMAP", 1, None, None, (), True, False)}
MAPPATORI = tuple(TIPI)
BIT_VELOCITA_ZERO = 0
# Le voci del menu del modulo di PackOne che cambiano le mappature in Rack, dove la griglia non le
# vede: il Fronte non le mostra, e ha le sue, come Mappa un modulo intero. Lette nel Rack vero.
VOCI_CHE_MAPPANO = ("Import MIDI-MAP preset", "Clear all mappings", "Map module (left)", "Map module (select)", "Map parameters by selection")
# I modi di MIDI-CAT coi nomi di PackOne, nell'ordine dei numeri che Rack scrive.
MODI_CC = ("Direct", "Pickup (snap)", "Pickup (jump)", "Toggle", "Toggle + Value", "Snapped", "Snapped (short/long)")
MODI_NOTA = ("Momentary", "Momentary + Velocity", "Toggle", "Toggle + Velocity", "Snapped", "Snapped (short/long)")


class Celle(NamedTuple):
    """Le sedici celle di un modulo: la chiave dei dati, cc o nota, le prese sotto le celle, che
    danno loro il nome, e i valori di partenza, letti da un modulo appena creato in Rack 2.6.6."""

    chiave: str
    tipo: str
    prese: str
    partenza: tuple


CC_DI_PARTENZA = tuple(range(1, 17))
NOTE_DI_PARTENZA = (48, 49, 50, 51, 44, 45, 46, 47, 40, 41, 42, 43, 36, 37, 38, 39)
CELLE = {("Core", "MIDICCToCVInterface"): Celle("ccs", "cc", "uscite", CC_DI_PARTENZA),
         ("Core", "MIDITriggerToCVInterface"): Celle("notes", "nota", "uscite", NOTE_DI_PARTENZA),
         ("Core", "CV-CC"): Celle("ccs", "cc", "ingressi", CC_DI_PARTENZA),
         ("Core", "CV-Gate"): Celle("notes", "nota", "ingressi", NOTE_DI_PARTENZA)}


def e_mappatore(oggetto):
    return (oggetto.plugin, oggetto.modello) in TIPI


def tipo_di(oggetto):
    """Il Tipo del mappatore, o None se l'oggetto non lo è."""
    return TIPI.get((oggetto.plugin, oggetto.modello))


def massimo(mappatore):
    """Quante mappature tiene il mappatore."""
    tipo = tipo_di(mappatore)
    return tipo.slot if tipo is not None else MASSIMO_MAPPE


def voci_escluse(oggetto):
    """I nomi delle voci di primo livello del menu del modulo che il Fronte non mostra."""
    return set(VOCI_CHE_MAPPANO) if e_mappatore(oggetto) else set()


def celle_di(oggetto):
    """Le Celle del modulo, o None se non ne ha."""
    return CELLE.get((oggetto.plugin, oggetto.modello))


def valori_celle(oggetto, dati_modulo=None):
    """I sedici valori delle celle: dai dati letti da Rack, se ci sono, poi da quelli che
    l'oggetto ricorda, poi dallo stato del preset, poi quelli di partenza."""
    celle = celle_di(oggetto)
    if celle is None:
        return []
    for fonte in (dati_modulo, oggetto.opzioni, (oggetto.salvato or {}).get("data")):
        valori = fonte.get(celle.chiave) if isinstance(fonte, dict) else None
        if isinstance(valori, list) and len(valori) >= NUMERO_CELLE and all(isinstance(v, int) for v in valori[:NUMERO_CELLE]):
            return list(valori[:NUMERO_CELLE])
    return list(celle.partenza)


# Le impostazioni degli slot


def normali(tipo, valori):
    """Le impostazioni come le tiene Mappa: (chiave, valore) in ordine, solo le chiavi che lo slot
    ha in partenza, solo quelle col valore cambiato."""
    partenza = dict(tipo.partenza) if tipo is not None else {}
    return tuple(sorted((chiave, valore) for chiave, valore in valori.items()
                        if chiave in partenza and isinstance(valore, (bool, int, float, str)) and valore != partenza[chiave]))


def impostazioni(mappa):
    """Tutte le impostazioni dello slot, in un dizionario: quelle di partenza, sotto quelle della
    mappa."""
    tipo = tipo_di(mappa.mappatore)
    return {**dict(tipo.partenza if tipo is not None else ()), **dict(mappa.impostazioni)}


def con_impostazioni(mappa, **cambi):
    """La mappa con le impostazioni cambiate."""
    return mappa._replace(impostazioni=normali(tipo_di(mappa.mappatore), {**impostazioni(mappa), **cambi}))


def cursori(mappatore):
    """Le impostazioni numeriche dello slot: (chiave, nome, minimo, massimo, in percentuale),
    coi limiti dei cursori di PackOne."""
    tipo = tipo_di(mappatore)
    if tipo is None or not tipo.partenza:
        return []
    elenco = [("slew", _("Slew"), 0.0, 5.0, False), ("min", _("Minimo"), -1.0, 2.0, True), ("max", _("Massimo"), -1.0, 2.0, True)]
    if tipo.impara == "cc_o_nota":
        elenco.append(("curve", _("Curva"), -3.0, 3.0, False))
    return elenco


def intervalli(mappatore):
    """Gli intervalli già pronti, come Presets di PackOne: (nome, minimo, massimo)."""
    tipo = tipo_di(mappatore)
    if tipo is None or not tipo.partenza:
        return []
    elenco = [(_("Predefinito, da 0% a 100%"), 0.0, 1.0), (_("Invertito, da 100% a 0%"), 1.0, 0.0)]
    if tipo.impara == "cc_o_nota":
        elenco += [(_("Metà bassa, da 0% a 50%"), 0.0, 0.5), (_("Metà alta, da 50% a 100%"), 0.5, 1.0)]
    return elenco


def testo_cursore(valore, percento):
    """Il valore come si dice: 50% in percentuale, 0.25 altrimenti, col punto come i valori di Rack."""
    if percento:
        testo = f"{valore * 100:.1f}".rstrip("0").rstrip(".")
        return ("0" if testo in ("-0", "") else testo) + "%"
    return f"{valore:.2f}"


def leggi_cursore(testo, minimo, massimo, percento):
    """Il valore scritto, col punto o con la virgola, e in percentuale col simbolo o senza, o dalla 3.1.0 un conto; None
    se non è un numero o esce dai limiti."""
    valore = espressioni.calcola(espressioni.preparata(str(testo), "%"))
    if valore is None:
        return None
    if percento:
        valore /= 100
    return valore if minimo - 1e-9 <= valore <= massimo + 1e-9 else None


# I testi


def testo_cc(cc):
    """"CC 74", "nessun CC", o dalla 3.1.0 "Manopola 1A", per le manopole della tastiera virtuale."""
    if manopole.nome_del_cc(cc):
        return manopole.nome_del_cc(cc)
    return _("CC {numero}").format(numero=cc) if cc is not None and cc >= 0 else _("nessun CC")


def testo_nota(nota):
    """"Do4", come la tastiera virtuale, o "nessuna nota"."""
    from tastiera import nome_nota
    return nome_nota(nota) if nota is not None and 0 <= nota <= 127 else _("nessuna nota")


def testo_valore(tipo, valore, ascolta=True):
    """Il CC o la nota di una cella. Un modulo che manda i CC invece di ascoltarli, come CV to MIDI CC, con le manopole
    della tastiera virtuale non c'entra: lì serve il numero."""
    if tipo != "cc":
        return testo_nota(valore)
    return testo_cc(valore) if ascolta or valore < 0 else _("CC {numero}").format(numero=valore)


def testo_canale(canali, canale):
    """"ingresso 1 canale 3" per CV-MAP, "uscita 2 canale 1" per CV-PAM: canale va da 0 a 31."""
    porta, numero = canale // 16 + 1, canale % 16 + 1
    if canali == "uscita":
        return _("uscita {porta} canale {numero}").format(porta=porta, numero=numero)
    return _("ingresso {porta} canale {numero}").format(porta=porta, numero=numero)


def testo_ingresso(mappa):
    """Quello che muove il parametro, o dove va il suo valore: "CC 74", "nota Do4", "CC 74 e
    nota Do4", "ingresso 1 canale 3", "uscita 1 canale 3"; per µMAP niente."""
    tipo = tipo_di(mappa.mappatore)
    if tipo is None or tipo.impara == "cc":
        return testo_cc(mappa.cc)
    if tipo.impara == "cc_o_nota":
        nota = _("nota {nota}").format(nota=testo_nota(mappa.nota)) if mappa.nota is not None else None
        if mappa.cc is not None and nota is not None:
            return _("{cc} e {nota}").format(cc=testo_cc(mappa.cc), nota=nota)
        if mappa.cc is not None:
            return testo_cc(mappa.cc)
        return nota or _("nessun CC né nota")
    if tipo.canali is not None:
        return testo_canale(tipo.canali, mappa.canale or 0)
    return ""


def testo_sul_controllo(mappa):
    """Quello che il parametro mappato dice nel Fronte, dopo il valore: "CC 74", "nota Do4",
    "CV-MAP ingresso 1 canale 3", "verso CV-PAM uscita 1 canale 3", "µMAP"."""
    tipo = tipo_di(mappa.mappatore)
    if tipo is None or tipo.impara == "cc":
        return testo_cc(mappa.cc) if mappa.cc is not None else _("mappato senza CC")
    if tipo.impara == "cc_o_nota":
        return testo_ingresso(mappa) if mappa.cc is not None or mappa.nota is not None else _("mappato senza CC né nota")
    if tipo.canali == "uscita":
        return _("verso {nome} {canale}").format(nome=tipo.nome, canale=testo_ingresso(mappa))
    if tipo.canali == "ingresso":
        return f"{tipo.nome} {testo_ingresso(mappa)}"
    return tipo.nome


def parametri_del_modello(cache, nomi, oggetto):
    """I parametri che si possono mappare, (indice, nome), coi nomi dati da Gabriele: quelli sul
    pannello e i nascosti che ha scelto di mostrare."""
    from cache_nomi import cerca_modello
    modello = cerca_modello(cache, oggetto.plugin, oggetto.modello) or {}
    mostrati = nomi_personali.mostrati(nomi, oggetto.plugin, oggetto.modello)
    elenco = []
    for p in modello.get("parametri") or []:
        if not isinstance(p, dict) or not isinstance(p.get("indice"), int):
            continue
        if p.get("sul_pannello") is False and p["indice"] not in mostrati:
            continue
        elenco.append((p["indice"], nomi_personali.nome_da_mostrare(nomi, oggetto.plugin, oggetto.modello, "parametri", p["indice"], p.get("nome", ""))))
    return elenco


def nome_parametro(cache, nomi, oggetto, indice):
    from cache_nomi import cerca_modello
    modello = cerca_modello(cache, oggetto.plugin, oggetto.modello) or {}
    nome_rack = next((p.get("nome", "") for p in modello.get("parametri") or [] if isinstance(p, dict) and p.get("indice") == indice), "")
    nome = nomi_personali.nome_da_mostrare(nomi, oggetto.plugin, oggetto.modello, "parametri", indice, nome_rack)
    return nome or _("parametro {numero}").format(numero=indice + 1)


def nome_oggetto(griglia, oggetto):
    """"A1 VCO", con la casa, se l'oggetto è nella griglia."""
    casa = griglia.dove(oggetto) if griglia is not None else None
    return f"{g.coordinata(*casa)} {oggetto.detto}" if casa is not None else oggetto.detto


def testo_mappa(griglia, cache, nomi, mappa):
    """"CC 74, A1 VCO, Frequency": quello che lo muove, poi il controllo, e l'etichetta dello slot
    di MIDI-CAT, se ce l'ha."""
    parti = [testo_ingresso(mappa), nome_oggetto(griglia, mappa.bersaglio), nome_parametro(cache, nomi, mappa.bersaglio, mappa.parametro)]
    etichetta = dict(mappa.impostazioni).get("label")
    if etichetta:
        parti.append(_("etichetta {etichetta}").format(etichetta=etichetta))
    return ", ".join(parte for parte in parti if parte)


def ordine_di_lettura(griglia, oggetto):
    """Per ordinare gli oggetti come si legge la griglia: riga 1 prima, da sinistra."""
    casa = griglia.dove(oggetto) or (0, 0)
    return (casa[1], casa[0])


def elenco(griglia, cache, nomi):
    """Per Ctrl+M nella griglia, dalla 2.17.0: i rami (titolo, voci) con tutto quello che un controller muove. Le
    mappature di ogni mappatore, in ordine di slot, col dato ("mappa", Mappa), poi le celle collegate dei moduli
    MIDI, col dato ("cella", oggetto). Un CC che muove più controlli lo dice."""
    # Si conta il CC, o la nota, e non lo slot: MIDI-CAT può averli tutti e due, o nessuno.
    che_imparano = [m for m in griglia.mappe if (tipo_di(m.mappatore) or TIPI[MIDI_MAP]).impara is not None]
    dei_cc = collections.Counter(m.cc for m in che_imparano if m.cc is not None)
    delle_note = collections.Counter(m.nota for m in che_imparano if m.nota is not None)
    rami = []
    for mappatore in mappatori_della_griglia(griglia):
        voci = []
        for mappa in griglia.mappe_di(mappatore):
            testo, impara = testo_mappa(griglia, cache, nomi, mappa), tipo_di(mappatore).impara is not None
            for quanti, cosa in ((dei_cc[mappa.cc], testo_cc(mappa.cc)), (delle_note[mappa.nota], testo_nota(mappa.nota) if mappa.nota is not None else "")):
                if impara and quanti > 1:
                    # Con un CC e una nota nello stesso slot si dice quale dei due.
                    tutti_e_due = mappa.cc is not None and mappa.nota is not None
                    testo += ", " + (_("{cosa} muove {n} controlli") if tutti_e_due else _("muove {n} controlli")).format(cosa=cosa, n=quanti)
            voci.append((testo, ("mappa", mappa)))
        rami.append((nome_oggetto(griglia, mappatore), voci))
    for oggetto in sorted(griglia.case.values(), key=lambda o: ordine_di_lettura(griglia, o)):
        celle = celle_di(oggetto)
        if celle is None or celle.prese != "uscite":
            continue
        valori, voci = valori_celle(oggetto), []
        for cavo in sorted(griglia.cavi_out(oggetto), key=lambda c: c.uscita):
            if cavo.uscita < len(valori):
                verso = _("verso {oggetto}, In {presa}").format(oggetto=nome_oggetto(griglia, cavo.a), presa=testi_cavi.nome_porta(nomi, cavo.a, "ingressi", cavo.ingresso))
                voci.append((f"{testo_valore(celle.tipo, valori[cavo.uscita])}, {verso}", ("cella", oggetto)))
        rami.append((nome_oggetto(griglia, oggetto), voci))
    return [ramo for ramo in rami if ramo[1]]


def mappatori_della_griglia(griglia):
    return sorted((o for o in griglia.case.values() if e_mappatore(o)), key=lambda o: ordine_di_lettura(griglia, o))


def mappe_del_mappatore(griglia, mappatore):
    """Le mappature del mappatore nell'ordine dei suoi slot: quelle di CV-PAM per canale."""
    mappe = griglia.mappe_di(mappatore)
    tipo = tipo_di(mappatore)
    if tipo is not None and tipo.canali == "uscita":
        return sorted(mappe, key=lambda m: m.canale if m.canale is not None else tipo.slot)
    return mappe


def canale_libero(griglia, mappatore, tranne=None):
    """Il primo canale che nessuna mappatura del mappatore usa, senza contare tranne; None se li
    usano tutti."""
    tipo = tipo_di(mappatore)
    usati = {m.canale for m in griglia.mappe_di(mappatore) if m != tranne}
    return next((canale for canale in range(tipo.slot if tipo is not None else 0) if canale not in usati), None)


# Leggere quello che si scrive


def leggi_cc(testo):
    """Il CC scritto, da 0 a 127, anche come "CC 21"; None se non va."""
    testo = str(testo).strip()
    if testo[:2].casefold() == "cc":
        testo = testo[2:].strip()
    if not re.fullmatch(r"\d{1,3}", testo):
        return None
    numero = int(testo)
    return numero if numero <= 127 else None


NOMI_DELLE_NOTE = {"do": 0, "re": 2, "mi": 4, "fa": 5, "sol": 7, "la": 9, "si": 11,
                   "c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
FORMA_DELLA_NOTA = re.compile(r"(do|re|mi|fa|sol|la|si|[a-g])\s*(#|diesis|b|bemolle)?\s*(-?\d{1,2})", re.IGNORECASE)


def leggi_nota(testo):
    """La nota scritta, come Do4, Do#4, Mib3, C#4, Bb2 o 60; la 60 è il Do centrale, Do4. None
    se non va."""
    testo = str(testo).strip()
    if re.fullmatch(r"\d{1,3}", testo):
        numero = int(testo)
        return numero if numero <= 127 else None
    forma = FORMA_DELLA_NOTA.fullmatch(testo)
    if forma is None:
        return None
    nome, alterazione, ottava = forma.groups()
    semitono = NOMI_DELLE_NOTE[nome.casefold()]
    if alterazione:
        semitono += 1 if alterazione.casefold() in ("#", "diesis") else -1
    numero = (int(ottava) + 1) * 12 + semitono
    return numero if 0 <= numero <= 127 else None


def leggi_valore(tipo, testo):
    """Il valore scritto. Per "cc_o_nota", di MIDI-CAT, ("cc", numero) o ("nota", numero): un
    numero, anche come "CC 21", è un CC; un nome, come Do4, è una nota."""
    if tipo == "cc":
        return leggi_cc(testo)
    if tipo == "nota":
        return leggi_nota(testo)
    cc = leggi_cc(testo)
    if cc is not None:
        return ("cc", cc)
    if not re.search(r"[^\d\s]", str(testo)):
        return None
    nota = leggi_nota(testo)
    return ("nota", nota) if nota is not None else None


def testo_da_scrivere(tipo, valore):
    """Il valore come si scrive nel campo: 74 per un CC, Do4 per una nota."""
    if tipo == "cc_o_nota":
        if not valore:
            return ""
        tipo, valore = valore
    if valore is None or valore < 0:
        return ""
    return str(valore) if tipo == "cc" else testo_nota(valore)


# I dati di Rack


def _midi(valore):
    return valore if isinstance(valore, int) and not isinstance(valore, bool) and 0 <= valore <= 127 else None


def voce_per_rack(mappa, numero):
    """La voce di "maps" per lo slot della mappa, con numero, l'id del modulo in Rack."""
    tipo = tipo_di(mappa.mappatore) or TIPI[MIDI_MAP]
    voce = impostazioni(mappa)
    if tipo.impara is not None:
        voce["cc"] = mappa.cc if mappa.cc is not None else -1
    if tipo.impara == "cc_o_nota":
        voce["note"] = mappa.nota if mappa.nota is not None else -1
    if tipo.canali == "ingresso":
        voce["input"] = mappa.canale if mappa.canale is not None else 0
    voce["moduleId"] = numero
    voce["paramId"] = mappa.parametro
    return voce


def maps_per_rack(mappe, mappatore, id_di, riempi=False):
    """I dati "maps" del mappatore: per ogni sua mappatura, nell'ordine degli slot, quello che la
    muove, l'id del modulo, il parametro e le impostazioni dello slot. id_di(oggetto) dà l'id, o
    None: quella mappatura si salta. CV-PAM mette ogni mappatura al posto del suo canale, con
    voci vuote in mezzo, che Rack salta. Con riempi, per MIDI-CAT, che non svuota gli slot che non
    riceve, le voci vuote arrivano fino all'ultimo slot: una voce senza "cc" e senza "note" lo
    svuota."""
    tipo = tipo_di(mappatore) or TIPI[MIDI_MAP]
    maps = []
    for mappa in mappe:
        if mappa.mappatore is not mappatore:
            continue
        numero = id_di(mappa.bersaglio)
        if numero is None:
            continue
        if tipo.canali == "uscita":
            if not isinstance(mappa.canale, int) or not 0 <= mappa.canale < tipo.slot:
                continue
            maps += [{} for _vuota in range(mappa.canale + 1 - len(maps))]
            maps[mappa.canale] = voce_per_rack(mappa, numero)
        elif len(maps) < tipo.slot:
            maps.append(voce_per_rack(mappa, numero))
    if riempi and not tipo.da_capo:
        maps += [{} for _vuota in range(tipo.slot - len(maps))]
    return maps


def maps_dai_dati(dati, mappatore=None):
    """Le mappature nei dati di un mappatore, MIDI-Map se non si dice: (id del modulo, parametro,
    campi), dove campi sono gli argomenti di Mappa dopo il parametro. Gli slot senza parametro si
    saltano; cc e nota sono None se lo slot non li ha."""
    tipo = (tipo_di(mappatore) if mappatore is not None else None) or TIPI[MIDI_MAP]
    maps = dati.get("maps") if isinstance(dati, dict) else None
    elenco = []
    for posizione, voce in enumerate(maps if isinstance(maps, list) else []):
        if not isinstance(voce, dict) or posizione >= tipo.slot:
            continue
        numero, parametro = voce.get("moduleId"), voce.get("paramId")
        if not isinstance(numero, int) or numero < 0 or not isinstance(parametro, int) or parametro < 0:
            continue
        campi = {"cc": _midi(voce.get("cc")) if tipo.impara is not None else None}
        if tipo.impara == "cc_o_nota":
            campi["nota"] = _midi(voce.get("note"))
        if tipo.canali == "ingresso":
            canale = voce.get("input")
            campi["canale"] = canale if isinstance(canale, int) and not isinstance(canale, bool) and 0 <= canale < tipo.slot else posizione
        elif tipo.canali == "uscita":
            campi["canale"] = posizione
        if tipo.partenza:
            campi["impostazioni"] = normali(tipo, voce)
        elenco.append((numero, parametro, campi))
    return elenco[:tipo.slot]


def senza_mappe(oggetto, modulo):
    """Il modulo di un mappatore senza le mappature, che tiene la griglia: una copia leggera. Gli
    altri moduli tornano come sono."""
    if not e_mappatore(oggetto) or not isinstance(modulo, dict):
        return modulo
    dati = modulo.get("data")
    if not isinstance(dati, dict) or "maps" not in dati:
        return modulo
    return {**modulo, "data": {chiave: valore for chiave, valore in dati.items() if chiave != "maps"}}


# Il dialogo che impara


class DialogoAscolto(wx.Dialog):
    """Impara un CC o una nota: ascolta la tastiera virtuale e, dalla 2.17.0, tutti gli apparecchi MIDI
    collegati, e prende il primo che arriva. Intanto si può scrivere il numero, o la nota, e
    premere Invio; Esc annulla. tipo è "cc", "nota", o "cc_o_nota" per MIDI-CAT, che prende
    l'uno o l'altra; vivo, se c'è, è il collegamento con Rack."""

    def __init__(self, genitore, titolo, tipo, attuale=None, vivo=None, avvisa=None, ascolta=True):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=titolo, style=STILE_ADATTABILE)
        self.tipo = tipo
        self.vivo = vivo
        self.avvisa = avvisa or (lambda _testo, **_opzioni: None)
        self.valore = None
        self._in_attesa = False
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(pannello, label=self.spiegazione()), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        self.campo = wx.TextCtrl(pannello, value=testo_da_scrivere(tipo, attuale))
        self.campo.SetMinSize(self.FromDIP(wx.Size(320, -1)))
        sizer.Add(self.campo, 0, wx.EXPAND | wx.ALL, 6)
        # Le manopole della tastiera virtuale, dalla 3.1.0: qui i loro tasti scriverebbero nel campo.
        if tipo != "nota" and ascolta:
            for n in range(len(manopole.NOMI)):
                scelta = wx.Button(pannello, label=_("{manopola} della tastiera virtuale").format(manopola=manopole.nome(n).replace(manopole.NOMI[n], "&" + manopole.NOMI[n])))
                scelta.Bind(wx.EVT_BUTTON, lambda _e, cc=manopole.CC[n]: self.sentito({"cc": cc}, None))
                sizer.Add(scelta, 0, wx.LEFT | wx.RIGHT, 6)
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        conferma = wx.Button(pannello, wx.ID_OK, label=_("OK"))
        annulla = wx.Button(pannello, wx.ID_CANCEL, label=_("Annulla"))
        conferma.SetDefault()
        pulsanti.Add(conferma, 0, wx.ALL, 6)
        pulsanti.Add(annulla, 0, wx.ALL, 6)
        sizer.Add(pulsanti)
        pannello.SetSizer(sizer)
        conferma.Bind(wx.EVT_BUTTON, lambda _e: self.conferma())
        self.orologio = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda _e: self.chiedi(), self.orologio)
        adatta_finestra(self, pannello, (480, 180))
        self.campo.SetFocus()
        self.campo.SelectAll()
        if self.vivo is not None:
            self.orologio.Start(INTERVALLO_ASCOLTO)

    def spiegazione(self):
        """L'etichetta del campo, che NVDA legge entrando: cosa fare per imparare e cosa scrivere."""
        apparecchi = getattr(self.vivo, "apparecchi", None)
        if isinstance(apparecchi, list) and not any(a.get("stato") not in ("escluso", "occupato") for a in apparecchi):
            return _("Non sento nessun apparecchio MIDI. {cosa}").format(cosa=self._che_cosa_fare())
        return self._che_cosa_fare()

    def _che_cosa_fare(self):
        if self.tipo == "cc":
            scrivi = _("o scrivi il CC, da 0 a 127, e premi Invio:")
            if self.vivo is None:
                return _("Rack non è in funzione: scrivi il CC, da 0 a 127, e premi Invio:")
            return _("Muovi una manopola o un cursore di un apparecchio MIDI, {scrivi}").format(scrivi=scrivi)
        if self.tipo == "cc_o_nota":
            if self.vivo is None:
                return _("Rack non è in funzione: scrivi il CC, come 74, o la nota, come Do4, e premi Invio:")
            return _("Muovi una manopola di un apparecchio MIDI o suona una nota, o scrivi il CC, come 74, o la nota, come Do4, e premi Invio:")
        scrivi = _("o scrivi la nota, come Do4, Do#4 o 60, e premi Invio:")
        if self.vivo is None:
            return _("Rack non è in funzione: scrivi la nota, come Do4, Do#4 o 60, e premi Invio:")
        return _("Suona una nota sulla tastiera MIDI, {scrivi}").format(scrivi=scrivi)

    def chiedi(self):
        if self._in_attesa or self.vivo is None:
            return
        self._in_attesa = True
        self.vivo.ascoltato(lambda dati, problema: wx.CallAfter(self.sentito, dati, problema))

    def sentito(self, dati, problema):
        """Quello che il ponte ha sentito: il primo CC, o la prima nota, chiude il dialogo."""
        if not self:
            return
        self._in_attesa = False
        if problema is not None or not isinstance(dati, dict) or self.valore is not None:
            return
        for tipo in ("cc", "nota") if self.tipo == "cc_o_nota" else (self.tipo,):
            numero = dati.get(tipo)
            if isinstance(numero, int) and 0 <= numero <= 127:
                self.valore = (tipo, numero) if self.tipo == "cc_o_nota" else numero
                self.orologio.Stop()
                self.EndModal(wx.ID_OK)
                return

    def conferma(self):
        if self.valore is not None:
            return
        valore = leggi_valore(self.tipo, self.campo.GetValue())
        if valore is None:
            problemi = {"cc": _("Non è un CC da 0 a 127"), "nota": _("Non è una nota: scrivila come Do4, Do#4 o 60"),
                        "cc_o_nota": _("Non è un CC né una nota: scrivi un CC come 74, o una nota come Do4")}
            self.avvisa(problemi[self.tipo], suono="azione_impossibile")
            self.campo.SetFocus()
            self.campo.SelectAll()
            return
        self.valore = valore
        self.orologio.Stop()
        self.EndModal(wx.ID_OK)


def impara(genitore, titolo, tipo, attuale=None, vivo=None, avvisa=None, ascolta=True):
    """Apre il dialogo che impara un CC o una nota, e restituisce il numero, o per "cc_o_nota"
    ("cc", numero) o ("nota", numero); None se si annulla. Con vivo, il ponte ascolta finché il
    dialogo è aperto. ascolta è falso per le celle che mandano, dove le manopole della tastiera non c'entrano."""
    dialogo = DialogoAscolto(genitore, titolo, tipo, attuale, vivo, avvisa, ascolta)
    if vivo is not None:
        vivo.ascolta(True)
    try:
        if dialogo.ShowModal() != wx.ID_OK:
            return None
        return dialogo.valore
    finally:
        dialogo.orologio.Stop()
        if vivo is not None:
            vivo.ascolta(False)
        dialogo.Destroy()
