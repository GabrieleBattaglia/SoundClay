"""I testi dei cavi e il pop-up delle porte, per la griglia e per la finestra dell'oggetto.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 7.

Un capo di cavo si dice con la casa, l'oggetto e la porta: "B3 VCO, Out Sine". Le porte hanno il
nome dato con F2, se c'è, poi quello di Rack, poi "Ingresso 3".
"""

import wx

import colori
import griglia as g
import manopole
import menu_modulo
from lingua import _, plurale


def prese(oggetto, tipo):
    """Le porte dell'oggetto, come coppie (indice, nome di Rack)."""
    elenco = []
    for posizione, presa in enumerate(getattr(oggetto, tipo)):
        if isinstance(presa, dict):
            elenco.append((presa.get("indice", posizione), presa.get("nome", "")))
        else:
            elenco.append((posizione, str(presa)))
    return elenco


def nome_porta(nomi, oggetto, tipo, indice):
    nome_rack = next((nome for i, nome in prese(oggetto, tipo) if i == indice), "")
    return manopole.nome_presa(nomi, oggetto, tipo, indice, nome_rack)


def capo(griglia, nomi, oggetto, tipo, indice, scrivi_casa=g.coordinata):
    """"B3 VCO, Out Sine": dove sta, chi è e quale porta. Con g.casa_parlata, "Bravo 3 VCO, Out Sine"."""
    casa = griglia.dove(oggetto)
    dove = f"{scrivi_casa(*casa)} " if casa is not None else ""
    verso = _("In") if tipo == "ingressi" else _("Out")
    return f"{dove}{oggetto.detto}, {verso} {nome_porta(nomi, oggetto, tipo, indice)}"


def colore(cavo):
    """"cavo rosso": il colore del cavo, detto dopo i suoi capi. Deciso da Gabriele il 10
    dicembre 2026: il colore si dice sempre, ovunque si dice un cavo."""
    return _("cavo {colore}").format(colore=colori.detto(cavo.colore, cavo.a_mano))


# Dalla 1.23.0, la scelta che riporta un cavo al colore della regola.
REGOLA = "regola"


def _tavolozza(finestra, cavi, scelta, voce=lambda esadecimale: esadecimale):
    """Il menu dei colori, col colore in uso segnato se i cavi ne hanno uno solo: la voce scelta
    mette in scelta voce(esadecimale). Dalla 1.23.0, per cavi che ci sono, in cima Secondo la
    regola, segnata se nessuno ha un colore scelto a mano: mette in scelta voce(REGOLA)."""
    tavolozza = wx.Menu()
    if cavi:
        elemento = tavolozza.AppendCheckItem(wx.ID_ANY, _("Secondo la &regola"))
        elemento.Check(not any(c.a_mano for c in cavi))
        finestra.Bind(wx.EVT_MENU, lambda _e: scelta.append(voce(REGOLA)), elemento)
    in_uso = {colori.normale(c.colore) for c in cavi}
    for (esadecimale, _nome), nome in zip(colori.TAVOLOZZA, colori.nomi(), strict=True):
        elemento = tavolozza.AppendCheckItem(wx.ID_ANY, nome[:1].upper() + nome[1:])
        if in_uso == {esadecimale}:
            elemento.Check(True)
        finestra.Bind(wx.EVT_MENU, lambda _e, esadecimale=esadecimale: scelta.append(voce(esadecimale)), elemento)
    return tavolozza


def scegli_colore(finestra, controllo, cavi=()):
    """La tavolozza da sola, in un menu sul controllo: l'esadecimale scelto, o None. Dalla 1.14.0,
    per i colori scelti in Ctrl+Invio; col colore dei cavi segnato, se è uno solo."""
    scelta = []
    menu = _tavolozza(finestra, cavi, scelta)
    controllo.PopupMenu(menu)
    menu.Destroy()
    return scelta[0] if scelta else None


