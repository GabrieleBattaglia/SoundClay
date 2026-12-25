"""I campi di testo del pannello, come quello del modulo Notes di Core: la riga del Fronte che li
dice e il dialogo che li apre, da leggere e da cambiare.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, nella 1.17.0, dalla voce 10 del piano preso da RackAccess.

Il ponte dà i campi come dizionari con indice, etichetta, cioè il segnaposto di Rack, multiriga,
password e testo, che in un campo password è sempre vuoto. Come ha scelto Gabriele, la riga dice
il nome e la prima riga del testo, e Invio apre il dialogo: nei campi a più righe Invio va a capo
e Ctrl+Invio salva e chiude, in quelli a una riga conferma Invio ed Esc annulla. Dalla 2.13.0, issue
16, come ha scelto Gabriele, in un campo a più righe Esc non butta via il testo cambiato: chiede se
salvarlo, sì o no.
"""

import wx

from lingua import _


def nome_campo(campo):
    """Il nome del campo: il segnaposto di Rack senza i puntini in fondo, come fa RackAccess, o
    Testo per un campo a più righe e Casella di testo per uno a una riga."""
    nome = (campo.get("etichetta") or "").rstrip(". ")
    if nome:
        return nome
    return _("Testo") if campo.get("multiriga") else _("Casella di testo")


def righe_del_testo(testo):
    """Le righe del testo, senza quelle vuote in fondo."""
    return (testo or "").replace("\r\n", "\n").rstrip("\n").split("\n") if (testo or "").strip() else []


def testo_riga(campo):
    """La riga del Fronte: il nome e la prima riga che dice qualcosa, e quante righe sono se più
    d'una, come "Testo: Basso acido, 3 righe". Un campo password non dice il suo testo."""
    nome = nome_campo(campo)
    if campo.get("password"):
        return _("{nome}, password").format(nome=nome)
    righe = righe_del_testo(campo.get("testo"))
    if not righe:
        return _("{nome}: vuoto").format(nome=nome)
    prima = next(riga.strip() for riga in righe if riga.strip())
    if len(righe) > 1:
        return _("{nome}: {prima}, {quante} righe").format(nome=nome, prima=prima, quante=len(righe))
    return f"{nome}: {prima}"


def e_conferma(codice, ctrl, alt, shift, multiriga):
    """Vero se il tasto conferma il dialogo: Ctrl+Invio sempre, e Invio da solo nei campi a una
    riga; nei campi a più righe Invio va a capo."""
    if codice not in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) or alt or shift:
        return False
    return ctrl or not multiriga


class DialogoCampo(wx.Dialog):
    """Il testo di un campo, massimizzato, con OK e Annulla. In un campo a una riga Esc annulla; in uno
    a più righe Esc e Alt+F4, se il testo è cambiato, chiedono se salvarlo, e Annulla lo lascia
    com'era senza chiedere. Un campo password parte vuoto, perché il suo testo non si legge mai."""

    def __init__(self, genitore, titolo, campo):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=titolo, style=STILE_ADATTABILE)
        self.multiriga = bool(campo.get("multiriga"))
        nome = nome_campo(campo)
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        etichetta = _("{nome}, Ctrl+Invio salva e chiude:") if self.multiriga else _("{nome}:")
        sizer.Add(wx.StaticText(pannello, label=etichetta.format(nome=nome)), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        stile = wx.TE_MULTILINE if self.multiriga else (wx.TE_PASSWORD if campo.get("password") else 0)
        iniziale = "" if campo.get("password") else (campo.get("testo") or "")
        # Il testo si mette dopo: Windows non crea un controllo con un testo iniziale troppo lungo.
        self.campo = wx.TextCtrl(pannello, style=stile)
        self.campo.ChangeValue(iniziale)
        if self.multiriga:
            self.campo.SetMinSize(self.FromDIP(wx.Size(600, 360)))
        sizer.Add(self.campo, 1 if self.multiriga else 0, wx.EXPAND | wx.ALL, 6)
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        ok = wx.Button(pannello, wx.ID_OK, label=_("OK"))
        annulla = wx.Button(pannello, wx.ID_CANCEL, label=_("Annulla"))
        pulsanti.Add(ok, 0, wx.ALL, 6)
        pulsanti.Add(annulla, 0, wx.ALL, 6)
        sizer.Add(pulsanti)
        pannello.SetSizer(sizer)
        if not self.multiriga:
            ok.SetDefault()
        # Ctrl+Invio lo si prende prima del campo, che altrimenti andrebbe a capo.
        self.Bind(wx.EVT_CHAR_HOOK, self._gancio)
        if self.multiriga:
            self.Bind(wx.EVT_CLOSE, lambda _e: self.esci())
        # Il testo di partenza come lo dà il campo: serve a sapere se è cambiato.
        self._partenza = self.campo.GetValue()
        adatta_finestra(self, pannello, (640, 480) if self.multiriga else (520, 200))
        self.Maximize()
        if self.multiriga:
            self.campo.SetInsertionPoint(0)
        else:
            self.campo.SelectAll()
        self.campo.SetFocus()

    def _gancio(self, evento):
        if evento.GetEventObject() is self.campo and e_conferma(evento.GetKeyCode(), evento.ControlDown(), evento.AltDown(),
                                                                 evento.ShiftDown(), self.multiriga):
            self.EndModal(wx.ID_OK)
            return
        if self.multiriga and evento.GetKeyCode() == wx.WXK_ESCAPE and not evento.HasAnyModifiers():
            self.esci()
            return
        evento.Skip()

    def esci(self):
        """Esc e Alt+F4 in un campo a più righe: col testo cambiato si chiede se salvarlo, sì o no; col
        testo di partenza si chiude e basta."""
        if self.campo.GetValue() == self._partenza:
            self.EndModal(wx.ID_CANCEL)
            return
        risposta = wx.MessageBox(_("Il testo è cambiato. Salvarlo?"), self.GetTitle(), wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION, self)
        self.EndModal(wx.ID_OK if risposta == wx.YES else wx.ID_CANCEL)

    def testo(self):
        """Il testo scritto, con gli a capo di Rack."""
        return self.campo.GetValue().replace("\r\n", "\n")
