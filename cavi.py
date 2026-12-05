"""I testi dei cavi e il pop-up delle porte, per la griglia e per la finestra dell'oggetto.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 7.

Un capo di cavo si dice con la casa, l'oggetto e la porta: "B3 VCO, Out Sine". Le porte hanno il
nome dato con F2, se c'è, poi quello di Rack, poi "Ingresso 3".
"""

import wx

import griglia as g
import nomi_personali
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
    return nomi_personali.nome_presa(nomi, oggetto.plugin, oggetto.modello, tipo, indice, nome_rack)


def capo(griglia, nomi, oggetto, tipo, indice):
    """"B3 VCO, Out Sine": dove sta, chi è e quale porta."""
    casa = griglia.dove(oggetto)
    dove = f"{g.coordinata(*casa)} " if casa is not None else ""
    verso = _("In") if tipo == "ingressi" else _("Out")
    return f"{dove}{oggetto.nome}, {verso} {nome_porta(nomi, oggetto, tipo, indice)}"


def testo_entrata(griglia, nomi, cavo):
    """Un cavo visto dall'ingresso: "V/Oct da B3 VCO, Out Sine"."""
    return _("{porta} da {capo}").format(porta=nome_porta(nomi, cavo.a, "ingressi", cavo.ingresso),
                                         capo=capo(griglia, nomi, cavo.da, "uscite", cavo.uscita))


def testo_uscita(griglia, nomi, cavo):
    """Un cavo visto dall'uscita: "Sine verso C1 Audio, In Left"."""
    return _("{porta} verso {capo}").format(porta=nome_porta(nomi, cavo.da, "uscite", cavo.uscita),
                                            capo=capo(griglia, nomi, cavo.a, "ingressi", cavo.ingresso))


def frase_cavo(griglia, nomi, cavo):
    """Il cavo da dire, in due frasi: "Da A1 VCO, Out Sine. A C1 VCF, In Audio."."""
    return _("Da {da}. A {a}.").format(da=capo(griglia, nomi, cavo.da, "uscite", cavo.uscita),
                                     a=capo(griglia, nomi, cavo.a, "ingressi", cavo.ingresso))


def frase_entrata(griglia, nomi, cavo):
    """Un cavo da dire, visto dall'ingresso: "V/Oct: da A1 LFO, Out Tri."."""
    return _("{porta}: da {capo}.").format(porta=nome_porta(nomi, cavo.a, "ingressi", cavo.ingresso),
                                          capo=capo(griglia, nomi, cavo.da, "uscite", cavo.uscita))


def frase_uscita(griglia, nomi, cavo):
    """Un cavo da dire, visto dall'uscita: "Sine: verso C1 Audio, In Left."."""
    return _("{porta}: verso {capo}.").format(porta=nome_porta(nomi, cavo.da, "uscite", cavo.uscita),
                                             capo=capo(griglia, nomi, cavo.a, "ingressi", cavo.ingresso))


def frase_dei_cavi(griglia, nomi, oggetto, tipo):
    """I cavi dell'oggetto da dire, in entrata o in uscita: solo le porte collegate, ognuna con la
    casa, l'oggetto e la porta dall'altra parte. "In entrata. V/Oct: da A1 LFO, Out Tri.", o
    "Nessun cavo in entrata". Lo dicono I e O, nella griglia e nella finestra dell'oggetto."""
    if tipo == "ingressi":
        elenco = [frase_entrata(griglia, nomi, c) for c in griglia.cavi_in(oggetto)] if griglia is not None else []
        return _("In entrata. {elenco}").format(elenco=" ".join(elenco)) if elenco else _("Nessun cavo in entrata")
    elenco = [frase_uscita(griglia, nomi, c) for c in griglia.cavi_out(oggetto)] if griglia is not None else []
    return _("In uscita. {elenco}").format(elenco=" ".join(elenco)) if elenco else _("Nessun cavo in uscita")


def stato_porta(griglia, nomi, oggetto, tipo, indice):
    """Come sta una porta: l'ingresso dice chi lo occupa, l'uscita quanti cavi ha."""
    if tipo == "ingressi":
        cavo = griglia.cavo_nell_ingresso(oggetto, indice)
        if cavo is None:
            return _("libera")
        return _("occupata da {capo}").format(capo=capo(griglia, nomi, cavo.da, "uscite", cavo.uscita))
    quanti = sum(1 for c in griglia.cavi_out(oggetto) if c.uscita == indice)
    return plurale(quanti, "{n} cavo", "{n} cavi") if quanti else _("nessun cavo")


class DialogoScelta(wx.Dialog):
    """Un piccolo albero da cui scegliere con Invio: le porte, o i cavi.

    rami è un elenco di (titolo, voci), voci un elenco di (testo, dato); i rami vuoti non si
    mostrano. Invio su una voce la sceglie, Esc chiude senza scegliere. Non c'è un pulsante
    predefinito: Invio lo prende l'albero, con la guardia del tasto tenuto giù.
    """

    def __init__(self, genitore, titolo, rami):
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
        primo = None
        for titolo_ramo, voci in rami:
            if not voci:
                continue
            ramo = self.albero.AppendItem(radice, f"{titolo_ramo}, {len(voci)}")
            for testo, dato in voci:
                voce = self.albero.AppendItem(ramo, testo, data=(dato,))
                if primo is None:
                    primo = voce
            self.albero.Expand(ramo)
        if primo is not None:
            self.albero.SelectItem(primo)
        scegli.Bind(wx.EVT_BUTTON, lambda _e: self.conferma())
        self.albero.Bind(wx.EVT_KEY_DOWN, self.tasto)
        self.albero.Bind(wx.EVT_TREE_ITEM_ACTIVATED, lambda _e: self.conferma())
        adatta_finestra(self, pannello, (560, 420))
        self.guardia = GuardiaInvio()
        self.albero.SetFocus()

    def tasto(self, evento):
        if evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento):
                self.conferma()
            return
        evento.Skip()

    def conferma(self):
        if self.scelto is not None:
            return
        voce = self.albero.GetSelection()
        dati = self.albero.GetItemData(voce) if voce.IsOk() else None
        if dati is None:
            return
        self.scelto = dati
        self.EndModal(wx.ID_OK)


def scegli(genitore, titolo, rami):
    """Apre il pop-up e restituisce il dato della voce scelta, o None."""
    dialogo = DialogoScelta(genitore, titolo, rami)
    try:
        if dialogo.ShowModal() != wx.ID_OK or dialogo.scelto is None:
            return None
        return dialogo.scelto[0]
    finally:
        dialogo.Destroy()
