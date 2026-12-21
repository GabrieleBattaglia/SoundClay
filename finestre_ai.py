"""Le finestre di Chiedi alla AI: Configura AI e il dialogo con le risposte.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 21 dicembre 2026 con la 2.0.0, issue 12 di Gabriele.
"""

import threading

import wx

import ai
from finestre_libreria import _etichetta
from lingua import _

# I modelli proposti per primi, se la chiave li offre: veloci, e nel piano gratuito.
PREFERITI = ("gemini-3.8-flash", "gemini-3.6-flash", "gemini-helium", "gemini-3.5-flash-lite")


def preferito(nomi, salvato=None):
    """Il modello da proporre: quello salvato, se c'è ancora, poi i PREFERITI, poi il primo Flash."""
    if salvato in nomi:
        return salvato
    for nome in PREFERITI:
        if nome in nomi:
            return nome
    return next((nome for nome in nomi if "flash" in nome), nomi[0] if nomi else None)


def voce_del_modello(nome, detto):
    """Come si legge un modello nell'elenco: "Gemini 3.8 Flash, gemini-3.8-flash"."""
    return detto if detto.casefold() == nome.casefold() else f"{detto}, {nome}"


class DialogoConfiguraAI(wx.Dialog):
    """La chiave dell'API di Google e il modello. Dopo ShowModal con wx.ID_OK: chiave, da
    salvare, o None per tenere quella salvata; modello, il nome per l'API."""

    def __init__(self, genitore, chiave_salvata="", modello_salvato=None, fabbrica=ai.cliente):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=_("Configura AI"), style=STILE_ADATTABILE)
        self.chiave_salvata, self.fabbrica = chiave_salvata, fabbrica
        self.chiave, self.modello = None, None
        self.modelli = []
        self._verificata = None
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        spiegazione = _("Chiedi alla AI usa Gemini di Google. La chiave dell'API si crea gratis in Google AI Studio, "
                        "aistudio.google.com, alla voce Get API key. Incollala qui, poi verificala: SoundClay scarica "
                        "i modelli che la chiave può usare. Col piano gratuito Google usa le domande e le risposte per "
                        "migliorare i suoi prodotti; col piano a pagamento no. La chiave si salva cifrata per il tuo "
                        "utente di Windows, in settings/secrets.json.")
        if chiave_salvata:
            spiegazione += " " + _("Una chiave è già salvata: lascia il campo vuoto per tenerla.")
        sizer.Add(wx.StaticText(pannello, label=spiegazione), 0, wx.ALL, 6)
        self.campo = _etichetta(pannello, sizer, _("&Chiave dell'API di Google:"), lambda: wx.TextCtrl(pannello))
        self.verifica = wx.Button(pannello, label=_("&Verifica la chiave e scarica i modelli"))
        sizer.Add(self.verifica, 0, wx.ALL, 6)
        self.elenco = _etichetta(pannello, sizer, _("&Modello:"), lambda: wx.ListBox(pannello, style=wx.LB_SINGLE))
        self.elenco.SetMinSize(self.FromDIP(wx.Size(400, 200)))
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        self.salva = wx.Button(pannello, wx.ID_OK, label=_("&Salva"))
        annulla = wx.Button(pannello, wx.ID_CANCEL, label=_("Annulla"))
        pulsanti.Add(self.salva, 0, wx.ALL, 6)
        pulsanti.Add(annulla, 0, wx.ALL, 6)
        sizer.Add(pulsanti, 0, wx.ALL, 6)
        pannello.SetSizer(sizer)
        if modello_salvato:
            # Senza verificare di nuovo, si può tenere il modello di prima.
            self.modelli = [(modello_salvato, modello_salvato)]
            self.elenco.Set([modello_salvato])
            self.elenco.SetSelection(0)
            self._verificata = chiave_salvata
        self.verifica.Bind(wx.EVT_BUTTON, self.verifica_chiave)
        self.salva.Bind(wx.EVT_BUTTON, self.conferma)
        adatta_finestra(self, pannello, (560, 460))
        self.Maximize()
        self.campo.SetFocus()

    def _scritta(self):
        return self.campo.GetValue().strip() or self.chiave_salvata

    def _occupato(self, si):
        for controllo in (self.campo, self.verifica, self.elenco, self.salva):
            controllo.Enable(not si)

    def verifica_chiave(self, _evento=None):
        chiave = self._scritta()
        if not chiave:
            wx.MessageBox(_("Incolla prima la chiave dell'API."), _("Configura AI"), wx.OK | wx.ICON_WARNING, self)
            self.campo.SetFocus()
            return
        self._occupato(True)
        self.verifica.SetLabel(_("Verifico la chiave..."))
        fabbrica = self.fabbrica

        def lavoro():
            try:
                risultato, problema = ai.modelli(chiave, fabbrica), None
            except ai.ErroreAI as errore:
                risultato, problema = None, str(errore)
            wx.CallAfter(self._verificato, chiave, risultato, problema)

        threading.Thread(target=lavoro, daemon=True).start()

    def _verificato(self, chiave, modelli, problema):
        if not self:
            return
        self._occupato(False)
        self.verifica.SetLabel(_("&Verifica la chiave e scarica i modelli"))
        if problema is not None:
            wx.MessageBox(problema, _("Configura AI"), wx.OK | wx.ICON_ERROR, self)
            self.campo.SetFocus()
            return
        attuale = self.modello_scelto()
        self.modelli, self._verificata = modelli, chiave
        self.elenco.Set([voce_del_modello(nome, detto) for nome, detto in modelli])
        scelto = preferito([nome for nome, _detto in modelli], attuale)
        if scelto is not None:
            self.elenco.SetSelection([nome for nome, _detto in modelli].index(scelto))
        self.elenco.SetFocus()

    def modello_scelto(self):
        posto = self.elenco.GetSelection()
        return self.modelli[posto][0] if posto != wx.NOT_FOUND and posto < len(self.modelli) else None

    def conferma(self, _evento=None):
        chiave = self._scritta()
        if not chiave:
            wx.MessageBox(_("Incolla prima la chiave dell'API."), _("Configura AI"), wx.OK | wx.ICON_WARNING, self)
            self.campo.SetFocus()
            return
        if chiave != self._verificata:
            wx.MessageBox(_("Verifica prima la chiave nuova, che scarica i modelli."), _("Configura AI"), wx.OK | wx.ICON_WARNING, self)
            self.verifica.SetFocus()
            return
        modello = self.modello_scelto()
        if modello is None:
            wx.MessageBox(_("Scegli un modello dall'elenco."), _("Configura AI"), wx.OK | wx.ICON_WARNING, self)
            self.elenco.SetFocus()
            return
        self.chiave = chiave if chiave != self.chiave_salvata else None
        self.modello = modello
        self.EndModal(wx.ID_OK)