def menu_del_cavo(finestra, controllo, cavi, togli=True, sue=()):
    """Il menu di un cavo, o di tutti i cavi di una presa: Colore, con la tavolozza e il colore
    in uso segnato, e, per un cavo solo, Togli. Restituisce ("colore", esadecimale), ("togli",
    None) o None. Deciso da Gabriele il 10 dicembre 2026. Dalla 2.20.0 sue sono le voci che lo
    sviluppatore del modulo ha dato alla presa, in fondo: allora restituisce ("voce", voce)."""
    scelta = []
    menu = wx.Menu()
    if cavi:
        tavolozza = _tavolozza(finestra, cavi, scelta, lambda esadecimale: ("colore", esadecimale))
        menu.AppendSubMenu(tavolozza, _("&Colore") if len(cavi) == 1 else _("&Colore di tutti i cavi"))
    if togli and len(cavi) == 1:
        elemento = menu.Append(wx.ID_ANY, _("&Togli il cavo"))
        finestra.Bind(wx.EVT_MENU, lambda _e: scelta.append(("togli", None)), elemento)
    if sue:
        if cavi:
            menu.AppendSeparator()
        _menu, mappa = menu_modulo.costruisci_menu(sue, menu)
        for numero, voce in mappa.items():
            finestra.Bind(wx.EVT_MENU, lambda _e, voce=voce: scelta.append(("voce", voce)), id=numero)
    controllo.PopupMenu(menu)
    menu.Destroy()
    return scelta[0] if scelta else None


def testo_entrata(griglia, nomi, cavo):
    """Un cavo visto dall'ingresso: "V/Oct da B3 VCO, Out Sine, cavo rosso"."""
    return _("{porta} da {capo}, {colore}").format(porta=nome_porta(nomi, cavo.a, "ingressi", cavo.ingresso),
                                                   capo=capo(griglia, nomi, cavo.da, "uscite", cavo.uscita), colore=colore(cavo))


def testo_uscita(griglia, nomi, cavo):
    """Un cavo visto dall'uscita: "Sine verso C1 Audio, In Left, cavo rosso"."""
    return _("{porta} verso {capo}, {colore}").format(porta=nome_porta(nomi, cavo.da, "uscite", cavo.uscita),
                                                      capo=capo(griglia, nomi, cavo.a, "ingressi", cavo.ingresso), colore=colore(cavo))


def frase_cavo(griglia, nomi, cavo):
    """Il cavo da dire, in tre frasi: "Da A1 VCO, Out Sine. A C1 VCF, In Audio. Cavo rosso."."""
    return _("Da {da}. A {a}. Cavo {colore}.").format(da=capo(griglia, nomi, cavo.da, "uscite", cavo.uscita),
                                                    a=capo(griglia, nomi, cavo.a, "ingressi", cavo.ingresso),
                                                    colore=colori.detto(cavo.colore, cavo.a_mano))


def frase_entrata(griglia, nomi, cavo):
    """Un cavo da dire, visto dall'ingresso: "V/Oct: da A1 LFO, Out Tri, cavo rosso."."""
    return _("{porta}: da {capo}, {colore}.").format(porta=nome_porta(nomi, cavo.a, "ingressi", cavo.ingresso),
                                                    capo=capo(griglia, nomi, cavo.da, "uscite", cavo.uscita), colore=colore(cavo))


def frase_uscita(griglia, nomi, cavo):
    """Un cavo da dire, visto dall'uscita: "Sine: verso C1 Audio, In Left, cavo rosso."."""
    return _("{porta}: verso {capo}, {colore}.").format(porta=nome_porta(nomi, cavo.da, "uscite", cavo.uscita),
                                                       capo=capo(griglia, nomi, cavo.a, "ingressi", cavo.ingresso), colore=colore(cavo))


