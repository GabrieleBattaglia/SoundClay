"""La finestra della playlist di un Player: Invio suona un brano, Alt e le frecce lo spostano.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026 con la 2.21.0, per la issue 17 di Gabriele. Si apre dalla riga Playlist del Fronte. Ogni
cambio va subito al modulo, anche mentre suona, e Ctrl+Z lo annulla.
"""

import os

import wx

import playlist
from finestra_oggetto import MONITOR
from lingua import _, plurale

# I messaggi di Windows per il cursore, la selezione e il suo inizio in un elenco.
LB_SELITEMRANGE, LB_SETANCHORINDEX, LB_GETANCHORINDEX, LB_SETCARETINDEX, LB_GETCARETINDEX = 0x19B, 0x19C, 0x19D, 0x19E, 0x19F
# E per la prima riga che si vede.
LB_GETTOPINDEX, LB_SETTOPINDEX = 0x18E, 0x197
# Ogni quanti millisecondi si chiede al Player che cosa suona, e quanto durano i brani appena aggiunti.
INTERVALLO = 1000


class DialogoPlaylist(wx.Dialog):
    """padrone è la finestra dell'oggetto: dà la playlist, la cambia, l'annulla e la fa suonare."""

    def __init__(self, padrone):
        from GBwx import STILE_ADATTABILE, GuardiaInvio, adatta_finestra, pannello_scorrevole
        super().__init__(padrone, title=_("Playlist di {nome}").format(nome=padrone.oggetto.detto), style=STILE_ADATTABILE)
        self.padrone = padrone
        # Lo stato di ogni brano, per id; il brano di adesso con le parole che lo dicono, o None; le righe mostrate.
        self.stati, self.adesso, self.righe = {}, None, []
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(pannello, label=_("&Brani:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        self.lista = wx.ListBox(pannello, style=wx.LB_EXTENDED)
        self.lista.SetMinSize(self.FromDIP(wx.Size(520, 300)))
        sizer.Add(self.lista, 1, wx.EXPAND | wx.ALL, 6)
        pulsanti = wx.WrapSizer(wx.HORIZONTAL)
        for etichetta, azione in ((_("Aggiungi &file..."), self.aggiungi_file), (_("Aggiungi una &cartella..."), self.aggiungi_cartella),
                                  (_("S&uona"), self.suona_il_brano), (_("&Pausa"), lambda: self.padrone.premi_il_player("pausa")),
                                  (_("St&op"), lambda: self.padrone.premi_il_player("stop")), (_("&Togli"), self.togli),
                                  (_("Sposta &su"), lambda: self.sposta(-1)), (_("Sposta &giù"), lambda: self.sposta(1))):
            pulsante = wx.Button(pannello, label=etichetta)
            pulsante.Bind(wx.EVT_BUTTON, lambda _e, azione=azione: azione())
            pulsanti.Add(pulsante, 0, wx.ALL, 6)
        pulsanti.Add(wx.Button(pannello, wx.ID_CLOSE, label=_("C&hiudi")), 0, wx.ALL, 6)
        sizer.Add(pulsanti, 0, wx.EXPAND)
        pannello.SetSizer(sizer)
        self.SetEscapeId(wx.ID_CLOSE)
        self.Bind(wx.EVT_CHAR_HOOK, self._gancio)
        self.guardia = GuardiaInvio()
        self.orologio = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda _e: self.chiedi(), self.orologio)
        adatta_finestra(self, pannello, (620, 480))
        self.mostra([0])
        self.lista.SetFocus()
        self.chiedi()
        self.orologio.Start(INTERVALLO)

    # Quello che si vede

    def _testi(self):
        testi = []
        for posto, brano in enumerate(self.padrone.brani()):
            testo = playlist.testo_del_brano(posto, brano, self.stati.get(brano.get("id")))
            testi.append(testo + (f", {self.adesso[1]}" if self.adesso is not None and brano.get("id") == self.adesso[0] else ""))
        return testi or [_("Nessun brano: Alt+F aggiunge dei file, Alt+C una cartella")]

    def mostra(self, scelti=None):
        """Riscrive l'elenco, con quei posti selezionati; senza, restano quelli di adesso."""
        if scelti is None:
            scelti = self.scelti()
        self.righe = self._testi()
        self.lista.Set(self.righe)
        for posto in scelti or [0]:
            if posto < len(self.righe):
                self.lista.SetSelection(posto)

    def rinfresca(self):
        """Cambia solo le righe diverse: chi ascolta l'elenco non deve sentirselo rileggere. Per questo ogni passo qui sotto
        è scelto fra quelli che non mandano a NVDA la notizia del focus, tranne quando cambia proprio la riga del
        cursore. Una riga non si riscrive, perché Windows sposterebbe il cursore: si mette quella nuova sotto, e si
        toglie la vecchia."""
        testi = self._testi()
        if len(testi) != len(self.righe):
            self.mostra()
            return
        diverse = [posto for posto, testo in enumerate(testi) if testo != self.righe[posto]]
        if not diverse:
            return
        import ctypes

        def chiedi(messaggio, posto=0, altro=0):
            return ctypes.windll.user32.SendMessageW(ctypes.c_void_p(self.lista.GetHandle()), messaggio, ctypes.c_void_p(max(0, posto)), ctypes.c_void_p(altro))
        cursore, inizio, cima, scelti = chiedi(LB_GETCARETINDEX), chiedi(LB_GETANCHORINDEX), chiedi(LB_GETTOPINDEX), set(self.lista.GetSelections())
        for posto in diverse:
            self.lista.Insert(testi[posto], posto + 1)
            self.lista.Delete(posto)
            if posto in scelti:
                chiedi(LB_SELITEMRANGE, 1, posto | posto << 16)
        chiedi(LB_SETANCHORINDEX, inizio)
        if cursore in diverse or chiedi(LB_GETCARETINDEX) != cursore:
            chiedi(LB_SETCARETINDEX, cursore)
        # Rimettere l'inizio della selezione lo porta in vista: chi guarda si vedrebbe scappare l'elenco.
        chiedi(LB_SETTOPINDEX, cima)
        self.righe = testi

    def chiedi(self):
        self.padrone.chiedi_al_player(self._dal_player)

    def _dal_player(self, dati):
        if not self:
            return
        if dati is None:
            # Rack non risponde: niente suona più.
            self.adesso = None
            self.rinfresca()
            return
        self.stati = {b["id"]: b["stato"] for b in dati["brani"]}
        parole = {"suona": _("suona"), "pausa": _("in pausa"), "si_ferma": _("si ferma")}
        self.adesso = (dati["brano"], parole[dati["stato"]]) if dati["stato"] in parole else None
        self.rinfresca()

    # Quello che si fa

    def scelti(self):
        quanti = len(self.padrone.brani())
        return [p for p in self.lista.GetSelections() if p < quanti]

    def _metti(self, nuova, detto, scelti, chiave=None):
        self.padrone.metti_i_brani(nuova, detto, chiave)
        self.mostra(scelti)

    def _aggiungi(self, percorsi):
        prima = self.padrone.brani()
        scelti = self.scelti()
        # Dopo il brano scelto, o in fondo se è l'ultimo: così la playlist si costruisce di seguito.
        dopo = scelti[-1] if scelti else len(prima) - 1
        detto = _("Aggiunto {nome}").format(nome=playlist.nome({"file": percorsi[0]})) if len(percorsi) == 1 else _("Aggiunti {n} brani").format(n=len(percorsi))
        self._metti(playlist.con(prima, percorsi, dopo if prima else None), detto, [dopo + len(percorsi) if prima else len(percorsi) - 1])

    def aggiungi_file(self):
        filtri = ";".join("*" + e for e in playlist.ESTENSIONI)
        with wx.FileDialog(self, _("Aggiungi file alla playlist"), defaultDir=self.padrone.cartella_dei_brani(),
                           wildcard=_("File audio") + f"|{filtri}|" + _("Tutti i file") + "|*.*", style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST) as dialogo:
            scelti = dialogo.GetPaths() if dialogo.ShowModal() == wx.ID_OK else []
        self.lista.SetFocus()
        if scelti:
            self._aggiungi(scelti)

    def aggiungi_cartella(self):
        with wx.DirDialog(self, _("Aggiungi una cartella alla playlist, con le sue sottocartelle"), self.padrone.cartella_dei_brani(),
                          wx.DD_DEFAULT_STYLE | wx.DD_DIR_MUST_EXIST) as dialogo:
            cartella = dialogo.GetPath() if dialogo.ShowModal() == wx.ID_OK else None
        self.lista.SetFocus()
        if cartella is None:
            return
        trovati = playlist.file_della_cartella(cartella)
        if trovati:
            self._aggiungi(trovati)
        else:
            self.padrone.annuncia(_("In {cartella} non ci sono file audio").format(cartella=os.path.basename(cartella) or cartella), suono="azione_impossibile")

    def togli(self):
        scelti, brani = self.scelti(), self.padrone.brani()
        if not scelti:
            self.padrone.annuncia(_("Nessun brano scelto"), suono="azione_impossibile")
            return
        detto = _("Tolto {nome}").format(nome=playlist.nome(brani[scelti[0]])) if len(scelti) == 1 else plurale(len(scelti), "Tolto {n} brano", "Tolti {n} brani")
        resta = [b for p, b in enumerate(brani) if p not in scelti]
        self._metti(resta, detto, [min(scelti[0], max(0, len(resta) - 1))])

    def sposta(self, verso):
        scelti, brani = self.scelti(), self.padrone.brani()
        nuova, posti = playlist.spostati(brani, scelti, verso)
        if not scelti or posti == sorted(scelti):
            self.padrone.annuncia((_("È già il primo") if verso < 0 else _("È già l'ultimo")) if scelti else _("Nessun brano scelto"), suono="azione_impossibile")
            return
        self._metti(nuova, _("Posto {n}").format(n=posti[0] + 1) + (f", {playlist.nome(nuova[posti[0]])}" if len(posti) == 1 else ""), posti, "sposta")

    def suona_il_brano(self):
        scelti = self.scelti()
        if not scelti:
            self.padrone.annuncia(_("Nessun brano scelto"), suono="azione_impossibile")
            return
        self.padrone.suona_il_brano(self.padrone.brani()[scelti[0]])

    def annulla(self, ripeti):
        self.padrone.annulla_o_ripeti(ripeti=ripeti)
        self.mostra()

    def _gancio(self, evento):
        codice = evento.GetKeyCode()
        ctrl, alt, shift = evento.ControlDown(), evento.AltDown(), evento.ShiftDown()
        if evento.GetEventObject() is self.lista:
            if codice in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and not (ctrl or alt or shift):
                if self.guardia.vale(evento):
                    self.suona_il_brano()
                return
            if codice in (wx.WXK_UP, wx.WXK_DOWN) and alt and not (ctrl or shift):
                self.sposta(-1 if codice == wx.WXK_UP else 1)
                return
            if codice == wx.WXK_DELETE and not (ctrl or alt or shift):
                if not evento.IsAutoRepeat():
                    self.togli()
                return
            if codice == ord("A") and ctrl and not (alt or shift):
                for posto in range(self.lista.GetCount()):
                    self.lista.SetSelection(posto)
                self.padrone.annuncia(plurale(len(self.scelti()), "{n} brano scelto", "{n} brani scelti"))
                return
        if codice == wx.WXK_INSERT and not (ctrl or alt):
            if not evento.IsAutoRepeat():
                (self.aggiungi_cartella if shift else self.aggiungi_file)()
            return
        if codice in MONITOR and not (ctrl or alt or shift):
            # F9 è il Display, cioè che brano suona e quanto manca: serve soprattutto qui.
            if not evento.IsAutoRepeat():
                self.padrone.monitor(codice)
            return
        if codice == ord("S") and ctrl and not alt:
            if not evento.IsAutoRepeat():
                self.padrone.salva_il_preset(self, con_nome=shift)
            return
        if codice in (ord("Z"), ord("Y")) and ctrl and not alt:
            if not evento.IsAutoRepeat():
                self.annulla(codice == ord("Y") or shift)
            return
        evento.Skip()