def testo_del_dialogo(scambi):
    """Il dialogo da leggere, una riga per domanda e una per risposta, e dove comincia l'ultima
    risposta: lì va il cursore, e NVDA la legge appena la finestra si apre."""
    righe, inizio = [], 0
    for domanda, risposta in scambi:
        righe.append(_("Domanda: {testo}").format(testo=domanda))
        inizio = sum(len(riga) + 1 for riga in righe)
        righe.append(_("Risposta: {testo}").format(testo=risposta))
    return "\n".join(righe), inizio


class DialogoAI(wx.Dialog):
    """Dalla 2.1.0 il dialogo con la AI, in una finestra sola: il testo del dialogo, il campo della
    domanda, i pulsanti con le domande suggerite dalla AI e Chiudi, in quest'ordine anche per Tab.
    Ci si resta finché non la si chiude, con Chiudi o Esc. manda(domanda) è della finestra
    principale: vero se la domanda è partita; la risposta torna con mostra_risposta, un problema
    con rimetti_domanda."""

    def __init__(self, genitore, modello, manda):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=_("Dialogo con la AI, {modello}").format(modello=modello), style=STILE_ADATTABILE)
        self.manda = manda
        self.suggerimenti = []
        self.pannello = pannello = pannello_scorrevole(self)
        self.sizer = sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(pannello, label=_("Dialogo con la AI:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        # Nel controllo ricco un ritorno a capo vale un carattere, come nel testo: il cursore va
        # dove comincia l'ultima risposta anche con le righe lunghe.
        self.area = wx.TextCtrl(pannello, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2)
        self.area.SetMinSize(self.FromDIP(wx.Size(600, 300)))
        sizer.Add(self.area, 1, wx.EXPAND | wx.ALL, 6)
        self.campo = _etichetta(pannello, sizer, _("&Domanda per la AI:"), lambda: wx.TextCtrl(pannello, style=wx.TE_PROCESS_ENTER))
        # I pulsanti delle domande suggerite stanno qui, fra il campo e Chiudi, anche per Tab.
        self.riquadro = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.riquadro, 0, wx.EXPAND)
        self.chiudi = wx.Button(pannello, wx.ID_CLOSE, label=_("Chiudi"))
        sizer.Add(self.chiudi, 0, wx.ALL, 6)
        pannello.SetSizer(sizer)
        self.SetEscapeId(wx.ID_CLOSE)
        self.chiudi.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE))
        self.campo.Bind(wx.EVT_TEXT_ENTER, lambda _e: self.chiedi(self.campo.GetValue()))
        adatta_finestra(self, pannello, (640, 480))
        self.Maximize()
        self.campo.SetFocus()

    def chiedi(self, domanda):
        """Manda la domanda: il campo si svuota, i pulsanti della risposta di prima se ne vanno, e
        il fuoco resta nel campo, o ci torna da un pulsante, finché arriva la risposta."""
        if not self.manda(domanda):
            return False
        self.campo.SetValue("")
        self._metti_suggerimenti([])
        self.campo.SetFocus()
        return True

    def mostra_risposta(self, scambi, suggerimenti=()):
        """Il dialogo con la risposta nuova, col cursore sulla sua prima riga, e i pulsanti delle
        domande suggerite."""
        testo, inizio = testo_del_dialogo(scambi)
        self.area.SetValue(testo)
        self._metti_suggerimenti(list(suggerimenti))
        self.area.SetInsertionPoint(inizio)
        self.area.SetFocus()

    def rimetti_domanda(self, domanda):
        """La domanda non è andata: torna nel campo, per riprovarla o cambiarla."""
        self.campo.SetValue(domanda)
        self.campo.SetInsertionPointEnd()
        self.campo.SetFocus()

    def _metti_suggerimenti(self, domande):
        # Un pulsante può essere quello appena premuto, che sta ancora gestendo la pressione: si
        # nasconde subito, e Tab non lo trova più; si distrugge dopo, se c'è ancora.
        for pulsante in self.suggerimenti:
            pulsante.Hide()
            wx.CallAfter(lambda pulsante=pulsante: pulsante and pulsante.Destroy())
        self.riquadro.Clear()
        self.suggerimenti = []
        for domanda in domande:
            # La e commerciale nel nome di un pulsante segna il tasto rapido: raddoppiata, si vede.
            pulsante = wx.Button(self.pannello, label=domanda.replace("&", "&&"))
            pulsante.MoveBeforeInTabOrder(self.chiudi)
            pulsante.Bind(wx.EVT_BUTTON, lambda _e, domanda=domanda: self.chiedi(domanda))
            self.riquadro.Add(pulsante, 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
            self.suggerimenti.append(pulsante)
        self.pannello.Layout()