def frase_dei_cavi(griglia, nomi, oggetto, tipo):
    """I cavi dell'oggetto da dire, in entrata o in uscita: solo le porte collegate, ognuna con la
    casa, l'oggetto e la porta dall'altra parte. "In entrata. V/Oct: da A1 LFO, Out Tri.", o
    "Nessun cavo in entrata". Lo dicono I e O, nella griglia e nella finestra dell'oggetto."""
    if tipo == "ingressi":
        elenco = [frase_entrata(griglia, nomi, c) for c in griglia.cavi_in(oggetto)] if griglia is not None else []
        return _("In entrata. {elenco}").format(elenco=" ".join(elenco)) if elenco else _("Nessun cavo in entrata")
    elenco = [frase_uscita(griglia, nomi, c) for c in griglia.cavi_out(oggetto)] if griglia is not None else []
    return _("In uscita. {elenco}").format(elenco=" ".join(elenco)) if elenco else _("Nessun cavo in uscita")


def frase_quanti(griglia, nomi, cavo):
    """Dalla 2.5.0, da dire quando un cavo arriva a un ingresso che ne aveva già: "Ora In FM ha 2
    cavi."."""
    return _("Ora In {porta} ha {n} cavi.").format(porta=nome_porta(nomi, cavo.a, "ingressi", cavo.ingresso),
                                                  n=len(griglia.cavi_nell_ingresso(cavo.a, cavo.ingresso)))


def stato_porta(griglia, nomi, oggetto, tipo, indice):
    """Come sta una porta: l'ingresso dice chi lo occupa, l'uscita quanti cavi ha. Dalla 2.5.0 un
    ingresso con più cavi dice prima quanti sono: "2 cavi: da A1 LFO, Out Tri, cavo nero; da ..."."""
    if tipo == "ingressi":
        cavi = griglia.cavi_nell_ingresso(oggetto, indice)
        if not cavi:
            return _("libera")
        capi = [_("da {capo}, {colore}").format(capo=capo(griglia, nomi, cavo.da, "uscite", cavo.uscita), colore=colore(cavo)) for cavo in cavi]
        if len(cavi) == 1:
            return _("occupata {capo}").format(capo=capi[0])
        return _("{n} cavi: {capi}").format(n=len(cavi), capi="; ".join(capi))
    quanti = sum(1 for c in griglia.cavi_out(oggetto) if c.uscita == indice)
    return plurale(quanti, "{n} cavo", "{n} cavi") if quanti else _("nessun cavo")


