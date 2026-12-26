"""Le finestre del gestore della libreria: l'accesso all'account di VCV e i plugin.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 3.

Ogni controllo ha la sua etichetta, creata subito prima di lui, perché NVDA la legga. Le
finestre si aprono massimizzate, Esc chiude, e si adattano ai caratteri grandi con GBwx. La rete
lavora in un filo a parte: la finestra resta viva, e i risultati tornano con wx.CallAfter.
"""

import os
import threading
import time
import webbrowser

import wx

import libreria
import percorsi
from lingua import _, plurale
from rack import versione_installata

PAGINA_PLUGIN = "https://library.vcvrack.com/"


def _etichetta(pannello, sizer, testo, controllo_da_creare):
    """Crea l'etichetta e subito dopo il controllo, nello stesso pannello: Windows li lega."""
    sizer.Add(wx.StaticText(pannello, label=testo), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
    controllo = controllo_da_creare()
    sizer.Add(controllo, 0, wx.EXPAND | wx.ALL, 6)
    return controllo


def _nel_filo(lavoro, alla_fine):
    """Esegue lavoro() in un filo; alla_fine(risultato, errore) torna nel filo di wx. Qualunque
    errore del lavoro torna come errore: se il filo morisse senza chiamare alla_fine, la finestra
    resterebbe in attesa per sempre, coi pulsanti spenti."""
    def corri():
        try:
            risultato, errore = lavoro(), None
        except libreria.ErroreLibreria as problema:
            risultato, errore = None, problema
        except Exception as problema:  # noqa: BLE001 - il disco, una risposta inattesa del server: la finestra deve saperlo comunque
            risultato, errore = None, f"{type(problema).__name__}: {problema}"
        wx.CallAfter(alla_fine, risultato, errore)
    threading.Thread(target=corri, daemon=True).start()


def _avviso(genitore, testo, titolo=None, stile=wx.OK | wx.ICON_INFORMATION):
    return wx.MessageBox(testo, titolo or _("SoundClay"), stile, genitore)


class DialogoAccesso(wx.Dialog):
    """L'accesso all'account di VCV. Dopo ShowModal, con wx.ID_OK, token e nome sono pronti."""

    def __init__(self, genitore):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=_("Accesso all'account di VCV"), style=STILE_ADATTABILE)
        self.token = ""
        self.nome = ""
        self.token_rack = libreria.token_del_rack_normale(percorsi.cartella_rack_normale())
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        spiegazione = _("Scrivi email e password dell'account di VCV. La password serve solo a chiedere il token "
                        "e non si salva: SoundClay conserva il token in settings/secrets.json.")
        if self.token_rack:
            spiegazione += " " + _("Il Rack normale di questo computer ha già un accesso: puoi usare quello.")
        sizer.Add(wx.StaticText(pannello, label=spiegazione), 0, wx.ALL, 6)
        self.email = _etichetta(pannello, sizer, _("&Email:"), lambda: wx.TextCtrl(pannello))
        self.password = _etichetta(pannello, sizer, _("&Password:"), lambda: wx.TextCtrl(pannello, style=wx.TE_PASSWORD))
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        self.pulsante_accedi = wx.Button(pannello, label=_("&Accedi"))
        self.pulsante_accedi.SetDefault()
        pulsanti.Add(self.pulsante_accedi, 0, wx.ALL, 6)
        self.pulsante_rack = wx.Button(pannello, label=_("&Usa l'accesso del Rack normale"))
        self.pulsante_rack.Show(bool(self.token_rack))
        pulsanti.Add(self.pulsante_rack, 0, wx.ALL, 6)
        annulla = wx.Button(pannello, wx.ID_CANCEL, label=_("Annulla"))
        pulsanti.Add(annulla, 0, wx.ALL, 6)
        sizer.Add(pulsanti, 0, wx.ALL, 6)
        pannello.SetSizer(sizer)
        self.pulsante_accedi.Bind(wx.EVT_BUTTON, self.accedi)
        self.pulsante_rack.Bind(wx.EVT_BUTTON, self.usa_rack)
        adatta_finestra(self, pannello, (520, 300))
        self.Maximize()
        self.email.SetFocus()

    def _occupato(self, si):
        for controllo in (self.email, self.password, self.pulsante_accedi, self.pulsante_rack):
            controllo.Enable(not si)

    def accedi(self, _evento):
        email = self.email.GetValue().strip()
        password = self.password.GetValue()
        if not email or not password:
            _avviso(self, _("Scrivi email e password."), stile=wx.OK | wx.ICON_WARNING)
            return
        self._occupato(True)

        def lavoro():
            token = libreria.accedi(email, password)
            return token, libreria.nome_utente(libreria.utente(token))
        _nel_filo(lavoro, self._finito)

    def usa_rack(self, _evento):
        self._occupato(True)
        token = self.token_rack
        _nel_filo(lambda: (token, libreria.nome_utente(libreria.utente(token))), self._finito)

    def _finito(self, risultato, errore):
        if not self:
            return
        self.password.SetValue("")
        self._occupato(False)
        if errore:
            _avviso(self, _("Accesso non riuscito: {motivo}").format(motivo=errore), stile=wx.OK | wx.ICON_ERROR)
            self.email.SetFocus()
            return
        self.token, self.nome = risultato
        self.EndModal(wx.ID_OK)


