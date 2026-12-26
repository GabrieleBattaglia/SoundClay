"""La finestra Impostazioni, nel menu File: le due rotelle della tastiera virtuale, il volume degli effetti sonori e
l'avviso del processore.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 23 dicembre 2026 con la 2.8.0, punto SC7 del piano di Gabriele. Dalla 2.10.0, chiesta da lui dopo
il collaudo, la casella che spegne l'avviso del processore oltre il 100%. Dalla 2.22.0, chiesto da lui, il volume degli
effetti sonori.
"""

import wx

import suoni
import tastiera
from finestre_libreria import _etichetta
from lingua import _
from numeri import leggibile


class CampoVelocita(wx.SpinCtrl):
    """Una percentuale, di solito una velocità: si scrive, o si cambia di dieci con Su e Giù. Quando il fuoco ci
    arriva il numero è selezionato, così scrivendo si sostituisce. Lasciato vuoto, torna quello di
    prima: Windows da sé ci metterebbe il minimo."""

    def __init__(self, genitore, valore, minimo=tastiera.VELOCITA_MINIMA, massimo=tastiera.VELOCITA_MASSIMA):
        super().__init__(genitore, min=minimo, max=massimo, initial=valore)
        self.minimo, self.massimo = minimo, massimo
        self.SetIncrement(tastiera.PASSO_VELOCITA)
        self.prima = valore
        self.Bind(wx.EVT_SET_FOCUS, self._preso_il_fuoco)
        self.Bind(wx.EVT_KILL_FOCUS, self._perso_il_fuoco)

    def _preso_il_fuoco(self, evento):
        evento.Skip()
        scritta = self.scritta()
        self.prima = self.prima if scritta is None else scritta
        self.SetSelection(-1, -1)

    def _perso_il_fuoco(self, evento):
        if not self.GetTextValue().strip():
            self.SetValue(self.prima)
        evento.Skip()

    def scritta(self):
        """Il numero che si legge nel campo, o None se è vuoto o fuori dai limiti: GetValue lo
        porterebbe dentro da sé, senza dirlo."""
        testo = self.GetTextValue().strip()
        valore = int(testo) if testo.isdecimal() else None
        return valore if valore is not None and self.minimo <= valore <= self.massimo else None


class DialogoImpostazioni(wx.Dialog):
    """Dopo ShowModal con wx.ID_OK: velocita_bend, velocita_modulazione e volume_effetti, in percentuale, e
    avviso_processore, vero se SoundClay avvisa quando il processore supera il 100%."""

    def __init__(self, genitore, velocita_bend, velocita_modulazione, avviso_processore=True, volume_effetti=suoni.VOLUME_DI_PARTENZA):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=_("Impostazioni"), style=STILE_ADATTABILE)
        self.velocita_bend, self.velocita_modulazione, self.avviso_processore = velocita_bend, velocita_modulazione, avviso_processore
        self.volume_effetti = volume_effetti
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        spiegazione = _("Quanto corrono le due rotelle della tastiera virtuale mentre tieni giù il tasto, da {minimo}% a {massimo}%. "
                        "Al 100%, la velocità di partenza, il pitch bend arriva in fondo in {bend} secondi, e la modulazione va da "
                        "zero al massimo in {corsa}. Il 200% va al doppio, il 50% alla metà.").format(
                            minimo=tastiera.VELOCITA_MINIMA, massimo=tastiera.VELOCITA_MASSIMA,
                            bend=leggibile(f"{tastiera.CORSA / 2:.2f}"), corsa=leggibile(f"{tastiera.CORSA:.2f}"))
        testo = wx.StaticText(pannello, label=spiegazione)
        testo.Wrap(self.FromDIP(520))
        sizer.Add(testo, 0, wx.ALL, 6)
        self.campo_bend = _etichetta(pannello, sizer, _("Velocità del &pitch bend, in %:"), lambda: CampoVelocita(pannello, velocita_bend))
        self.campo_modulazione = _etichetta(pannello, sizer, _("Velocità della &modulazione, in %:"), lambda: CampoVelocita(pannello, velocita_modulazione))
        self.campo_effetti = _etichetta(pannello, sizer, _("&Volume degli effetti sonori, da 0 a {massimo}%:").format(massimo=suoni.VOLUME_MASSIMO),
                                        lambda: CampoVelocita(pannello, volume_effetti, 0, suoni.VOLUME_MASSIMO))
        # Cambiandolo si sente subito com'è: è il solo modo di sceglierlo.
        self.campo_effetti.Bind(wx.EVT_SPINCTRL, self._prova_il_volume)
        self.casella_processore = wx.CheckBox(pannello, label=_("&Avvisa, col suono e con la voce, quando il processore supera il 100%"))
        self.casella_processore.SetValue(avviso_processore)
        sizer.Add(self.casella_processore, 0, wx.ALL, 6)
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        self.salva = wx.Button(pannello, wx.ID_OK, label=_("&Salva"))
        self.salva.SetDefault()
        annulla = wx.Button(pannello, wx.ID_CANCEL, label=_("Annulla"))
        pulsanti.Add(self.salva, 0, wx.ALL, 6)
        pulsanti.Add(annulla, 0, wx.ALL, 6)
        sizer.Add(pulsanti, 0, wx.ALL, 6)
        pannello.SetSizer(sizer)
        self.salva.Bind(wx.EVT_BUTTON, self.conferma)
        adatta_finestra(self, pannello, (560, 320))
        self.Maximize()
        self.campo_bend.SetFocus()

    def _prova_il_volume(self, evento):
        evento.Skip()
        volume = self.campo_effetti.scritta()
        if volume is not None:
            # Uno a metà volume, che al 200% raddoppia: con uno già al massimo sopra il 100% non cambierebbe niente.
            suoni.suona("cavo_collegato", volume=volume)

    def conferma(self, _evento=None):
        scritte = []
        for campo in (self.campo_bend, self.campo_modulazione):
            valore = campo.scritta()
            if valore is None:
                wx.MessageBox(_("Scrivi una velocità da {minimo} a {massimo}.").format(minimo=tastiera.VELOCITA_MINIMA, massimo=tastiera.VELOCITA_MASSIMA),
                              _("Impostazioni"), wx.OK | wx.ICON_WARNING, self)
                campo.SetFocus()
                return
            scritte.append(valore)
        volume = self.campo_effetti.scritta()
        if volume is None:
            wx.MessageBox(_("Scrivi un volume da 0 a {massimo}.").format(massimo=suoni.VOLUME_MASSIMO), _("Impostazioni"), wx.OK | wx.ICON_WARNING, self)
            self.campo_effetti.SetFocus()
            return
        self.velocita_bend, self.velocita_modulazione = scritte
        self.volume_effetti = volume
        self.avviso_processore = self.casella_processore.GetValue()
        self.EndModal(wx.ID_OK)
