"""Le mappature MIDI: MIDI-Map del Core e le celle di MIDI-CC, MIDI-Gate, CV-CC e CV-Gate.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, nella 1.15.0, dalla voce 9 del piano preso da RackAccess.

MIDI-Map lega i CC di un controller MIDI ai parametri dei moduli, e in Rack tiene le mappature
nei suoi dati, sotto "maps", con l'id del modulo e l'indice del parametro. Gli id cambiano ogni
volta che SoundClay fa rinascere i moduli, così le mappature stanno nella griglia, come i cavi,
coi riferimenti agli oggetti: griglia.Mappa. Il collegamento dal vivo le riscrive nei dati del
MIDI-Map con gli id del momento, e il preset con quelli del file; lo stato salvato di un MIDI-Map
non le porta, perché valgono quelle della griglia. In Rack un parametro ha una mappatura sola.

Le celle di MIDI-CC, MIDI-Gate, CV-CC e CV-Gate, sedici CC o sedici note, sono invece dati come
gli altri, sotto "ccs" e "notes", e stanno nelle opzioni dell'oggetto.

Decisioni di Gabriele del 10 dicembre 2026: la mappatura si crea dal controllo, con Ctrl+M nel
Fronte, e dagli slot del Fronte di MIDI-Map; il CC o la nota si imparano muovendo il controller o
suonando, attraverso SoundClay keyboard, oppure si scrivono; un controllo mappato dice il suo CC
nel Fronte, sempre. MIDI-CAT, CV-MAP, CV-PAM e µMAP di PackOne verranno nella 1.16.0.
"""

import re
from typing import NamedTuple

import wx

import griglia as g
import nomi_personali
from lingua import _

MIDI_MAP = ("Core", "MIDI-Map")
MAPPATORI = (MIDI_MAP,)
MASSIMO_MAPPE = g.MASSIMO_MAPPE
NUMERO_CELLE = 16
# Ogni quanto il dialogo chiede al ponte se ha sentito qualcosa, in millisecondi.
INTERVALLO_ASCOLTO = 150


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
    return (oggetto.plugin, oggetto.modello) in MAPPATORI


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


# I testi


def testo_cc(cc):
    """"CC 74", o "nessun CC"."""
    return _("CC {numero}").format(numero=cc) if cc is not None and cc >= 0 else _("nessun CC")


def testo_nota(nota):
    """"Do4", come la tastiera virtuale, o "nessuna nota"."""
    from tastiera import nome_nota
    return nome_nota(nota) if nota is not None and 0 <= nota <= 127 else _("nessuna nota")


def testo_valore(tipo, valore):
    return testo_cc(valore) if tipo == "cc" else testo_nota(valore)


def testo_sul_controllo(mappa):
    """Quello che il parametro mappato dice nel Fronte, dopo il valore: "CC 74"."""
    return testo_cc(mappa.cc) if mappa.cc is not None else _("mappato senza CC")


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
    return f"{g.coordinata(*casa)} {oggetto.nome}" if casa is not None else oggetto.nome


def testo_mappa(griglia, cache, nomi, mappa):
    """"CC 74, A1 VCO, Frequency": il CC, poi il controllo."""
    return f"{testo_cc(mappa.cc)}, {nome_oggetto(griglia, mappa.bersaglio)}, {nome_parametro(cache, nomi, mappa.bersaglio, mappa.parametro)}"


def ordine_di_lettura(griglia, oggetto):
    """Per ordinare gli oggetti come si legge la griglia: riga 1 prima, da sinistra."""
    casa = griglia.dove(oggetto) or (0, 0)
    return (casa[1], casa[0])


def mappatori_della_griglia(griglia):
    return sorted((o for o in griglia.case.values() if e_mappatore(o)), key=lambda o: ordine_di_lettura(griglia, o))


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
    return leggi_cc(testo) if tipo == "cc" else leggi_nota(testo)