class FinestraLibreria(wx.Dialog):
    """Il gestore dei plugin: catalogo, account, installazione, aggiornamenti e rimozione.

    Dopo la chiusura, cambiati dice se i plugin installati sono cambiati: allora la cache dei
    nomi va aggiornata. installa, dalla 1.27.0, sono gli slug dei plugin mancanti di una patch:
    appena letto il catalogo, quelli gratuiti, nell'account o da aggiornare si installano da soli.
    """

    def __init__(self, genitore, cartella=None, segreti=None, installa=None):
        from GBwx import STILE_ADATTABILE, GuardiaInvio, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=_("Libreria dei plugin"), style=STILE_ADATTABILE)
        self.cartella = cartella or percorsi.cartella_plugin()
        self.segreti = segreti or percorsi.file_segreti()
        self.token = libreria.carica_token(self.segreti)
        self.versione_rack = versione_installata()
        self.nome_account = ""
        self.catalogo = {}
        self.account = None
        self.voci = []
        self.visibili = []
        self.cambiati = False
        # Dalla 1.27.0: i plugin mancanti di una patch, da installare appena c'è il catalogo.
        self._da_installare = set(installa or ())
        self.fermata = None
        # Vero da quando si è chiesto di chiudere a scaricamento in corso: la finestra si chiude
        # quando il filo ha finito davvero.
        self._chiusura_chiesta = False
        libreria.pulisci_lavori(self.cartella)
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.testo_account = _etichetta(pannello, sizer, _("Account:"), lambda: wx.TextCtrl(pannello, style=wx.TE_READONLY))
        riga = wx.BoxSizer(wx.HORIZONTAL)
        self.pulsante_accedi = wx.Button(pannello, label=_("&Accedi all'account..."))
        self.pulsante_esci = wx.Button(pannello, label=_("&Esci dall'account"))
        riga.Add(self.pulsante_accedi, 0, wx.ALL, 6)
        riga.Add(self.pulsante_esci, 0, wx.ALL, 6)
        sizer.Add(riga)
        self.ricerca = _etichetta(pannello, sizer, _("&Cerca:"), lambda: wx.TextCtrl(pannello))
        self.FILTRI = [
            (_("Tutti quelli per Windows"), set(libreria.STATI) - {libreria.NON_PER_WINDOWS, libreria.RACK_TROPPO_VECCHIO}),
            (_("Installati"), {libreria.INSTALLATO, libreria.AGGIORNABILE, libreria.SOLO_QUI}),
            (_("Aggiornabili"), {libreria.AGGIORNABILE}),
            (_("Da installare: nell'account o gratuiti"), {libreria.DA_SCARICARE, libreria.GRATUITO}),
            (_("A pagamento"), {libreria.A_PAGAMENTO}),
            (_("Non per Windows o per questo Rack"), {libreria.NON_PER_WINDOWS, libreria.RACK_TROPPO_VECCHIO}),
            (_("Proprio tutti"), None),
        ]
        self.filtro = _etichetta(pannello, sizer, _("&Mostra:"), lambda: wx.Choice(pannello, choices=[n for n, _s in self.FILTRI]))
        self.filtro.SetSelection(0)
        self.lista = _etichetta(pannello, sizer, _("Pl&ugin:"), lambda: wx.ListBox(pannello, style=wx.LB_SINGLE))
        self.lista.SetMinSize(self.FromDIP(wx.Size(600, 260)))
        self.dettagli = _etichetta(pannello, sizer, _("&Dettagli:"), lambda: wx.TextCtrl(pannello, style=wx.TE_MULTILINE | wx.TE_READONLY))
        self.dettagli.SetMinSize(self.FromDIP(wx.Size(600, 140)))
        self.testo_riepilogo = _etichetta(pannello, sizer, _("Riepilogo:"), lambda: wx.TextCtrl(pannello, style=wx.TE_READONLY))
        self.testo_lavoro = _etichetta(pannello, sizer, _("Lavoro in corso:"), lambda: wx.TextCtrl(pannello, style=wx.TE_READONLY))
        self.barra = _etichetta(pannello, sizer, _("Avanzamento:"), lambda: wx.Gauge(pannello, range=100))
        pulsanti = wx.WrapSizer(wx.HORIZONTAL)
        self.pulsante_installa = wx.Button(pannello, label=_("&Installa"))
        self.pulsante_tutti = wx.Button(pannello, label=_("Aggiorna &tutti"))
        self.pulsante_rimuovi = wx.Button(pannello, label=_("&Rimuovi"))
        self.pulsante_pagina = wx.Button(pannello, label=_("Apri la &pagina"))
        self.pulsante_ferma = wx.Button(pannello, label=_("&Ferma"))
        chiudi = wx.Button(pannello, wx.ID_CLOSE, label=_("Chiudi"))
        for pulsante in (self.pulsante_installa, self.pulsante_tutti, self.pulsante_rimuovi, self.pulsante_pagina, self.pulsante_ferma, chiudi):
            pulsanti.Add(pulsante, 0, wx.ALL, 6)
        sizer.Add(pulsanti, 0, wx.EXPAND)
        pannello.SetSizer(sizer)
        self.SetEscapeId(wx.ID_CLOSE)
        self.pulsante_accedi.Bind(wx.EVT_BUTTON, self.accedi)
        self.pulsante_esci.Bind(wx.EVT_BUTTON, self.esci)
        self.ricerca.Bind(wx.EVT_TEXT, lambda _e: self.mostra())
        self.filtro.Bind(wx.EVT_CHOICE, lambda _e: self.mostra())
        self.lista.Bind(wx.EVT_LISTBOX, lambda _e: self.aggiorna_dettagli())
        self.lista.Bind(wx.EVT_KEY_DOWN, self.tasto_lista)
        self.Bind(wx.EVT_CHAR_HOOK, self._gancio)
        self.pulsante_installa.Bind(wx.EVT_BUTTON, lambda _e: self.installa_scelto())
        self.pulsante_tutti.Bind(wx.EVT_BUTTON, lambda _e: self.aggiorna_tutti())
        self.pulsante_rimuovi.Bind(wx.EVT_BUTTON, lambda _e: self.rimuovi_scelto())
        self.pulsante_pagina.Bind(wx.EVT_BUTTON, lambda _e: self.apri_pagina())
        self.pulsante_ferma.Bind(wx.EVT_BUTTON, lambda _e: self.ferma())
        chiudi.Bind(wx.EVT_BUTTON, lambda _e: self.Close())
        self.Bind(wx.EVT_CLOSE, self.alla_chiusura)
        adatta_finestra(self, pannello, (720, 620))
        self.Maximize()
        self.guardia = GuardiaInvio()
        self._mostra_account()
        self._aggiorna_pulsanti()
        self.carica()
        self.lista.SetFocus()

    # Caricamento

    def carica(self):
        self.testo_lavoro.SetValue(_("Leggo il catalogo di VCV..."))
        self.lista.Set([_("Caricamento del catalogo...")])
        token = self.token

        def lavoro():
            catalogo = libreria.manifesti()
            account, nome, problema = None, "", None
            if token:
                try:
                    nome = libreria.nome_utente(libreria.utente(token))
                    account = libreria.posseduti(token)
                except libreria.ErroreLibreria as errore:
                    problema = errore
            return catalogo, account, nome, problema
        _nel_filo(lavoro, self._caricato)

    def _caricato(self, risultato, errore):
        if not self:
            return
        if errore:
            self.testo_lavoro.SetValue(_("Catalogo non letto: {motivo}").format(motivo=errore))
            self.lista.Set([_("Catalogo non disponibile")])
            return
        self.catalogo, self.account, nome, problema = risultato
        if self.token and problema is None:
            self.nome_account = nome
        elif problema is not None:
            self.account = None
            self.testo_lavoro.SetValue(_("Account non letto: {motivo}").format(motivo=problema))
        self.ricalcola()
        if problema is None:
            self.testo_lavoro.SetValue(_("Pronto."))
        if self._da_installare:
            voci = [v for v in self.voci if v.slug in self._da_installare
                    and v.stato in (libreria.GRATUITO, libreria.DA_SCARICARE, libreria.AGGIORNABILE)]
            self._da_installare = set()
            if voci:
                wx.CallAfter(self._lavora, voci)

    def ricalcola(self):
        self.voci = libreria.elenco(self.catalogo, libreria.installati(self.cartella), self.account, self.versione_rack)
        self._mostra_account()
        self.mostra()
        conti = libreria.riepilogo(self.voci)
        installati = sum(conti.get(s, 0) for s in (libreria.INSTALLATO, libreria.AGGIORNABILE, libreria.SOLO_QUI))
        pezzi = [plurale(len(self.catalogo), "Catalogo di {n} plugin", "Catalogo di {n} plugin"),
                 plurale(installati, "{n} installato", "{n} installati"),
                 plurale(conti.get(libreria.AGGIORNABILE, 0), "{n} da aggiornare", "{n} da aggiornare")]
        if self.account is not None:
            pezzi.append(plurale(len(self.account), "{n} nell'account", "{n} nell'account"))
        self.testo_riepilogo.SetValue(", ".join(pezzi) + ".")

    def _mostra_account(self):
        if not self.token:
            testo = _("non collegato")
        elif self.account is None:
            testo = _("token salvato, non verificato")
        else:
            testo = _("collegato come {nome}").format(nome=self.nome_account or _("utente senza nome"))
        self.testo_account.SetValue(testo)
        self.pulsante_esci.Enable(bool(self.token))

    # La lista

    def _testo_voce(self, voce):
        stato = libreria.nome_stato(voce.stato)
        if voce.stato == libreria.AGGIORNABILE:
            return _("{nome}, aggiornabile da {da} a {a}").format(nome=voce.nome, da=voce.installata, a=voce.versione)
        versione = voce.installata or voce.versione
        return f"{voce.nome}, {stato} {versione}".rstrip()

    def mostra(self):
        cercato = self.ricerca.GetValue().strip().casefold()
        stati = self.FILTRI[self.filtro.GetSelection()][1]
        scelto = self.scelta()
        self.visibili = [v for v in self.voci
                         if (stati is None or v.stato in stati)
                         and (not cercato or cercato in f"{v.nome} {v.slug} {v.marca} {v.autore}".casefold())]
        self.lista.Set([self._testo_voce(v) for v in self.visibili] or [_("Nessun plugin")])
        indice = next((i for i, v in enumerate(self.visibili) if scelto and v.slug == scelto.slug), 0)
        if self.visibili:
            self.lista.SetSelection(indice)
        self.aggiorna_dettagli()

    def scelta(self):
        indice = self.lista.GetSelection()
        if 0 <= indice < len(self.visibili):
            return self.visibili[indice]
        return None

    def aggiorna_dettagli(self):
        voce = self.scelta()
        if voce is None:
            self.dettagli.SetValue("")
            self._aggiorna_pulsanti()
            return
        si, no = _("sì"), _("no")
        account = _("non collegato") if voce.posseduto is None else (si if voce.posseduto else no)
        righe = [
            _("Nome: {v}").format(v=voce.nome),
            _("Stato: {v}").format(v=libreria.nome_stato(voce.stato)),
            _("Versione installata: {v}").format(v=voce.installata or _("nessuna")),
            _("Versione nel catalogo: {v}").format(v=voce.versione or _("nessuna")),
            _("Marca: {v}").format(v=voce.marca),
            _("Autore: {v}").format(v=voce.autore),
            _("Slug: {v}").format(v=voce.slug),
            _("A pagamento: {v}").format(v=si if voce.premium else no),
            _("Nell'account: {v}").format(v=account),
        ]
        if voce.descrizione:
            righe.append(_("Descrizione: {v}").format(v=voce.descrizione))
        self.dettagli.SetValue("\n".join(righe))
        self._aggiorna_pulsanti()

    def _aggiorna_pulsanti(self):
        voce = self.scelta()
        lavoro = self.fermata is not None
        etichette = {
            libreria.AGGIORNABILE: _("&Installa l'aggiornamento"),
            libreria.GRATUITO: _("Aggiungi all'account e &installa"),
        }
        self.pulsante_installa.SetLabel(etichette.get(voce.stato if voce else None, _("&Installa")))
        installabile = voce is not None and voce.stato in (libreria.AGGIORNABILE, libreria.DA_SCARICARE, libreria.GRATUITO)
        self.pulsante_installa.Enable(installabile and not lavoro)
        aggiornabili = any(v.stato == libreria.AGGIORNABILE for v in self.voci)
        self.pulsante_tutti.Enable(aggiornabili and not lavoro)
        self.pulsante_rimuovi.Enable(voce is not None and bool(voce.installata) and not lavoro)
        self.pulsante_pagina.Enable(voce is not None and voce.slug in self.catalogo)
        self.pulsante_ferma.Enable(lavoro)
        self.pulsante_accedi.Enable(not lavoro)
        self.pulsante_esci.Enable(bool(self.token) and not lavoro)
        self.pulsante_installa.GetParent().Layout()

    def _gancio(self, evento):
        """Dalla 2.20.0: l'Invio sulla lista il dialogo lo tiene per sé, per un pulsante predefinito che qui non c'è."""
        if evento.GetEventObject() is self.lista and evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.tasto_lista(evento)
            return
        evento.Skip()

    def tasto_lista(self, evento):
        if evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and self.pulsante_installa.IsEnabled():
                self.installa_scelto()
            return
        if evento.GetKeyCode() == wx.WXK_DELETE and self.pulsante_rimuovi.IsEnabled():
            self.rimuovi_scelto()
            return
        evento.Skip()

    # L'account

    def accedi(self, _evento=None):
        dialogo = DialogoAccesso(self)
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return False
            self.token, self.nome_account = dialogo.token, dialogo.nome
        finally:
            dialogo.Destroy()
        libreria.salva_token(self.segreti, self.token)
        self.carica()
        return True

    def esci(self, _evento=None):
        risposta = _avviso(self, _("Uscire dall'account? Il token salvato si cancella; i plugin installati restano."),
                           stile=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION)
        if risposta != wx.YES:
            return
        libreria.salva_token(self.segreti, "")
        libreria.togli_copie_dei_segreti(self.segreti)
        self.token, self.nome_account, self.account = "", "", None
        self.ricalcola()

    # Installare, aggiornare, rimuovere

    def installa_scelto(self):
        voce = self.scelta()
        if voce is not None:
            self._lavora([voce])

    def aggiorna_tutti(self):
        da_fare = [v for v in self.voci if v.stato == libreria.AGGIORNABILE]
        if not da_fare:
            return
        testo = plurale(len(da_fare), "Aggiornare {n} plugin?", "Aggiornare {n} plugin?") + "\n" + ", ".join(v.nome for v in da_fare)
        if _avviso(self, testo, stile=wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION) == wx.YES:
            self._lavora(da_fare)

    def _lavora(self, voci):
        if not self.token and not self.accedi():
            return
        self.fermata = threading.Event()
        fermata = self.fermata
        token = self.token
        cartella = self.cartella
        self._aggiorna_pulsanti()
        inizio = time.monotonic()

        def lavoro():
            riusciti, falliti, byte = [], [], 0
            for numero, voce in enumerate(voci, 1):
                if fermata.is_set():
                    break
                wx.CallAfter(self._avanza, voce.nome, numero, len(voci), 0, None)

                def avanzamento(arrivati, dichiarati, voce=voce, numero=numero):
                    wx.CallAfter(self._avanza, voce.nome, numero, len(voci), arrivati, dichiarati)
                try:
                    if voce.stato == libreria.GRATUITO:
                        libreria.iscrivi(token, voce.slug)
                    libreria.installa(token, voce.slug, voce.versione, cartella, avanzamento, fermata)
                    riusciti.append(voce.nome)
                    byte += _misura(cartella, voce.slug)
                except (libreria.ErroreLibreria, OSError) as problema:
                    # Un plugin che non si installa, anche per il disco, non ferma gli altri.
                    falliti.append(f"{voce.nome}: {problema}")
            try:
                account = libreria.posseduti(token)
            except (libreria.ErroreLibreria, OSError):
                account = None
            return riusciti, falliti, byte, account
        _nel_filo(lavoro, lambda r, e: self._lavorato(r, e, inizio))

    def _avanza(self, nome, numero, totale, arrivati, dichiarati):
        if not self:
            return
        if dichiarati:
            percento = int(arrivati * 100 / dichiarati)
            self.barra.SetValue(min(percento, 100))
            testo = _("{nome}, {numero} di {totale}: {percento}%").format(nome=nome, numero=numero, totale=totale, percento=percento)
        else:
            testo = _("{nome}, {numero} di {totale}").format(nome=nome, numero=numero, totale=totale)
        if self.testo_lavoro.GetValue() != testo:
            self.testo_lavoro.SetValue(testo)

    def _lavorato(self, risultato, errore, inizio):
        if not self:
            return
        self.fermata = None
        self.barra.SetValue(0)
        riusciti, falliti, byte, account = risultato if risultato else ([], [str(errore)], 0, None)
        if riusciti:
            self.cambiati = True
        if account is not None:
            self.account = account
        self.ricalcola()
        durata = time.monotonic() - inizio
        from GBUtils import formatta_dimensione, formatta_durata
        righe = [plurale(len(riusciti), "{n} plugin installato", "{n} plugin installati")
                 + _(", {misura} in {durata}.").format(misura=formatta_dimensione(byte, 1, ","), durata=formatta_durata(durata))]
        if falliti:
            righe.append(plurale(len(falliti), "{n} non riuscito:", "{n} non riusciti:"))
            righe += falliti
        self.testo_lavoro.SetValue(righe[0])
        if self._chiusura_chiesta:
            # Chi ha chiesto di fermare e chiudere non aspetta il resoconto: i plugin già
            # installati contano, e la finestra si chiude adesso che il filo ha finito.
            self.Close()
            return
        _avviso(self, "\n".join(righe), stile=wx.OK | (wx.ICON_WARNING if falliti else wx.ICON_INFORMATION))
        self.lista.SetFocus()

    def rimuovi_scelto(self):
        voce = self.scelta()
        if voce is None or not voce.installata:
            return
        testo = _("Mandare {nome} nel cestino? Le patch che lo usano non lo troveranno più.").format(nome=voce.nome)
        if _avviso(self, testo, stile=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION) != wx.YES:
            return
        try:
            tolto = libreria.rimuovi(voce.slug, self.cartella, finestra=self.GetHandle())
        except libreria.ErroreLibreria as problema:
            _avviso(self, str(problema), stile=wx.OK | wx.ICON_ERROR)
            return
        if not tolto:
            _avviso(self, _("{nome} non è andato nel cestino: forse Rack è aperto.").format(nome=voce.nome), stile=wx.OK | wx.ICON_ERROR)
            return
        self.cambiati = True
        self.testo_lavoro.SetValue(_("{nome} è nel cestino.").format(nome=voce.nome))
        self.ricalcola()

    def apri_pagina(self):
        voce = self.scelta()
        if voce is not None:
            webbrowser.open(PAGINA_PLUGIN + voce.slug)

    def ferma(self):
        if self.fermata is not None:
            self.fermata.set()
            self.testo_lavoro.SetValue(_("Mi fermo alla fine del blocco in corso..."))

    def alla_chiusura(self, evento):
        if self.fermata is not None:
            if self._chiusura_chiesta:
                evento.Veto()
                return
            if _avviso(self, _("C'è uno scaricamento in corso. Fermarlo e chiudere?"),
                       stile=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION) != wx.YES:
                evento.Veto()
                return
            # Il filo sta ancora scrivendo nella cartella dei plugin: la finestra si chiude quando
            # ha finito, così Rack non riparte con un plugin a metà, e quelli già installati contano.
            self._chiusura_chiesta = True
            self.ferma()
            evento.Veto()
            return
        if self.IsModal():
            self.EndModal(wx.ID_CLOSE)
        else:
            self.Destroy()


def _misura(cartella, slug):
    """I byte della cartella di un plugin, per le statistiche."""
    totale = 0
    for radice, _cartelle, file in os.walk(os.path.join(cartella, slug)):
        for nome in file:
            try:
                totale += os.path.getsize(os.path.join(radice, nome))
            except OSError:
                continue
    return totale