class DialogoScelta(wx.Dialog):
    """Un piccolo albero da cui scegliere con Invio: le porte, o i cavi.

    rami è un elenco di (titolo, voci), voci un elenco di (testo, dato), o dalla 1.14.0 di (testo,
    dato, figli), con figli un elenco di voci uguale, chiuso all'inizio; i rami vuoti non si
    mostrano. Invio su una voce la sceglie, anche se ha figli, Esc chiude senza scegliere. Non c'è
    un pulsante predefinito: Invio lo prende l'albero, con la guardia del tasto tenuto giù.
    menu, se c'è, si chiama col tasto Applicazioni o con Shift+F10 sulla voce: menu(dialogo,
    dato) restituisce "scegli" per sceglierla, un testo nuovo per la voce, o None.
    azione, se c'è, riceve (dialogo, dato) quando si sceglie, e restituisce il dato da dare a chi
    ha aperto il dialogo, o None per restare: serve a chiedere qualcosa in più, come un colore.
    iniziale, dalla 1.15.0, è il dato della voce da cui partire, se c'è: i suoi rami si aprono.
    """

    def __init__(self, genitore, titolo, rami, menu=None, azione=None, iniziale=None):
        from GBwx import STILE_ADATTABILE, GuardiaInvio, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=titolo, style=STILE_ADATTABILE)
        self.scelto = None
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(pannello, label=titolo + ":"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        self.albero = wx.TreeCtrl(pannello, style=wx.TR_HAS_BUTTONS | wx.TR_HIDE_ROOT | wx.TR_SINGLE | wx.TR_LINES_AT_ROOT)
        self.albero.SetMinSize(self.FromDIP(wx.Size(520, 300)))
        sizer.Add(self.albero, 1, wx.EXPAND | wx.ALL, 6)
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        scegli = wx.Button(pannello, label=_("&Scegli"))
        annulla = wx.Button(pannello, wx.ID_CANCEL, label=_("Annulla"))
        pulsanti.Add(scegli, 0, wx.ALL, 6)
        pulsanti.Add(annulla, 0, wx.ALL, 6)
        sizer.Add(pulsanti)
        pannello.SetSizer(sizer)
        radice = self.albero.AddRoot(titolo)
        self._iniziale, self._voce_iniziale = iniziale, None
        primo = None
        for titolo_ramo, voci in rami:
            if not voci:
                continue
            ramo = self.albero.AppendItem(radice, f"{titolo_ramo}, {len(voci)}")
            primo = self._aggiungi_voci(ramo, voci, primo)
            self.albero.Expand(ramo)
        self.azione = azione
        self._appena_rinunciato = False
        if self._voce_iniziale is not None:
            self.albero.EnsureVisible(self._voce_iniziale)
            self.albero.SelectItem(self._voce_iniziale)
        elif primo is not None:
            self.albero.SelectItem(primo)
        scegli.Bind(wx.EVT_BUTTON, lambda _e: self.conferma())
        self.albero.Bind(wx.EVT_KEY_DOWN, self.tasto)
        self.albero.Bind(wx.EVT_TREE_ITEM_ACTIVATED, lambda _e: self.conferma())
        self.menu = menu
        if menu is not None:
            self.albero.Bind(wx.EVT_CONTEXT_MENU, self.apri_menu)
        adatta_finestra(self, pannello, (560, 420))
        self.guardia = GuardiaInvio()
        self.albero.SetFocus()

    def tasto(self, evento):
        if evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento):
                self.conferma()
            return
        evento.Skip()

    def apri_menu(self, _evento):
        voce = self.albero.GetSelection()
        dati = self.albero.GetItemData(voce) if voce.IsOk() else None
        if dati is None:
            return
        risultato = self.menu(self, dati[0])
        if risultato == "scegli":
            self.conferma()
        elif isinstance(risultato, str):
            self.albero.SetItemText(voce, risultato)

    def _aggiungi_voci(self, padre, voci, primo):
        for testo, dato, *figli in voci:
            voce = self.albero.AppendItem(padre, testo, data=(dato,))
            if primo is None:
                primo = voce
            if self._iniziale is not None and self._voce_iniziale is None and dato == self._iniziale:
                self._voce_iniziale = voce
            if figli and figli[0]:
                self._aggiungi_voci(voce, figli[0], primo)
        return primo

    def conferma(self):
        if self.scelto is not None or self._appena_rinunciato:
            return
        voce = self.albero.GetSelection()
        dati = self.albero.GetItemData(voce) if voce.IsOk() else None
        if dati is None:
            return
        dato = dati[0]
        if self.azione is not None:
            dato = self.azione(self, dato)
            if dato is None:
                # Se lo stesso Invio arriva due volte, la seconda non riapre la domanda.
                self._appena_rinunciato = True
                wx.CallAfter(self._riprendi)
                return
        self.scelto = (dato,)
        self.EndModal(wx.ID_OK)

    def _riprendi(self):
        if self:
            self._appena_rinunciato = False


def scegli(genitore, titolo, rami, menu=None, azione=None, iniziale=None):
    """Apre il pop-up e restituisce il dato della voce scelta, o None."""
    dialogo = DialogoScelta(genitore, titolo, rami, menu, azione, iniziale)
    try:
        if dialogo.ShowModal() != wx.ID_OK or dialogo.scelto is None:
            return None
        return dialogo.scelto[0]
    finally:
        dialogo.Destroy()