def testo_da_scrivere(tipo, valore):
    """Il valore come si scrive nel campo: 74 per un CC, Do4 per una nota."""
    if valore is None or valore < 0:
        return ""
    return str(valore) if tipo == "cc" else testo_nota(valore)


# I dati di Rack


def maps_per_rack(mappe, mappatore, id_di):
    """I dati "maps" del MIDI-Map: per ogni sua mappatura, nell'ordine degli slot, il CC, l'id del
    modulo e il parametro. id_di(oggetto) dà l'id, o None: quella mappatura si salta."""
    maps = []
    for mappa in mappe:
        if mappa.mappatore is not mappatore:
            continue
        numero = id_di(mappa.bersaglio)
        if numero is None:
            continue
        maps.append({"cc": mappa.cc if mappa.cc is not None else -1, "moduleId": numero, "paramId": mappa.parametro})
    return maps


def maps_dai_dati(dati):
    """Le mappature nei dati di un MIDI-Map: (cc, id del modulo, parametro). Gli slot senza
    parametro si saltano; cc è None se lo slot ha il parametro ma non ancora il CC."""
    maps = dati.get("maps") if isinstance(dati, dict) else None
    elenco = []
    for voce in maps if isinstance(maps, list) else []:
        if not isinstance(voce, dict):
            continue
        cc, numero, parametro = voce.get("cc"), voce.get("moduleId"), voce.get("paramId")
        if not isinstance(numero, int) or numero < 0 or not isinstance(parametro, int) or parametro < 0:
            continue
        elenco.append((cc if isinstance(cc, int) and 0 <= cc <= 127 else None, numero, parametro))
    return elenco


def senza_mappe(oggetto, modulo):
    """Il modulo di un MIDI-Map senza le mappature, che tiene la griglia: una copia leggera.
    Gli altri moduli tornano come sono."""
    if not e_mappatore(oggetto) or not isinstance(modulo, dict):
        return modulo
    dati = modulo.get("data")
    if not isinstance(dati, dict) or "maps" not in dati:
        return modulo
    return {**modulo, "data": {chiave: valore for chiave, valore in dati.items() if chiave != "maps"}}


# Il dialogo che impara


class DialogoAscolto(wx.Dialog):
    """Impara un CC o una nota: ascolta SoundClay keyboard, dove passano la tastiera MIDI vera e
    la virtuale, e prende il primo che arriva. Intanto si può scrivere il numero, o la nota, e
    premere Invio; Esc annulla. tipo è "cc" o "nota"; vivo, se c'è, è il collegamento con Rack."""

    def __init__(self, genitore, titolo, tipo, attuale=None, vivo=None, avvisa=None):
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
        if self.tipo == "cc":
            scrivi = _("o scrivi il CC, da 0 a 127, e premi Invio:")
            if self.vivo is None:
                return _("Rack non è in funzione: scrivi il CC, da 0 a 127, e premi Invio:")
            return _("Muovi una manopola o un cursore del controller MIDI, {scrivi}").format(scrivi=scrivi)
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
        numero = dati.get(self.tipo)
        if isinstance(numero, int) and 0 <= numero <= 127:
            self.valore = numero
            self.orologio.Stop()
            self.EndModal(wx.ID_OK)

    def conferma(self):
        if self.valore is not None:
            return
        valore = leggi_valore(self.tipo, self.campo.GetValue())
        if valore is None:
            self.avvisa(_("Non è un CC da 0 a 127") if self.tipo == "cc" else _("Non è una nota: scrivila come Do4, Do#4 o 60"),
                        suono="azione_impossibile")
            self.campo.SetFocus()
            self.campo.SelectAll()
            return
        self.valore = valore
        self.orologio.Stop()
        self.EndModal(wx.ID_OK)


def impara(genitore, titolo, tipo, attuale=None, vivo=None, avvisa=None):
    """Apre il dialogo che impara un CC o una nota, e restituisce il numero, o None se si
    annulla. Con vivo, il ponte ascolta finché il dialogo è aperto."""
    dialogo = DialogoAscolto(genitore, titolo, tipo, attuale, vivo, avvisa)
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
