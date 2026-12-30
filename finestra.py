"""La finestra principale di SoundClay: la griglia in una grande area di testo.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 4.

Una riga della griglia è una riga di testo, dalla più alta in cima alla riga 1 in fondo, con le
case di una colonna allineate: sul display braille la griglia è una mappa. I tasti li prende
l'area: le frecce saltano di casa e il cursore si posa all'inizio della casa, così la barra
braille mostra la riga con la casa sotto il cursore.

NVDA, a ogni freccia in un campo di testo, legge da sé il carattere o la riga sotto il cursore:
la casa intera la dice SoundClay, con GBsintesi, un attimo dopo e interrompendo NVDA. Il ritardo
sta in RITARDO_ANNUNCIO. Alla voce le colonne arrivano in alfabeto NATO, "Bravo 12", e i dati
sono staccati dalla punteggiatura, che mette le pause: "Bravo 12: VCO. In 2/8. Out 0/2". Le frasi
da dire si scrivono già così, brevi e chiuse dal punto. Il braille, che è quello di NVDA sulla
riga dell'area, resta col testo scritto.

I cavi, dalla tappa 7: Ctrl+Invio prende in mano un capo da una porta dell'oggetto, Shift+Invio
sull'oggetto d'arrivo lo collega a una porta compatibile, Shift+Canc ne toglie uno. Il capo in
mano può essere un'uscita o un ingresso: all'arrivo si offrono le porte dell'altro tipo.

I preset, dalla 0.9.0, nel menu File: Nuovo preset con la griglia pulita, Apri, Salva, che senza
nome passa a Salva con nome, e Salva con nome. Chiudendo, il lavoro in corso si salva sempre, col
suo nome o come Senza nome, e all'avvio si riapre. Dalla 2.2.0 i preset stanno in tre cartelle,
Creati da me, Patches scaricate e In lavorazione, e il .json commentato si scrive solo a
richiesta: lo spiega preset.py.

Dalla 0.12.0 si suona: Ctrl+K apre la tastiera virtuale, che manda le note a SoundClay keyboard, e
nella libreria dei moduli, in cima, Tastiera SoundClay posa un MIDI to CV che la ascolta. Una
griglia nuova nasce con l'Audio 2 nell'ultima casa della riga 1: senza, una patch non suona.

Dalla 0.13.0 Tastiera MIDI, nel menu Suona, sceglie la tastiera vera che SoundClay keyboard
raccoglie insieme a quella virtuale; la scelta si ricorda nelle impostazioni, per nome.

Dalla 0.14.0 anche la scheda audio scelta nel Fronte di un modulo audio si ricorda, per nome, e
i moduli audio nuovi, come l'Audio 2 di una griglia nuova, nascono su di lei.

Dalla 0.15.0 Ctrl+P, nel menu Rack, racconta il percorso del segnale: lo scrive percorso.py.

Dalla 0.17.0 c'è il componente di NVDA, in nvda_addon, e la griglia è la sua area GRIGLIA:
col componente NVDA tace dopo le frecce, e la casa si annuncia subito. Lo spiega componente_nvda.py.

Dalla 0.16.0 Tastiera SoundClay nasce polifonica, a 8 voci, e la tastiera virtuale regola il
volume generale, il Level degli Audio 2, con volume_generale.

Dalla 0.20.0 gli eventi hanno il loro suono, quello della mappa di suoni.py, scelto da Gabriele
all'ascolto: dici lo prende con suono=, e lo fa partire subito, prima della voce.

Dalla 1.15.0 le mappature MIDI: le crea il Fronte, con Ctrl+M e negli slot di MIDI-Map, e la
finestra le mette nella griglia e in Rack, con mappa_controllo e smappa, che le annotano. Dalla
1.16.0 anche quelle dei mappatori di stoermelder, con le impostazioni degli slot, imposta_mappa, e
i moduli interi, mappa_modulo.

Dalla 2.15.0, issue 18, copia, taglia e incolla: Ctrl+C e Ctrl+Shift+C copiano l'oggetto senza cavi o
coi cavi in entrata, Ctrl+X lo taglia, e resta al suo posto finché Ctrl+V non lo sposta; Ctrl+Shift+X
taglia il capo di un cavo e Ctrl+Shift+V lo incolla, anche nella finestra dell'oggetto, che per questo
conosce la finestra principale. I monitor stanno in fila sui tasti funzione, da F3 a F7.
"""

import copy
import functools
import os
from typing import NamedTuple

import wx

import cache_nomi
import cavi as testi_cavi
import colori
import componente_nvda
import espansori
import griglia as g
import manopole
import mappature
import monitor
import nomi_personali
import percorsi
import playlist
import preset
import preset_moduli
import segnali
import storia
import suoni
from dal_vivo import FREQUENZE_DEL_MOTORE, IN_AVVIO, IN_FUNZIONE, OCCUPATA, fotografia, massimo_fili, nome_stato, senza_numero, testo_del_carico, testo_frequenza
from lingua import _, plurale
from patch_vcv import MODULI_DI_SOUNDCLAY
from version import __version__ as VERSIONE

# Dalla 1.21.0, la pagina dove si scarica VCV Rack, aperta quando ne esce una versione nuova.
PAGINA_DI_RACK = "https://vcvrack.com/Rack"
# L'indirizzo dell'invito al caffè, lo stesso di Ciechino, MESS e MeTeOra: GBUtils non ne ha uno suo.
PAYPAL = "https://paypal.me/GabrieleBattaglia780"

RITARDO_ANNUNCIO = 60
# I driver MIDI che non si offrono come tastiera vera: il Loopback collega i moduli fra loro.
DRIVER_NON_TASTIERA = ("Loopback",)
# L'uscita verso le casse, che ogni griglia nuova ha già, e il modulo della tastiera.
USCITA_AUDIO = ("Core", "AudioInterface2")
# Il Level dell'Audio 2, il suo unico parametro: è il volume generale della tastiera virtuale.
INDICE_LEVEL = 0
# Dopo quanti millisecondi un Rack che non è ancora pronto si dice lento.
ATTESA_RACK = 3000
# Dalla 1.24.0: quanti millisecondi dopo l'ultimo tasto si cerca la casa scritta.
ATTESA_CASA = 700
# Quanti secondi l'apertura di una patch aspetta di sapere se ci sono i brani dei Player: di solito basta molto meno.
ATTESA_DEI_BRANI = 0.4
# Dalla 3.3.2: dopo quanti millisecondi Ctrl+F1 dice che sta ancora cercando la pagina.
ATTESA_DEL_MANUALE = 900
MODULO_TASTIERA = ("Core", "MIDIToCVInterface")
# Le voci del menu del MIDI to CV di Tastiera SoundClay: 8 voci, e il pitch bend di 2 semitoni.
OPZIONI_TASTIERA = {"channels": 8, "pwRange": 2.0}


def _con_etichetta(pannello, sizer, testo, crea, proporzione=0):
    sizer.Add(wx.StaticText(pannello, label=testo), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
    controllo = crea()
    sizer.Add(controllo, proporzione, wx.EXPAND | wx.ALL, 6)
    return controllo


class DialogoModuli(wx.Dialog):
    """La libreria dei moduli installati: si sceglie quello da posare nella casa vuota. Fra i moduli, quelli con visivo
    vero servono solo a chi vede, e dalla 2.23.0 non si mostrano: se si cerca uno di loro per nome, e non c'è altro, lo
    si dice. Dalla 2.24.0, chiesto da Gabriele, la casella Nascondi moduli solo visivi li fa vedere: nasce attiva ogni
    volta che la libreria si apre, e quando la si toglie un avviso dice che cosa si rischia."""

    def __init__(self, genitore, moduli, casa):
        from GBwx import STILE_ADATTABILE, GuardiaInvio, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=_("Libreria dei moduli, casa {casa}").format(casa=casa), style=STILE_ADATTABILE)
        self.moduli = moduli
        self.visibili = []
        self.scelto = None
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.ricerca = _con_etichetta(pannello, sizer, _("&Cerca:"), lambda: wx.TextCtrl(pannello))
        # Dalla 3.1.1, chiesto da Gabriele: i risultati subito dopo la ricerca, a un Tab di distanza, e i filtri dopo.
        self.lista = _con_etichetta(pannello, sizer, _("&Moduli:"), lambda: wx.ListBox(pannello, style=wx.LB_SINGLE))
        self.lista.SetMinSize(self.FromDIP(wx.Size(600, 280)))
        self.descrizione = _con_etichetta(pannello, sizer, _("&Descrizione:"), lambda: wx.TextCtrl(pannello, style=wx.TE_MULTILINE | wx.TE_READONLY))
        self.descrizione.SetMinSize(self.FromDIP(wx.Size(600, 100)))
        self.nomi_plugin, self.categorie = [], []
        self.plugin = _con_etichetta(pannello, sizer, _("&Plugin:"), lambda: wx.Choice(pannello))
        self.categoria = _con_etichetta(pannello, sizer, _("C&ategoria:"), lambda: wx.Choice(pannello))
        self.nascondi = wx.CheckBox(pannello, label=_("&Nascondi moduli solo visivi"))
        self.nascondi.SetValue(True)
        sizer.Add(self.nascondi, 0, wx.ALL, 6)
        self._riempi_i_filtri()
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        self.posa = wx.Button(pannello, wx.ID_OK, label=_("P&osa nella casa"))
        self.posa.SetDefault()
        annulla = wx.Button(pannello, wx.ID_CANCEL, label=_("Annulla"))
        pulsanti.Add(self.posa, 0, wx.ALL, 6)
        pulsanti.Add(annulla, 0, wx.ALL, 6)
        sizer.Add(pulsanti)
        pannello.SetSizer(sizer)
        self.ricerca.Bind(wx.EVT_TEXT, lambda _e: self.mostra())
        self.plugin.Bind(wx.EVT_CHOICE, lambda _e: self.mostra())
        self.categoria.Bind(wx.EVT_CHOICE, lambda _e: self.mostra())
        self.nascondi.Bind(wx.EVT_CHECKBOX, lambda _e: self.cambia_i_visivi())
        self.lista.Bind(wx.EVT_LISTBOX, lambda _e: self.aggiorna_descrizione())
        self.lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda _e: self.conferma())
        self.lista.Bind(wx.EVT_KEY_DOWN, self.tasto_lista)
        self.Bind(wx.EVT_CHAR_HOOK, self._gancio)
        self.posa.Bind(wx.EVT_BUTTON, lambda _e: self.conferma())
        adatta_finestra(self, pannello, (720, 560))
        self.Maximize()
        self.guardia = GuardiaInvio()
        self.mostra()
        self.ricerca.SetFocus()

    def _riempi_i_filtri(self):
        """I plugin e le categorie dei moduli che si possono vedere adesso; quello scelto resta, se c'è ancora."""
        plugin, categoria = self.plugin.GetStringSelection(), self.categoria.GetStringSelection()
        moduli = [m for m in self.moduli if not (self.nascondi.GetValue() and m.get("visivo"))]
        self.nomi_plugin = sorted({m["nome_plugin"] for m in moduli}, key=str.casefold)
        self.categorie = sorted({e for m in moduli for e in m["etichette"]}, key=str.casefold)
        self.plugin.Set([_("Tutti i plugin"), *self.nomi_plugin])
        self.categoria.Set([_("Tutte le categorie"), *self.categorie])
        self.plugin.SetSelection(self.nomi_plugin.index(plugin) + 1 if plugin in self.nomi_plugin else 0)
        self.categoria.SetSelection(self.categorie.index(categoria) + 1 if categoria in self.categorie else 0)

    def cambia_i_visivi(self):
        self._riempi_i_filtri()
        self.mostra()
        if not self.nascondi.GetValue():
            wx.MessageBox(_("Adesso la libreria mostra anche i moduli solo visivi, come gli spettrogrammi e i pannelli vuoti. Li riconosci "
                            "perché dopo il nome c'è scritto solo visivo.\n"
                            "Puoi posarli, a tuo rischio: SoundClay non può leggerti quello che mostrano, e qualcuno chiede a Rack una grafica "
                            "che senza finestra non c'è. SoundClay la sostituisce, ma un modulo potrebbe bloccarsi lo stesso, o far cadere Rack.\n"
                            "Prima di posarne uno, salva la patch."),
                          _("Moduli solo visivi"), wx.OK | wx.ICON_WARNING, self)

    def mostra(self):
        cercato = self.ricerca.GetValue().strip().casefold()
        plugin = self.plugin.GetSelection()
        categoria = self.categoria.GetSelection()

        def nei_filtri(m):
            return ((plugin <= 0 or m["nome_plugin"] == self.nomi_plugin[plugin - 1])
                    and (categoria <= 0 or self.categorie[categoria - 1] in m["etichette"]))
        nascosti = [m for m in self.moduli if m.get("visivo")] if self.nascondi.GetValue() else []
        self.visibili = [m for m in self.moduli if nei_filtri(m) and not (nascosti and m.get("visivo"))
                         and (not cercato or cercato in f"{m['nome']} {m['nome_plugin']} {m['modello']} {m['descrizione']}".casefold())]
        # Solo nel nome: chi scrive la marca non sta cercando un pannello vuoto.
        fuori = [m for m in nascosti if cercato and nei_filtri(m) and cercato in m["nome"].casefold()]
        nessuno = _("Nessun modulo: {nome} è solo visivo").format(nome=f"{fuori[0]['nome']}, {fuori[0]['nome_plugin']}") if fuori else _("Nessun modulo")
        self.lista.Set([f"{m['nome']}, {m['nome_plugin']}" + (", " + _("solo visivo") if m.get("visivo") else "") for m in self.visibili] or [nessuno])
        if self.visibili:
            self.lista.SetSelection(0)
        self.posa.Enable(bool(self.visibili))
        self.aggiorna_descrizione()

    def aggiorna_descrizione(self):
        indice = self.lista.GetSelection()
        if not 0 <= indice < len(self.visibili):
            self.descrizione.SetValue("")
            return
        m = self.visibili[indice]
        righe = [m["descrizione"] or _("Nessuna descrizione."),
                 *([m["espansore"]] if m.get("espansore") else []),
                 _("Categorie: {elenco}").format(elenco=", ".join(m["etichette"]) or _("nessuna")),
                 _("Ingressi {ingressi}, uscite {uscite}.").format(ingressi=len(m["ingressi"]), uscite=len(m["uscite"]))]
        self.descrizione.SetValue("\n".join(righe))

    def tasto_lista(self, evento):
        if evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento):
                self.conferma()
            return
        evento.Skip()

    def _gancio(self, evento):
        """Ctrl+F1, da qualunque controllo: il manuale del modulo scelto, prima di posarlo; Ctrl+Shift+F1, dalla
        2.18.0, le informazioni."""
        if evento.GetKeyCode() == wx.WXK_F1 and evento.ControlDown() and not evento.AltDown():
            indice, principale = self.lista.GetSelection(), self.GetParent()
            if 0 <= indice < len(self.visibili) and hasattr(principale, "dici_manuale"):
                m = self.visibili[indice]
                if evento.ShiftDown():
                    principale.informazioni_sul_modulo(self, m["plugin"], m["modello"], m["nome"])
                else:
                    principale.dici_manuale(*m.get("chi", (m["plugin"], m["modello"])), m["nome"])
            return
        evento.Skip()

    def conferma(self):
        indice = self.lista.GetSelection()
        if 0 <= indice < len(self.visibili):
            self.scelto = self.visibili[indice]
            self.EndModal(wx.ID_OK)


class DialogoTesto(wx.Dialog):
    """Un testo da leggere, massimizzato, con Chiudi ed Esc."""

    def __init__(self, genitore, titolo, testo):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=titolo, style=STILE_ADATTABILE)
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        area = _con_etichetta(pannello, sizer, titolo + ":", lambda: wx.TextCtrl(pannello, value=testo, style=wx.TE_MULTILINE | wx.TE_READONLY), 1)
        area.SetMinSize(self.FromDIP(wx.Size(600, 360)))
        chiudi = wx.Button(pannello, wx.ID_CLOSE, label=_("Chiudi"))
        sizer.Add(chiudi, 0, wx.ALL, 6)
        pannello.SetSizer(sizer)
        self.SetEscapeId(wx.ID_CLOSE)
        chiudi.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE))
        adatta_finestra(self, pannello, (640, 480))
        self.Maximize()
        area.SetInsertionPoint(0)
        area.SetFocus()


class DialogoPercorso(wx.Dialog):
    """Ctrl+P, dalla 1.25.0, issue 10: il percorso del segnale da leggere, con la casella Dall'uscita
    alle sorgenti, spuntata a ogni apertura, scelta di Gabriele del 21 dicembre 2026, e Chiudi.
    racconta(a_ritroso) dà il testo; la casella lo rifà, e il fuoco resta su di lei."""

    def __init__(self, genitore, titolo, racconta):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=titolo, style=STILE_ADATTABILE)
        self.racconta = racconta
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.area = _con_etichetta(pannello, sizer, titolo + ":", lambda: wx.TextCtrl(pannello, value=racconta(True), style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.TE_DONTWRAP), 1)
        self.area.SetMinSize(self.FromDIP(wx.Size(600, 360)))
        self.a_ritroso = wx.CheckBox(pannello, label=_("Dall'uscita alle sorgenti"))
        self.a_ritroso.SetValue(True)
        sizer.Add(self.a_ritroso, 0, wx.ALL, 6)
        chiudi = wx.Button(pannello, wx.ID_CLOSE, label=_("Chiudi"))
        sizer.Add(chiudi, 0, wx.ALL, 6)
        pannello.SetSizer(sizer)
        self.SetEscapeId(wx.ID_CLOSE)
        self.a_ritroso.Bind(wx.EVT_CHECKBOX, self.gira)
        chiudi.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE))
        adatta_finestra(self, pannello, (640, 480))
        self.Maximize()
        self.area.SetInsertionPoint(0)
        self.area.SetFocus()

    def gira(self, _evento=None):
        self.area.SetValue(self.racconta(self.a_ritroso.GetValue()))
        self.area.SetInsertionPoint(0)


def durata_dell_attesa(secondi):
    """Un tempo in parole: 2 minuti, 90 secondi."""
    secondi = max(1, round(secondi))
    if secondi % 60 == 0:
        return plurale(secondi // 60, "{n} minuto", "{n} minuti")
    return plurale(secondi, "{n} secondo", "{n} secondi")


class DialogoAggiornamento(wx.Dialog):
    """La proposta dell'aggiornamento: il testo, con le novità, in un campo di sola lettura che ha
    il fuoco, e i pulsanti Aggiorna, il predefinito, e Non adesso, che è anche Esc. Con attesa, in
    secondi, allo scadere si chiude da solo come Non adesso, e scaduta diventa vero: è la regola
    del parco, e l'aggiornamento torna al prossimo avvio. ShowModal dà wx.ID_OK per aggiornare."""

    def __init__(self, genitore, testo, attesa=None):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        titolo = _("Aggiornamento di SoundClay")
        super().__init__(genitore, title=titolo, style=STILE_ADATTABILE)
        self.scaduta = False
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        area = _con_etichetta(pannello, sizer, titolo + ":", lambda: wx.TextCtrl(pannello, value=testo, style=wx.TE_MULTILINE | wx.TE_READONLY), 1)
        area.SetMinSize(self.FromDIP(wx.Size(600, 360)))
        aggiorna = wx.Button(pannello, wx.ID_OK, label=_("&Aggiorna"))
        non_adesso = wx.Button(pannello, wx.ID_CANCEL, label=_("&Non adesso"))
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        pulsanti.Add(aggiorna, 0, wx.ALL, 6)
        pulsanti.Add(non_adesso, 0, wx.ALL, 6)
        sizer.Add(pulsanti, 0)
        pannello.SetSizer(sizer)
        self.SetAffirmativeId(wx.ID_OK)
        self.SetEscapeId(wx.ID_CANCEL)
        aggiorna.SetDefault()
        adatta_finestra(self, pannello, (640, 480))
        self.Maximize()
        area.SetInsertionPoint(0)
        area.SetFocus()
        self._scadenza = wx.CallLater(round(attesa * 1000), self._scaduta) if attesa else None

    def _scaduta(self):
        # Il dialogo può essere già chiuso, o distrutto.
        if self and self.IsModal():
            self.scaduta = True
            self.EndModal(wx.ID_CANCEL)

    def ferma(self):
        """A domanda chiusa, la scadenza non serve più."""
        if self._scadenza is not None:
            self._scadenza.Stop()
            self._scadenza = None


def testo_dei_comandi():
    return "\n".join([
        _("Frecce: muovono fra le case. Shift+F1: il manuale nel browser."),
        _("Ctrl+F1: il manuale del modulo della casa, nel browser, o la sua pagina se un manuale non c'è; i nostri oggetti aprono il loro capitolo. Anche nella finestra dell'oggetto e, sul modulo scelto, nella libreria dei moduli. Ctrl+Shift+F1: le informazioni sul modulo, cioè versione, autore, licenza e pagine da aprire."),
        _("Ctrl+Shift+P: i preset del modulo della casa, quelli di fabbrica e i tuoi; Invio ne mette uno, Salva con nome salva il modulo com'è adesso. Anche nella finestra dell'oggetto, dove in fondo al Fronte c'è la riga Preset del modulo: Destra e Sinistra li fanno sentire uno dopo l'altro, e un solo Ctrl+Z riporta al suono di partenza."),
        _("Su un modulo Notes, il foglietto della patch, la voce dice nota e i primi 50 caratteri del suo testo, senza aprire il Fronte; un foglietto senza testo è una nota vuota."),
        _("Home e Fine: prima e ultima casa della riga. Pagina su e Pagina giù: riga più alta e riga 1."),
        _("Ctrl+Home: A1. Ctrl+Fine: l'ultima casa della riga più alta."),
        _("Invio su una casa vuota: la libreria dei moduli; Invio posa il modulo scelto."),
        _("Gli espansori, i moduli che ne ampliano un altro, funzionano solo nella casa accanto al loro modulo, dalla parte giusta: la dice la libreria, o il manuale del modulo con Ctrl+F1. Se uno si stacca la voce lo dice, e in fondo alla sua casa c'è scritto da solo."),
        _("Invio su un oggetto: la sua finestra, con le schede Fronte: pannello, scelta all'apertura, e Retro: cavi; Ctrl+Tab passa dall'una all'altra."),
        _("Sul Fronte: frecce Destra e Sinistra cambiano di un passo, con Shift di dieci, con Ctrl di un decimo, con Ctrl+Shift di un centesimo; Pagina su e Pagina giù di un decimo dell'intervallo; Home e Fine massimo e minimo."),
        _("Sul Fronte, sotto i parametri, l'area Display mostra due volte al secondo i testi del pannello, le luci e i segnali delle prese collegate, e nell'ultima riga i LED in breve per la barra braille; ci si arriva con Tab o Alt+D."),
        _("Sul Fronte, dopo i parametri, i moduli audio e MIDI hanno le righe di driver, dispositivo, frequenza, blocco e canale, e il MIDI to CV le voci del suo menu, come Polyphony channels: Invio apre le scelte, Destra e Sinistra passano alla seguente e alla precedente."),
        _("Sul Fronte, dopo le porte, i campi di testo del pannello, come quello di Notes, dicono il nome e la prima riga: Invio apre il testo intero; nei campi a più righe Invio va a capo, Ctrl+Invio salva e chiude, ed Esc, se il testo è cambiato, chiede se salvarlo; in quelli a una riga Invio conferma ed Esc annulla."),
        _("Sul Fronte, in fondo, il menu del modulo: Invio sulla riga di titolo lo apre tutto; le scelte si scorrono con Destra e Sinistra, le voci si eseguono con Invio o Spazio, i valori si scrivono con Invio. Anche qualche manopola, e nel Retro qualche presa, ha voci del suo modulo: stanno in fondo al suo menu, col tasto Applicazioni."),
        _("Sul Fronte: Invio scrive il valore, Alt+Invio rimette quello iniziale, Spazio preme i pulsanti, F2 rinomina; Parametri nascosti mostra quelli senza controllo sul pannello. Esc chiude la finestra."),
        _("Nella finestra dell'oggetto, sul Fronte e sul Retro: I dice i cavi in entrata e O quelli in uscita, con le case e le porte dall'altra parte; D dice il Display. Parla la voce, e il fuoco resta dov'è. Ci sono anche i monitor della griglia, da F3 a F12; F7 qui dice il Display, e F8 sul Retro la presa o il cavo sotto il cursore."),
        _("Sul Fronte, Ctrl+M su un parametro lo mappa col mappatore della griglia, MIDI Map, MIDI-CAT, CV-MAP, CV-PAM o µMAP; se ce n'è più d'uno, chiede quale, e se non c'è chiede se posare un MIDI Map. MIDI Map impara il CC, MIDI-CAT il CC o la nota: muovi una manopola di un apparecchio MIDI qualunque, suona, o scrivi e premi Invio. CV-MAP e CV-PAM prendono il primo canale libero. Ctrl+Shift+M toglie la mappatura. La riga del parametro mappato lo dice."),
        _("Sul Fronte del mappatore ci sono le sue mappature e Mappa nuova: Invio sceglie il parametro e il CC, Ctrl+M impara di nuovo il CC o la nota, Canc toglie la mappatura, e il menu contestuale ha le impostazioni dello slot. MIDI-CAT e CV-MAP hanno anche Mappa un modulo intero. MIDI CC to CV, MIDI to Gate, CV to MIDI CC e Gate to MIDI hanno sedici celle: Invio le fa imparare, muovendo un controllo o suonando una nota, o scrivere."),
        _("Canc: toglie l'oggetto."),
        _("Ctrl+C: copia l'oggetto senza i cavi; Ctrl+Shift+C lo copia coi cavi che gli entrano. Ctrl+V su una casa vuota: ne posa un gemello, lo stesso modulo con gli stessi valori; si può incollare più volte."),
        _("Ctrl+X: taglia l'oggetto, che resta al suo posto e continua a suonare finché non premi Ctrl+V sulla casa d'arrivo; lì arriva con tutti i suoi cavi, spingendo chi c'è. Esc ci ripensa. In un altro preset arriva senza i cavi, e l'originale resta dov'era; un gruppo tiene i cavi fra i suoi oggetti."),
        _("Ctrl+V su un oggetto dello stesso tipo: gli incolla le impostazioni dell'oggetto copiato, cioè valori e voci di menu; le sue porte audio e MIDI restano com'erano."),
        _("Ctrl+Z: annulla l'ultima azione sulla griglia, sui cavi o nel Fronte; Ctrl+Y o Ctrl+Shift+Z la ripete. Una serie di cambi dello stesso parametro si annulla in un passo solo. Vale anche nella finestra dell'oggetto."),
        _("Ctrl+D: duplica l'oggetto nella casa a destra, spingendo chi c'è, e il cursore va sul doppione; Ctrl+Shift+D lo duplica coi cavi che gli entrano."),
        _("F2: un nome tuo per l'oggetto della casa, come Basso, che si sente prima del nome del modulo: Basso, VCO. Vale ovunque, anche nei cavi e nel percorso, va nel preset, e le copie lo tengono; vuoto, torna il nome del modulo."),
        _("F3: il carico del processore di Rack, medio e di picco nell'ultimo secondo, poi il picco più alto e i secondi sopra il 100% dall'avvio di Rack; anche nella finestra dell'oggetto. Sopra il 100% l'audio gracchia, e SoundClay lo dice da solo, al massimo una volta ogni 10 secondi; l'avviso si spegne nel menu File, Impostazioni."),
        _("Ctrl+Shift+U: stacca tutti i cavi della griglia, come Clear cables di Rack; Ctrl+Z li rimette."),
        _("Nel menu Rack: Frequenza del motore, Automatica come la scheda audio o fissa da 11.025 a 768 kHz, e Fili di calcolo, quanti core usa Rack; valgono per tutto SoundClay. Poi la cartella utente di Rack e la ricerca di un Rack nuovo."),
        _("Ctrl+Shift+T: inizializza l'oggetto, tenendo le porte audio e MIDI; Ctrl+Alt+T gli dà valori casuali; Ctrl+E lo spegne senza toglierlo, e la casa dice spento, e lo riaccende; Ctrl+U stacca tutti i suoi cavi. Anche nella finestra dell'oggetto."),
        _("Ctrl+Spazio: seleziona l'oggetto, e la casa dice selezionato, o lo deseleziona; Ctrl+A li seleziona tutti, Ctrl+Shift+A nessuno, F7 dice quali sono."),
        _("Col cursore su un oggetto selezionato, Canc, Ctrl+C, Ctrl+Shift+C, Ctrl+X, Ctrl+D, Ctrl+Shift+D, Ctrl+Shift+T, Ctrl+Alt+T, Ctrl+E e Ctrl+U lavorano su tutti i selezionati. Ctrl+V posa il gruppo copiato con la sua disposizione, dalla casa del cursore in su e verso destra, coi cavi fra i suoi oggetti, spingendo a destra chi c'è; il gruppo tagliato si sposta allo stesso modo, con tutti i suoi cavi."),
        _("Ctrl+frecce: spostano l'oggetto; se la casa è occupata spingono gli oggetti attaccati fino al primo buco, e al bordo la griglia si allarga."),
        _("Spazio: solleva l'oggetto; le frecce lo portano in giro, Spazio lo posa. Su una casa occupata spinge nella direzione dell'ultimo movimento. Esc lo rimette dov'era."),
        _("Alt+frecce su una casa del bordo: allargano la griglia da quella parte."),
        _("Backspace: compatta la griglia, togliendo tutte le colonne e le righe senza oggetti; gli oggetti si avvicinano, nello stesso ordine e con gli stessi cavi. Ctrl+Backspace: toglie solo le colonne e le righe vuote sui bordi."),
        _("Ctrl+I e Ctrl+O: le porte d'ingresso e d'uscita dell'oggetto. Shift+I e Shift+O: i cavi in entrata e in uscita, con le case e le porte dall'altra parte."),
        _("Una lettera, poi le cifre: per esempio B 3, scritti di seguito, portano il cursore nella casa B3, 700 ms dopo l'ultimo tasto. Un altro tasto annulla, e fa il suo lavoro."),
        _("Ctrl+Invio su un oggetto: sceglie la porta da cui parte un cavo e lo prende in mano. Ctrl+Invio con un cavo in mano lo lascia e ricomincia."),
        _("Sotto una porta, in Ctrl+Invio, ci sono i suoi cavi e Cavo nuovo in un colore. Invio su un cavo ne prende il capo, da posare con Shift+Invio su una porta dello stesso tipo; sotto il cavo, Sposta questo capo, Copia il cavo, Colore, Vai all'altro capo e Togli il cavo."),
        _("Shift+Invio sull'oggetto d'arrivo: le sue porte compatibili; Invio collega. Un ingresso che ha già dei cavi lo dice, e il cavo nuovo si aggiunge: Rack somma le loro tensioni, e SoundClay dice quanti sono. Esc chiude l'elenco, e il cavo resta in mano; un altro Esc, nella griglia, lo abbandona."),
        _("Ctrl+Shift+X: taglia il capo di un cavo. Scegli il cavo fra quelli dell'oggetto, e il capo che sta su di lui va in mano; il cavo resta collegato finché non lo incolli. Ctrl+Shift+V su un altro oggetto: scegli la porta, e il capo ci va, anche se ha già dei cavi. Esc lo lascia dov'era."),
        _("Nella scheda Retro: cavi, Ctrl+Shift+X taglia il cavo sotto il cursore e Ctrl+Shift+V lo incolla sulla presa sotto il cursore; sul Fronte si sceglie dall'elenco. Il capo resta in mano anche chiudendo la finestra."),
        _("Shift+Canc: i cavi dell'oggetto; Invio toglie quello scelto. Nella scheda Retro: cavi, Canc toglie il cavo sotto il cursore."),
        _("I cavi hanno un colore, detto dopo i due capi, che dice quanti cavi ha il capo che ne ha di più, l'uscita da cui parte o l'ingresso dove arriva: nero se il cavo è l'unico da tutte e due le parti, rosso se sono due, giallo se sono tre, poi verde, blu, viola, arancione, azzurro, rosa, bianco, grigio e marrone. Un colore scelto da te resta. Nell'elenco di Shift+Canc e nel Retro, il tasto Applicazioni o Shift+F10 apre il menu del cavo: Colore e Togli il cavo."),
        _("Ctrl+J: tutti i cavi della griglia, con le case, le porte e il colore. Destra su un cavo apre i colori; Invio dà al cavo quello scelto, e Secondo la regola lo riporta alla regola. Esc chiude."),
        _("Ctrl+K: la tastiera virtuale, che suona i moduli MIDI in ascolto di SoundClay keyboard, come Tastiera SoundClay in cima alla libreria dei moduli; ha anche pitch bend, modulazione, cinque manopole da collegare a quello che vuoi, pedale, latch e volume, e la sua finestra li elenca."),
        _("Nel menu File, Impostazioni: la velocità del pitch bend e quella della rotella di modulazione nella tastiera virtuale, in percentuale, il volume degli effetti sonori, che a zero tacciono, e l'avviso del processore oltre il 100%, acceso o spento."),
        _("Sorgente app, in cima alla libreria dei moduli: porta nella griglia l'audio di un programma di Windows, come NVDA o il browser. Nel suo Fronte la riga App, nel menu del modulo, sceglie il programma fra quelli che stanno suonando; il Display dice se è in ascolto o chiuso, e quando il programma riparte si riaggancia da solo. È una copia: il programma continua a sentirsi anche da sé."),
        _("Player, in cima alla libreria dei moduli: suona i tuoi file audio, MP3 e M4A compresi, per i sottofondi di un podcast. La prima riga del suo Fronte è la playlist: Invio la apre, Alt+F aggiunge dei file e Alt+C una cartella, Invio su un brano lo suona, Alt con Su e Giù lo sposta, Canc lo toglie, F9 dice quanto manca. Collega le voci ai suoi ingressi Voce, e la musica si abbassa da sola: le uscite Ducking mandano voci e musica alla registrazione. Il manuale ha un capitolo sul Player."),
        _("Ctrl+M nella griglia: le mappature, cioè quale controllo muove che cosa. Invio porta al parametro; il tasto Applicazioni apre il menu, per toglierne una. Gli apparecchi MIDI si ascoltano tutti da soli; Apparecchi per le mappature, nel menu Suona, ne lascia libero uno per un altro programma."),
        _("Ctrl+Shift+K: la tastiera MIDI vera, scelta fra quelle collegate; suona insieme alla virtuale, e SoundClay la ricorda."),
        _("Ctrl+Shift+R: accende e spegne la registrazione dei Recorder della griglia, il modulo che scrive il suono in un file; nella tastiera virtuale è F10. Fa partire e sfuma anche i Player, se la loro riga Parte con la registrazione dice sì."),
        _("Ctrl+G: va alla casa scritta, per esempio F12."),
        _("Barra rovesciata, il tasto a sinistra dell'1: cerca. Una casa porta lì il cursore; un altro testo si cerca nei nomi degli oggetti, poi nelle descrizioni, poi nei parametri e nelle prese. Un risultato solo ci porta il cursore, più risultati si scelgono da un elenco."),
        _("Barra, cioè Shift+7: il dialogo con la AI, Gemini di Google, che guarda la griglia e può cambiarla. Nella finestra scrivi la domanda e premi Invio; la risposta si legge nel testo. Tab passa dal testo al campo della domanda, ai pulsanti con le domande suggerite dalla AI, e a Chiudi; Esc chiude, e la conversazione finisce. Ctrl+Z annulla in un passo i cambi di una domanda. La chiave dell'API si incolla nel menu AI, Configura AI."),
        _("F4: che cosa hai in mano, cioè l'oggetto sollevato, tagliato o copiato e il cavo. F5: riepilogo della griglia. F7: gli oggetti selezionati."),
        _("Ctrl+P: il percorso del segnale, una frase per riga con le prese, dall'uscita alle sorgenti, e dove il segnale si divide o più strade si riuniscono; la casella lo gira, dalle sorgenti all'uscita; Esc chiude."),
        _("F6: lo stato di Rack. Il menu Rack lo riavvia, ricreando gli oggetti della griglia."),
        _("F8: i segnali delle prese collegate dell'oggetto, in volt e hertz, o acceso e spento per gate, trigger, clock e reset; Shift+F8 li dice canale per canale, anche delle prese senza cavo. Sul Retro, F8 su un'uscita senza cavo la misura davvero, attaccandole per un attimo un cavo di SoundClay."),
        _("F9: il Display dell'oggetto, cioè i testi del pannello e i LED. F10: i suoi parametri che non sono al valore iniziale. F11: la scheda audio, la tastiera MIDI e gli apparecchi delle mappature. F12: ripete l'ultimo annuncio."),
        _("Ctrl+N: nuovo preset, con la griglia pulita e l'Audio 2 nell'ultima casa della riga 1. Ctrl+Shift+O: apri un preset, da My SoundClay Presets. Ctrl+S: salva; senza nome chiede il nome, un esempio passa sempre da Salva con nome, e una patch presa da fuori va in Creati da me. Ctrl+Shift+S: salva con nome, col dialogo di Windows. I due tasti valgono anche nella finestra dell'oggetto e nella playlist."),
        _("Ctrl+Shift+E, o Apri un esempio nel menu File: tredici piccoli sintetizzatori pronti, e il nono è da suonare subito, tre con le manopole della tastiera virtuale, cinque generatori di melodie casuali, due podcast e un accordatore, spiegati nel manuale. Nella cartella Enrico Cosimi, capitolo 4, le dodici patch di quel capitolo del suo libro; nella cartella Esempi Stella, sette sintetizzatori e sequenze, con la loro guida. Salvandone uno, la copia va fra i tuoi preset, in Creati da me."),
        _("I preset stanno in My SoundClay Presets, nei Documenti: i tuoi in Creati da me, quelli presi da internet in Patches scaricate, il lavoro non ancora salvato in In lavorazione. Si salva il .vcv per Rack; in Salva con nome il tipo col JSON aggiunge il .json commentato da leggere, che poi resta aggiornato. Chiudendo, il lavoro in corso si salva sempre, e all'avvio si riapre."),
    ])


class Mano(NamedTuple):
    """Il cavo in mano: la porta da cui parte, e dalla 1.14.0 il modo. "nuovo" è un cavo nuovo, del
    colore scelto, a mano, o della regola; "copia" è un cavo nuovo dalla stessa uscita di un cavo
    che c'è, col suo colore se scelto a mano; "sposta" è il capo di cavo che sta in quella porta,
    da posare su una porta dello stesso tipo mentre l'altro capo resta fermo."""

    oggetto: object
    tipo: str
    indice: int
    modo: str = "nuovo"
    cavo: object = None
    colore: str | None = None
    a_mano: bool = False


class Finestra(wx.Frame):
    """La finestra principale, con la griglia."""

    def __init__(self, griglia=None, cache=None, nomi=None, sintesi=None, vivo=None, cartella_preset=None, file_sessione=None,
                 cartella_esempi=None, file_impostazioni=None, controlla_i_mancanti=False):
        super().__init__(None, title=_("SoundClay {versione}").format(versione=VERSIONE))
        # Dalla 1.27.0 i plugin mancanti di una patch si cercano nel catalogo di VCV: lo chiede
        # soltanto il programma, perché le prove non vanno in rete.
        self.controlla_i_mancanti = controlla_i_mancanti
        # I preset: la cartella My SoundClay Presets, con le sue tre sottocartelle, il file che
        # ricorda quello in corso e il suo nome, None se non ne ha. Senza cartella, nelle prove, i
        # preset non si salvano.
        self.cartella_preset = cartella_preset
        self.file_sessione = file_sessione
        self.cartella_esempi = cartella_esempi
        self.preset = None
        # Vero finché il preset porta il nome di un file aperto da fuori da Creati da me, una patch
        # scaricata, un esempio o il lavoro rimasto in In lavorazione, e Gabriele non l'ha ancora
        # salvato.
        self.da_fuori = False
        # Dalla 2.2.0: il file del preset sul disco, .vcv o .json, None se non ne ha ancora uno.
        self.file_preset = None
        from GBwx import GuardiaInvio, dentro_area_utile
        self.cache = cache if cache is not None else cache_nomi.carica(percorsi.file_cache_nomi())
        self.griglia = griglia or self.griglia_nuova()
        # La griglia e la sua impronta all'ultima apertura o all'ultimo salvataggio: se è la
        # stessa, il preset non è cambiato e si lascia senza domande.
        self.salvata = None
        self.file_nomi = percorsi.file_nomi_personali() if nomi is None else None
        self.nomi = nomi if nomi is not None else nomi_personali.carica(self.file_nomi)[0]
        self.sintesi = sintesi
        # Il collegamento dal vivo con Rack, o None: senza, la griglia vive solo qui.
        self.vivo = vivo
        # Le impostazioni: nelle prove, senza file, non si scrivono.
        self.file_impostazioni = file_impostazioni
        self.impostazioni = self._leggi_impostazioni()
        suoni.metti_il_volume(self.impostazioni.get("volume_effetti"))
        # Dalla 2.0.0, Chiedi alla AI: la chiave sta coi segreti, cifrata; nelle prove, senza file
        # di impostazioni, non si legge e non si scrive.
        self.file_segreti = percorsi.file_segreti() if file_impostazioni is not None else None
        self._chiave_delle_prove = ""
        self.assistente, self.esecutore, self._ai_al_lavoro, self._ai_numero, self._ai_scambi = None, None, False, 0, []
        # Dalla 2.1.0 la finestra del dialogo con la AI, mentre è aperta: le risposte arrivano lì.
        self._dialogo_ai = None
        if vivo is not None:
            vivo.tastiera_vera = self.impostazioni.get("tastiera_midi")
            vivo.controller_esclusi = self._controller_esclusi()
            vivo.scheda_audio = self.impostazioni.get("scheda_audio")
            vivo.motore_scelto = self.impostazioni.get("motore")
        self.stato_rack = _("Rack fermo")
        # Dalla 2.11.1, issue 13: i nomi dei moduli, che al primo avvio mancano. In lettura: None, "da
        # soli" o "a richiesta". Da soli si leggono una volta sola per sessione: se non riesce, resta
        # la voce del menu Plugin.
        self._nomi_in_lettura = None
        self._nomi_da_soli = False
        self._nomi_appena_letti = False
        # I moduli MIDI passati a SoundClay keyboard al primo avviato, da dire a quello dopo la lettura.
        self._passati_da_dire = []
        # I brani dei Player che mancano, da dire quando Rack è pronto; e se si sta ancora aspettando di sapere com'è
        # andato il suo avvio.
        self._brani_da_dire, self._rack_parte = (None, ""), False
        # Che la scheda ricordata era un microfono, da dire con Rack pronto.
        self._scheda_muta = ""
        # Dalla 3.2.0: che cosa si è accordato fra le schede audio mentre Rack partiva, da dire con Rack pronto.
        self._schede_da_dire = ""
        # Dalla 3.3.2: i moduli di cui Ctrl+F1 sta cercando la pagina, ognuno col suo timer.
        self._manuali_cercati = {}
        # Gli oggetti che l'ultima apertura ha detto non installati, finché Rack non prova a crearli.
        self._assenti_detti = []
        # Il timer che dice se Rack tarda a partire.
        self._attesa_rack = None
        self.colonna, self.riga = 0, 0
        self.sollevato = None
        # L'oggetto copiato con Ctrl+C, com'era in quel momento: Ctrl+V ne posa un gemello.
        self.copiato = None
        # Dalla 2.15.0, issue 18: i cavi in entrata presi con la copia, g.CavoCopiato, o None se è senza
        # cavi; gli oggetti tagliati con Ctrl+X, che stanno al loro posto fino a Ctrl+V; se la copia viene
        # da un taglio fatto in un altro preset, e quanti cavi sono rimasti di là, da dire incollando.
        self.cavi_copiati = None
        self.tagliati = None
        # Le frasi sugli espansori che l'ultima azione ha cambiato, da dire in coda al suo esito.
        self._novita_espansori = []
        self._case_guardate = None
        self._da_un_altro_preset = False
        self._cavi_rimasti_di_la = 0
        # Il capo di cavo in mano: (oggetto, tipo, indice), o None.
        self.cavo_in_mano = None
        # Annulla e ripeti, con Ctrl+Z e Ctrl+Y: si svuota quando arriva una griglia intera.
        self.cronologia = storia.Storia()
        self.ultima_direzione = None
        self.inizi = {}
        self._annuncio = None
        # I pezzi dell'ultimo annuncio, che F12 ripete.
        self._pezzi = []
        # Dalla 1.24.0 la casa scritta con le lettere e le cifre: quello che si è scritto e il
        # tempo che, scadendo, la cerca.
        self._casa_scritta = ""
        self._attesa_casa = None
        pannello = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.area = _con_etichetta(pannello, sizer, _("Griglia:"),
                                   lambda: wx.TextCtrl(pannello, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.TE_DONTWRAP), 1)
        pannello.SetSizer(sizer)
        self.CreateStatusBar()
        self._menu()
        self.area.Bind(wx.EVT_KEY_DOWN, self.tasto)
        self.area.Bind(wx.EVT_CHAR, self._carattere)
        componente_nvda.componente().segna(self.area, componente_nvda.GRIGLIA)
        self.Bind(wx.EVT_CLOSE, self.alla_chiusura)
        self.guardia = GuardiaInvio()
        dentro_area_utile(self, (900, 640))
        self.aggiorna_titolo()
        self.disegna()
        self.area.SetFocus()

    def porta_in_primo_piano(self):
        """Un altro SoundClay si è aperto e ha chiamato questo: la finestra torna dall'icona, se
        c'era, e viene avanti."""
        if self.IsIconized():
            self.Iconize(False)
        self.Raise()

    # Menu

    def _menu(self):
        barra = wx.MenuBar()
        voci = {
            _("&File"): [
                (_("&Nuovo preset\tCtrl+N"), self.nuovo_preset),
                (_("&Apri preset...\tCtrl+Shift+O"), self.apri_preset),
                (_("Apri un &esempio...\tCtrl+Shift+E"), self.apri_esempio),
                (_("&Salva\tCtrl+S"), self.salva),
                (_("Salva con &nome...\tCtrl+Shift+S"), self.salva_con_nome),
                None,
                (_("&Impostazioni..."), self.apri_impostazioni),
                None,
                (_("&Esci\tAlt+F4"), lambda: self.Close()),
            ],
            _("&Griglia"): [
                (_("Annulla l'ultima azione (Ctrl+Z)"), self.annulla_da_tastiera),
                (_("Ripeti l'azione annullata (Ctrl+Y)"), lambda: self.annulla_da_tastiera(ripeti=True)),
                None,
                (_("Libreria dei moduli o finestra dell'oggetto (Invio)"), self.invio),
                (_("Togli l'oggetto (Canc)"), self.togli),
                (_("Copia l'oggetto (Ctrl+C)"), self.copia),
                (_("Copia l'oggetto coi cavi in entrata (Ctrl+Shift+C)"), lambda: self.copia(con_cavi=True)),
                (_("Preset del modulo dell'oggetto\tCtrl+Shift+P"), self.preset_del_modulo),
                (_("Taglia l'oggetto, per spostarlo coi suoi cavi (Ctrl+X)"), self.taglia),
                (_("Incolla l'oggetto copiato o tagliato, o le impostazioni su uno uguale (Ctrl+V)"), self.incolla),
                (_("Lascia al suo posto l'oggetto tagliato (Esc)"), self.annulla_il_taglio),
                (_("Duplica l'oggetto a destra (Ctrl+D)"), self.duplica),
                (_("Duplica l'oggetto coi cavi in entrata (Ctrl+Shift+D)"), lambda: self.duplica(con_cavi=True)),
                (_("Inizializza l'oggetto (Ctrl+Shift+T)"), lambda: self.comando_sul_modulo("inizializza")),
                (_("Valori casuali all'oggetto (Ctrl+Alt+T)"), lambda: self.comando_sul_modulo("casuali")),
                (_("Spegni o riaccendi l'oggetto (Ctrl+E)"), lambda: self.comando_sul_modulo("spegni")),
                (_("Dai un nome all'oggetto (F2)"), self.rinomina),
                (_("Solleva o posa l'oggetto (Spazio)"), self.solleva_o_posa),
                (_("Rimetti a posto l'oggetto sollevato (Esc)"), self.annulla_sollevamento),
                None,
                (_("Seleziona o deseleziona l'oggetto (Ctrl+Spazio)"), self.seleziona),
                (_("Seleziona tutti gli oggetti (Ctrl+A)"), self.seleziona_tutti),
                (_("Deseleziona tutti gli oggetti (Ctrl+Shift+A)"), self.deseleziona_tutti),
                (_("Di' gli oggetti selezionati\tF7"), self.di_la_selezione),
                None,
                (_("Segnali dell'oggetto\tF8"), self.di_i_segnali),
                (_("Segnali dell'oggetto, canale per canale\tShift+F8"), lambda: self.di_i_segnali(canali=True)),
                (_("Display dell'oggetto\tF9"), self.di_il_display),
                (_("Valori cambiati dell'oggetto\tF10"), self.di_i_valori),
                None,
                (_("Sposta l'oggetto a sinistra (Ctrl+Sinistra)"), lambda: self.sposta(g.SINISTRA)),
                (_("Sposta l'oggetto a destra (Ctrl+Destra)"), lambda: self.sposta(g.DESTRA)),
                (_("Sposta l'oggetto su (Ctrl+Su)"), lambda: self.sposta(g.SU)),
                (_("Sposta l'oggetto giù (Ctrl+Giù)"), lambda: self.sposta(g.GIU)),
                None,
                (_("Allarga a sinistra (Alt+Sinistra)"), lambda: self.allarga(g.SINISTRA, dal_menu=True)),
                (_("Allarga a destra (Alt+Destra)"), lambda: self.allarga(g.DESTRA, dal_menu=True)),
                (_("Allarga in alto (Alt+Su)"), lambda: self.allarga(g.SU, dal_menu=True)),
                (_("Allarga in basso (Alt+Giù)"), lambda: self.allarga(g.GIU, dal_menu=True)),
                (_("Compatta la griglia (Backspace)"), self.compatta),
                (_("Togli le file vuote dai bordi (Ctrl+Backspace)"), lambda: self.compatta(solo_bordi=True)),
                None,
                (_("Porte d'ingresso (Ctrl+I)"), lambda: self.porte("ingressi")),
                (_("Porte d'uscita (Ctrl+O)"), lambda: self.porte("uscite")),
                (_("Cavi in entrata (Shift+I)"), lambda: self.cavi("ingressi")),
                (_("Cavi in uscita (Shift+O)"), lambda: self.cavi("uscite")),
                None,
                (_("Prendi un cavo, o un capo da spostare (Ctrl+Invio)"), self.prendi_cavo),
                (_("Collega il cavo, o posa il capo, in mano (Shift+Invio)"), self.collega_cavo),
                (_("Taglia il capo di un cavo, per attaccarlo altrove (Ctrl+Shift+X)"), self.taglia_cavo),
                (_("Incolla il capo in mano (Ctrl+Shift+V)"), self.collega_cavo),
                (_("Abbandona il cavo in mano (Esc)"), self.lascia_cavo),
                (_("Togli un cavo dell'oggetto (Shift+Canc)"), self.togli_cavo),
                (_("Stacca tutti i cavi dell'oggetto (Ctrl+U)"), lambda: self.comando_sul_modulo("stacca")),
                (_("Elenco dei cavi e i loro colori (Ctrl+J)"), self.elenco_dei_cavi),
                (_("Elenco delle mappature dei controller (Ctrl+M)"), self.elenco_delle_mappature),
                None,
                (_("&Vai alla casa...\tCtrl+G"), self.vai_alla_casa),
                (_("&Cerca... (barra rovesciata)"), self.cerca),
                (_("Che cosa &ho in mano\tF4"), self.di_che_cosa_ho_in_mano),
                (_("&Riepilogo della griglia\tF5"), self.riepilogo),
                (_("Ripeti l'&ultimo annuncio\tF12"), self.ripeti_l_annuncio),
            ],
            _("&Suona"): [
                (_("&Tastiera virtuale\tCtrl+K"), self.tastiera_virtuale),
                (_("Tastiera &MIDI...\tCtrl+Shift+K"), self.tastiera_midi),
                (_("&Apparecchi per le mappature..."), self.apparecchi_per_le_mappature),
                (_("&Registra\tCtrl+Shift+R"), self.registra),
            ],
            _("&Rack"): [
                (_("&Percorso del segnale\tCtrl+P"), self.percorso_del_segnale),
                (_("&Stato di Rack\tF6"), self.chiedi_stato_rack),
                (_("&Carico del processore\tF3"), self.di_il_carico),
                (_("Sc&heda audio e apparecchi MIDI\tF11"), self.di_gli_apparecchi_in_uso),
                None,
                (_("&Frequenza del motore"), self._sottomenu_frequenze()),
                (_("F&ili di calcolo"), self._sottomenu_fili()),
                None,
                (_("&Togli tutti i cavi\tCtrl+Shift+U"), self.togli_tutti_i_cavi),
                (_("Apri la cartella &utente di Rack"), self.apri_cartella_rack),
                (_("Cerca un &aggiornamento di Rack"), self.cerca_aggiornamento_rack),
                None,
                (_("&Riavvia Rack"), self.riavvia_rack),
            ],
            _("&Plugin"): [
                (_("&Libreria dei plugin...\tCtrl+L"), self.libreria_plugin),
                (_("&Aggiorna i nomi dei moduli"), self.aggiorna_nomi_dal_menu),
            ],
            _("A&I"): [
                (_("&Chiedi alla AI... (barra)"), self.chiedi_alla_ai),
                None,
                (_("C&onfigura AI..."), self.configura_ai),
            ],
            _("&Aiuto"): [
                (_("&Comandi della griglia\tF1"), self.comandi),
                (_("&Manuale\tShift+F1"), self.manuale),
                (_("Manuale dell'&oggetto\tCtrl+F1"), self.manuale_oggetto),
                (_("In&formazioni sul modulo dell'oggetto\tCtrl+Shift+F1"), self.informazioni_della_casa),
                (_("No&vità"), self.novita),
                (_("Installa il componente per &NVDA..."), self.installa_componente_nvda),
                None,
                (_("&Entra al PUB, il gruppo di supporto..."), self.entra_al_pub),
                (_("Chiedi &aiuto al PUB..."), self.chiedi_aiuto_al_pub),
                (_("&Offrimi un caffè..."), self.caffe),
                None,
                (_("&Informazioni su SoundClay"), self.informazioni),
            ],
        }
        for titolo, elenco in voci.items():
            menu = wx.Menu()
            for voce in elenco:
                if voce is None:
                    menu.AppendSeparator()
                    continue
                etichetta, azione = voce
                # Dalla 1.21.0 una voce può essere un sottomenu, come la frequenza del motore.
                if isinstance(azione, wx.Menu):
                    menu.AppendSubMenu(azione, etichetta)
                    continue
                elemento = menu.Append(wx.ID_ANY, etichetta)
                self.Bind(wx.EVT_MENU, lambda _e, azione=azione: azione(), elemento)
            barra.Append(menu, titolo)
        self.SetMenuBar(barra)

    # Disegno e annunci

    def disegna(self):
        """Riscrive il testo della griglia e rimette il cursore sulla casa."""
        self.griglia.soli = espansori.soli(self.griglia.case, self.cache)
        righe, self.inizi = self.griglia.righe_di_testo()
        self.area.ChangeValue("\n".join(righe))
        self.colonna = min(self.colonna, self.griglia.colonne - 1)
        self.riga = min(self.riga, self.griglia.righe - 1)
        self.metti_cursore()
        # Col componente di NVDA la barra rilegge la griglia dal cursore.
        componente_nvda.componente().avvisa(self.area)
        self.aggiorna_stato()

    def metti_cursore(self):
        numero, carattere = self.inizi[(self.colonna, self.riga)]
        self.area.SetInsertionPoint(self.area.XYToPosition(carattere, numero))

    def aggiorna_stato(self):
        testo = _("Griglia {colonne} per {righe}, {oggetti}.").format(
            colonne=self.griglia.colonne, righe=self.griglia.righe,
            oggetti=plurale(self.griglia.quanti(), "{n} oggetto", "{n} oggetti"))
        if self.sollevato is not None:
            testo += " " + _("In mano: {nome}.").format(nome=self.sollevato.detto)
        if self.tagliati is not None:
            testo += " " + self._testo_del_taglio()
        selezionati = len(self.griglia.selezione())
        if selezionati:
            testo += " " + plurale(selezionati, "{n} selezionato.", "{n} selezionati.")
        if self.cavo_in_mano is not None:
            if self.cavo_in_mano.modo == "sposta":
                testo += " " + _("Capo in mano: {capo}.").format(capo=self._capo_in_mano())
            else:
                testo += " " + _("Cavo in mano da {capo}.").format(capo=self._capo_in_mano())
        testo += " " + self.stato_rack + "."
        self.SetStatusText(testo)

    def dici(self, testo, subito=False, suono=None, come_scritto=False, seguito=()):
        """Dice il testo un attimo dopo, interrompendo quello che NVDA legge da sé. Con subito,
        per i movimenti nella griglia, e il componente di NVDA, che lì fa tacere NVDA, non aspetta.
        suono è l'evento di suoni.py, che parte subito: l'esito si sente prima delle parole.
        come_scritto è per i testi che non parlano di case, come il Display di un modulo: vanno
        alla voce senza l'alfabeto NATO, perché lì "C4" è una nota e non una casa. seguito, dalla
        2.13.0, sono altri pezzi, (testo, come_scritto), che la voce dice subito dopo senza
        interrompersi: il prossimo annuncio li interrompe tutti."""
        if suono is not None:
            suoni.suona(suono)
        novita = self._novita_da_dire()
        if novita and seguito:
            # Col cursore su un foglietto il seguito è il suo testo: gli espansori vengono dopo.
            seguito = (*seguito, (novita, False))
        elif novita:
            testo = self._con_in_coda(testo, novita)
        if self._annuncio is not None and self._annuncio.IsRunning():
            self._annuncio.Stop()
        pezzi = self._pezzi = [(testo, come_scritto), *seguito]
        self.ultimo_annuncio = " ".join(pezzo for pezzo, _scritto in pezzi)
        ritardo = 1 if subito and componente_nvda.componente().attivo(self.area) else RITARDO_ANNUNCIO
        self._annuncio = wx.CallLater(ritardo, self._parla_di_seguito, pezzi)

    def _parla_di_seguito(self, pezzi):
        for numero, (testo, come_scritto) in enumerate(pezzi):
            self._parla(testo, come_scritto, interrompi=numero == 0)

    def _parla(self, testo, come_scritto=False, interrompi=True):
        if self.sintesi is None:
            from GBsintesi import Sintesi
            self.sintesi = Sintesi()
        # Alla voce le colonne in alfabeto NATO; il braille di NVDA resta con le lettere.
        if not come_scritto:
            testo = g.testo_parlato(testo, self.griglia.colonne, self.griglia.righe)
        self.sintesi.dici(testo, dove="sintesi", interrompi=interrompi)

    def accoda(self, testo, suono=None, come_scritto=False):
        """Dalla 2.0.0, per i cambi della AI: il testo detto dopo quello che la voce sta già
        dicendo, senza interromperlo, perché i cambi di seguito si sentano tutti. come_scritto è come in dici."""
        if suono is not None:
            suoni.suona(suono)
        novita = self._novita_da_dire()
        if novita:
            testo = self._con_in_coda(testo, novita)
        if self._annuncio is not None and self._annuncio.IsRunning():
            # Un annuncio sta per partire, e interromperebbe questo: gli si mette in coda.
            self._pezzi.append((testo, come_scritto))
        else:
            self._pezzi = [(testo, come_scritto)]
            self._parla(testo, come_scritto, interrompi=False)
        self.ultimo_annuncio = testo

    def _novita_da_dire(self):
        """Dalla 2.16.0, issue 22: in coda all'esito di un'azione, una volta sola, che cosa è cambiato per gli
        espansori: chi si è staccato dal suo modulo, e chi si è attaccato."""
        frasi, self._novita_espansori = self._novita_espansori, []
        return " ".join(frasi)

    @staticmethod
    def _con_in_coda(testo, novita):
        return testo + ("" if testo.endswith((".", ":", "?", "!")) else ".") + " " + novita

    def _guarda_gli_espansori(self):
        """Le novità degli espansori rispetto all'ultima volta che si sono guardati, e non a quando l'azione è
        cominciata: così la risposta di Rack che arriva tardi non ridice quello che si è già sentito."""
        self._novita_espansori = espansori.novita(self._case_guardate[1], self.griglia.case, self.cache)
        self._case_guardate = self.griglia, dict(self.griglia.case)

    def _comincia_a_guardare(self):
        """Prima di ogni azione: su una griglia nuova, quello che c'è già non è una novità."""
        if self._case_guardate is None or self._case_guardate[0] is not self.griglia:
            self._case_guardate = self.griglia, dict(self.griglia.case)

    def braille(self, testo):
        """Un messaggio al display braille, senza voce: per i testi che cambiano sotto il cursore."""
        if self.sintesi is None:
            from GBsintesi import Sintesi
            self.sintesi = Sintesi()
        self.sintesi.dici(testo, dove="braille")

    def voce_del_cursore(self):
        """Quello che si dice della casa sotto il cursore: (testo, seguito), da dare a dici. Il seguito
        c'è solo su un Notes col suo testo, issue 16: prima il foglietto, com'è scritto, poi quello
        che si ha in mano."""
        casa, foglietto = self.griglia.voce_della_casa(self.colonna, self.riga)
        in_mano = _("In mano: {nome}").format(nome=self.sollevato.detto) if self.sollevato is not None else ""
        if not foglietto:
            return (f"{casa}. {in_mano}" if in_mano else casa), ()
        return casa, ((foglietto, True), (in_mano, False)) if in_mano else ((foglietto, True),)

    def dici_la_casa(self, **opzioni):
        """Dice la casa sotto il cursore, con le opzioni di dici."""
        testo, seguito = self.voce_del_cursore()
        self.dici(testo, seguito=seguito, **opzioni)

    # Tasti

    def tasto(self, evento):
        codice = evento.GetKeyCode()
        ctrl, alt, shift = evento.ControlDown(), evento.AltDown(), evento.ShiftDown()
        if self._scrivi_la_casa(codice, ctrl or alt or shift):
            return
        frecce = {wx.WXK_LEFT: g.SINISTRA, wx.WXK_RIGHT: g.DESTRA, wx.WXK_UP: g.SU, wx.WXK_DOWN: g.GIU}
        if codice in frecce:
            direzione = frecce[codice]
            if alt and not ctrl:
                self.allarga(direzione)
            elif ctrl and not alt:
                self.sposta(direzione)
            elif not (ctrl or alt or shift):
                self.muovi(direzione)
            return
        if codice in (wx.WXK_HOME, wx.WXK_END, wx.WXK_PAGEUP, wx.WXK_PAGEDOWN) and not alt:
            self.salta(codice, ctrl and codice in (wx.WXK_HOME, wx.WXK_END))
            return
        if codice in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and not alt:
                if not (ctrl or shift):
                    self.invio()
                elif ctrl and not shift:
                    self.prendi_cavo()
                elif shift and not ctrl:
                    self.collega_cavo()
            return
        if codice == wx.WXK_F2 and not (ctrl or alt or shift):
            if not evento.IsAutoRepeat():
                self.rinomina()
            return
        if codice == wx.WXK_DELETE and not (ctrl or alt):
            # Dalla 2.15.0 i cavi li toglie Shift+Canc, e non più Ctrl+Canc: Shift riguarda i cavi.
            if shift:
                self.togli_cavo()
            else:
                self.togli()
            return
        if codice == wx.WXK_SPACE and ctrl and not (alt or shift):
            if not evento.IsAutoRepeat():
                self.seleziona()
            return
        if codice == ord("A") and ctrl and not alt:
            if not evento.IsAutoRepeat():
                if shift:
                    self.deseleziona_tutti()
                else:
                    self.seleziona_tutti()
            return
        if codice == wx.WXK_SPACE and not (ctrl or alt):
            if not evento.IsAutoRepeat():
                self.solleva_o_posa()
            return
        if codice == wx.WXK_BACK and not (alt or shift):
            # Il tasto tenuto giù non ripete: la seconda volta non avrebbe niente da togliere.
            if not evento.IsAutoRepeat():
                self.compatta(solo_bordi=ctrl)
            return
        if codice in (ord("Z"), ord("Y")) and ctrl and not alt:
            # Il tasto tenuto giù non ripete: annullerebbe tutto in un attimo.
            if not evento.IsAutoRepeat():
                self.annulla_da_tastiera(ripeti=codice == ord("Y") or shift)
            return
        if codice == ord("D") and ctrl and not alt:
            if not evento.IsAutoRepeat():
                self.duplica(con_cavi=shift)
            return
        if codice == ord("J") and ctrl and not (alt or shift):
            if not evento.IsAutoRepeat():
                self.elenco_dei_cavi()
            return
        if codice == ord("M") and ctrl and not (alt or shift):
            if not evento.IsAutoRepeat():
                self.elenco_delle_mappature()
            return
        comando = {(ord("T"), False, True): "inizializza", (ord("T"), True, False): "casuali", (ord("E"), False, False): "spegni",
                   (ord("U"), False, False): "stacca"}.get((codice, alt, shift)) if ctrl else None
        if comando is not None:
            if not evento.IsAutoRepeat():
                self.comando_sul_modulo(comando)
            return
        if codice in (ord("C"), ord("X"), ord("V")) and ctrl and not alt:
            if not evento.IsAutoRepeat():
                if codice == ord("C"):
                    self.copia(con_cavi=shift)
                elif codice == ord("X"):
                    if shift:
                        self.taglia_cavo()
                    else:
                        self.taglia()
                elif shift:
                    self.collega_cavo()
                else:
                    self.incolla()
            return
        if codice == wx.WXK_ESCAPE and self.sollevato is not None:
            self.annulla_sollevamento()
            return
        if codice == wx.WXK_ESCAPE and self.cavo_in_mano is not None:
            self.lascia_cavo()
            return
        if codice == wx.WXK_ESCAPE and self.tagliati is not None:
            self.annulla_il_taglio()
            return
        # Dalla 1.24.0, voluto da Gabriele il 14 dicembre 2026: I e O da soli scrivono le case, e
        # i cavi passano a Shift, le porte a Ctrl.
        if not (ctrl or alt or shift) and ord("\\") in (codice, evento.GetUnicodeKey()):
            self.cerca()
            return
        if codice in (ord("I"), ord("O")) and not alt and ctrl != shift:
            tipo = "ingressi" if codice == ord("I") else "uscite"
            if ctrl:
                self.porte(tipo)
            else:
                self.cavi(tipo)
            return
        evento.Skip()

    # La casa scritta

    def _scrivi_la_casa(self, codice, modificatori):
        """Dalla 1.24.0, voluto da Gabriele il 14 dicembre 2026: una lettera senza modificatori
        comincia una casa scritta, con un bip, e le lettere e le cifre che seguono si aggiungono;
        ognuna fa ripartire l'attesa di ATTESA_CASA, alla cui fine la casa si cerca. Un altro tasto
        annulla senza suoni, e fa il suo lavoro. Vero se il tasto è servito alla casa."""
        lettera = ord("A") <= codice <= ord("Z")
        cifra = ord("0") <= codice <= ord("9")
        if self._attesa_casa is not None:
            if (lettera or cifra) and not modificatori:
                self._casa_scritta += chr(codice)
                self._attesa_casa.Restart(ATTESA_CASA)
                return True
            self._annulla_casa_scritta()
            return False
        if not lettera or modificatori:
            return False
        self._casa_scritta = chr(codice)
        self._attesa_casa = wx.CallLater(ATTESA_CASA, self._cerca_la_casa_scritta)
        suoni.suona("casa_in_scrittura")
        return True

    def _annulla_casa_scritta(self):
        if self._attesa_casa is not None:
            self._attesa_casa.Stop()
        self._attesa_casa, self._casa_scritta = None, ""

    def _cerca_la_casa_scritta(self):
        """Allo scadere dell'attesa: se il testo è una casa della griglia, il cursore ci va, col
        segnale a due note; altrimenti il segnale a tre note, e non succede altro."""
        testo = self._casa_scritta
        self._attesa_casa, self._casa_scritta = None, ""
        if not self:
            return
        try:
            colonna, riga = g.leggi_coordinata(testo)
        except ValueError:
            suoni.suona("casa_sbagliata")
            return
        if not self.griglia.dentro(colonna, riga):
            suoni.suona("casa_sbagliata")
            return
        self.colonna, self.riga = colonna, riga
        self.metti_cursore()
        self.dici_la_casa(suono="casa_raggiunta")

    # Movimento

    def muovi(self, direzione):
        colonna, riga = self.colonna + direzione[0], self.riga + direzione[1]
        if not self.griglia.dentro(colonna, riga):
            self.metti_cursore()
            casa, seguito = self.voce_del_cursore()
            self.dici(_("Bordo. {casa}").format(casa=casa), subito=True, suono="bordo", seguito=seguito)
            return
        self.colonna, self.riga = colonna, riga
        self.ultima_direzione = direzione
        self.metti_cursore()
        self.dici_la_casa(subito=True)

    def salta(self, codice, ctrl):
        if ctrl and codice == wx.WXK_HOME:
            self.colonna, self.riga = 0, 0
        elif ctrl and codice == wx.WXK_END:
            self.colonna, self.riga = self.griglia.colonne - 1, self.griglia.righe - 1
        elif codice == wx.WXK_HOME:
            self.colonna = 0
        elif codice == wx.WXK_END:
            self.colonna = self.griglia.colonne - 1
        elif codice == wx.WXK_PAGEUP:
            self.riga = self.griglia.righe - 1
        else:
            self.riga = 0
        self.metti_cursore()
        self.dici_la_casa(subito=True)

    def vai_alla_casa(self):
        dialogo = wx.TextEntryDialog(self, _("Casa, per esempio B3:"), _("Vai alla casa"))
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            testo = dialogo.GetValue()
        finally:
            dialogo.Destroy()
        try:
            colonna, riga = g.leggi_coordinata(testo)
        except ValueError:
            self.dici(_("{testo} non è una casa").format(testo=testo), suono="azione_impossibile")
            return
        if not self.griglia.dentro(colonna, riga):
            self.dici(_("{casa} è fuori dalla griglia").format(casa=g.coordinata(colonna, riga)), suono="azione_impossibile")
            return
        self.colonna, self.riga = colonna, riga
        self.metti_cursore()
        self.dici_la_casa()

    def cerca(self):
        """La barra rovesciata, dalla 1.26.0, issue 11 di Gabriele: una casa porta lì il cursore;
        un altro testo si cerca negli oggetti, con ricerca.cerca. Un risultato solo ci porta il
        cursore, più risultati si scelgono da un albero, un ramo per livello; nessuno si dice col
        suono d'errore. Esc, nel campo o nell'elenco, non fa niente."""
        import ricerca
        dialogo = wx.TextEntryDialog(self, _("Casa, nome o testo da cercare:"), _("Cerca"))
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                self.area.SetFocus()
                return
            testo = dialogo.GetValue().strip()
        finally:
            dialogo.Destroy()
        self.area.SetFocus()
        if not testo:
            return
        try:
            colonna, riga = g.leggi_coordinata(testo)
        except ValueError:
            pass
        else:
            if not self.griglia.dentro(colonna, riga):
                self.dici(_("{casa} è fuori dalla griglia").format(casa=g.coordinata(colonna, riga)), suono="azione_impossibile")
                return
            self._vai_e_di(colonna, riga)
            return
        trovati = ricerca.cerca(self.griglia, self.cache, self.nomi, testo)
        if not trovati:
            self.dici(_("Nessun oggetto con {testo}").format(testo=testo), suono="azione_impossibile")
            return
        if len(trovati) == 1:
            casa = trovati[0][1]
        else:
            rami = [(titolo, [(ricerca.testo_del_risultato(self.griglia, casa, dove), casa) for di_livello, casa, dove in trovati if di_livello == livello])
                    for livello, titolo in ricerca.livelli()]
            casa = testi_cavi.scegli(self, _("Risultati per {testo}").format(testo=testo), rami)
            self.area.SetFocus()
            if casa is None:
                return
        self._vai_e_di(*casa)

    def _vai_e_di(self, colonna, riga):
        self.colonna, self.riga = colonna, riga
        self.metti_cursore()
        self.dici_la_casa()

    # Chiedi alla AI, dalla 2.0.0, issue 12 di Gabriele

    def _carattere(self, evento):
        """La barra: sulla tastiera italiana è Shift+7, e arriva come carattere, non come tasto."""
        if evento.GetUnicodeKey() == ord("/") and not (evento.ControlDown() or evento.AltDown()):
            self.chiedi_alla_ai()
            return
        evento.Skip()

    def _chiave_ai(self):
        """La chiave dell'API salvata, o "" se non c'è; se c'è ma non si legge, lo dice."""
        if self.file_segreti is None:
            return self._chiave_delle_prove
        import ai
        try:
            return ai.carica_chiave(self.file_segreti)
        except ai.ErroreAI as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return ""

    def configura_ai(self):
        """Menu AI, Configura AI: la chiave dell'API di Google, verificata, e il modello, che
        valgono per sempre. Vero se si è salvato."""
        import ai
        import finestre_ai
        dialogo = finestre_ai.DialogoConfiguraAI(self, self._chiave_ai(), self.impostazioni.get("ai_modello"))
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return False
            chiave, modello = dialogo.chiave, dialogo.modello
        finally:
            dialogo.Destroy()
            self.area.SetFocus()
        if chiave is not None:
            if self.file_segreti is None:
                self._chiave_delle_prove = chiave
            else:
                try:
                    ai.salva_chiave(self.file_segreti, chiave)
                except (ai.ErroreAI, OSError) as problema:
                    self.dici(_("La chiave non si è salvata: {problema}").format(problema=problema), suono="azione_impossibile")
                    return False
        self.impostazioni["ai_modello"] = modello
        self._scrivi_impostazioni()
        # Con la chiave o il modello nuovi il dialogo ricomincia.
        self.ricomincia_ai()
        self.dici(_("AI configurata: {modello}").format(modello=modello), suono="ai_configurata")
        return True

    def chiedi_alla_ai(self):
        """La barra: la finestra del dialogo con la AI, col fuoco nel campo della domanda. Dalla
        2.1.0 ci si resta finché non la si chiude, con Chiudi o Esc, e la conversazione dura
        quanto la finestra: chiudendola la AI dimentica, e se sta lavorando si ferma."""
        import finestre_ai
        if self._dialogo_ai is not None:
            return
        chiave, modello = self._chiave_ai(), self.impostazioni.get("ai_modello")
        if not chiave or not modello:
            if wx.MessageBox(_("La AI non è ancora configurata: serve la chiave dell'API di Google. La configuro adesso?"),
                             _("Chiedi alla AI"), wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES or not self.configura_ai():
                self.area.SetFocus()
                return
            chiave, modello = self._chiave_ai(), self.impostazioni.get("ai_modello")
        self.ricomincia_ai()
        dialogo = finestre_ai.DialogoAI(self, modello, lambda domanda: self.domanda_dalla_finestra(domanda, chiave, modello))
        self._dialogo_ai = dialogo
        try:
            dialogo.ShowModal()
        finally:
            self._dialogo_ai = None
            dialogo.Destroy()
            if self._ai_al_lavoro:
                self.dici(_("Dialogo chiuso: la AI si ferma"))
            self.ricomincia_ai()
            self.area.SetFocus()

    def domanda_dalla_finestra(self, domanda, chiave, modello):
        """Invio nel campo della finestra del dialogo, o un pulsante con una domanda suggerita:
        vero se la domanda è partita."""
        domanda = " ".join(domanda.split())
        if self._ai_al_lavoro:
            self.dici(_("La AI sta ancora lavorando alla domanda di prima"), suono="azione_impossibile")
            return False
        if not domanda:
            self.dici(_("Scrivi la domanda, poi Invio"), suono="azione_impossibile")
            return False
        self.manda_alla_ai(domanda, chiave, modello)
        return True

    def _prepara_la_ai(self, domanda, chiave, modello, fabbrica=None):
        """L'assistente e l'esecutore per la domanda: il dialogo continua finché la finestra del
        dialogo resta aperta, con la stessa chiave e lo stesso modello."""
        import ai
        import strumenti_ai
        if self.assistente is None or (self.assistente.chiave, self.assistente.modello) != (chiave, modello):
            self.ricomincia_ai()
            self.assistente = ai.Assistente(chiave, modello) if fabbrica is None else ai.Assistente(chiave, modello, fabbrica)
        if self.esecutore is None:
            self.esecutore = strumenti_ai.Esecutore(self, self._nel_filo_principale)
        self._ai_numero += 1
        self.esecutore.nuova_domanda(self._ai_numero)
        # I cambi della AI sono un passo nuovo, anche dopo un cambio fatto a mano.
        self.cronologia.chiudi_serie()
        self._ai_al_lavoro = True
        self.dici(_("La AI pensa"), suono="ai_al_lavoro")
        return self.assistente, self.esecutore

    def manda_alla_ai(self, domanda, chiave, modello):
        """Manda la domanda in un filo a parte; la risposta arriva in _ai_ha_finito."""
        import threading
        assistente, esecutore = self._prepara_la_ai(domanda, chiave, modello)

        def lavora():
            risposta, problema = self.risposta_della_ai(assistente, esecutore, domanda)
            wx.CallAfter(self._ai_ha_finito, assistente, domanda, risposta, problema, list(esecutore.suggerimenti))

        threading.Thread(target=lavora, daemon=True).start()

    @staticmethod
    def risposta_della_ai(assistente, esecutore, domanda):
        """Nel filo della AI: (risposta, None), o (None, il problema da dire)."""
        import ai
        try:
            return assistente.chiedi(domanda, esecutore.esegui), None
        except ai.ErroreAI as problema:
            return None, str(problema)
        except Exception as problema:  # noqa: BLE001 - il filo non deve morire senza dirlo
            return None, _("Problema imprevisto con la AI: {problema}").format(problema=problema)

    def _ai_ha_finito(self, assistente, domanda, risposta, problema, suggerimenti=()):
        """La risposta, nel filo di wx: nella finestra del dialogo, col cursore sulla sua prima
        riga e i pulsanti delle domande suggerite. Se la finestra si è chiusa intanto, la
        conversazione è finita, e la risposta non serve più."""
        if not self or assistente is not self.assistente:
            return
        self._ai_al_lavoro = False
        dialogo = self._dialogo_ai
        if problema is not None:
            self.dici(problema, suono="azione_impossibile")
            if dialogo is not None:
                dialogo.rimetti_domanda(domanda)
            return
        self._ai_scambi.append((domanda, risposta))
        suoni.suona("ai_ha_risposto")
        if dialogo is not None:
            dialogo.mostra_risposta(self._ai_scambi, suggerimenti)

    def ricomincia_ai(self):
        """La finestra del dialogo che si apre o si chiude, o un preset nuovo o aperto: la AI
        dimentica il dialogo, e se sta lavorando si ferma."""
        if self.esecutore is not None:
            self.esecutore.fermo = True
        self.assistente, self.esecutore, self._ai_scambi, self._ai_al_lavoro = None, None, [], False

    def _nel_filo_principale(self, funzione):
        """Per il filo della AI: esegue funzione nel filo di wx e ne restituisce il risultato, o ne
        solleva l'errore."""
        if wx.IsMainThread():
            return funzione()
        import threading

        import strumenti_ai
        fatto, esito = threading.Event(), {}

        def esegui():
            try:
                esito["valore"] = funzione()
            except BaseException as problema:  # noqa: BLE001 - torna al filo della AI, che lo dice al modello
                esito["problema"] = problema
            finally:
                fatto.set()

        wx.CallAfter(esegui)
        if not fatto.wait(strumenti_ai.ATTESA_RACK * 3):
            raise strumenti_ai.Errore(_("SoundClay non ha risposto"))
        if "problema" in esito:
            raise esito["problema"]
        return esito.get("valore")

    # Oggetti

    def invio(self):
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.libreria_moduli()
        else:
            self.informazioni_oggetto(oggetto)

    def libreria_moduli(self):
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        moduli = self.moduli_della_libreria(anche_visivi=True)
        if not moduli:
            if self._nomi_in_lettura:
                self.dici(_("Sto leggendo i nomi dei moduli: riprova fra qualche secondo"), suono="azione_impossibile")
                return
            if self.vivo is not None and self.vivo.stato_rack == IN_AVVIO and not self._nomi_da_soli:
                self.dici(_("I nomi dei moduli si leggono appena Rack è pronto: riprova fra qualche secondo"), suono="azione_impossibile")
                return
            wx.MessageBox(_("Non conosco ancora nessun modulo: usa Aggiorna i nomi dei moduli nel menu Plugin."),
                          _("SoundClay"), wx.OK | wx.ICON_WARNING, self)
            return
        dialogo = DialogoModuli(self, moduli, g.coordinata(self.colonna, self.riga))
        try:
            if dialogo.ShowModal() != wx.ID_OK or dialogo.scelto is None:
                return
            scelto = dialogo.scelto
        finally:
            dialogo.Destroy()
        oggetto = g.Oggetto(scelto["plugin"], scelto["modello"], scelto.get("nome_oggetto", scelto["nome"]),
                            ingressi=scelto["ingressi"], uscite=scelto["uscite"], opzioni=copy.deepcopy(scelto.get("opzioni", {})), proprio=scelto.get("proprio", ""))
        accanto = self._casa_accanto_al_modulo(oggetto)
        compagni = self._compagni_da_posare(oggetto)
        prima, casa_prima = self.istantanea(), (self.colonna, self.riga)
        spinti, allargata = [], False
        try:
            if accanto is None:
                self.griglia.metti(self.colonna, self.riga, oggetto)
            else:
                self.colonna, self.riga, spinti, allargata = self.griglia.inserisci(*accanto, oggetto)
            for compagno, passo in compagni:
                _colonna, _riga, altri, larga = self.griglia.inserisci(self.colonna + passo, self.riga, compagno)
                spinti += [o for o in altri if not any(o is s for s in spinti)]
                allargata = allargata or larga
        except g.FuoriGriglia as problema:
            storia.ripristina(self.griglia, prima)
            self.colonna, self.riga = casa_prima
            self.dici(str(problema), suono="azione_impossibile")
            return
        if self.vivo is not None:
            for nuovo in (oggetto, *(compagno for compagno, _passo in compagni)):
                self.vivo.aggiungi(nuovo, self.griglia)
        self.disegna()
        testo = _("{nome} posato in {casa}").format(nome=oggetto.detto, casa=g.coordinata(self.colonna, self.riga))
        self.annota(testo, prima, casa_prima)
        self.dici(testo + self._dopo_spinta(spinti, allargata), suono="oggetto_posato")

    def _casa_accanto_al_modulo(self, oggetto):
        """Dalla 2.16.0, issue 22: posando un espansore lontano dal suo modulo, SoundClay chiede se metterlo
        accanto a lui, dalla parte giusta. La casa, o None per quella del cursore."""
        qui = self.colonna, self.riga
        legame = espansori.legami({**self.griglia.case, qui: oggetto}, self.cache).get(id(oggetto))
        if legame is None or legame[2].stato == espansori.ATTACCATO:
            return None
        trovato = espansori.posto_accanto(self.griglia, self.cache, oggetto.plugin, oggetto.modello)
        if trovato is None:
            return None
        madre, casa = trovato
        # A sinistra, senza una casa libera, prende il posto del modulo, che va a destra.
        spostando = _(", spostando {madre} a destra").format(madre=madre.detto) if self.griglia.dove(madre) == casa else ""
        risposta = wx.MessageBox(
            _("{nome} è un espansore di {madre}, che sta in {dove}, e {lato}. Lo poso in {casa}{spostando}? Con No resta in {qui}, e lì non funziona.").format(
                nome=oggetto.detto, madre=madre.detto, dove=g.coordinata(*self.griglia.dove(madre)), casa=g.coordinata(*casa), spostando=spostando,
                lato=espansori.testo_del_lato(espansori.espansore(self.cache, oggetto.plugin, oggetto.modello).lato), qui=g.coordinata(*qui)),
            _("Dove poso l'espansore"), wx.YES_NO | wx.ICON_QUESTION, self)
        return casa if risposta == wx.YES else None

    def _compagni_da_posare(self, oggetto):
        """Dalla 2.16.0, issue 22: Echo ed Empath di Sapphire suonano da un altro modulo, che in Rack nasce col
        pannello e qui no. SoundClay chiede se posarlo insieme, se lì accanto non c'è già. Coppie (oggetto,
        passi verso destra)."""
        mancano = espansori.compagni_mancanti(self.griglia.case, (self.colonna, self.riga), oggetto.plugin, oggetto.modello, self.cache)
        descrizioni = [cache_nomi.cerca_modello(self.cache, oggetto.plugin, m) for m, _passo in mancano]
        if not descrizioni or None in descrizioni:
            return []
        nomi = _(" ed ").join(d["nome"] for d in descrizioni)
        testo = (_("{nome} non suona senza {altri}, un espansore che va alla sua destra. Poso anche lui?") if len(descrizioni) == 1
                 else _("{nome} non suona senza {altri}, due espansori che vanno alla sua destra, in quest'ordine. Poso anche loro?"))
        if wx.MessageBox(testo.format(nome=oggetto.detto, altri=nomi), _("L'uscita di {nome}").format(nome=oggetto.detto), wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
            return []
        return [(g.Oggetto(oggetto.plugin, m, d["nome"], ingressi=d["ingressi"], uscite=d["uscite"]), passo)
                for (m, passo), d in zip(mancano, descrizioni, strict=True)]

    def moduli_della_libreria(self, anche_visivi=False):
        """I moduli installati, con in cima quelli di SoundClay: Tastiera SoundClay, cioè il MIDI to
        CV, che nasce in ascolto della tastiera virtuale, dalla 0.16.0 con OPZIONI_TASTIERA: polifonico,
        e col pitch bend che piega la nota; dalla 2.14.0 la Sorgente app, e dalla 2.21.0 il Player. Con
        anche_visivi ci sono pure quelli solo da guardare, segnati."""
        moduli = cache_nomi.elenco_moduli(self.cache, anche_visivi)
        for modulo in moduli:
            modulo["espansore"] = espansori.descrivi(self.cache, modulo["plugin"], modulo["modello"])
        # L'ordinamento è stabile: gli altri restano in ordine di nome.
        moduli.sort(key=lambda m: {chi: posto for posto, chi in enumerate(MODULI_DI_SOUNDCLAY)}.get((m["plugin"], m["modello"]), len(MODULI_DI_SOUNDCLAY)))
        cc = next((m for m in moduli if (m["plugin"], m["modello"]) == manopole.MODULO), None)
        if cc is not None:
            moduli.insert(0, {**cc, "nome": _("Manopole della tastiera"), "nome_plugin": "SoundClay", "nome_oggetto": cc["nome"], "chi": ("SoundClay", "Manopole"),
                              "opzioni": manopole.OPZIONI, "proprio": _("Manopole"),
                              "descrizione": _("Il {nome} con le cinque manopole della tastiera virtuale, sulle prime cinque uscite: da ognuna escono da 0 a 10 volt, "
                                               "da portare con un cavo a qualunque ingresso, anche più d'uno. Le muovono i tasti 1 e A, 4 e F, 8 e K, apostrofo e à, Backspace e Invio; dove le lasci "
                                               "restano, anche nella patch.").format(nome=cc["nome"])})
        midi = next((m for m in moduli if (m["plugin"], m["modello"]) == MODULO_TASTIERA), None)
        if midi is None:
            return moduli
        tastiera = {**midi, "nome": _("Tastiera SoundClay"), "nome_plugin": "SoundClay", "nome_oggetto": midi["nome"], "chi": ("SoundClay", "Tastiera"),
                    "opzioni": OPZIONI_TASTIERA,
                    "descrizione": _("Il {nome} in ascolto di SoundClay keyboard: lo suona la tastiera virtuale, con Ctrl+K. "
                                     "Dall'uscita 1V/octave pitch la nota va al VCO, da Gate all'inviluppo. "
                                     "Nasce a 8 voci, per gli accordi, e col pitch bend di 2 semitoni.").format(nome=midi["nome"])}
        return [tastiera, *moduli]

    def informazioni_oggetto(self, oggetto, parametro=None):
        """La finestra dell'oggetto, con Fronte e Retro; col numero di un parametro, il Fronte parte da lì."""
        import finestra_oggetto
        finestra_oggetto.apri(self, oggetto, self.colonna, self.riga, self.cache, self.nomi, self.vivo, self.dici, self.salva_nomi,
                              griglia=self.griglia, scollega=self.scollega, braille=self.braille, colora=self.colora_cavi,
                              annota=self.annota, istantanea=self.istantanea, annulla=self.annulla, comando=self.comando_sul_modulo,
                              mappa=self.mappa_controllo, smappa=self.smappa, imposta=self.imposta_mappa, intero=self.mappa_modulo,
                              principale=self, parametro=parametro)
        # Riaprendo la finestra, un cambio dello stesso parametro è un passo nuovo.
        self.cronologia.chiudi_serie()
        self.disegna()
        self.area.SetFocus()

    def salva_nomi(self):
        """Scrive i nomi dati con F2 e i parametri nascosti da mostrare; nelle prove non c'è file."""
        if self.file_nomi is not None:
            nomi_personali.salva(self.file_nomi, self.nomi)

    def togli(self):
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        gruppo = self._gruppo()
        if gruppo is not None:
            self._togli_gruppo(gruppo)
            return
        prima = self.istantanea()
        oggetto = self.griglia.togli(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
            return
        if self.cavo_in_mano is not None and (self.cavo_in_mano.oggetto is oggetto or not self._cavo_in_mano_c_e()):
            self.cavo_in_mano = None
        if self.vivo is not None:
            self.vivo.togli(oggetto, self.griglia)
        self.disegna()
        testo = _("{nome} tolto da {casa}").format(nome=oggetto.detto, casa=g.coordinata(self.colonna, self.riga))
        self.annota(testo, prima)
        self.dici(testo, suono="oggetto_tolto")

    def copia(self, con_cavi=False):
        """Ctrl+C: ricorda l'oggetto com'è adesso, coi valori, le porte e le voci di menu; col cursore
        su un oggetto selezionato, dalla 1.13.0, tutta la selezione, come Gruppo. Dalla 2.15.0, issue 18,
        Ctrl+Shift+C ricorda anche i cavi che gli entrano, come fa Ctrl+Shift+D: quelli che escono no,
        perché la copia si sommerebbe all'originale su ogni ingresso dove lui arriva."""
        originali = self._prendi_una_copia(_("Casa vuota, niente da copiare"))
        if originali is None:
            return
        if len(originali) > 1:
            testo = _("Copiati {n} oggetti selezionati").format(n=len(originali))
        else:
            testo = _("{nome} copiato da {casa}").format(nome=originali[0].detto, casa=g.coordinata(self.colonna, self.riga))
        if con_cavi:
            self.cavi_copiati = self._cavi_in_entrata(originali)
            testo += ", " + self._quanti_in_entrata()
        self.dici(testo, suono="oggetto_copiato")

    def _quanti_in_entrata(self):
        quanti = len(self.cavi_copiati)
        return plurale(quanti, "con {n} cavo in entrata", "con {n} cavi in entrata") if quanti else _("nessun cavo in entrata")

    def _cavi_in_entrata(self, originali):
        """I cavi che entrano negli oggetti, come g.CavoCopiato. Fra i più oggetti di un gruppo i cavi
        dall'uno all'altro li tiene già il Gruppo."""
        posti = {id(o): posto for posto, o in enumerate(originali)}
        cavi = []
        for cavo in self.griglia.cavi:
            interno = id(cavo.da) in posti
            if id(cavo.a) in posti and not (interno and len(originali) > 1):
                cavi.append(g.CavoCopiato(None if interno else cavo.da, cavo.uscita, posti[id(cavo.a)], cavo.ingresso, cavo.colore, cavo.a_mano))
        return cavi

    def _ricollega_la_copia(self, posati):
        """I cavi presi con Ctrl+Shift+C, rifatti sulle copie appena posate, nello stesso ordine: (cavi,
        saltati). Un cavo si salta se l'oggetto da cui partiva non è in questa griglia."""
        cavi, saltati = [], 0
        for copiato in self.cavi_copiati or ():
            da = posati[copiato.indice] if copiato.da is None else copiato.da
            if self.griglia.dove(da) is None:
                saltati += 1
                continue
            cavo, _altri = self.griglia.collega(da, copiato.uscita, posati[copiato.indice], copiato.ingresso, colore=copiato.colore, a_mano=copiato.a_mano)
            cavi.append(cavo)
        return cavi, saltati

    def _testo_dei_saltati(self, saltati):
        """Quello che incollando si è lasciato indietro: i cavi della copia senza il loro oggetto, e,
        una volta sola, quelli degli oggetti tagliati in un altro preset."""
        testo = ""
        if saltati:
            testo += ". " + plurale(saltati, "{n} cavo saltato: qui manca l'oggetto da cui partiva", "{n} cavi saltati: qui manca da dove partivano")
        if self._cavi_rimasti_di_la:
            testo += ". " + plurale(self._cavi_rimasti_di_la, "{n} cavo è rimasto nell'altro preset", "{n} cavi sono rimasti nell'altro preset")
            self._cavi_rimasti_di_la = 0
        return testo

    def _prendi_una_copia(self, casa_vuota):
        """La copia dell'oggetto della casa, o della selezione, in copiato: serve a Ctrl+C e a Ctrl+X.
        Quello che si era copiato o tagliato prima si lascia. Restituisce gli oggetti copiati, o None,
        detto casa_vuota."""
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(casa_vuota, suono="azione_impossibile")
            return None
        originali = self._gruppo() or [oggetto]
        self._dimentica_la_copia()
        self._copia_di(originali)
        return originali

    def _copia_di(self, originali):
        """In copiato il gemello dell'oggetto, o il Gruppo se sono più d'uno, com'è adesso; con Rack in
        funzione gli si chiede anche lo stato vivo dei moduli."""
        if len(originali) > 1:
            # Dalla 1.13.0 si copia la selezione, con la disposizione e i cavi fra gli oggetti.
            self.copiato = self.griglia.gruppo(originali)
            coppie = [(copia, originale) for (_dc, _dr, copia), originale in zip(self.copiato.oggetti, originali, strict=True)]
        else:
            self.copiato = originali[0].gemello()
            coppie = [(self.copiato, originali[0])]
        if self.vivo is not None and self.vivo.stato_rack == IN_FUNZIONE:
            # Rack conosce lo stato intero del modulo, anche quello che non passa dal Fronte, come
            # un sequencer in marcia: lo si chiede a lui, e il gemello nasce da lì.
            self.vivo.esporta(self.griglia, lambda dati, problema: wx.CallAfter(self._stato_del_copiato, coppie, dati))

    def _dimentica_la_copia(self):
        self.copiato, self.cavi_copiati, self.tagliati, self._da_un_altro_preset, self._cavi_rimasti_di_la = None, None, None, False, 0
        # La barra di stato dice quello che si è tagliato.
        self.aggiorna_stato()

    def _stato_del_copiato(self, coppie, dati):
        """La patch di Rack chiesta da copia: lo stato di ogni modulo copiato va nel suo gemello.
        coppie sono (gemello, oggetto copiato)."""
        if not self or dati is None:
            return
        patch, foto = dati
        moduli = {m.get("id"): m for m in patch.get("modules", []) if isinstance(m, dict)}
        for copia, oggetto in coppie:
            numero = (foto.get("id") or {}).get(oggetto)
            if numero is not None and numero in moduli:
                copia.salvato = copy.deepcopy(moduli[numero])
                copia.file = dict((foto.get("file") or {}).get(oggetto, copia.file))

    def incolla(self):
        """Ctrl+V: posa nella casa vuota un gemello dell'oggetto copiato, senza i cavi. Si può
        incollare più volte, anche in un altro preset. Su un oggetto dello stesso tipo, dalla
        1.12.0, incolla le impostazioni: si veda incolla_impostazioni. Dalla 2.15.0 la copia di
        Ctrl+Shift+C riprende i suoi cavi in entrata, e quello che si è tagliato si sposta."""
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        if self.tagliati is not None:
            self._incolla_i_tagliati()
            return
        if self.copiato is None:
            self.dici(_("Niente da incollare: copia un oggetto con Ctrl+C o taglialo con Ctrl+X"), suono="azione_impossibile")
            return
        if isinstance(self.copiato, g.Gruppo):
            self._incolla_gruppo()
            return
        casa = g.coordinata(self.colonna, self.riga)
        bersaglio = self.griglia.oggetto(self.colonna, self.riga)
        if bersaglio is not None and not self._da_un_altro_preset:
            self.incolla_impostazioni(bersaglio, casa)
            return
        oggetto = self.copiato.gemello()
        prima = self.istantanea()
        try:
            # Su una casa occupata si arriva solo con un taglio fatto in un altro preset: spinge a destra.
            _colonna, _riga, spinti, allargata = self.griglia.inserisci(self.colonna, self.riga, oggetto)
        except g.FuoriGriglia as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return
        self._da_un_altro_preset = False
        cavi, saltati = self._ricollega_la_copia([oggetto])
        if self.vivo is not None:
            self.vivo.aggiungi(oggetto, self.griglia)
            for cavo in cavi:
                self.vivo.collega(cavo)
        self.disegna()
        testo = _("{nome} incollato in {casa}").format(nome=oggetto.detto, casa=casa) + self._coi_cavi(cavi)
        self.annota(testo, prima)
        self.dici(testo + self._dopo_spinta(spinti, allargata) + self._testo_dei_saltati(saltati), suono="oggetto_posato")

    def taglia(self):
        """Ctrl+X, dalla 2.15.0, issue 18: l'oggetto, o la selezione, da spostare con Ctrl+V. Fino ad
        allora non cambia niente: resta al suo posto e continua a suonare, ed Esc ci ripensa. Se ne
        prende anche la copia, che serve se intanto si apre un altro preset."""
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        originali = self._prendi_una_copia(_("Casa vuota, niente da tagliare"))
        if originali is None:
            return
        self.tagliati = originali
        # Come per l'oggetto sollevato: su una casa occupata si spinge nella direzione dell'ultima freccia.
        self.ultima_direzione = None
        self.aggiorna_stato()
        self.dici(self._testo_del_taglio() + " " + _("Ctrl+V sulla casa d'arrivo."), suono="oggetto_sollevato")

    def _tagliati_nella_griglia(self):
        """Gli oggetti tagliati che ci sono ancora: uno può essere stato tolto."""
        return [o for o in self.tagliati or () if self.griglia.dove(o) is not None]

    def _testo_del_taglio(self):
        oggetti = self._tagliati_nella_griglia()
        if len(oggetti) == 1:
            return _("Tagliato: {nome}, che resta in {casa}.").format(nome=oggetti[0].detto, casa=g.coordinata(*self.griglia.dove(oggetti[0])))
        if not oggetti:
            return plurale(len(self.tagliati), "Tagliato {n} oggetto che non c'è più.", "Tagliati {n} oggetti che non ci sono più.")
        return _("Tagliati {n} oggetti, che restano al loro posto.").format(n=len(oggetti))

    def _testo_degli_spariti(self):
        """Per Ctrl+V ed Esc, quando di quello che si era tagliato non c'è più niente."""
        return _("L'oggetto tagliato non c'è più") if len(self.tagliati) == 1 else _("Gli oggetti tagliati non ci sono più")

    def annulla_il_taglio(self):
        """Esc: quello che si era tagliato resta dov'è."""
        if self.tagliati is None:
            self.dici(_("Niente di tagliato"), suono="azione_impossibile")
            return
        oggetti, spariti = self._tagliati_nella_griglia(), self._testo_degli_spariti()
        self._dimentica_la_copia()
        if len(oggetti) == 1:
            testo = _("{nome} resta in {casa}").format(nome=oggetti[0].detto, casa=g.coordinata(*self.griglia.dove(oggetti[0])))
        else:
            testo = _("Gli oggetti tagliati restano al loro posto") if oggetti else spariti
        self.dici(testo, suono="sollevamento_annullato")

    def _incolla_i_tagliati(self):
        """Ctrl+V dopo Ctrl+X: gli oggetti, gli stessi, vanno nella casa del cursore coi loro cavi, spingendo
        chi c'è: uno solo come l'oggetto sollevato con Spazio, più d'uno come il gruppo copiato."""
        oggetti = self._tagliati_nella_griglia()
        if not oggetti:
            spariti = self._testo_degli_spariti()
            self._dimentica_la_copia()
            self.dici(spariti, suono="azione_impossibile")
            return
        prima, origine = self.istantanea(), self.griglia.dove(oggetti[0])
        try:
            if len(oggetti) == 1:
                self.colonna, self.riga, spinti, allargata = self.griglia.posa(origine, self.colonna, self.riga, self.ultima_direzione)
            else:
                spinti, allargata = self.griglia.sposta_gruppo(oggetti, self.colonna, self.riga)
        except g.FuoriGriglia as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return
        # Allargata la griglia, le case possono sembrare le stesse, ma un passo c'è stato.
        if not allargata and self.griglia.case == prima.case:
            self.annulla_il_taglio()
            return
        self._dimentica_la_copia()
        self._disponi()
        self.disegna()
        casa, dentro = g.coordinata(self.colonna, self.riga), {id(o) for o in oggetti}
        if len(oggetti) == 1:
            testo = _("{nome} spostato in {casa}").format(nome=oggetti[0].detto, casa=casa)
        else:
            testo = _("Spostati {n} oggetti a partire da {casa}").format(n=len(oggetti), casa=casa)
        testo += self._coi_cavi([c for c in self.griglia.cavi if id(c.da) in dentro or id(c.a) in dentro])
        self.annota(testo, prima, origine)
        self.dici(testo + self._dopo_spinta(spinti, allargata), suono="oggetto_posato")

    def incolla_impostazioni(self, oggetto, casa):
        """Ctrl+V su un oggetto dello stesso tipo di quello copiato: gli incolla le impostazioni,
        come Paste di Rack sul modulo, cioè valori e voci di menu. Le porte audio e MIDI restano le
        sue, come ha scelto Gabriele, e così lo spento. Su un oggetto di un altro tipo avvisa e non
        fa niente, scelta di Gabriele. Con Rack lo fa Rack; senza, l'oggetto ricorda i valori e i
        dati della copia, e Rack li riceve quando riparte."""
        copiato = self.copiato
        if (oggetto.plugin, oggetto.modello) != (copiato.plugin, copiato.modello):
            self.dici(_("In {casa} c'è {nome}: le impostazioni di {copiato} si incollano solo su un oggetto {copiato}").format(
                casa=casa, nome=oggetto.detto, copiato=copiato.detto), suono="azione_impossibile")
            return
        testo = _("Impostazioni di {nome} incollate in {casa}").format(nome=copiato.detto, casa=casa)
        self._metti_lo_stato(oggetto, preset.stato_del_modulo(copiato), testo, self._dici_l_esito)

    def _dici_l_esito(self, testo, suono, _riuscito):
        self.dici(testo, suono=suono)

    def _metti_lo_stato(self, oggetto, modulo, testo, poi, chiave=None):
        """Dà all'oggetto lo stato di un altro modulo dello stesso tipo, copiato o letto da un preset, e lo annota
        come testo. Con Rack lo fa Rack; senza, l'oggetto ricorda i valori e i dati, e Rack li riceve quando
        riparte. Alla fine chiama poi(testo, suono, riuscito), nel filo di wx. Gli stati messi di seguito con la
        stessa chiave sono un passo solo."""
        prima = self.istantanea()
        if self.vivo is not None and self.vivo.stato_rack == IN_FUNZIONE and oggetto.id is not None:
            self.vivo.incolla(oggetto, modulo, lambda dati, problema: wx.CallAfter(self._stato_messo, oggetto, prima, testo, poi, chiave, dati, problema))
            # Incollando, Rack svuota le mappature del mappatore: restano quelle della griglia.
            if mappature.e_mappatore(oggetto):
                self.vivo.mappe(self.griglia)
            return
        stato = prima.stato(oggetto)
        if stato is not None:
            # Rack può partire prima di Ctrl+Z, e allora l'oggetto è nato con lo stato nuovo.
            stato.intero = preset_moduli.senza_rack(oggetto, self._parametri_della_cache(oggetto))
        for parametro in modulo.get("params", []):
            if isinstance(parametro, dict) and isinstance(parametro.get("id"), int) and isinstance(parametro.get("value"), (int, float)):
                oggetto.valori[parametro["id"]] = parametro["value"]
        if isinstance(modulo.get("data"), dict):
            oggetto.opzioni.update(copy.deepcopy(modulo["data"]))
        self._annota_lo_stato(oggetto, prima, testo, chiave, preset_moduli.senza_rack(oggetto, self._parametri_della_cache(oggetto)))
        poi(testo, "impostazioni_incollate", True)

    def _parametri_della_cache(self, oggetto):
        modello = self.cache.get("plugin", {}).get(oggetto.plugin, {}).get("modelli", {}).get(oggetto.modello) or {}
        return modello.get("parametri", [])

    def _annota_lo_stato(self, oggetto, prima, testo, chiave, dopo):
        """Il passo di uno stato intero messo sull'oggetto: di più stati messi di seguito Ctrl+Z torna a prima del
        primo, e Ctrl+Y rimette l'ultimo."""
        self.annota(testo, prima, chiave=chiave)
        passo = self.cronologia.prossimo()
        stato = passo.stato.stato(oggetto) if passo is not None else None
        if stato is not None:
            stato.poi = dopo

    def _stato_messo(self, oggetto, prima, testo, poi, chiave, dati, problema):
        if not self:
            return
        if problema is not None or dati is None:
            poi(_("Rack non ha incollato su {nome}: {problema}").format(nome=oggetto.detto, problema=problema), "azione_impossibile", False)
            return
        stato = prima.stato(oggetto)
        if stato is not None and isinstance(dati.get("prima"), dict):
            stato.intero = preset_moduli.pulito(oggetto, dati["prima"])
        self._annota_lo_stato(oggetto, prima, testo, chiave, preset_moduli.pulito(oggetto, dati["modulo"]) if isinstance(dati.get("modulo"), dict) else None)
        poi(testo, "impostazioni_incollate", True)

    # I preset dei moduli e le informazioni, dalla 2.18.0, issue 21: li usa anche la finestra dell'oggetto.

    def preset_del_modulo(self):
        """Ctrl+Shift+P: i preset del modulo della casa. Invio ne mette uno, Salva con nome salva com'è adesso."""
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
            return
        # Nei nomi dei preset C2 è una nota, e non una casa: si dicono come sono scritti.
        scelto = self.scegli_preset(self, oggetto, lambda testo, suono, _file: self.dici(testo, suono=suono, come_scritto=True))
        self.area.SetFocus()
        self.metti_cursore()

        def messo(testo, suono, riuscito):
            if riuscito:
                dove = _("su {casa} {oggetto}").format(casa=g.coordinata(*self.griglia.dove(oggetto)), oggetto=oggetto.detto)
                self.dici(_("Preset {nome}").format(nome=scelto.nome), suono=suono, come_scritto=True, seguito=((dove, False),))
            else:
                self.dici(testo, suono=suono, come_scritto=True)
        if scelto is not None:
            self.applica_preset(oggetto, scelto, messo)

    def scegli_preset(self, genitore, oggetto, salvato, attuale=None):
        """L'elenco dei preset del modulo, e il PresetDelModulo scelto, o None. Salva con nome sta in cima: allora
        si salva, e salvato(testo, suono, file) dice com'è andata; file è None se non si è salvato niente."""
        tutti = preset_moduli.elenco(oggetto.plugin, oggetto.modello)
        rami = [(_("Salva"), [(_("Salva con nome..."), "salva")])]
        for provenienza, titolo in preset_moduli.titoli().items():
            rami.append((titolo, [(p.nome, p) for p in tutti if p.provenienza == provenienza]))
        # Si parte dal preset in uso, o dal primo che c'è.
        iniziale = next((p for p in tutti if p.percorso == attuale), tutti[0] if tutti else None)
        scelto = testi_cavi.scegli(genitore, _("Preset del modulo {nome}").format(nome=oggetto.nome), rami, iniziale=iniziale)
        if scelto != "salva":
            return scelto
        self._salva_un_preset(genitore, oggetto, salvato)
        return None

    def applica_preset(self, oggetto, scelto, poi, chiave=None):
        """Mette sull'oggetto il preset scelto; poi(testo, suono, riuscito) alla fine."""
        try:
            modulo = preset_moduli.leggi(scelto.percorso, oggetto)
        except preset_moduli.PresetSbagliato as problema:
            poi(_("Il preset {nome} non va bene. {problema}").format(nome=scelto.nome, problema=problema), "azione_impossibile", False)
            return
        except OSError as problema:
            poi(_("Il preset {nome} non si legge: {problema}").format(nome=scelto.nome, problema=problema.strerror or problema), "azione_impossibile", False)
            return
        testo = _("Preset {nome} su {casa} {oggetto}").format(nome=scelto.nome, casa=g.coordinata(*self.griglia.dove(oggetto)), oggetto=oggetto.detto)
        self._metti_lo_stato(oggetto, modulo, testo, poi, chiave)

    def _salva_un_preset(self, genitore, oggetto, salvato):
        nome = ""
        while True:
            dialogo = wx.TextEntryDialog(genitore, _("Nome del preset per {nome}:").format(nome=oggetto.nome), _("Salva un preset del modulo"), nome)
            try:
                if dialogo.ShowModal() != wx.ID_OK:
                    return
                nome = dialogo.GetValue()
            finally:
                dialogo.Destroy()
            file = preset_moduli.file_mio(oggetto, nome)
            if file is None:
                wx.MessageBox(_("Il nome non va bene per un file: niente caratteri come < > : \" / \\ | ? *, e non vuoto."),
                              _("Salva un preset del modulo"), wx.OK | wx.ICON_WARNING, genitore)
                continue
            nome = os.path.basename(file)[:-len(preset_moduli.ESTENSIONE)]
            if not os.path.exists(file) or wx.MessageBox(_("{nome} c'è già per {modulo}. Lo sostituisco?").format(nome=nome, modulo=oggetto.nome),
                                                         _("Salva un preset del modulo"), wx.YES_NO | wx.ICON_QUESTION, genitore) == wx.YES:
                break
        if self.vivo is not None and self.vivo.stato_rack == IN_FUNZIONE and oggetto.id is not None:
            # Lo stato vero lo sa Rack: i dati di un modulo possono cambiare da soli mentre suona.
            self.vivo.esporta(self.griglia, lambda dati, problema: wx.CallAfter(self._scrivi_il_preset, oggetto, file, nome, salvato, dati, problema))
        else:
            self._scrivi_il_preset(oggetto, file, nome, salvato, None, None)

    def _scrivi_il_preset(self, oggetto, file, nome, salvato, dati, problema):
        if not self:
            return
        modulo, suoi_file = None, oggetto.file
        if dati is not None:
            patch, foto = dati
            # I campioni caricati dopo l'ultimo salvataggio li sa solo Rack.
            suoi_file = (foto.get("file") or {}).get(oggetto, oggetto.file)
            modulo = next((m for m in patch.get("modules", []) if isinstance(m, dict) and m.get("id") == foto["id"].get(oggetto)), None)
        if problema is not None:
            salvato(_("Preset non salvato: {problema}").format(problema=problema), "azione_impossibile", None)
            return
        try:
            preset_moduli.scrivi(file, oggetto, modulo if modulo is not None else preset_moduli.senza_rack(oggetto, self._parametri_della_cache(oggetto)))
        except OSError as errore:
            salvato(_("Preset non salvato: {problema}").format(problema=errore.strerror or errore), "azione_impossibile", None)
            return
        testo = _("Preset {nome} salvato per {modulo}").format(nome=nome, modulo=oggetto.nome)
        if modulo is None and not oggetto.salvato:
            testo += ". " + _("Rack non è in funzione: dentro ci sono solo i valori dei parametri")
        if suoi_file:
            testo += ". " + _("I file del modulo, come i campioni, dentro non ci sono")
        salvato(testo, "preset_salvato", file)

    def informazioni_della_casa(self):
        """Ctrl+Shift+F1: le informazioni sul modulo della casa."""
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
            return
        self.informazioni_sul_modulo(self, oggetto.plugin, oggetto.modello, oggetto.nome)
        self.area.SetFocus()
        self.metti_cursore()

    def informazioni_sul_modulo(self, genitore, plugin, modello, nome):
        """Quello che Rack mostra sotto Info nel menu del modulo: versione, autore, licenza, e le pagine, che Invio
        apre nel browser. L'elenco resta aperto, per aprirne più d'una."""
        import manuali
        righe, pagine = manuali.informazioni(plugin, modello)
        if not righe:
            self.dici(_("Non trovo le informazioni su {nome}").format(nome=nome), suono="azione_impossibile")
            return

        def azione(_dialogo, dato):
            if dato[0] == "riga":
                self.dici(dato[1])
                return
            if dato[2].startswith("file:"):
                # Il nostro manuale: come con Ctrl+F1, la voce dice se si è aperto al capitolo o dall'inizio.
                testo, riuscito = manuali.apri_trovato((manuali.CAPITOLO, "", dato[2]), nome)
                self.dici(testo, suono="manuale_aperto" if riuscito else "azione_impossibile")
                return
            aperta = manuali.apri(dato[2])
            self.dici((_("Apro {pagina} nel browser") if aperta else _("Non riesco ad aprire {pagina}")).format(pagina=dato[1]),
                      suono="manuale_aperto" if aperta else "azione_impossibile")
        testi_cavi.scegli(genitore, _("Informazioni su {nome}").format(nome=nome),
                          [(_("Informazioni"), [(riga, ("riga", riga)) for riga in righe]), (_("Pagine da aprire"), [(titolo, ("pagina", titolo, url)) for titolo, url in pagine])],
                          azione=azione)

    def duplica(self, con_cavi=False):
        """Ctrl+D: un gemello dell'oggetto nella casa a destra, spingendo chi c'è come Ctrl+Destra,
        e il cursore va sul gemello. Con Rack, il gemello nasce dallo stato intero dell'originale.
        Ctrl+Shift+D copia anche i cavi che entrano: le uscite restano libere, e un cavo che
        l'oggetto manda a sé stesso va al gemello."""
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        originale = self.griglia.oggetto(self.colonna, self.riga)
        if originale is None:
            self.dici(_("Casa vuota, niente da duplicare"), suono="azione_impossibile")
            return
        gruppo = self._gruppo()
        if gruppo is not None:
            self._duplica_gruppo(gruppo, con_cavi)
            return
        prima, casa_prima = self.istantanea(), (self.colonna, self.riga)
        gemello = originale.gemello()
        try:
            self.colonna, self.riga, spinti, allargata = self.griglia.inserisci(self.colonna + 1, self.riga, gemello)
        except g.FuoriGriglia as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return
        cavi = []
        if con_cavi:
            for cavo in self.griglia.cavi_in(originale):
                da = gemello if cavo.da is originale else cavo.da
                nuovo, _altri = self.griglia.collega(da, cavo.uscita, gemello, cavo.ingresso, colore=cavo.colore, a_mano=cavo.a_mano)
                cavi.append(nuovo)
        if self.vivo is not None:
            self.vivo.gemello(originale, gemello, self.griglia)
            for cavo in cavi:
                self.vivo.collega(cavo)
        self.disegna()
        testo = _("{nome} duplicato in {casa}").format(nome=originale.detto, casa=g.coordinata(self.colonna, self.riga))
        if con_cavi:
            testo += ", " + (plurale(len(cavi), "con {n} cavo", "con {n} cavi") if cavi else _("senza cavi in entrata"))
        self.annota(testo, prima, casa_prima)
        self.dici(testo + self._dopo_spinta(spinti, allargata), suono="oggetto_duplicato_coi_cavi" if con_cavi else "oggetto_duplicato")

    def _dopo_spinta(self, spinti, allargata):
        pezzi = []
        if spinti:
            pezzi.append(plurale(len(spinti), "spinto {n} oggetto", "spinti {n} oggetti"))
        if allargata:
            pezzi.append(_("griglia allargata a {colonne} per {righe}").format(colonne=self.griglia.colonne, righe=self.griglia.righe))
        return "".join(". " + pezzo[:1].upper() + pezzo[1:] for pezzo in pezzi)

    def sposta(self, direzione):
        if self.sollevato is not None:
            self.dici(_("Hai in mano {nome}: posalo con Spazio").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
            return
        prima, casa_prima = self.istantanea(), (self.colonna, self.riga)
        try:
            self.colonna, self.riga, spinti, allargata = self.griglia.sposta(self.colonna, self.riga, direzione)
        except g.FuoriGriglia as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return
        self.ultima_direzione = direzione
        self._disponi()
        self.disegna()
        self.annota(_("{nome} spostato in {casa}").format(nome=oggetto.detto, casa=g.coordinata(self.colonna, self.riga)), prima, casa_prima)
        self.dici(_("{nome} in {casa}").format(nome=oggetto.detto, casa=g.coordinata(self.colonna, self.riga)) + self._dopo_spinta(spinti, allargata),
                  suono="oggetto_spinto")

    def solleva_o_posa(self):
        if self.sollevato is None:
            oggetto = self.griglia.oggetto(self.colonna, self.riga)
            if oggetto is None:
                self.dici(_("Casa vuota, niente da sollevare"), suono="azione_impossibile")
                return
            self.sollevato = oggetto
            self.ultima_direzione = None
            self.aggiorna_stato()
            self.dici(_("{nome} sollevato da {casa}").format(nome=oggetto.detto, casa=g.coordinata(self.colonna, self.riga)), suono="oggetto_sollevato")
            return
        oggetto = self.sollevato
        origine = self.griglia.dove(oggetto)
        prima = self.istantanea()
        try:
            self.colonna, self.riga, spinti, allargata = self.griglia.posa(origine, self.colonna, self.riga, self.ultima_direzione)
        except g.FuoriGriglia as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return
        self.sollevato = None
        self._disponi()
        self.disegna()
        self.annota(_("{nome} posato in {casa}").format(nome=oggetto.detto, casa=g.coordinata(self.colonna, self.riga)), prima, origine)
        self.dici(_("{nome} posato in {casa}").format(nome=oggetto.detto, casa=g.coordinata(self.colonna, self.riga)) + self._dopo_spinta(spinti, allargata),
                  suono="oggetto_posato")

    def annulla_sollevamento(self):
        if self.sollevato is None:
            return
        oggetto, self.sollevato = self.sollevato, None
        self.colonna, self.riga = self.griglia.dove(oggetto)
        self.disegna()
        self.dici(_("{nome} resta in {casa}").format(nome=oggetto.detto, casa=g.coordinata(self.colonna, self.riga)), suono="sollevamento_annullato")

    def allarga(self, direzione, dal_menu=False):
        bordo = {g.SINISTRA: self.colonna == 0, g.DESTRA: self.colonna == self.griglia.colonne - 1,
                 g.GIU: self.riga == 0, g.SU: self.riga == self.griglia.righe - 1}[direzione]
        if not bordo and not dal_menu:
            self.dici(_("Non sei sul bordo verso {direzione}").format(direzione=g.nome_direzione(direzione)), suono="azione_impossibile")
            return
        prima, casa_prima = self.istantanea(), (self.colonna, self.riga)
        try:
            self.griglia.allarga(direzione)
        except g.FuoriGriglia as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return
        # Allargando a sinistra o in basso le coordinate crescono: il cursore resta sulla sua casa.
        if direzione == g.SINISTRA:
            self.colonna += 1
        elif direzione == g.GIU:
            self.riga += 1
        self._disponi()
        self.disegna()
        self.annota(_("griglia allargata verso {direzione}").format(direzione=g.nome_direzione(direzione)), prima, casa_prima)
        self.dici(_("Griglia allargata verso {direzione}: {colonne} per {righe}. Sei in {casa}").format(
            direzione=g.nome_direzione(direzione), colonne=self.griglia.colonne, righe=self.griglia.righe,
            casa=g.coordinata(self.colonna, self.riga)), suono="griglia_allargata")

    def compatta(self, solo_bordi=False):
        """Backspace toglie tutte le colonne e le righe senza oggetti, e gli oggetti si avvicinano;
        Ctrl+Backspace toglie solo quelle sui bordi. I cavi restano com'erano, e il cursore segue
        la sua casa: se la sua fila sparisce, va sulla prima rimasta dopo."""
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        if not self.griglia.quanti():
            self.dici(_("La griglia è vuota: niente da compattare"), suono="azione_impossibile")
            return
        colonne_prima, righe_prima = self.griglia.colonne, self.griglia.righe
        prima, casa_prima = self.istantanea(), (self.colonna, self.riga)
        colonne, righe = self.griglia.stringi(anche_in_mezzo=not solo_bordi)
        tolte = [plurale(colonne_prima - len(colonne), "{n} colonna", "{n} colonne")] if colonne_prima > len(colonne) else []
        if righe_prima > len(righe):
            tolte.append(plurale(righe_prima - len(righe), "{n} riga", "{n} righe"))
        if not tolte:
            self.dici(_("Nessuna fila vuota sui bordi") if solo_bordi else _("Nessuna colonna e nessuna riga vuota: la griglia è già compatta"),
                      suono="azione_impossibile")
            return
        self.colonna, self.riga = g.fila_dopo(colonne, self.colonna), g.fila_dopo(righe, self.riga)
        self._disponi()
        self.disegna()
        self.annota(_("bordi puliti") if solo_bordi else _("griglia compattata"), prima, casa_prima)
        inizio = _("Bordi puliti, via {tolte}: ora {colonne} per {righe}. {casa}") if solo_bordi else _("Griglia compattata, via {tolte}: ora {colonne} per {righe}. {casa}")
        casa, seguito = self.voce_del_cursore()
        self.dici(inizio.format(tolte=_(" e ").join(tolte), colonne=self.griglia.colonne, righe=self.griglia.righe, casa=casa),
                  suono="bordi_puliti" if solo_bordi else "griglia_compattata", seguito=seguito)

    # Selezione, dalla 1.13.0: voce 7 del piano preso da RackAccess

    def seleziona(self):
        """Ctrl+Spazio: seleziona l'oggetto della casa, o lo deseleziona, come RackAccess."""
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota, niente da selezionare"), suono="azione_impossibile")
            return
        si = not self.griglia.selezionato(oggetto)
        self.griglia.seleziona(oggetto, si)
        self.disegna()
        testo = (_("{nome} selezionato") if si else _("{nome} deselezionato")).format(nome=oggetto.detto)
        self.dici(testo + ". " + self._quanti_selezionati(), suono="oggetto_selezionato" if si else "oggetto_deselezionato")

    def _quanti_selezionati(self):
        quanti = len(self.griglia.selezione())
        return plurale(quanti, "{n} oggetto selezionato", "{n} oggetti selezionati") if quanti else _("Nessun oggetto selezionato")

    def di_la_selezione(self):
        """F7, fino alla 2.14.0 Ctrl+Shift+Spazio: quali oggetti sono selezionati, con la casa."""
        selezione = self.griglia.selezione()
        if not selezione:
            self.dici(_("Nessun oggetto selezionato"))
            return
        elenco = ", ".join(_("{nome} in {casa}").format(nome=o.detto, casa=g.coordinata(*self.griglia.dove(o))) for o in selezione)
        self.dici(self._quanti_selezionati() + ": " + elenco)

    def seleziona_tutti(self):
        """Ctrl+A, come in Rack."""
        if not self.griglia.quanti():
            self.dici(_("La griglia è vuota: niente da selezionare"), suono="azione_impossibile")
            return
        self._seleziona_solo(self.griglia.case.values())
        self.disegna()
        quanti = self.griglia.quanti()
        self.dici(_("Selezionato l'unico oggetto") if quanti == 1 else _("Selezionati {n} oggetti, tutti quelli della griglia").format(n=quanti),
                  suono="tutti_selezionati")

    def deseleziona_tutti(self):
        """Ctrl+Shift+A, come in Rack."""
        quanti = len(self.griglia.selezione())
        self.griglia.selezionati.clear()
        if not quanti:
            self.dici(_("Nessun oggetto era selezionato"))
            return
        self.disegna()
        self.dici(plurale(quanti, "Deselezionato {n} oggetto", "Deselezionati {n} oggetti"), suono="tutti_deselezionati")

    def _seleziona_solo(self, oggetti):
        self.griglia.selezionati.clear()
        for oggetto in oggetti:
            self.griglia.seleziona(oggetto)

    def _gruppo(self):
        """Gli oggetti selezionati, quando il cursore sta su uno di loro e sono almeno due: i comandi
        lavorano su tutti, come Rack col mouse, scelta di Gabriele. Col cursore su un oggetto non
        selezionato lavorano solo su quello, e allora qui None."""
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None or not self.griglia.selezionato(oggetto):
            return None
        selezione = self.griglia.selezione()
        return selezione if len(selezione) > 1 else None

    def _coi_cavi(self, cavi):
        return ", " + plurale(len(cavi), "con {n} cavo", "con {n} cavi") if cavi else ""

    def _togli_gruppo(self, gruppo):
        prima = self.istantanea()
        for oggetto in gruppo:
            self.griglia.togli(*self.griglia.dove(oggetto))
            if self.cavo_in_mano is not None and (self.cavo_in_mano.oggetto is oggetto or not self._cavo_in_mano_c_e()):
                self.cavo_in_mano = None
        if self.vivo is not None:
            for oggetto in gruppo:
                self.vivo.togli(oggetto, self.griglia)
        self.disegna()
        testo = _("Tolti {n} oggetti selezionati").format(n=len(gruppo))
        self.annota(testo, prima)
        self.dici(testo, suono="oggetto_tolto")

    def _incolla_gruppo(self):
        """Ctrl+V di un gruppo copiato: i gemelli con la loro disposizione, dalla casa del cursore
        in su e verso destra, coi cavi fra loro; poi sono loro la selezione, come in Rack."""
        prima, casa = self.istantanea(), g.coordinata(self.colonna, self.riga)
        try:
            posati, cavi, spinti, allargata = self.griglia.posa_gruppo(self.copiato, self.colonna, self.riga)
        except g.FuoriGriglia as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return
        self._da_un_altro_preset = False
        entranti, saltati = self._ricollega_la_copia(posati)
        cavi = cavi + entranti
        if self.vivo is not None:
            for oggetto in posati:
                self.vivo.aggiungi(oggetto, self.griglia)
            for cavo in cavi:
                self.vivo.collega(cavo)
        self._seleziona_solo(posati)
        self.disegna()
        testo = _("Incollati {n} oggetti a partire da {casa}").format(n=len(posati), casa=casa) + self._coi_cavi(cavi)
        self.annota(testo, prima)
        self.dici(testo + self._dopo_spinta(spinti, allargata) + self._testo_dei_saltati(saltati), suono="oggetto_posato")

    def _duplica_gruppo(self, originali, con_cavi):
        """Ctrl+D sulla selezione: le copie subito a destra del gruppo, con la sua disposizione e i
        cavi fra loro; con Ctrl+Shift+D anche i cavi che entrano da fuori. Il cursore va sulla
        copia del suo oggetto, e le copie diventano la selezione, come in Rack."""
        prima, casa_prima = self.istantanea(), (self.colonna, self.riga)
        sotto = self.griglia.oggetto(self.colonna, self.riga)
        case = [self.griglia.dove(o) for o in originali]
        colonna, riga = max(c for c, _r in case) + 1, min(r for _c, r in case)
        dentro = {id(o) for o in originali}
        entranti = [c for c in self.griglia.cavi if id(c.a) in dentro and id(c.da) not in dentro] if con_cavi else []
        try:
            posati, cavi, spinti, allargata = self.griglia.posa_gruppo(self.griglia.gruppo(originali), colonna, riga)
        except g.FuoriGriglia as problema:
            self.dici(str(problema), suono="azione_impossibile")
            return
        copia_di = {id(o): copia for o, copia in zip(originali, posati, strict=True)}
        for cavo in entranti:
            nuovo, _altri = self.griglia.collega(cavo.da, cavo.uscita, copia_di[id(cavo.a)], cavo.ingresso, colore=cavo.colore,
                                                 a_mano=cavo.a_mano)
            cavi.append(nuovo)
        if self.vivo is not None:
            for originale, copia in zip(originali, posati, strict=True):
                self.vivo.gemello(originale, copia, self.griglia)
            for cavo in cavi:
                self.vivo.collega(cavo)
        self._seleziona_solo(posati)
        self.colonna, self.riga = self.griglia.dove(copia_di[id(sotto)])
        self.disegna()
        testo = _("Duplicati {n} oggetti a partire da {casa}").format(n=len(posati), casa=g.coordinata(colonna, riga)) + self._coi_cavi(cavi)
        if con_cavi and not entranti:
            testo += ", " + _("nessun cavo in entrata")
        self.annota(testo, prima, casa_prima)
        self.dici(testo + self._dopo_spinta(spinti, allargata), suono="oggetto_duplicato_coi_cavi" if con_cavi else "oggetto_duplicato")

    def _comando_sul_gruppo(self, nome, gruppo, poi):
        """I comandi sul modulo per tutti i selezionati, in un passo solo di Ctrl+Z."""
        quanti = len(gruppo)
        if nome == "stacca":
            dentro = {id(o) for o in gruppo}
            cavi = [c for c in self.griglia.cavi if id(c.da) in dentro or id(c.a) in dentro]
            if not cavi:
                poi(_("I {n} oggetti selezionati non hanno cavi").format(n=quanti), "azione_impossibile")
                return
            prima = self.istantanea()
            for cavo in cavi:
                self.griglia.scollega(cavo)
                if self.vivo is not None:
                    self.vivo.scollega(cavo)
            self._lascia_il_cavo_tolto()
            self.disegna()
            testo = _("{cavi} da {n} oggetti").format(cavi=plurale(len(cavi), "Staccato {n} cavo", "Staccati {n} cavi"), n=quanti)
            self.annota(testo, prima)
            poi(testo, "cavi_staccati")
            return
        if nome == "spegni":
            # Come Rack: si spengono tutti, o si riaccendono tutti se erano già tutti spenti.
            spento = not all(o.spento for o in gruppo)
            prima = self.istantanea()
            for oggetto in gruppo:
                if oggetto.spento != spento:
                    oggetto.spento = spento
                    if self.vivo is not None:
                        self.vivo.spegni(oggetto, spento)
            self.disegna()
            testo = (_("Spenti {n} oggetti") if spento else _("Riaccesi {n} oggetti")).format(n=quanti)
            self.annota(testo, prima)
            poi(testo, "oggetto_spento" if spento else "oggetto_riacceso")
            return
        casuali = nome == "casuali"
        if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE or any(o.id is None for o in gruppo):
            poi(_("I valori casuali si danno solo con Rack in funzione") if casuali else _("Si inizializza solo con Rack in funzione"),
                "azione_impossibile")
            return
        prima, esiti = self.istantanea(), []

        def arrivato(oggetto, dati, problema):
            esiti.append((oggetto, dati, problema))
            if len(esiti) == quanti:
                self._gruppo_inizializzato(casuali, prima, esiti, poi)
        for oggetto in gruppo:
            self.vivo.inizializza(oggetto, lambda dati, problema, oggetto=oggetto: wx.CallAfter(arrivato, oggetto, dati, problema),
                                  casuali=casuali)
        # Inizializzando, Rack svuota le mappature dei mappatori: restano quelle della griglia.
        if any(mappature.e_mappatore(o) for o in gruppo):
            self.vivo.mappe(self.griglia)

    def _gruppo_inizializzato(self, casuali, prima, esiti, poi):
        if not self:
            return
        riusciti = [(o, dati) for o, dati, problema in esiti if problema is None and dati is not None]
        falliti = [(o, problema) for o, dati, problema in esiti if problema is not None or dati is None]
        if not riusciti:
            poi(_("Rack non ha cambiato i {n} oggetti selezionati: {problema}").format(n=len(esiti), problema=falliti[0][1]), "azione_impossibile")
            return
        for oggetto, dati in riusciti:
            storia.completa_dal_modulo(prima.stato(oggetto), oggetto, dati.get("prima"))
        if casuali:
            testo = plurale(len(riusciti), "Valori casuali a {n} oggetto", "Valori casuali a {n} oggetti")
        else:
            testo = plurale(len(riusciti), "Inizializzato {n} oggetto", "Inizializzati {n} oggetti")
        self.annota(testo, prima)
        for oggetto, problema in falliti:
            testo += ". " + _("Rack non ha cambiato {nome}: {problema}").format(nome=oggetto.detto, problema=problema)
        poi(testo, "valori_casuali" if casuali else "oggetto_inizializzato")

    # Comandi sul modulo

    def rinomina(self):
        """F2: dalla 1.19.0, voluto da Gabriele, un nome tuo per l'oggetto della casa, come Basso,
        detto prima del nome del modulo: "Basso, VCO". Vuoto, o uguale al nome del modulo, torna
        il nome del modulo. Il nome va nel preset e si annulla con Ctrl+Z; Rack non lo conosce."""
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota, niente da rinominare"), suono="azione_impossibile")
            return
        dialogo = wx.TextEntryDialog(self, _("Nome per questo {modulo}; vuoto lo chiama di nuovo {modulo}:").format(modulo=oggetto.nome),
                                     _("Rinomina {nome}").format(nome=oggetto.detto), oggetto.proprio)
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            nuovo = " ".join(dialogo.GetValue().split())
        finally:
            dialogo.Destroy()
        if nuovo.casefold() == oggetto.nome.casefold():
            nuovo = ""
        if nuovo == oggetto.proprio:
            self.dici(_("Il nome resta {nome}").format(nome=oggetto.detto))
            return
        prima = self.istantanea()
        vecchio = oggetto.detto
        oggetto.proprio = nuovo
        self.disegna()
        if nuovo:
            testo = _("{prima} ora si chiama {nome}").format(prima=vecchio, nome=nuovo)
        else:
            testo = _("{prima} si chiama di nuovo {nome}").format(prima=vecchio, nome=oggetto.nome)
        self.annota(testo, prima)
        self.dici(testo, suono="nome_dato" if nuovo else "nome_tolto")

    def comando_sul_modulo(self, nome, oggetto=None, poi=None):
        """I comandi sul modulo presi da Rack: "inizializza", con Ctrl+Shift+T; "casuali", con
        Ctrl+Alt+T; "spegni", con Ctrl+E, che spegne e riaccende; "stacca", con Ctrl+U, che stacca
        tutti i cavi. Senza oggetto vale quello della casa. poi(testo, suono) riceve l'esito: lo
        passa il Fronte, che poi si rilegge; senza, lo dice la griglia. Il suono è quello del
        comando, o suoni.NON_RIUSCITO se non è riuscito."""
        if poi is None:
            def poi(testo, suono):
                self.dici(testo, suono=suono)
        if oggetto is None:
            if self.sollevato is not None:
                poi(_("Prima posa {nome}").format(nome=self.sollevato.detto), "azione_impossibile")
                return
            oggetto = self.griglia.oggetto(self.colonna, self.riga)
            if oggetto is None:
                poi(_("Casa vuota"), "azione_impossibile")
                return
            # Dalla 1.13.0, col cursore su un oggetto selezionato, su tutta la selezione.
            gruppo = self._gruppo()
            if gruppo is not None:
                self._comando_sul_gruppo(nome, gruppo, poi)
                return
        if nome == "stacca":
            self._stacca_cavi(oggetto, poi)
            return
        if nome == "spegni":
            prima = self.istantanea()
            oggetto.spento = not oggetto.spento
            if self.vivo is not None:
                self.vivo.spegni(oggetto, oggetto.spento)
            self.disegna()
            testo = (_("{nome} spento") if oggetto.spento else _("{nome} riacceso")).format(nome=oggetto.detto)
            self.annota(testo, prima)
            poi(testo, "oggetto_spento" if oggetto.spento else "oggetto_riacceso")
            return
        casuali = nome == "casuali"
        if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE or oggetto.id is None:
            poi(_("I valori casuali si danno solo con Rack in funzione") if casuali else _("Si inizializza solo con Rack in funzione"),
                "azione_impossibile")
            return
        prima = self.istantanea()
        self.vivo.inizializza(oggetto, lambda dati, problema: wx.CallAfter(self._inizializzato, oggetto, casuali, prima, dati, problema, poi),
                              casuali=casuali)
        if mappature.e_mappatore(oggetto):
            self.vivo.mappe(self.griglia)

    def _inizializzato(self, oggetto, casuali, prima, dati, problema, poi):
        if not self:
            return
        if problema is not None or dati is None:
            poi(_("Rack non ha cambiato {nome}: {problema}").format(nome=oggetto.detto, problema=problema), "azione_impossibile")
            return
        # L'oggetto ricorda i valori e i dati cambiati: annullare li rimette come erano nel modulo di prima.
        storia.completa_dal_modulo(prima.stato(oggetto), oggetto, dati.get("prima"))
        testo = (_("{nome}, valori casuali") if casuali else _("{nome} inizializzato")).format(nome=oggetto.detto)
        self.annota(testo, prima)
        poi(testo, "valori_casuali" if casuali else "oggetto_inizializzato")

    def _stacca_cavi(self, oggetto, poi):
        cavi = [c for c in self.griglia.cavi if c.da is oggetto or c.a is oggetto]
        if not cavi:
            poi(_("{nome} non ha cavi").format(nome=oggetto.detto), "azione_impossibile")
            return
        prima = self.istantanea()
        for cavo in cavi:
            self.griglia.scollega(cavo)
            if self.vivo is not None:
                self.vivo.scollega(cavo)
        self._lascia_il_cavo_tolto()
        self.disegna()
        testo = _("{cavi} da {nome}").format(cavi=plurale(len(cavi), "Staccato {n} cavo", "Staccati {n} cavi"), nome=oggetto.detto)
        self.annota(testo, prima)
        poi(testo, "cavi_staccati")

    # Annulla e ripeti

    def istantanea(self):
        """La griglia com'è adesso, da dare ad annota dopo averla cambiata."""
        self._novita_espansori = []
        self._comincia_a_guardare()
        return storia.istantanea(self.griglia)

    def annota(self, nome, prima, casa_prima=None, chiave=None):
        """Mette nella cronologia l'azione appena fatta: prima è l'istantanea presa prima di
        farla, casa_prima la casa del cursore di allora, se il cursore si è mosso. Le azioni
        di seguito con la stessa chiave sono un passo solo."""
        casa = (self.colonna, self.riga)
        # Dalla 1.23.0 la regola dei colori: ogni azione può aver cambiato il numero di cavi di
        # un'uscita o di un ingresso, e i suoi cavi cambiano colore insieme, anche in Rack.
        for cavo in self.griglia.ricolora():
            if self.vivo is not None:
                self.vivo.colora(cavo)
        self._guarda_gli_espansori()
        self.cronologia.registra(nome, prima, casa_prima or casa, casa, chiave)

    def annulla(self, ripeti=False, tieni=None):
        """Rovescia l'ultima azione, o con ripeti l'ultima annullata, nella griglia e in Rack.
        tieni è l'oggetto della finestra aperta, che non può sparire dalla griglia.
        Restituisce il testo da dire e il suono: dalla 1.22.0 azione_annullata o azione_ripetuta,
        e suoni.NON_RIUSCITO se non si è potuto."""
        if self.sollevato is not None:
            return _("Prima posa {nome}").format(nome=self.sollevato.detto), "azione_impossibile"
        passo = self.cronologia.prossimo(ripeti)
        if passo is None:
            return (_("Niente da ripetere") if ripeti else _("Niente da annullare")), "azione_impossibile"
        if tieni is not None and passo.stato.stato(tieni) is None:
            testo = (_("Ripetere toglierebbe {nome} dalla griglia: fallo dalla griglia") if ripeti
                     else _("Annullare toglierebbe {nome} dalla griglia: fallo dalla griglia"))
            return testo.format(nome=tieni.detto), "azione_impossibile"
        self._comincia_a_guardare()
        passo = self.cronologia.ripeti(self.griglia) if ripeti else self.cronologia.annulla(self.griglia)
        storia.ripristina(self.griglia, passo.stato, self.vivo)
        self._guarda_gli_espansori()
        self.colonna, self.riga = passo.casa
        if self.cavo_in_mano is not None and (self.griglia.dove(self.cavo_in_mano.oggetto) is None or not self._cavo_in_mano_c_e()):
            self.cavo_in_mano = None
        self.disegna()
        return ((_("Ripetuto: {azione}") if ripeti else _("Annullato: {azione}")).format(azione=passo.nome.rstrip(".")),
                "azione_ripetuta" if ripeti else "azione_annullata")

    def annulla_da_tastiera(self, ripeti=False):
        """Ctrl+Z, e con ripeti Ctrl+Y e Ctrl+Shift+Z: dopo l'azione, la casa del cursore."""
        testo, suono = self.annulla(ripeti)
        if suono != suoni.NON_RIUSCITO:
            casa, seguito = self.voce_del_cursore()
            self.dici(f"{testo}. {casa}", suono=suono, seguito=seguito)
            return
        self.dici(testo, suono=suono)

    # Porte e cavi

    def _testo_porte(self, oggetto, tipo):
        nomi = [testi_cavi.nome_porta(self.nomi, oggetto, tipo, indice) for indice, _nome in testi_cavi.prese(oggetto, tipo)]
        if tipo == "ingressi":
            return _("Ingressi: {elenco}.").format(elenco=", ".join(nomi)) if nomi else _("Nessun ingresso.")
        return _("Uscite: {elenco}.").format(elenco=", ".join(nomi)) if nomi else _("Nessuna uscita.")

    def porte(self, tipo):
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
            return
        self.dici(self._testo_porte(oggetto, tipo))

    def cavi(self, tipo):
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
            return
        self.dici(testi_cavi.frase_dei_cavi(self.griglia, self.nomi, oggetto, tipo))

    def _capo_in_mano(self):
        mano = self.cavo_in_mano
        return testi_cavi.capo(self.griglia, self.nomi, mano.oggetto, mano.tipo, mano.indice)

    def _lascia_il_cavo_tolto(self):
        """Tolti dei cavi: se fra loro c'era quello di cui si ha il capo in mano, la mano si svuota."""
        if self.cavo_in_mano is not None and not self._cavo_in_mano_c_e():
            self.cavo_in_mano = None

    def _cavo_in_mano_c_e(self):
        """Il cavo del capo da spostare è ancora nella griglia; per un cavo nuovo, sempre vero."""
        mano = self.cavo_in_mano
        return mano.modo != "sposta" or any(c is mano.cavo for c in self.griglia.cavi)

    def _voci_porte(self, oggetto, tipo):
        """Le porte per i pop-up, con In e Out davanti: si sa sempre di che tipo è la porta."""
        verso = _("In") if tipo == "ingressi" else _("Out")
        return [(f"{verso} {testi_cavi.nome_porta(self.nomi, oggetto, tipo, indice)}, {testi_cavi.stato_porta(self.griglia, self.nomi, oggetto, tipo, indice)}",
                 (tipo, indice)) for indice, _nome in testi_cavi.prese(oggetto, tipo)]

    def _oggetto_per_i_cavi(self):
        """L'oggetto sotto il cursore, o None, detto il perché."""
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return None
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
        return oggetto

    def prendi_cavo(self):
        """Ctrl+Invio: si sceglie la porta di partenza, e il cavo va in mano. Dalla 1.14.0, voce 8
        del piano preso da RackAccess: sotto ogni porta ci sono i suoi cavi e Cavo nuovo in un
        colore, e sotto ogni cavo le scelte sul cavo. Invio sulla porta prende un cavo nuovo,
        Invio sul cavo ne prende il capo da spostare."""
        oggetto = self._oggetto_per_i_cavi()
        if oggetto is None:
            return
        if not oggetto.ingressi and not oggetto.uscite:
            self.dici(_("{nome} non ha porte").format(nome=oggetto.detto), suono="azione_impossibile")
            return
        # Con un cavo già in mano si ricomincia: quello vecchio si lascia, e la barra di stato lo sa.
        self.cavo_in_mano = None
        self.aggiorna_stato()
        scelta = testi_cavi.scegli(self, _("Porta di partenza, {casa} {nome}").format(casa=g.coordinata(self.colonna, self.riga), nome=oggetto.detto),
                                   [(_("Uscite"), self._voci_di_partenza(oggetto, "uscite")), (_("Ingressi"), self._voci_di_partenza(oggetto, "ingressi"))],
                                   azione=self._azione_di_partenza)
        self.area.SetFocus()
        self.metti_cursore()
        if scelta is None:
            return
        self._scelta_di_partenza(oggetto, scelta)

    def _cavi_della_porta(self, oggetto, tipo, indice):
        if tipo == "uscite":
            return [c for c in self.griglia.cavi_out(oggetto) if c.uscita == indice]
        return self.griglia.cavi_nell_ingresso(oggetto, indice)

    def _voci_di_partenza(self, oggetto, tipo):
        """Le porte per Ctrl+Invio, ognuna con le sue scelte sotto: prima i suoi cavi, ognuno con le
        scelte sul cavo, poi Cavo nuovo in un colore e, se i cavi sono più d'uno, il colore di tutti."""
        voci = []
        for testo, (_tipo, indice) in self._voci_porte(oggetto, tipo):
            cavi = self._cavi_della_porta(oggetto, tipo, indice)
            figli = []
            for cavo in cavi:
                if tipo == "uscite":
                    testo_cavo = _("Verso {capo}, {colore}").format(capo=testi_cavi.capo(self.griglia, self.nomi, cavo.a, "ingressi", cavo.ingresso),
                                                                   colore=testi_cavi.colore(cavo))
                else:
                    testo_cavo = _("Da {capo}, {colore}").format(capo=testi_cavi.capo(self.griglia, self.nomi, cavo.da, "uscite", cavo.uscita),
                                                                colore=testi_cavi.colore(cavo))
                sposta = ("sposta", cavo, tipo, indice)
                figli.append((testo_cavo, sposta, [
                    (_("Sposta questo capo"), sposta),
                    (_("Copia il cavo"), ("copia", cavo)),
                    (_("Colore..."), ("colore", [cavo])),
                    (_("Vai all'altro capo"), ("vai", cavo, tipo)),
                    (_("Togli il cavo"), ("togli", cavo)),
                ]))
            figli.append((_("Cavo nuovo in un colore..."), ("colore_nuovo", tipo, indice)))
            if len(cavi) > 1:
                figli.append((_("Colore di tutti i {n} cavi...").format(n=len(cavi)), ("colore", cavi)))
            voci.append((testo, (tipo, indice), figli))
        return voci

    def _azione_di_partenza(self, dialogo, dato):
        """Per le voci dei colori, la tavolozza sopra l'albero; Esc torna all'albero."""
        if dato[0] not in ("colore", "colore_nuovo"):
            return dato
        cavi = dato[1] if dato[0] == "colore" else []
        colore = testi_cavi.scegli_colore(dialogo, dialogo.albero, cavi)
        if colore is None:
            return None
        if dato[0] == "colore_nuovo":
            return ("nuovo", dato[1], dato[2], colore)
        return ("colora", cavi, colore)

    def _scelta_di_partenza(self, oggetto, scelta):
        modo = scelta[0]
        if modo in ("uscite", "ingressi"):
            self._metti_in_mano(Mano(oggetto, modo, scelta[1]))
        elif modo == "nuovo":
            self._metti_in_mano(Mano(oggetto, scelta[1], scelta[2], colore=scelta[3], a_mano=True))
        elif modo == "copia":
            cavo = scelta[1]
            self._metti_in_mano(Mano(cavo.da, "uscite", cavo.uscita, modo="copia", cavo=cavo, colore=cavo.colore, a_mano=cavo.a_mano))
        elif modo == "sposta":
            _modo, cavo, tipo, indice = scelta
            self._metti_in_mano(Mano(oggetto, tipo, indice, modo="sposta", cavo=cavo, colore=cavo.colore))
        elif modo == "colora":
            self.dici(self.colora_cavi(scelta[1], scelta[2]))
        elif modo == "togli":
            self.dici(self.scollega(scelta[1]))
        elif modo == "vai":
            self._vai_all_altro_capo(scelta[1], scelta[2])

    def _metti_in_mano(self, mano):
        self.cavo_in_mano = mano
        self.aggiorna_stato()
        arrivo = _("Ctrl+Shift+V o Shift+Invio sull'oggetto d'arrivo.") if mano.modo == "sposta" else _("Shift+Invio sull'oggetto d'arrivo.")
        # Il capo di un cavo che c'era si stacca: suona come un cavo tolto.
        self.dici(self._testo_della_mano() + " " + arrivo, suono="cavo_tolto" if mano.modo == "sposta" else "capo_in_mano")

    def _testo_della_mano(self):
        """Il cavo in mano, a parole: lo dicono i comandi che lo prendono e F4."""
        mano, capo = self.cavo_in_mano, self._capo_in_mano()
        if mano.modo == "sposta":
            altro = (testi_cavi.capo(self.griglia, self.nomi, mano.cavo.da, "uscite", mano.cavo.uscita) if mano.tipo == "ingressi"
                     else testi_cavi.capo(self.griglia, self.nomi, mano.cavo.a, "ingressi", mano.cavo.ingresso))
            return _("Capo in mano: {capo}. L'altro capo resta in {altro}.").format(capo=capo, altro=altro)
        if mano.modo == "copia":
            return _("Copia del cavo {colore} in mano. Da {capo}.").format(colore=colori.detto(mano.colore, mano.a_mano), capo=capo)
        if mano.colore is not None:
            return _("Cavo {colore} in mano. Da {capo}.").format(colore=colori.detto(mano.colore, mano.a_mano), capo=capo)
        return _("Cavo in mano. Da {capo}.").format(capo=capo)

    # Taglia e incolla dei cavi, dalla 2.15.0, issue 18: i metodi senza trattino basso davanti li chiama
    # anche la finestra dell'oggetto, dal Fronte e dal Retro. Il capo in mano è uno solo, e sta qui.

    def capi_dell_oggetto(self, oggetto):
        """I rami per scegliere uno dei cavi dell'oggetto, dal capo che sta su di lui: il dato di ogni voce
        è (cavo, tipo, indice della porta). Un cavo che l'oggetto manda a sé stesso ha due voci."""
        entrata = [(testi_cavi.testo_entrata(self.griglia, self.nomi, c), (c, "ingressi", c.ingresso)) for c in self.griglia.cavi_in(oggetto)]
        uscita = [(testi_cavi.testo_uscita(self.griglia, self.nomi, c), (c, "uscite", c.uscita)) for c in self.griglia.cavi_out(oggetto)]
        return [(_("In entrata"), entrata), (_("In uscita"), uscita)] if entrata or uscita else []

    def prendi_il_capo(self, oggetto, cavo, tipo, indice):
        """Prende in mano il capo del cavo che sta su quella porta. Il cavo resta collegato finché il capo
        non si posa altrove. Restituisce il testo da dire."""
        self.cavo_in_mano = Mano(oggetto, tipo, indice, modo="sposta", cavo=cavo, colore=cavo.colore)
        self.aggiorna_stato()
        return self._testo_della_mano()

    def taglia_cavo(self):
        """Ctrl+Shift+X: i cavi dell'oggetto, e Invio prende in mano il capo che sta su di lui. Esc, o
        nessun cavo, lascia in mano quello che c'era."""
        oggetto = self._oggetto_per_i_cavi()
        if oggetto is None:
            return
        rami = self.capi_dell_oggetto(oggetto)
        if not rami:
            self.dici(_("{nome} non ha cavi").format(nome=oggetto.detto), suono="azione_impossibile")
            return
        scelta = testi_cavi.scegli(self, self.titolo_del_taglio(oggetto), rami)
        self.area.SetFocus()
        self.metti_cursore()
        if scelta is None:
            return
        cavo, tipo, indice = scelta
        self._metti_in_mano(Mano(oggetto, tipo, indice, modo="sposta", cavo=cavo, colore=cavo.colore))

    def titolo_del_taglio(self, oggetto):
        return _("Taglia un cavo di {casa} {nome}").format(casa=g.coordinata(*self.griglia.dove(oggetto)), nome=oggetto.detto)

    def problema_della_mano(self):
        """None se in mano c'è un cavo da posare; altrimenti il testo che dice perché no, e un cavo che non
        c'è più si lascia."""
        if self.cavo_in_mano is None:
            return _("Nessun cavo in mano: prendilo con Ctrl+Invio, o taglialo con Ctrl+Shift+X")
        if not self._cavo_in_mano_c_e():
            self.cavo_in_mano = None
            self.aggiorna_stato()
            return _("Il cavo non c'è più")
        return None

    def tipo_d_arrivo(self):
        """Su che porte può andare il cavo in mano: un cavo nuovo dall'altra parte, il capo spostato, dalla
        1.14.0, su una porta come la sua."""
        mano = self.cavo_in_mano
        if mano.modo == "sposta":
            return mano.tipo
        return "ingressi" if mano.tipo == "uscite" else "uscite"

    def porte_d_arrivo(self, oggetto):
        """(titolo, rami) per scegliere la porta dell'oggetto dove posare il cavo in mano: tutte quelle del
        tipo giusto, anche occupate, ognuna coi cavi che ha. Senza porte adatte i rami sono vuoti."""
        tipo = self.tipo_d_arrivo()
        voci = self._voci_porte(oggetto, tipo)
        titolo = (_("Sposta {capo} a {casa} {nome}") if self.cavo_in_mano.modo == "sposta" else _("Collega {capo} a {casa} {nome}")).format(
            capo=self._capo_in_mano(), casa=g.coordinata(*self.griglia.dove(oggetto)), nome=oggetto.detto)
        return titolo, ([(_("Ingressi") if tipo == "ingressi" else _("Uscite"), voci)] if voci else [])

    def testo_senza_porte(self, oggetto):
        return (_("{nome} non ha ingressi") if self.tipo_d_arrivo() == "ingressi" else _("{nome} non ha uscite")).format(nome=oggetto.detto)

    def _vai_all_altro_capo(self, cavo, tipo):
        """Il cursore va nella casa dell'oggetto all'altro capo del cavo."""
        if not any(c is cavo for c in self.griglia.cavi):
            self.dici(_("Il cavo non c'è più"), suono="azione_impossibile")
            return
        altro, tipo_altro, indice = (cavo.a, "ingressi", cavo.ingresso) if tipo == "uscite" else (cavo.da, "uscite", cavo.uscita)
        self.colonna, self.riga = self.griglia.dove(altro)
        self.metti_cursore()
        verso = _("In") if tipo_altro == "ingressi" else _("Out")
        self.dici(self.voce_del_cursore()[0] + ". " + _("Altro capo: {verso} {porta}").format(
            verso=verso, porta=testi_cavi.nome_porta(self.nomi, altro, tipo_altro, indice)))

    def lascia_cavo(self):
        if self.cavo_in_mano is None:
            self.dici(_("Nessun cavo in mano"), suono="azione_impossibile")
            return
        capo, modo = self._capo_in_mano(), self.cavo_in_mano.modo
        self.cavo_in_mano = None
        self.aggiorna_stato()
        if modo == "sposta":
            self.dici(_("Il capo resta dov'era: {capo}.").format(capo=capo), suono="capo_lasciato")
        else:
            self.dici(_("Lasciato il cavo. Da {capo}.").format(capo=capo), suono="capo_lasciato")

    def collega_cavo(self):
        """Shift+Invio, e dalla 2.15.0 Ctrl+Shift+V: si sceglie la porta d'arrivo fra quelle compatibili, e
        il cavo si collega, o ci va il capo tagliato."""
        problema = self.problema_della_mano()
        if problema is not None:
            self.dici(problema, suono="azione_impossibile")
            return
        oggetto = self._oggetto_per_i_cavi()
        if oggetto is None:
            return
        titolo, rami = self.porte_d_arrivo(oggetto)
        if not rami:
            self.dici(self.testo_senza_porte(oggetto), suono="azione_impossibile")
            return
        scelta = testi_cavi.scegli(self, titolo, rami)
        self.area.SetFocus()
        self.metti_cursore()
        if scelta is None:
            return
        testo, suono = self.posa_in_mano(oggetto, scelta[1])
        self.dici(testo, suono=suono)

    def posa_in_mano(self, oggetto, indice):
        """Posa il cavo in mano sulla porta dell'oggetto, che è del tipo giusto: lo collega, o ci sposta il
        capo. Restituisce (testo, suono)."""
        mano = self.cavo_in_mano
        if mano.modo == "sposta":
            return self._posa_il_capo(mano, oggetto, indice)
        partenza, indice_partenza = mano.oggetto, mano.indice
        if self.tipo_d_arrivo() == "ingressi":
            da, uscita, a, ingresso = partenza, indice_partenza, oggetto, indice
        else:
            da, uscita, a, ingresso = oggetto, indice, partenza, indice_partenza
        if self.griglia.dove(partenza) is None:
            self.cavo_in_mano = None
            self.aggiorna_stato()
            return _("{nome} non è più nella griglia").format(nome=partenza.detto), "azione_impossibile"
        esistente = self.griglia.cavo_fra(da, uscita, a, ingresso)
        if esistente is not None:
            self.cavo_in_mano = None
            self.aggiorna_stato()
            return _("Già collegati. {cavo}").format(cavo=testi_cavi.frase_cavo(self.griglia, self.nomi, esistente)), "cavo_gia_presente"
        prima = self.istantanea()
        cavo, altri = self.griglia.collega(da, uscita, a, ingresso, colore=mano.colore, a_mano=mano.a_mano)
        if self.vivo is not None:
            self.vivo.collega(cavo)
        self.cavo_in_mano = None
        self.disegna()
        frase = testi_cavi.frase_cavo(self.griglia, self.nomi, cavo)
        if mano.modo == "copia":
            self.annota(_("cavo copiato. {cavo}").format(cavo=frase), prima)
            testo = _("Copiato. {cavo}").format(cavo=frase)
        else:
            self.annota(_("cavo collegato. {cavo}").format(cavo=frase), prima)
            testo = _("Collegato. {cavo}").format(cavo=frase)
        # Dalla 2.5.0 gli altri cavi dell'ingresso restano: si dice quanti sono, con un suono suo.
        if altri:
            testo += " " + testi_cavi.frase_quanti(self.griglia, self.nomi, cavo)
        return testo, "cavo_aggiunto" if altri else "cavo_collegato"

    def _posa_il_capo(self, mano, arrivo, indice):
        """Con un capo da spostare: il cavo si rifà col capo nella porta scelta, col suo
        colore. Dalla 2.5.0, se l'ingresso aveva altri cavi, restano, e si dice quanti sono. Restituisce
        (testo, suono)."""
        cavo = mano.cavo
        if mano.tipo == "ingressi":
            da, uscita, a, ingresso = cavo.da, cavo.uscita, arrivo, indice
        else:
            da, uscita, a, ingresso = arrivo, indice, cavo.a, cavo.ingresso
        if arrivo is mano.oggetto and indice == mano.indice:
            self.cavo_in_mano = None
            self.aggiorna_stato()
            return _("Il capo è già lì. {cavo}").format(cavo=testi_cavi.frase_cavo(self.griglia, self.nomi, cavo)), "cavo_gia_presente"
        if self.griglia.dove(cavo.da) is None or self.griglia.dove(cavo.a) is None:
            self.cavo_in_mano = None
            self.aggiorna_stato()
            return _("Il cavo non c'è più"), "azione_impossibile"
        esistente = self.griglia.cavo_fra(da, uscita, a, ingresso)
        if esistente is not None:
            self.cavo_in_mano = None
            self.aggiorna_stato()
            return _("Già collegati. {cavo}").format(cavo=testi_cavi.frase_cavo(self.griglia, self.nomi, esistente)), "cavo_gia_presente"
        prima = self.istantanea()
        nuovo, altri = self.griglia.sposta_capo(cavo, da, uscita, a, ingresso)
        if self.vivo is not None:
            self.vivo.scollega(cavo)
            self.vivo.collega(nuovo)
        self.cavo_in_mano = None
        self.disegna()
        frase = testi_cavi.frase_cavo(self.griglia, self.nomi, nuovo)
        self.annota(_("capo spostato. {cavo}").format(cavo=frase), prima)
        testo = _("Spostato. {cavo}").format(cavo=frase)
        # Spostando l'altro capo, quello dell'uscita, l'ingresso resta lo stesso: non si è aggiunto niente.
        aggiunto = bool(altri) and mano.tipo == "ingressi"
        if aggiunto:
            testo += " " + testi_cavi.frase_quanti(self.griglia, self.nomi, nuovo)
        return testo, "cavo_aggiunto" if aggiunto else "capo_spostato"

    def scollega(self, cavo):
        """Toglie il cavo dalla griglia e da Rack, e restituisce il testo da dire. Il suono
        parte qui, perché lo chiama anche il Retro della finestra dell'oggetto."""
        frase = testi_cavi.frase_cavo(self.griglia, self.nomi, cavo)
        prima = self.istantanea()
        if not self.griglia.scollega(cavo):
            suoni.suona("azione_impossibile")
            return _("Il cavo non c'è più")
        self.annota(_("cavo tolto. {cavo}").format(cavo=frase), prima)
        testo = _("Tolto il cavo. {cavo}").format(cavo=frase)
        suoni.suona("cavo_tolto")
        if self.vivo is not None:
            self.vivo.scollega(cavo)
        self._lascia_il_cavo_tolto()
        self.disegna()
        return testo

    def colora_cavi(self, cavi, colore):
        """Dà il colore ai cavi, nella griglia e in Rack, e restituisce il testo da dire. Il suono
        parte qui, come in scollega, perché lo chiama anche il Retro della finestra dell'oggetto.
        Dalla 1.23.0 il colore scelto resta, e la regola non lo tocca più; con testi_cavi.REGOLA i
        cavi tornano alla regola, col colore che gli darebbe."""
        prima = self.istantanea()
        regola = colore == testi_cavi.REGOLA
        detto = _("secondo la regola") if regola else colori.detto(colore, a_mano=True)
        if len(cavi) == 1:
            da = testi_cavi.capo(self.griglia, self.nomi, cavi[0].da, "uscite", cavi[0].uscita)
            nome = _("colore {colore} al cavo da {da}").format(colore=detto, da=da)
        else:
            nome = _("colore {colore} a {n} cavi").format(colore=detto, n=len(cavi))
        for cavo in cavi:
            cavo.a_mano = not regola
            nuovo = self.griglia.colore_della_regola(cavo) if regola else colore
            if cavo.colore != nuovo:
                cavo.colore = nuovo
                if self.vivo is not None:
                    self.vivo.colora(cavo)
        self.annota(nome, prima)
        suoni.suona("colore_cambiato")
        if regola:
            if len(cavi) == 1:
                return _("Cavo {colore}, secondo la regola").format(colore=colori.nome(cavi[0].colore))
            return _("{n} cavi secondo la regola").format(n=len(cavi))
        if len(cavi) == 1:
            return _("Cavo {colore}").format(colore=detto)
        return _("{n} cavi, colore {colore}").format(n=len(cavi), colore=detto)

    def elenco_delle_mappature(self):
        """Ctrl+M nella griglia, dalla 2.17.0, issue 20: quale controllo muove che cosa. Un ramo per mappatore, e
        uno per i moduli con le celle collegate. Invio porta al parametro, nel Fronte del suo oggetto; il tasto
        Applicazioni apre il menu, per togliere la mappatura o andare al mappatore."""
        rami = mappature.elenco(self.griglia, self.cache, self.nomi)
        if not rami:
            self.dici(_("Nessuna mappatura nella griglia. Ctrl+M su un parametro, nel Fronte di un oggetto, ne fa una"), suono="azione_impossibile")
            return
        vai = testi_cavi.scegli(self, _("Mappature della griglia"), rami, menu=self._menu_nelle_mappature, azione=self._azione_nelle_mappature)
        self.area.SetFocus()
        if vai is None:
            self.metti_cursore()
            return
        oggetto, parametro = vai
        self.colonna, self.riga = self.griglia.dove(oggetto)
        self.metti_cursore()
        self.informazioni_oggetto(oggetto, parametro)

    def _azione_nelle_mappature(self, _dialogo, dato):
        """Invio su una mappatura porta al parametro, su una cella al suo modulo. Una appena tolta no."""
        cosa, valore = dato
        if cosa == "cella":
            return valore, None
        return (valore.bersaglio, valore.parametro) if valore in self.griglia.mappe else None

    def _menu_nelle_mappature(self, dialogo, dato):
        cosa, valore = dato
        if cosa == "cella" or valore not in self.griglia.mappe:
            return None
        menu, scelte = wx.Menu(), {}
        for testo, scelta in ((_("Vai al parametro"), "parametro"), (_("Vai a {nome}").format(nome=mappature.nome_oggetto(self.griglia, valore.mappatore)), "mappatore"),
                              (_("Togli la mappatura"), "togli")):
            scelte[menu.Append(wx.ID_ANY, testo).GetId()] = scelta
        scelta = scelte.get(dialogo.albero.GetPopupMenuSelectionFromUser(menu))
        menu.Destroy()
        if scelta == "parametro":
            return "scegli"
        if scelta == "mappatore":
            dialogo.scelto = ((valore.mappatore, None),)
            dialogo.EndModal(wx.ID_OK)
        elif scelta == "togli":
            tolta = dialogo.albero.GetItemText(dialogo.albero.GetSelection())
            testo, suono = self.smappa(valore)
            self.dici(testo, suono=suono)
            self._riscrivi_le_mappature(dialogo.albero)
            return _("Tolta: {mappa}").format(mappa=tolta)
        return None

    def _riscrivi_le_mappature(self, albero):
        """Tolta una mappatura, un CC che muoveva due controlli può muoverne uno: le altre righe si rifanno."""
        testi = {id(dato[1]): testo for _titolo, voci in mappature.elenco(self.griglia, self.cache, self.nomi) for testo, dato in voci if dato[0] == "mappa"}
        ramo, giro = albero.GetFirstChild(albero.GetRootItem())
        while ramo.IsOk():
            voce, altro = albero.GetFirstChild(ramo)
            while voce.IsOk():
                cosa, valore = albero.GetItemData(voce)[0]
                if cosa == "mappa" and id(valore) in testi:
                    albero.SetItemText(voce, testi[id(valore)])
                voce, altro = albero.GetNextChild(ramo, altro)
            ramo, giro = albero.GetNextChild(albero.GetRootItem(), giro)

    def elenco_dei_cavi(self):
        """Ctrl+J, dalla 1.23.0, voluto da Gabriele il 14 dicembre 2026: tutti i cavi della
        griglia, in ordine di casa d'uscita, come "D2 LFO/Sine, nero F3 VCO/FM". Sotto ogni cavo
        Secondo la regola e i colori, con quello in uso segnato: Invio lo dà al cavo, e l'elenco
        resta aperto per cambiarne altri; Esc lo chiude."""
        if not self.griglia.cavi:
            self.dici(_("Nessun cavo nella griglia"), suono="azione_impossibile")
            return

        def ordine(cavo):
            (colonna_da, riga_da), (colonna_a, riga_a) = self.griglia.dove(cavo.da), self.griglia.dove(cavo.a)
            return riga_da, colonna_da, cavo.uscita, riga_a, colonna_a, cavo.ingresso
        voci = [(self._testo_nell_elenco(c), ("cavo", c), self._colori_nell_elenco(c)) for c in sorted(self.griglia.cavi, key=ordine)]
        testi_cavi.scegli(self, _("Cavi della griglia"), [(_("Cavi"), voci)], azione=self._azione_nell_elenco)
        self.area.SetFocus()
        self.metti_cursore()

    def _testo_nell_elenco(self, cavo):
        def capo(oggetto, tipo, indice):
            return f"{g.coordinata(*self.griglia.dove(oggetto))} {oggetto.detto}/{testi_cavi.nome_porta(self.nomi, oggetto, tipo, indice)}"
        return _("{da}, {colore} {a}").format(da=capo(cavo.da, "uscite", cavo.uscita), colore=colori.detto(cavo.colore, cavo.a_mano),
                                              a=capo(cavo.a, "ingressi", cavo.ingresso))

    def _colori_nell_elenco(self, cavo):
        """I figli di un cavo in Ctrl+J: Secondo la regola, col colore che gli darebbe, e i colori,
        in minuscolo; quello in uso come lo dice il cavo, TUTTO MAIUSCOLO se scelto a mano."""
        regola = _("Secondo la regola: {colore}").format(colore=colori.nome(self.griglia.colore_della_regola(cavo)))
        voci = [(regola if cavo.a_mano else _("{voce}, attiva").format(voce=regola), ("colore", cavo, testi_cavi.REGOLA))]
        in_uso = colori.normale(cavo.colore)
        for (esadecimale, _nome), nome in zip(colori.TAVOLOZZA, colori.nomi(), strict=True):
            if esadecimale == in_uso:
                nome = _("{colore}, in uso").format(colore=colori.detto(esadecimale, cavo.a_mano))
            voci.append((nome, ("colore", cavo, esadecimale)))
        return voci

    def _azione_nell_elenco(self, dialogo, dato):
        """Invio in Ctrl+J: su un cavo apre o chiude i suoi colori; su un colore lo dà al cavo, e
        rinfresca il cavo e i suoi colori. L'elenco resta aperto."""
        albero = dialogo.albero
        voce = albero.GetSelection()
        if dato[0] == "cavo":
            if albero.IsExpanded(voce):
                albero.Collapse(voce)
            else:
                albero.Expand(voce)
            return
        _tipo, cavo, colore = dato
        if not any(c is cavo for c in self.griglia.cavi):
            self.dici(_("Il cavo non c'è più"), suono="azione_impossibile")
            return
        self.dici(self.colora_cavi([cavo], colore))
        padre = albero.GetItemParent(voce)
        albero.SetItemText(padre, self._testo_nell_elenco(cavo))
        figlio, biscotto = albero.GetFirstChild(padre)
        for testo, _dato in self._colori_nell_elenco(cavo):
            if not figlio.IsOk():
                break
            albero.SetItemText(figlio, testo)
            figlio, biscotto = albero.GetNextChild(padre, biscotto)
        return

    def mappatore_da_posare(self):
        """Dalla 2.17.0, issue 20: un MIDI Map nuovo, non ancora nella griglia, per mappare un controllo quando
        non c'è nessun mappatore; None se la cache dei nomi non lo conosce."""
        descrizione = cache_nomi.cerca_modello(self.cache, *mappature.MIDI_MAP)
        if descrizione is None:
            return None
        return g.Oggetto(*mappature.MIDI_MAP, descrizione["nome"], ingressi=descrizione["ingressi"], uscite=descrizione["uscite"])

    def _posa_nella_prima_casa_vuota(self, oggetto):
        """Leggendo la griglia dalla riga 1, da sinistra; se è piena, in una colonna nuova a destra, che non
        sposta nessuno. Restituisce il testo da dire. FuoriGriglia se non ci sta."""
        casa = next(((c, r) for r in range(self.griglia.righe) for c in range(self.griglia.colonne) if self.griglia.oggetto(c, r) is None), None)
        allargata = casa is None
        if allargata:
            self.griglia.allarga(g.DESTRA)
            casa = self.griglia.colonne - 1, 0
        self.griglia.metti(*casa, oggetto)
        if self.vivo is not None:
            self.vivo.aggiungi(oggetto, self.griglia)
        return _("{nome} posato in {casa}").format(nome=oggetto.detto, casa=g.coordinata(*casa)) + self._dopo_spinta([], allargata)

    def mappa_controllo(self, mappatore, cc, bersaglio, parametro, al_posto=None, **altro):
        """Dalla 1.15.0: mappa il parametro col CC nel mappatore, nella griglia e in Rack, e lo
        annota. Restituisce (testo, suono): lo chiama il Fronte, che lo dice. Dalla 1.16.0 altro
        sono nota, canale e impostazioni, per i mappatori di stoermelder. Dalla 2.17.0 un mappatore che non
        è ancora nella griglia ci va adesso, nello stesso passo di Ctrl+Z."""
        prima, posato = self.istantanea(), ""
        if self.griglia.dove(mappatore) is None:
            try:
                posato = " " + self._posa_nella_prima_casa_vuota(mappatore) + "."
            except g.FuoriGriglia as problema:
                return str(problema), "azione_impossibile"
            self.disegna()
        try:
            nuova, tolta = self.griglia.mappa(mappatore, cc, bersaglio, parametro, al_posto, massimo=mappature.massimo(mappatore), **altro)
        except ValueError as problema:
            return str(problema), "azione_impossibile"
        if self.vivo is not None:
            self.vivo.mappe(self.griglia)
        descritta = mappature.testo_mappa(self.griglia, self.cache, self.nomi, nuova)
        self.annota(_("mappatura. {mappa}").format(mappa=descritta), prima)
        testo = _("Mappato. {mappa}.").format(mappa=descritta)
        # µMAP non ha niente che lo dica: lui si nomina sempre.
        if len(mappature.mappatori_della_griglia(self.griglia)) > 1 or not mappature.testo_ingresso(nuova):
            testo += " " + _("Con {mappatore}.").format(mappatore=mappature.nome_oggetto(self.griglia, mappatore))
        vecchia = al_posto if al_posto is not None else tolta
        if vecchia is not None and vecchia != nuova:
            if (vecchia.bersaglio, vecchia.parametro, vecchia.mappatore) == (bersaglio, parametro, mappatore):
                di_prima = mappature.testo_ingresso(vecchia)
            else:
                di_prima = mappature.testo_mappa(self.griglia, self.cache, self.nomi, vecchia)
                if vecchia.mappatore is not mappatore:
                    di_prima += ", " + _("con {mappatore}").format(mappatore=mappature.nome_oggetto(self.griglia, vecchia.mappatore))
            testo += " " + _("Prima: {prima}.").format(prima=di_prima)
        return testo + posato, "controllo_mappato"

    def smappa(self, mappa):
        """Dalla 1.15.0: toglie la mappatura, nella griglia e in Rack, e lo annota. Restituisce
        (testo, suono)."""
        descritta = mappature.testo_mappa(self.griglia, self.cache, self.nomi, mappa)
        prima = self.istantanea()
        if not self.griglia.smappa(mappa):
            return _("La mappatura non c'è più"), "azione_impossibile"
        if self.vivo is not None:
            self.vivo.mappe(self.griglia)
        self.annota(_("mappatura tolta. {mappa}").format(mappa=descritta), prima)
        return _("Mappatura tolta. {mappa}.").format(mappa=descritta), "mappatura_tolta"

    def imposta_mappa(self, vecchia, nuova, descrizione):
        """Dalla 1.16.0: un'impostazione dello slot, come il modo del CC di MIDI-CAT o il canale
        di CV-MAP. La mappatura nuova prende il posto della vecchia, nella griglia e in Rack, e lo
        si annota. Restituisce (testo, suono): il testo è descrizione."""
        if vecchia not in self.griglia.mappe:
            return _("La mappatura non c'è più"), "azione_impossibile"
        prima = self.istantanea()
        self.griglia.mappa(nuova.mappatore, nuova.cc, nuova.bersaglio, nuova.parametro, vecchia, massimo=mappature.massimo(nuova.mappatore),
                           nota=nuova.nota, canale=nuova.canale, impostazioni=nuova.impostazioni)
        if self.vivo is not None:
            self.vivo.mappe(self.griglia)
        self.annota(_("{impostazione}. {mappa}").format(impostazione=descrizione, mappa=mappature.testo_mappa(self.griglia, self.cache, self.nomi, nuova)),
                    prima)
        return descrizione, "voce_cambiata"

    def mappa_modulo(self, mappatore, bersaglio):
        """Dalla 1.16.0, voluto da Gabriele: mappa nel mappatore tutti i parametri dell'oggetto,
        uno per slot, come Map module di PackOne; per MIDI-CAT senza CC né nota, da imparare poi,
        per CV-MAP coi primi canali liberi. I parametri già mappati restano come sono, e quelli
        che non ci stanno restano fuori. Restituisce (testo, suono)."""
        parametri = [indice for indice, _nome in mappature.parametri_del_modello(self.cache, self.nomi, bersaglio)]
        liberi = [indice for indice in parametri if self.griglia.mappa_del_controllo(bersaglio, indice) is None]
        nome = mappature.nome_oggetto(self.griglia, bersaglio)
        posto = mappature.massimo(mappatore) - len(self.griglia.mappe_di(mappatore))
        if not liberi:
            return _("I parametri di {oggetto} sono già tutti mappati").format(oggetto=nome), "azione_impossibile"
        if posto <= 0:
            return _("{mappatore} è pieno").format(mappatore=mappature.nome_oggetto(self.griglia, mappatore)), "azione_impossibile"
        prima = self.istantanea()
        tipo = mappature.tipo_di(mappatore)
        for indice in liberi[:posto]:
            altro = {}
            if tipo.canali is not None:
                canale = mappature.canale_libero(self.griglia, mappatore)
                altro["canale"] = canale if canale is not None else 0
            self.griglia.mappa(mappatore, None, bersaglio, indice, massimo=mappature.massimo(mappatore), **altro)
        if self.vivo is not None:
            self.vivo.mappe(self.griglia)
        mappati = min(len(liberi), posto)
        self.annota(_("mappatura di {oggetto}").format(oggetto=nome), prima)
        testo = plurale(mappati, "Mappato {n} parametro", "Mappati {n} parametri") + " " + _("di {oggetto}.").format(oggetto=nome)
        gia = len(parametri) - len(liberi)
        if gia:
            testo += " " + plurale(gia, "{n} era già mappato, e resta com'era.", "{n} erano già mappati, e restano come erano.")
        if len(liberi) > posto:
            testo += " " + plurale(len(liberi) - posto, "{n} non ci sta: il mappatore è pieno.", "{n} non ci stanno: il mappatore è pieno.")
        if tipo.impara is not None:
            testo += " " + _("Impara il CC o la nota di ogni slot con Ctrl+M.")
        return testo, "modulo_mappato"

    def togli_cavo(self):
        """Shift+Canc, fino alla 2.14.0 Ctrl+Canc: i cavi dell'oggetto, e Invio toglie quello scelto."""
        oggetto = self._oggetto_per_i_cavi()
        if oggetto is None:
            return
        entrata = [(testi_cavi.testo_entrata(self.griglia, self.nomi, c), c) for c in self.griglia.cavi_in(oggetto)]
        uscita = [(testi_cavi.testo_uscita(self.griglia, self.nomi, c), c) for c in self.griglia.cavi_out(oggetto)]
        if not entrata and not uscita:
            self.dici(_("{nome} non ha cavi").format(nome=oggetto.detto), suono="azione_impossibile")
            return
        titolo = _("Togli un cavo di {casa} {nome}").format(casa=g.coordinata(self.colonna, self.riga), nome=oggetto.detto)

        def menu(dialogo, cavo):
            scelta = testi_cavi.menu_del_cavo(dialogo, dialogo.albero, [cavo])
            if scelta is None:
                return None
            if scelta[0] == "togli":
                return "scegli"
            self.dici(self.colora_cavi([cavo], scelta[1]))
            if cavo.a is oggetto:
                return testi_cavi.testo_entrata(self.griglia, self.nomi, cavo)
            return testi_cavi.testo_uscita(self.griglia, self.nomi, cavo)
        cavo = testi_cavi.scegli(self, titolo, [(_("In entrata"), entrata), (_("In uscita"), uscita)], menu)
        self.area.SetFocus()
        self.metti_cursore()
        if cavo is not None:
            self.dici(self.scollega(cavo))

    # Griglia intera, e i monitor: F3 il processore, F4 che cosa ho in mano, F5 la griglia, F6 Rack, F7 la
    # selezione. Dalla 2.15.0 valgono anche nella finestra dell'oggetto, dove F7 dice il Display. Dalla
    # 2.19.0 la fila arriva a F12: i nuovi stanno dopo il carico del processore.

    def testo_in_mano(self):
        """Tutto quello che si ha in mano: l'oggetto sollevato, quello tagliato, il cavo, e quello copiato,
        che Ctrl+V incollerebbe."""
        frasi = []
        if self.sollevato is not None:
            frasi.append(_("In mano: {nome}, sollevato da {casa}.").format(nome=self.sollevato.detto, casa=g.coordinata(*self.griglia.dove(self.sollevato))))
        if self.cavo_in_mano is not None:
            frasi.append(self._testo_della_mano() if self._cavo_in_mano_c_e() else _("Avevi in mano un cavo che non c'è più."))
        if self.tagliati is not None:
            frasi.append(self._testo_del_taglio())
        elif self.copiato is not None:
            frasi.append(self._testo_della_copia())
        return " ".join(frasi) or _("Niente in mano")

    def _testo_della_copia(self):
        """Che cosa incollerebbe Ctrl+V: un gruppo porta sempre i cavi fra i suoi oggetti."""
        fra_loro = 0
        if isinstance(self.copiato, g.Gruppo):
            fra_loro = len(self.copiato.cavi)
            testo = _("Tagliati in un altro preset {n} oggetti") if self._da_un_altro_preset else _("Copiati {n} oggetti")
            testo = testo.format(n=len(self.copiato.oggetti))
        else:
            testo = _("Tagliato in un altro preset: {nome}") if self._da_un_altro_preset else _("Copiato: {nome}")
            testo = testo.format(nome=self.copiato.detto)
        if fra_loro:
            testo += ", " + plurale(fra_loro, "con {n} cavo fra loro", "con {n} cavi fra loro")
        if self.cavi_copiati is not None:
            testo += ", " + self._quanti_in_entrata()
        elif not fra_loro:
            testo += ", " + _("senza cavi")
        return testo + "."

    def di_che_cosa_ho_in_mano(self):
        """F4."""
        self.dici(self.testo_in_mano())

    def riepilogo(self):
        """F5, fino alla 2.14.0 Ctrl+R."""
        oggetti = sorted(self.griglia.case.items(), key=lambda voce: (voce[0][1], voce[0][0]))
        testo = _("Griglia {colonne} per {righe}, {oggetti}").format(
            colonne=self.griglia.colonne, righe=self.griglia.righe,
            oggetti=plurale(len(oggetti), "{n} oggetto", "{n} oggetti"))
        if oggetti:
            testo += ". " + " ".join(f"{g.coordinata(*casa)} {o.detto}." for casa, o in oggetti)
        soli = [o for _casa, o in oggetti if id(o) in self.griglia.soli]
        if soli:
            testo += " " + plurale(len(soli), "{n} espansore da solo", "{n} espansori da soli") + ": " + ", ".join(o.detto for o in soli) + "."
        self.dici(testo)


    # Preset

    def nome_in_chiusura(self):
        """Il nome con cui si salva alla chiusura: quello del preset, o Senza nome."""
        return self.preset or _("Senza nome")

    def aggiorna_titolo(self):
        self.SetTitle(_("SoundClay {versione}: {nome}").format(versione=VERSIONE, nome=self.nome_in_chiusura()))

    def cartella_mia(self):
        """Dalla 2.2.0 i preset di Gabriele stanno in Creati da me."""
        return os.path.join(self.cartella_preset, preset.MIEI)

    def cartella_in_lavorazione(self):
        """Il lavoro non ancora salvato da Gabriele: Senza nome, e le patch prese da fuori e cambiate."""
        return os.path.join(self.cartella_preset, preset.IN_LAVORAZIONE)

    def _dove_si_salva(self):
        """La cartella dove Ctrl+S salva un preset con nome: quella del suo file, se è di Gabriele;
        per una patch presa da fuori, o per un preset che un file non ce l'ha ancora, Creati da me."""
        if not self.da_fuori and self.preset is not None and self.file_preset is not None:
            return os.path.dirname(self.file_preset)
        return self.cartella_mia()

    def _lascia_il_corrente(self, titolo):
        """Prima di cominciare un preset o di aprirne un altro: chiede se salvare quello in corso.
        Restituisce False se si annulla. Una griglia nuova, con il solo Audio 2, non chiede."""
        if self._griglia_intatta():
            return True
        if self.cartella_preset is None:
            return wx.MessageBox(_("Svuotare la griglia? Gli oggetti si perdono."), titolo,
                                 wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self) == wx.YES
        if self.preset:
            if not self.modificato():
                return True
            domanda = _("Salvare il preset {nome} prima di lasciarlo?").format(nome=self.preset)
        else:
            domanda = _("Il lavoro in corso non ha un nome. Salvarlo con un nome prima di lasciarlo?")
        risposta = wx.MessageBox(domanda, titolo, wx.YES_NO | wx.CANCEL | wx.YES_DEFAULT | wx.ICON_QUESTION, self)
        if risposta == wx.CANCEL:
            return False
        return self.salva() if risposta == wx.YES else True

    def ricorda_salvata(self, griglia=None, impronta=None):
        """Il preset com'è adesso, o com'era quando è partito il salvataggio, è quello sul disco."""
        griglia = griglia or self.griglia
        if griglia is self.griglia:
            self.salvata = (griglia, impronta if impronta is not None else griglia.impronta())

    def modificato(self):
        """Vero se il preset è cambiato dall'apertura o dall'ultimo salvataggio."""
        return self.salvata is None or self.salvata[0] is not self.griglia or self.salvata[1] != self.griglia.impronta()

    def _griglia_intatta(self):
        """Vero se la griglia è vuota, o ha soltanto l'Audio 2 di una griglia nuova, senza cavi."""
        oggetti = list(self.griglia.case.values())
        return not oggetti or (len(oggetti) == 1 and (oggetti[0].plugin, oggetti[0].modello) == USCITA_AUDIO
                               and not self.griglia.cavi and self.preset is None)

    def _metti_griglia(self, nuova, nome, da_fuori=False, file=None):
        """La griglia nuova al posto della vecchia, anche in Rack. Dalla 2.0.0 la AI ricomincia;
        dalla 2.2.0 il preset ricorda il suo file."""
        self.ricomincia_ai()
        vecchi = list(self.griglia.case.values())
        self._porta_il_taglio_di_la()
        self.griglia = nuova
        self.preset, self.da_fuori, self.file_preset = nome, da_fuori, file
        self.ricorda_salvata()
        self.colonna, self.riga, self.sollevato, self.cavo_in_mano = 0, 0, None, None
        self.cronologia.svuota()
        if self.vivo is not None:
            self.vivo.carica(vecchi, nuova)
        self.aggiorna_titolo()
        self.disegna()

    def _porta_il_taglio_di_la(self):
        """Dalla 2.15.0: quello che si era tagliato, cambiando preset, diventa una copia: di là si incolla
        senza i cavi, che andavano a oggetti di questo preset. Quelli fra gli oggetti di un gruppo
        restano, perché li tiene il Gruppo. Va chiamato con la griglia di prima, anche in Rack."""
        if self.tagliati is None:
            return
        oggetti = self._tagliati_nella_griglia()
        self._dimentica_la_copia()
        if not oggetti:
            return
        # Fatta adesso, e non con Ctrl+X, la copia ha i valori e il nome cambiati nel frattempo.
        self._copia_di(oggetti)
        self._da_un_altro_preset = True
        dentro = {id(o) for o in oggetti}
        piu_d_uno = len(oggetti) > 1
        self._cavi_rimasti_di_la = sum(1 for c in self.griglia.cavi if (id(c.da) in dentro or id(c.a) in dentro)
                                       and not (piu_d_uno and id(c.da) in dentro and id(c.a) in dentro))

    def griglia_nuova(self):
        """Una griglia pulita, con l'Audio 2 nell'ultima casa della riga 1, se Rack lo conosce."""
        griglia = g.Griglia()
        audio = self._audio_nuovo()
        if audio is not None:
            griglia.metti(griglia.colonne - 1, 0, audio)
        return griglia

    def _audio_nuovo(self):
        """Un Audio 2 da posare, o None se i nomi dei moduli non sono ancora stati letti."""
        descrizione = cache_nomi.cerca_modello(self.cache, *USCITA_AUDIO)
        if descrizione is None:
            return None
        return g.Oggetto(*USCITA_AUDIO, descrizione.get("nome") or USCITA_AUDIO[1],
                         ingressi=descrizione.get("ingressi") or [], uscite=descrizione.get("uscite") or [])

    def nuovo_preset(self):
        if not self._lascia_il_corrente(_("Nuovo preset")):
            return
        self._metti_griglia(self.griglia_nuova(), None)
        self.dici(_("Preset nuovo. {casa}").format(casa=self.voce_del_cursore()[0]), suono="preset_nuovo")

    def apri_preset(self):
        """Dalla 2.2.0 il dialogo parte da My SoundClay Presets, con le sue tre cartelle."""
        if self.cartella_preset is not None:
            preset.prepara(self.cartella_preset)
            self._scegli_e_apri(_("Apri preset"), self.cartella_preset)

    def apri_esempio(self):
        """Gli esempi viaggiano col programma; salvandone uno, va fra i preset dell'utente."""
        if self.cartella_preset is not None and self.cartella_esempi is not None:
            self._scegli_e_apri(_("Apri un esempio"), self.cartella_esempi)

    def _scegli_e_apri(self, titolo, cartella):
        if not self._lascia_il_corrente(titolo):
            return
        filtro = _("Preset e patch di Rack (*.vcv;*.json)|*.vcv;*.json|Tutti i file (*.*)|*.*")
        with wx.FileDialog(self, titolo, defaultDir=cartella, wildcard=filtro,
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            percorso = dialogo.GetPath()
        self.apri_file(percorso)

    def apri_file(self, percorso, nome=None, in_avvio=False):
        """Apre un .vcv o un .json; il preset prende il nome del file, o nome. Una patch aperta da
        fuori da Creati da me, salvando, va lì. Restituisce vero se è riuscito."""
        try:
            nuova, mancanti = preset.apri(percorso, self.cache)
        except (OSError, preset.PresetIllegibile) as problema:
            if in_avvio:
                self._non_ripreso = (percorso, problema)
            else:
                self._avvisa_non_aperto(percorso, problema)
            return False
        if nome is None:
            nome = os.path.splitext(os.path.basename(percorso))[0]
        da_fuori = False
        if self.cartella_preset is not None:
            # Dalla 2.2.0: di Gabriele è quello che sta in Creati da me; il resto, come le patch
            # scaricate e gli esempi, salvando va lì. Senza nome, in In lavorazione, è il lavoro
            # che un nome non ce l'ha ancora.
            if preset.dentro(percorso, self.cartella_in_lavorazione()) and nome.casefold() == _("Senza nome").casefold():
                nome = None
            else:
                da_fuori = not preset.dentro(percorso, self.cartella_mia())
        if in_avvio:
            # All'avvio Rack non c'è ancora: gli oggetti nascono con l'avvio.
            self.griglia, self.preset, self.da_fuori, self.file_preset = nuova, nome, da_fuori, percorso
            self.ricorda_salvata()
            self.aggiorna_titolo()
            self.disegna()
        else:
            self._metti_griglia(nuova, nome, da_fuori, percorso)
        testo = _("Aperto {nome}. Griglia {colonne} per {righe}, {oggetti}, {cavi}.").format(
            nome=self.nome_in_chiusura(), colonne=nuova.colonne, righe=nuova.righe,
            oggetti=plurale(nuova.quanti(), "{n} oggetto", "{n} oggetti"), cavi=plurale(len(nuova.cavi), "{n} cavo", "{n} cavi"))
        if mancanti and cache_nomi.e_vuota(self.cache):
            # Dalla 2.11.1, issue 13: senza i nomi ogni modulo sembrerebbe mancare. Quelli che mancano
            # davvero si cercano dopo averli letti, in _nomi_aggiornati.
            testo += " " + _("I nomi dei moduli non sono ancora stati letti.")
            mancanti = []
        elif nostri := {" ".join(chi) for chi in MODULI_DI_SOUNDCLAY if cache_nomi.cerca_modello(self.cache, *chi) is None}.intersection(mancanti):
            # Dalla 2.14.0: appena aggiornato SoundClay la cache non ha ancora i suoi moduli, che ci sono.
            testo += " " + _("I nomi dei moduli di SoundClay non sono ancora stati letti.")
            mancanti = [voce for voce in mancanti if voce not in nostri]
        self._assenti_detti = []
        if mancanti:
            testo += " " + _("Moduli non installati: {elenco}.").format(elenco=", ".join(mancanti))
            if not in_avvio:
                self._assenti_detti = [o for o in nuova.case.values() if cache_nomi.cerca_modello(self.cache, o.plugin, o.modello) is None]
        brani = self._cerca_i_brani(nuova)
        if in_avvio:
            self._brani_da_dire = nuova, brani
        elif brani:
            testo += " " + brani
        if not in_avvio:
            self.dici(testo, suono="preset_aperto")
        self.ultimo_aperto = testo
        if mancanti:
            # Dalla 1.27.0, issue 9: i plugin che mancano si propongono da installare; all'avvio,
            # a finestra aperta.
            if in_avvio:
                wx.CallAfter(self._controlla_i_mancanti, mancanti)
            else:
                self._controlla_i_mancanti(mancanti)
        return True

    def _cerca_i_brani(self, griglia):
        """Dalla 2.21.0, issue 17: i brani dei Player che non ci sono più. Restano nella playlist, e il Player li salta. Si
        cercano in un filo a parte, perché un disco di rete spento non deve fermare la finestra: se la risposta è
        pronta subito torna qui, altrimenti la dice _brani_cercati quando arriva."""
        self._brani_da_dire = None, ""
        elenco = playlist.dei_player(griglia)
        if not elenco:
            return ""
        import threading
        trovati, fatto, in_ritardo, lucchetto = [], threading.Event(), threading.Event(), threading.Lock()

        def lavoro():
            trovati.extend(playlist.che_mancano(elenco))
            with lucchetto:
                fatto.set()
                if not in_ritardo.is_set():
                    return
            wx.CallAfter(self._brani_cercati, griglia, trovati)
        threading.Thread(target=lavoro, daemon=True).start()
        fatto.wait(ATTESA_DEI_BRANI)
        with lucchetto:
            if fatto.is_set():
                return self._frase_dei_brani(griglia, trovati)
            in_ritardo.set()
        return ""

    def _brani_cercati(self, griglia, trovati):
        if not self or griglia is not self.griglia:
            return
        frase = self._frase_dei_brani(griglia, trovati)
        if frase and self._rack_parte:
            # Lo si sentirà dopo Rack pronto, che adesso la interromperebbe.
            self._brani_da_dire = griglia, frase
        elif frase:
            self.accoda(frase)

    def _dici_i_brani(self):
        frase = self._prendi_i_brani() if self else ""
        if frase and self._annuncio is not None and self._annuncio.IsRunning():
            self.accoda(frase)
        elif frase:
            # Chiuso un avviso NVDA rilegge la finestra, e coprirebbe una frase accodata.
            self.dici(frase)

    def _prendi_i_brani(self):
        """La frase dei brani che mancano messa da parte, se la griglia è ancora quella: si dice una volta sola."""
        (griglia, frase), self._brani_da_dire = self._brani_da_dire, (None, "")
        return frase if griglia is self.griglia else ""

    @staticmethod
    def _frase_dei_brani(griglia, trovati):
        frasi = []
        for player, quanti in trovati:
            casa = griglia.dove(player)
            if casa is not None:
                frasi.append(_("Nella playlist di {nome}, in {casa}, {brani}.").format(
                    nome=player.detto, casa=g.coordinata(*casa), brani=plurale(quanti, "manca {n} brano", "mancano {n} brani")))
        return " ".join(frasi)

    def riprendi_sessione(self):
        """All'avvio, prima di Rack: riapre il preset in corso alla chiusura, anche Senza nome.
        Dalla 2.2.0 la sessione ricorda il file; per quelle di prima, che hanno solo il nome, si
        cerca in Creati da me o in In lavorazione, e poi in My SoundClay Presets, dove allora
        stavano tutti i preset."""
        if self.file_sessione is None or self.cartella_preset is None:
            return
        import contextlib

        from file_json import leggi
        with contextlib.suppress(OSError):
            preset.prepara(self.cartella_preset)
        dati, _copia = leggi(self.file_sessione)
        if not isinstance(dati, dict) or not isinstance(dati.get("preset"), str):
            return
        nome = dati["preset"]
        candidati = []
        if isinstance(dati.get("file"), str):
            cartella, file = os.path.split(dati["file"])
            candidati.append((cartella, os.path.splitext(file)[0]))
        prima = self.cartella_in_lavorazione() if dati.get("senza_nome") else self.cartella_mia()
        candidati += [(prima, nome), (self.cartella_preset, nome)]
        # Le due copie del preset: se il .vcv è guasto si prova il .json. Se nessuna si apre la
        # griglia resta quella nuova, e l'avviso arriva a finestra mostrata.
        self._non_ripreso = None
        for cartella, nome_file in candidati:
            for percorso in preset.file_del_preset(cartella, nome_file):
                if os.path.exists(percorso) and self.apri_file(percorso, nome=nome_file, in_avvio=True):
                    if dati.get("senza_nome"):
                        self.preset, self.da_fuori = None, False
                        self.aggiorna_titolo()
                        if not self.griglia.quanti():
                            # Dalla 2.11.1: chiudendo prima che i nomi fossero letti la griglia era rimasta senza
                            # il suo Audio 2.
                            self.griglia = self.griglia_nuova()
                            self.disegna()
                    return
        if self._non_ripreso is not None:
            wx.CallAfter(self._avvisa_non_aperto, *self._non_ripreso)

    def _avvisa_non_aperto(self, percorso, problema):
        if not self:
            return
        suoni.suona("azione_impossibile")
        wx.MessageBox(_("Non riesco ad aprire {file}: {motivo}").format(file=percorso, motivo=problema),
                      _("Apri preset"), wx.OK | wx.ICON_ERROR, self)

    def _controlla_i_mancanti(self, mancanti):
        """Dalla 1.27.0, issue 9 di Gabriele: i moduli che la cache non conosce. In un filo a parte
        si chiede al catalogo di VCV di che plugin sono, con l'account se c'è; la proposta arriva
        dopo, se la griglia è ancora quella. Senza rete basta la riga di stato."""
        if not self.controlla_i_mancanti or not mancanti or not self:
            return
        import threading

        import libreria
        import mancanti as moduli_mancanti
        from rack import versione_installata
        griglia, token, cartella = self.griglia, libreria.carica_token(percorsi.file_segreti()), percorsi.cartella_plugin()

        def lavoro():
            try:
                catalogo = libreria.manifesti()
                account = None
                if token:
                    try:
                        account = libreria.posseduti(token)
                    except (libreria.ErroreLibreria, OSError):
                        account = None
                proposta = moduli_mancanti.proposta(mancanti, catalogo, libreria.installati(cartella), account, versione_installata())
            except (libreria.ErroreLibreria, OSError, ValueError) as problema:
                wx.CallAfter(self._mancanti_non_controllati, problema)
                return
            wx.CallAfter(self._proponi_i_mancanti, griglia, proposta)
        threading.Thread(target=lavoro, daemon=True).start()

    def _mancanti_non_controllati(self, problema):
        if self:
            self.SetStatusText(_("Catalogo di VCV non letto: {motivo}").format(motivo=problema))

    def _proponi_i_mancanti(self, griglia, proposta):
        """La domanda, Sì o No: Sì apre la libreria, che installa i plugin da sola. Senza niente da
        installare, solo l'avviso coi motivi."""
        if not self or griglia is not self.griglia:
            return
        import mancanti as moduli_mancanti
        testo = moduli_mancanti.testo(proposta)
        if not proposta.slug:
            wx.MessageBox(testo, _("Moduli mancanti"), wx.OK | wx.ICON_INFORMATION, self)
        elif wx.MessageBox(testo, _("Moduli mancanti"), wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION, self) == wx.YES:
            self.libreria_plugin(installa=proposta.slug)
        self.area.SetFocus()

    def salva(self, davanti=None):
        """Salva il preset in corso; senza nome, lo chiede. Dalla 2.2.0 un preset di Gabriele si
        salva sul suo file, una patch presa da fuori va in Creati da me col suo nome. Dalla 3.2.0, chiesto da
        Gabriele, un esempio passa sempre da Salva con nome: così si sente dove va. davanti è la finestra che sta
        davanti a questa, quella dell'oggetto o la playlist. Vero se il salvataggio è partito."""
        if self.preset is None or self._nome_conteso() or self._e_un_esempio():
            return self.salva_con_nome(davanti)
        self._salva_come(self.preset, self._dove_si_salva(), davanti=davanti)
        return True

    def _e_un_esempio(self):
        """Vero se il preset in corso è ancora quello della cartella degli esempi, che non si tocca."""
        return (self.da_fuori and self.file_preset is not None and self.cartella_esempi is not None
                and preset.dentro(self.file_preset, self.cartella_esempi))

    def _nome_conteso(self):
        """Vero se il preset viene da fuori e in Creati da me ce n'è già uno con lo stesso nome:
        salvare senza chiedere sostituirebbe quello dell'utente con un file che non è il suo."""
        return (self.da_fuori and self.preset is not None and self.cartella_preset is not None
                and preset.esiste(self.cartella_mia(), self.preset))

    def _e_il_suo_file(self, cartella, nome):
        """Vero se cartella e nome sono quelli del file del preset in corso, che è di Gabriele."""
        if self.da_fuori or self.preset is None or nome != self.preset:
            return False
        return os.path.normcase(os.path.abspath(cartella)) == os.path.normcase(os.path.abspath(self._dove_si_salva()))

    def salva_con_nome(self, davanti=None):
        """Dalla 2.2.0 il dialogo di Windows per salvare. Parte da Creati da me, o dalla cartella
        del preset se è di Gabriele. Dalla 3.2.0 una patch presa da fuori, come un esempio, propone un nome che in
        Creati da me non c'è ancora: il suo, o il suo col numero. Il tipo Patch di Rack scrive il .vcv; quello col JSON scrive
        anche il .json commentato, che poi resta aggiornato a ogni salvataggio."""
        if self.cartella_preset is None:
            return False
        davanti = davanti or self
        nome, cartella = self.preset or "", self._dove_si_salva()
        if self.da_fuori and nome:
            nome = preset.nome_libero(cartella, nome)
        indice = 1 if self.preset is not None and os.path.exists(preset.file_del_preset(cartella, self.preset)[1]) else 0
        filtro = _("Patch di Rack (*.vcv)|*.vcv|Patch di Rack e JSON commentato (*.vcv e *.json)|*.json")
        while True:
            os.makedirs(cartella, exist_ok=True)
            with wx.FileDialog(davanti, _("Salva con nome"), defaultDir=cartella, defaultFile=nome, wildcard=filtro,
                               style=wx.FD_SAVE) as dialogo:
                dialogo.SetFilterIndex(indice)
                if dialogo.ShowModal() != wx.ID_OK:
                    return False
                percorso, indice = dialogo.GetPath(), dialogo.GetFilterIndex()
            cartella, scritto = os.path.split(percorso)
            base, estensione = os.path.splitext(scritto)
            if estensione.casefold() in preset.ESTENSIONI:
                scritto = base
            nome = preset.nome_valido(scritto)
            if nome is None:
                wx.MessageBox(_("Il nome non va bene per un file: niente caratteri come < > : \" / \\ | ? *, e non vuoto."),
                              _("Salva con nome"), wx.OK | wx.ICON_WARNING, davanti)
                nome = scritto
                continue
            if nome.casefold() == _("Senza nome").casefold():
                # Con quel nome SoundClay salva da sé, chiudendo, il lavoro che un nome non ce l'ha,
                # in In lavorazione: un preset chiamato così si confonderebbe con lui.
                wx.MessageBox(_("Senza nome è il nome che SoundClay dà al lavoro non ancora salvato: scegline un altro."),
                              _("Salva con nome"), wx.OK | wx.ICON_WARNING, davanti)
                continue
            if not self._e_il_suo_file(cartella, nome) and preset.esiste(cartella, nome):
                risposta = wx.MessageBox(_("Il preset {nome} esiste già. Sostituirlo?").format(nome=nome), _("Salva con nome"),
                                         wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, davanti)
                if risposta != wx.YES:
                    continue
            break
        self._salva_come(nome, cartella, con_json=True if indice == 1 else None, nome_nuovo=True, davanti=davanti)
        return True

    def _salva_come(self, nome, cartella, con_json=None, nome_nuovo=False, davanti=None):
        """Con Rack in funzione la patch si chiede a lui, che conosce lo stato intero dei moduli;
        altrimenti la scrive SoundClay dalla griglia. L'impronta si prende alla partenza: quello
        che cambia mentre Rack risponde resta da salvare. Con nome_nuovo il preset prende quel
        nome, ma solo a file scritto."""
        salvata = (self.griglia, self.griglia.impronta(), self.file_preset)
        if self.vivo is not None and self.vivo.stato_rack == IN_FUNZIONE:
            self.vivo.esporta(self.griglia, lambda dati, problema: wx.CallAfter(
                self._esportata, nome, dati, problema, salvata, nome_nuovo, cartella, con_json, davanti))
            return
        # Con un collegamento che non è in funzione il file nasce dalla griglia, e lo si dice.
        self._esportata(nome, None, _("Rack non è in funzione") if self.vivo is not None else None, salvata, nome_nuovo,
                        cartella, con_json, davanti)

    def _esportata(self, nome, dati, problema, salvata=None, nome_nuovo=False, cartella=None, con_json=None, davanti=None):
        if not self:
            return
        cartella = cartella or self._dove_si_salva()
        patch_rack, foto = dati if dati is not None else (None, fotografia(self.griglia))
        try:
            vivi = self.scrivi_preset(nome, patch_rack, foto, cartella=cartella, con_json=con_json)
        except OSError as errore:
            suoni.suona("preset_non_salvato")
            wx.MessageBox(_("Il preset {nome} non si è salvato: {motivo}").format(nome=nome, motivo=errore),
                          _("Salva"), wx.OK | wx.ICON_ERROR, davanti or self)
            return
        # Lo stato intero che Rack ha dato resta negli oggetti: un salvataggio senza Rack, dopo,
        # parte da qui e non dallo stato dell'apertura.
        for oggetto, modulo in (vivi or {}).items():
            oggetto.salvato = copy.deepcopy(modulo)
            oggetto.file = (foto.get("file") or {}).get(oggetto, oggetto.file)
        # Dalla 3.2.0: mentre Rack rispondeva può essersi aperta un'altra griglia, come dopo Ctrl+N e Sì al salvataggio. Il
        # nome e il file sono di quella salvata: presi da quella nuova, chiudendo la si scriverebbe sopra al preset.
        corrente = salvata is None or salvata[0] is self.griglia
        vecchio, nuovo = self.file_preset if salvata is None else salvata[2], preset.file_del_preset(cartella, nome)[0]
        if vecchio is not None:
            vecchio = preset.file_del_preset(os.path.dirname(vecchio), os.path.splitext(os.path.basename(vecchio))[0])[0]
        spostato = vecchio is None or os.path.normcase(os.path.abspath(vecchio)) != os.path.normcase(os.path.abspath(nuovo))
        if corrente and (nome_nuovo or self.da_fuori):
            # Solo adesso che il file c'è il lavoro si chiama così, ed è di Gabriele: un salvataggio
            # non riuscito lascia il nome di prima, col titolo e la sessione.
            self.preset, self.da_fuori = nome, False
            self.aggiorna_titolo()
        if corrente:
            self.file_preset = nuovo
        if spostato and vecchio is not None and self.cartella_preset is not None:
            # Dalla 2.2.0: il lavoro che lascia In lavorazione non ci resta.
            lavorazione = self.cartella_in_lavorazione()
            if preset.dentro(vecchio, lavorazione) and not preset.dentro(nuovo, lavorazione):
                preset.togli(os.path.dirname(vecchio), os.path.splitext(os.path.basename(vecchio))[0])
        if salvata is not None:
            self.ricorda_salvata(*salvata[:2])
        if corrente:
            self.ricorda_sessione()
        if spostato:
            # Il preset arriva in una cartella per la prima volta: la voce dice quale.
            testo = _("Salvato {nome} in {cartella}.").format(nome=nome, cartella=os.path.basename(os.path.normpath(cartella)))
        else:
            testo = _("Salvato {nome}.").format(nome=nome)
        if problema:
            testo += " " + _("Senza lo stato di Rack: {motivo}.").format(motivo=problema)
        self.dici(testo, suono="preset_salvato")

    def scrivi_preset(self, nome, patch_rack, foto, cartella=None, con_json=None):
        """Scrive il preset: il .vcv, e il .json coi commenti su oggetti e cavi se con_json è vero
        o se c'è già. Restituisce i moduli presi da Rack, per oggetto."""
        return preset.salva(cartella or self._dove_si_salva(), nome, foto, patch_rack, self.cache, self.nomi, VERSIONE,
                            con_json=con_json)

    def ricorda_sessione(self):
        """Il preset in corso, da riaprire all'avvio: dalla 2.2.0 anche il suo file."""
        if self.file_sessione is None:
            return
        import contextlib

        from file_json import scrivi
        with contextlib.suppress(OSError):
            scrivi(self.file_sessione, {"preset": self.nome_in_chiusura(), "senza_nome": self.preset is None,
                                        "file": self.file_preset})

    def salva_in_chiusura(self):
        """Il lavoro in corso si salva sempre chiudendo. Dalla 2.2.0: un preset di Gabriele sul suo
        file; Senza nome in In lavorazione; una patch presa da fuori, se è cambiata, in In
        lavorazione col suo nome, e se è stata solo guardata non si copia: all'avvio si riapre da
        dov'è."""
        if self.cartella_preset is None:
            return
        lavorazione = self.cartella_in_lavorazione()
        if self.preset is None:
            cartella, nome = lavorazione, self.nome_in_chiusura()
        elif self.da_fuori:
            if not self.modificato():
                self.ricorda_sessione()
                return
            cartella, nome = lavorazione, self.preset
            gia_li = (self.file_preset is not None and preset.dentro(self.file_preset, lavorazione)
                      and os.path.splitext(os.path.basename(self.file_preset))[0] == self.preset)
            if not gia_li:
                # Un altro lavoro non salvato col suo stesso nome resta com'è: questo va in un nome libero.
                nome = self.preset = preset.nome_libero(lavorazione, self.preset)
        else:
            cartella, nome = self._dove_si_salva(), self.preset
        dati = None
        if self.vivo is not None and self.vivo.stato_rack == IN_FUNZIONE:
            dati = self.vivo.esporta_e_aspetta(self.griglia)
        if dati is None and self.preset is not None and not self.modificato():
            # Senza lo stato di Rack un preset con nome che non è cambiato resta com'è sul disco:
            # riscriverlo dalla griglia potrebbe soltanto impoverirlo.
            self.ricorda_sessione()
            return
        patch_rack, foto = dati if dati is not None else (None, fotografia(self.griglia))
        try:
            self.scrivi_preset(nome, patch_rack, foto, cartella=cartella)
        except OSError as errore:
            suoni.suona("preset_non_salvato")
            wx.MessageBox(_("Il lavoro in corso non si è salvato: {motivo}").format(motivo=errore),
                          _("SoundClay"), wx.OK | wx.ICON_ERROR, self)
            return
        self.file_preset = preset.file_del_preset(cartella, nome)[0]
        self.ricorda_sessione()

    # Suonare

    def tastiera_virtuale(self):
        """Ctrl+K: la tastiera virtuale, finché Rack è in funzione."""
        if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE:
            self.dici(_("Rack non è in funzione: la tastiera non avrebbe chi la ascolta"), suono="azione_impossibile")
            return
        import tastiera
        # La tastiera non parla mai di case: un parametro che si chiama B1 Level non è la casa Bravo 1.
        dialogo = tastiera.FinestraTastiera(self, self.vivo.nota, functools.partial(self.dici, come_scritto=True), self.braille,
                                            messaggio=self._messaggio_della_tastiera, volume=self.volume_generale, registra=self.registra,
                                            velocita_bend=self.impostazioni.get("velocita_bend"),
                                            velocita_modulazione=self.impostazioni.get("velocita_modulazione"),
                                            corse_manopole=self.impostazioni.get("corse_manopole"), salva_corse=self._salva_le_corse,
                                            che_cosa_muove=self._che_cosa_muove)
        try:
            dialogo.ShowModal()
        finally:
            dialogo.Destroy()
        self.area.SetFocus()
        self.metti_cursore()

    def _messaggio_della_tastiera(self, *byte):
        """Una manopola che muove qualcosa cambia la patch: i valori li salva Rack, col suo modulo o col parametro, e
        SoundClay deve sapere che c'è da salvare."""
        if byte[0] == 0xB0 and byte[1] in manopole.CC and self._manopola_in_uso(byte[1]):
            self.salvata = (self.griglia, None)
        self.vivo.messaggio(*byte)

    def _manopola_in_uso(self, cc):
        return any(m.cc == cc for m in self.griglia.mappe) or bool(manopole.uscite(self.griglia, manopole.CC.index(cc)))

    def _salva_le_corse(self, corse):
        """Quanto corrono le manopole, in secondi: vale per tutte le patch, come le velocità delle rotelle."""
        self.impostazioni["corse_manopole"] = corse
        self._scrivi_impostazioni()

    def _che_cosa_muove(self, n, richiamo):
        """Che cosa muove adesso la manopola n della tastiera, per la voce e per ripartire da dove sta: richiamo(testo,
        posizione). Il testo sono i parametri legati con Ctrl+M, col valore che hanno in Rack; è vuoto se la manopola
        esce soltanto da un cavo, None se non va da nessuna parte."""
        cc = manopole.CC[n]
        # Anche chi non ha ancora un id: la domanda va in coda dopo il caricamento della patch, e risponde quando c'è.
        mappe = [m for m in self.griglia.mappe if m.cc == cc]
        uscite = [o for o, _i in manopole.uscite(self.griglia, n)]
        moduli = list({id(o): o for o in [m.bersaglio for m in mappe] + uscite}.values())
        if not moduli:
            richiamo(None, None)
            return
        arrivati = {}

        def arrivato(oggetto, dati):
            arrivati[id(oggetto)] = dati or {}
            if len(arrivati) == len(moduli) and self:
                richiamo(*self._manopola_letta(cc, mappe, uscite, arrivati))
        for oggetto in moduli:
            self.vivo.info(oggetto, lambda dati, _problema, chi=oggetto: wx.CallAfter(arrivato, chi, dati))

    def _manopola_letta(self, cc, mappe, uscite, arrivati):
        from finestra_oggetto import completa_testo
        testi, posizioni = [], []
        for oggetto in uscite:
            valori = (arrivati[id(oggetto)].get("dati") or {}).get("values")
            if isinstance(valori, list) and len(valori) > cc and isinstance(valori[cc], int):
                posizioni.append(valori[cc])
        for mappa in mappe:
            p = next((p for p in arrivati[id(mappa.bersaglio)].get("parametri", []) if p["indice"] == mappa.parametro), None)
            if p is None:
                continue
            completa_testo(p)
            nome = nomi_personali.nome_da_mostrare(self.nomi, mappa.bersaglio.plugin, mappa.bersaglio.modello, "parametri", p["indice"], p.get("nome", ""))
            testi.append(f"{nome}: {p.get('testo', '')}{p.get('unita', '')}" if len(mappe) == 1 else
                         _("{nome} di {oggetto}: {valore}").format(nome=nome, oggetto=mappa.bersaglio.detto, valore=f"{p.get('testo', '')}{p.get('unita', '')}"))
            # Uno slot di MIDI-CAT può avere un intervallo suo, anche rovesciato: si torna indietro da lì. Con una curva no.
            slot = mappature.impostazioni(mappa)
            basso, alto = slot.get("min", 0.0), slot.get("max", 1.0)
            if None not in (p.get("min"), p.get("max"), p.get("valore")) and p["max"] > p["min"] and alto != basso and not slot.get("curve"):
                posizioni.append(((p["valore"] - p["min"]) / (p["max"] - p["min"]) - basso) / (alto - basso) * manopole.MASSIMO)
        if not any(arrivati.values()):
            testi = [_("Rack non risponde")]
        elif not testi and uscite and all(o.spento for o in uscite):
            testi = [_("{oggetto} è spento").format(oggetto=uscite[0].detto)]
        return ", ".join(testi), posizioni[0] if posizioni else None

    def registra(self):
        """Ctrl+Shift+R, e F10 nella tastiera: accende e spegne la registrazione dei VCV Recorder
        della griglia. Se uno registra già, si fermano tutti. Dalla 2.22.0, chiesto da Gabriele, partono e si fermano
        anche i Player con la riga Parte con la registrazione sul sì."""
        import opzioni_moduli
        tutti = [o for o in self.griglia.case.values() if opzioni_moduli.e_il_recorder(o)]
        if not tutti:
            self.dici(_("Nella griglia non c'è un Recorder: posalo dalla libreria, cercando Recorder"), suono="registrazione_non_riuscita")
            return
        vivi = [o for o in tutti if o.id is not None]
        if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE or not vivi:
            self.dici(_("Rack non è in funzione: non si registra"), suono="registrazione_non_riuscita")
            return
        player = [o for o in self.griglia.case.values() if playlist.e_il_player(o) and o.id is not None and not o.spento]
        self.vivo.registra(vivi, lambda dati, problema: wx.CallAfter(self._registrato, dati, problema), player=player)

    def _registrato(self, dati, problema):
        if not self:
            return
        suono = suoni.della_registrazione(dati, problema)
        if problema is not None:
            self.dici(_("La registrazione non è cambiata: {problema}").format(problema=problema), suono=suono)
            return
        import opzioni_moduli
        self.dici(opzioni_moduli.testo_della_registrazione(dati), suono=suono)

    def volume_generale(self, passo_db):
        """Home e Fine nella tastiera: il Level di ogni Audio 2 della griglia sale o scende di
        passo_db. Si dice il valore del primo."""
        import tastiera
        uscite = [o for o in self.griglia.case.values() if (o.plugin, o.modello) == USCITA_AUDIO and o.id is not None]
        if self.vivo is None or not uscite:
            self.dici(_("Nella griglia non c'è un Audio 2 di cui regolare il volume"), suono="azione_impossibile")
            return
        for numero, uscita in enumerate(uscite):
            richiamo = (lambda dati, problema: wx.CallAfter(self._volume_da_rack, passo_db, dati, problema)) if numero == 0 else (lambda _d, _p: None)
            self.vivo.regola(uscita, INDICE_LEVEL, lambda valore: tastiera.level_dopo(valore, passo_db), richiamo)

    def _volume_da_rack(self, passo_db, dati, problema):
        if problema is not None:
            self.dici(_("Il volume non è cambiato: {problema}").format(problema=problema), suono="azione_impossibile")
        elif dati.get("limite"):
            self.dici(_("Volume al massimo") if passo_db > 0 else _("Volume al minimo"), suono="limite_parametro")
        elif dati.get("valore", 0) <= 0:
            self.dici(_("Volume spento"))
        else:
            self.dici(_("Volume {valore}").format(valore=dati.get("testo", "") + dati.get("unita", "")))

    def _leggi_impostazioni(self):
        if self.file_impostazioni is None:
            return {}
        from file_json import leggi
        dati, _copia = leggi(self.file_impostazioni)
        return dati if isinstance(dati, dict) else {}

    def _scrivi_impostazioni(self):
        if self.file_impostazioni is None:
            return
        import contextlib

        from file_json import scrivi
        with contextlib.suppress(OSError):
            scrivi(self.file_impostazioni, self.impostazioni)

    def apri_impostazioni(self):
        """Menu File, Impostazioni, dalla 2.8.0: le velocità delle due rotelle della tastiera virtuale, e
        dalla 2.10.0 se avvisare quando il processore supera il 100%."""
        import finestre_impostazioni
        import tastiera
        chiavi = ("velocita_bend", "velocita_modulazione", "avviso_processore", "volume_effetti")
        dialogo = finestre_impostazioni.DialogoImpostazioni(self, *(tastiera.velocita_valida(self.impostazioni.get(c)) for c in chiavi[:2]),
                                                            self.avvisa_del_processore(), suoni.volume_valido(self.impostazioni.get("volume_effetti")))
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            for chiave in chiavi:
                self.impostazioni[chiave] = getattr(dialogo, chiave)
        finally:
            dialogo.Destroy()
            self.area.SetFocus()
        self._scrivi_impostazioni()
        suoni.metti_il_volume(self.impostazioni["volume_effetti"])
        self.dici(_("Impostazioni salvate: pitch bend {bend}%, modulazione {modulazione}%, effetti sonori {effetti}%, avviso del processore {avviso}").format(
            bend=self.impostazioni["velocita_bend"], modulazione=self.impostazioni["velocita_modulazione"], effetti=self.impostazioni["volume_effetti"],
            avviso=_("acceso") if self.avvisa_del_processore() else _("spento")))

    def avvisa_del_processore(self):
        """Dalla 2.10.0, chiesto da Gabriele: vero, all'inizio, se SoundClay avvisa da solo quando il
        processore supera il 100%. Spento, tacciono il suono e la voce; F3 risponde sempre."""
        return self.impostazioni.get("avviso_processore") is not False

    def tastiera_midi(self):
        """Ctrl+Shift+K: la tastiera MIDI vera da inoltrare a SoundClay keyboard. Il ponte cerca
        ogni volta i dispositivi collegati."""
        if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE:
            self.dici(_("Rack non è in funzione: le tastiere MIDI si cercano con Rack"), suono="azione_impossibile")
            return
        self.dici(_("Cerco le tastiere MIDI"))
        self.vivo.tastiera(lambda dati, problema: wx.CallAfter(self._scegli_tastiera, dati, problema))

    def _scegli_tastiera(self, stato, problema):
        if not self:
            return
        if problema:
            self.dici(_("Le tastiere MIDI non si leggono: {motivo}").format(motivo=problema), suono="azione_impossibile")
            return
        dispositivi = [d for d in stato.get("dispositivi", []) if d.get("nome_driver") not in DRIVER_NON_TASTIERA]
        voci = [_("Nessuna: solo la tastiera virtuale")]
        voci += [_("{dispositivo}, driver {driver}").format(dispositivo=d["nome_dispositivo"], driver=d["nome_driver"]) for d in dispositivi]
        attuale = next((i + 1 for i, d in enumerate(dispositivi)
                        if (d["driver"], d["dispositivo"]) == (stato.get("driver"), stato.get("dispositivo"))), 0)
        messaggio = _("La tastiera MIDI suona insieme alla virtuale, attraverso SoundClay keyboard.")
        if not dispositivi:
            messaggio += " " + _("Non ne trovo nessuna collegata: collegala e riapri questa finestra.")
        with wx.SingleChoiceDialog(self, messaggio, _("Tastiera MIDI"), voci) as dialogo:
            dialogo.SetSelection(attuale)
            if dialogo.ShowModal() != wx.ID_OK:
                self.area.SetFocus()
                return
            scelta = dialogo.GetSelection()
        self.area.SetFocus()
        if scelta <= 0:
            self.impostazioni["tastiera_midi"] = None
            self.vivo.tastiera_vera = None
            self.vivo.tastiera(lambda dati, problema: wx.CallAfter(self._tastiera_scelta, None, problema), dispositivo=-1)
            return
        d = dispositivi[scelta - 1]
        self.vivo.tastiera(lambda dati, problema: wx.CallAfter(self._tastiera_scelta, d, problema),
                           driver=d["driver"], dispositivo=d["dispositivo"])

    def apparecchi_per_le_mappature(self):
        """Dalla 2.17.0, issue 20: le mappature ascoltano tutti gli apparecchi MIDI collegati. Qui se ne può
        lasciare qualcuno agli altri programmi, perché Windows ne dà uno a un programma per volta."""
        if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE:
            self.dici(_("Rack non è in funzione: gli apparecchi MIDI si cercano con Rack"), suono="azione_impossibile")
            return
        self.vivo.controller(lambda dati, problema: wx.CallAfter(self._scegli_gli_apparecchi, dati, problema))

    def _controller_esclusi(self):
        """I nomi salvati degli apparecchi da non ascoltare; vuoto se il file delle impostazioni è rovinato."""
        nomi = self.impostazioni.get("controller_esclusi")
        return [nome for nome in nomi if isinstance(nome, str)] if isinstance(nomi, list) else []

    def _scegli_gli_apparecchi(self, elenco, problema):
        if not self:
            return
        if problema:
            self.dici(_("Gli apparecchi MIDI non si leggono: {motivo}").format(motivo=problema), suono="azione_impossibile")
            return
        from finestra_oggetto import DialogoNascosti
        # La tastiera con cui si suona non è fra quelli da escludere: si cambia con Ctrl+Shift+K.
        nomi = {}
        for apparecchio in elenco:
            if apparecchio["stato"] != "tastiera":
                nomi.setdefault(senza_numero(apparecchio["nome"]), apparecchio["stato"])
        if not nomi:
            self.dici(_("Nessun altro apparecchio MIDI collegato, oltre alla tastiera") if elenco
                      else _("Nessun apparecchio MIDI collegato. Quando ne colleghi uno SoundClay lo ascolta da solo"), suono="azione_impossibile")
            return
        esclusi = set(self._controller_esclusi())
        voci = [(nome, nome + (", " + _("occupato da un altro programma") if stato == "occupato" else "")) for nome, stato in nomi.items()]
        with DialogoNascosti(self, _("Apparecchi per le mappature"), voci, set(nomi) - esclusi,
                             _("Segna gli apparecchi da ascoltare. Togli il segno a quelli che servono a un altro programma:")) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                self.area.SetFocus()
                return
            scelti = dialogo.scelti()
        self.area.SetFocus()
        # Quelli esclusi e adesso scollegati restano esclusi.
        self.impostazioni["controller_esclusi"] = sorted((esclusi - set(nomi)) | (set(nomi) - scelti))
        self.vivo.controller_esclusi = list(self.impostazioni["controller_esclusi"])
        self._scrivi_impostazioni()
        self.vivo.controller(lambda dati, problema: wx.CallAfter(self._apparecchi_scelti, dati, problema))

    def _apparecchi_scelti(self, elenco, problema):
        """L'esito, da come stanno davvero dopo la scelta."""
        if not self:
            return
        if problema or elenco is None:
            self.dici(_("Scelta salvata: vale quando Rack riparte"), suono="tastiera_midi_scelta")
            return
        frasi = []
        for stato, uno, tanti in (("escluso", _("Non ascolto {nomi}"), _("Non ascolto {nomi}")),
                                  ("occupato", _("Occupato da un altro programma: {nomi}"), _("Occupati da un altro programma: {nomi}"))):
            nomi = list(dict.fromkeys(senza_numero(a["nome"]) for a in elenco if a["stato"] == stato))
            if nomi:
                frasi.append((uno if len(nomi) == 1 else tanti).format(nomi=", ".join(nomi)))
        self.dici(". ".join(frasi) or _("Ascolto tutti gli apparecchi MIDI"), suono="tastiera_midi_scelta")

    def _dici_gli_apparecchi(self, dati):
        """Un apparecchio MIDI attaccato o staccato mentre SoundClay lavora: in coda, senza interrompere."""
        frasi = [_("Tastiera MIDI: {nome}").format(nome=nome) for nome in dati.get("tastiere", [])]
        for chiave, uno, tanti in (("nuovi", _("Apparecchio MIDI collegato: {nomi}"), _("Apparecchi MIDI collegati: {nomi}")),
                                   ("persi", _("Apparecchio MIDI scollegato: {nomi}"), _("Apparecchi MIDI scollegati: {nomi}")),
                                   ("occupati", _("Non sento {nomi}: forse lo usa un altro programma"), _("Non sento {nomi}: forse li usa un altro programma")),
                                   ("liberi", _("Adesso sento {nomi}"), _("Adesso sento {nomi}"))):
            nomi = dati.get(chiave) or []
            if nomi:
                frasi.append((uno if len(nomi) == 1 else tanti).format(nomi=", ".join(nomi)))
        arrivati = dati.get("tastiere") or dati.get("nuovi") or dati.get("liberi")
        self.accoda(". ".join(frasi), suono="tastiera_midi_scelta" if arrivati else "tastiera_midi_assente")

    def _tastiera_scelta(self, dispositivo, problema):
        if not self:
            return
        if problema:
            self.dici(_("La tastiera MIDI non si apre: {motivo}").format(motivo=problema), suono="azione_impossibile")
            return
        if dispositivo is None:
            self._scrivi_impostazioni()
            self.dici(_("Nessuna tastiera MIDI: suona solo quella virtuale"), suono="tastiera_midi_assente")
            return
        scelta = {"nome_driver": dispositivo["nome_driver"], "nome_dispositivo": dispositivo["nome_dispositivo"]}
        self.impostazioni["tastiera_midi"] = scelta
        self.vivo.tastiera_vera = scelta
        self._scrivi_impostazioni()
        self.dici(_("Tastiera MIDI: {nome}. Suona insieme alla virtuale").format(nome=dispositivo["nome_dispositivo"]), suono="tastiera_midi_scelta")

    # Rack

    def _disponi(self):
        if self.vivo is not None:
            self.vivo.disponi(self.griglia)

    def chiedi_stato_rack(self):
        """F6, fino alla 2.14.0 Ctrl+T."""
        if self.vivo is None:
            self.dici(_("Rack non è collegato"), suono="azione_impossibile")
            return
        self.vivo.chiedi_stato()

    def di_il_carico(self):
        """F3, dalla 1.20.0, voce 13 del piano: il carico del processore del motore di Rack."""
        if self.vivo is None:
            self.dici(_("Rack non è collegato"), suono="azione_impossibile")
            return
        self.vivo.carico(lambda dati, problema: wx.CallAfter(self._carico_da_rack, dati, problema))

    def _carico_da_rack(self, dati, problema):
        if not self:
            return
        if problema is not None:
            self.dici(problema, suono="azione_impossibile")
        else:
            self.dici(testo_del_carico(dati))

    # I monitor da F8 a F12, dalla 2.19.0, issue 19: chiesti da Gabriele per riempire la fila.

    def _oggetto_in_rack(self):
        """L'oggetto della casa, se c'è ed è in Rack; altrimenti dice perché no, e dà None."""
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
        elif self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE or oggetto.id is None:
            self.dici(_("Rack non è in funzione") if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE
                      else _("In Rack {nome} non c'è").format(nome=oggetto.detto), suono="azione_impossibile")
            return None
        return oggetto

    def _dici_dell_oggetto(self, oggetto, testo, suono=None):
        """La risposta di Rack su un oggetto, col suo nome e la casa davanti. Se il cursore intanto se n'è andato si
        tace: la voce sta già dicendo un'altra casa. Il testo va com'è scritto, perché lì C4 è una nota."""
        if self and self.griglia.oggetto(self.colonna, self.riga) is oggetto:
            chi = _("{casa}: {nome}.").format(casa=g.coordinata(self.colonna, self.riga), nome=oggetto.detto)
            self.dici(chi, suono=suono, seguito=((testo, True),))

    def di_i_segnali(self, canali=False):
        """F8: i segnali delle prese collegate dell'oggetto. Con canali, Shift+F8, un canale per volta, e anche le
        prese senza cavo."""
        oggetto = self._oggetto_in_rack()
        if oggetto is None:
            return

        def arrivati(prese, problema):
            if problema is not None or prese is None:
                self._dici_dell_oggetto(oggetto, _("Segnali non letti: {problema}").format(problema=problema), "azione_impossibile")
                return
            self._dici_dell_oggetto(oggetto, segnali.frasi(prese, segnali.con_i_nomi(self.nomi, oggetto), canali))
        self.vivo.segnali(oggetto, lambda prese, problema: wx.CallAfter(arrivati, prese, problema), tutte=canali)

    def di_il_display(self):
        """F9: i testi del pannello e i LED dell'oggetto, senza aprire il Fronte; i segnali li dice F8. Per sapere se un LED
        lampeggia bisogna guardarlo: la risposta arriva dopo poco più di due secondi, o quattro se lampeggia piano. Dalla
        3.4.0, issue 24, l'attesa comincia e finisce coi suoni della casa scritta."""
        from finestra_oggetto import frasi_del_display, righe_display
        oggetto = self._oggetto_in_rack()
        if oggetto is None:
            return

        def arrivati(dati, problema):
            if problema is not None or dati is None:
                self._dici_dell_oggetto(oggetto, _("Display non letti: {problema}").format(problema=problema), "azione_impossibile")
                return
            nome = segnali.con_i_nomi(self.nomi, oggetto)
            self._dici_dell_oggetto(oggetto, frasi_del_display(righe_display({**dati, "prese": []}, nome, alla_voce=True)), "casa_raggiunta")
        suoni.suona("casa_in_scrittura")
        self.vivo.letture(oggetto, lambda dati, problema: wx.CallAfter(arrivati, dati, problema), osserva=False)

    def di_i_valori(self):
        """F10: i parametri dell'oggetto che non sono al valore iniziale."""
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
            return
        self.valori_dell_oggetto(oggetto, lambda testo, suono=None: self._dici_dell_oggetto(oggetto, testo, suono))

    def valori_dell_oggetto(self, oggetto, parla):
        """Il testo di F10, anche per la finestra dell'oggetto: parla(testo, suono) lo dice. I valori li sa Rack, che
        li muove anche dai controller; senza, valgono quelli che l'oggetto ricorda, o della patch da cui viene."""
        from finestra_oggetto import completa_testo, testo_del_valore

        def nome(p):
            return nomi_personali.nome_da_mostrare(self.nomi, oggetto.plugin, oggetto.modello, "parametri", p["indice"], p.get("nome", ""))

        def arrivati(dati, problema):
            if problema is not None or dati is None:
                parla(_("Rack non risponde: {problema}").format(problema=problema), "azione_impossibile")
                return
            # Uno nascosto che si è scelto di vedere sul Fronte conta; e un interruttore senza etichette, da Rack, non ha testo.
            mostrati = nomi_personali.mostrati(self.nomi, oggetto.plugin, oggetto.modello)
            parametri = [completa_testo({**p, "sul_pannello": True} if p["indice"] in mostrati else p) for p in dati.get("parametri", [])]
            parla(monitor.testo_dei_valori(parametri, nome))
        if self.vivo is not None and self.vivo.stato_rack == IN_FUNZIONE and oggetto.id is not None:
            self.vivo.info(oggetto, lambda dati, problema: wx.CallAfter(arrivati, dati, problema))
            return
        if cache_nomi.cerca_modello(self.cache, oggetto.plugin, oggetto.modello) is None:
            parla(_("I suoi parametri non si conoscono: il modulo non è installato"), "azione_impossibile")
            return
        della_cache = self._parametri_della_cache(oggetto)
        valori = {p["id"]: p["value"] for p in preset_moduli.senza_rack(oggetto, della_cache)["params"]}
        arrivati({"parametri": [{**p, "valore": valori[p["indice"]], "testo": testo_del_valore(p, valori[p["indice"]])} for p in della_cache if p["indice"] in valori]}, None)

    def di_gli_apparecchi_in_uso(self):
        """F11: la scheda audio di ogni modulo Audio, la tastiera MIDI e gli apparecchi delle mappature."""
        if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE:
            self.dici(_("Rack non è in funzione"), suono="azione_impossibile")
            return

        def arrivati(dati, problema):
            if not self:
                return
            if problema is not None or dati is None:
                self.dici(problema, suono="azione_impossibile")
                return
            porte, midi = dati
            audio = [(f"{g.coordinata(*self.griglia.dove(o))} {o.detto}", porta) for o, porta in porte if self.griglia.dove(o) is not None]
            midi = [{**a, "nome": senza_numero(a["nome"])} for a in midi]
            self.dici(monitor.testo_degli_apparecchi(audio, midi))
        self.vivo.apparecchi_in_uso(self.griglia, lambda dati, problema: wx.CallAfter(arrivati, dati, problema))

    def ripeti_l_annuncio(self):
        """F12: dice di nuovo l'ultima cosa detta, per intero."""
        if not self._pezzi:
            self.dici(_("Non ho ancora detto niente"))
            return
        (testo, come_scritto), *seguito = self._pezzi
        self.dici(testo, come_scritto=come_scritto, seguito=tuple(seguito))

    # Le impostazioni del motore, dalla 1.21.0

    def motore(self):
        """La frequenza e i fili del motore scelti, {"frequenza", "fili"}: senza scelta, quelli che
        Rack ha di fabbrica, Automatica e un filo. I fili scelti su una macchina con più core
        scendono al massimo di questa."""
        scelto = self.impostazioni.get("motore") if isinstance(self.impostazioni.get("motore"), dict) else {}
        frequenza = scelto.get("frequenza") if scelto.get("frequenza") in FREQUENZE_DEL_MOTORE else 0
        fili = scelto.get("fili") if isinstance(scelto.get("fili"), int) and scelto.get("fili") >= 1 else 1
        return {"frequenza": frequenza, "fili": min(fili, massimo_fili())}

    def _sottomenu_frequenze(self):
        """Le frequenze del motore, come nel menu Engine di Rack, a scelta singola."""
        menu = wx.Menu()
        scelta = self.motore()["frequenza"]
        for frequenza in (0, *FREQUENZE_DEL_MOTORE):
            elemento = menu.AppendRadioItem(wx.ID_ANY, testo_frequenza(frequenza))
            elemento.Check(frequenza == scelta)
            self.Bind(wx.EVT_MENU, lambda _e, frequenza=frequenza: self.scegli_motore(frequenza=frequenza), elemento)
        return menu

    def _sottomenu_fili(self):
        """I fili di calcolo, da 1 a due per core, come Rack: 1 carica meno il processore, un filo per
        core regge più moduli."""
        menu = wx.Menu()
        scelta, massimo = self.motore()["fili"], massimo_fili()
        for fili in range(1, massimo + 1):
            if fili == 1:
                etichetta = _("1, carico più basso")
            elif fili == massimo // 2:
                etichetta = _("{n}, per più moduli").format(n=fili)
            else:
                etichetta = str(fili)
            elemento = menu.AppendRadioItem(wx.ID_ANY, etichetta)
            elemento.Check(fili == scelta)
            self.Bind(wx.EVT_MENU, lambda _e, fili=fili: self.scegli_motore(fili=fili), elemento)
        return menu

    def scegli_motore(self, frequenza=None, fili=None):
        """Dalla 1.21.0, voce 14 del piano: la frequenza o i fili scelti nel menu Rack. Valgono per
        tutto SoundClay, come in Rack, e tornano a ogni avvio; con Rack in funzione, subito."""
        motore = self.motore()
        suono = "frequenza_del_motore" if frequenza is not None else "fili_di_calcolo"
        if frequenza is not None:
            motore["frequenza"] = frequenza
            valore = testo_frequenza(frequenza)
            testo = _("Frequenza del motore: {frequenza}").format(frequenza=valore if frequenza else valore.lower())
        else:
            motore["fili"] = fili
            testo = _("Fili di calcolo: {n}").format(n=fili)
        self.impostazioni["motore"] = motore
        self._scrivi_impostazioni()
        if self.vivo is None or self.vivo.stato_rack != IN_FUNZIONE:
            if self.vivo is not None:
                self.vivo.motore_scelto = dict(motore)
            self.dici(_("{testo}, dal prossimo avvio di Rack").format(testo=testo), suono=suono)
            return
        self.vivo.motore_scelto = dict(motore)
        self.vivo.motore(lambda dati, problema: wx.CallAfter(self._motore_da_rack, testo, problema, suono))

    def _motore_da_rack(self, testo, problema, suono=None):
        if not self:
            return
        if problema is not None:
            self.dici(_("Rack non ha cambiato il motore: {problema}").format(problema=problema), suono="azione_impossibile")
        else:
            self.dici(testo, suono=suono)

    def togli_tutti_i_cavi(self):
        """Ctrl+Shift+U, dalla 1.21.0, voce 14 del piano: come Clear cables di Rack, stacca tutti i
        cavi della griglia, in un passo che Ctrl+Z annulla."""
        if self.sollevato is not None:
            self.dici(_("Prima posa {nome}").format(nome=self.sollevato.detto), suono="azione_impossibile")
            return
        cavi = list(self.griglia.cavi)
        if not cavi:
            self.dici(_("La griglia non ha cavi"), suono="azione_impossibile")
            return
        prima = self.istantanea()
        for cavo in cavi:
            self.griglia.scollega(cavo)
            if self.vivo is not None:
                self.vivo.scollega(cavo)
        self._lascia_il_cavo_tolto()
        self.disegna()
        testo = _("{cavi} dalla griglia").format(cavi=plurale(len(cavi), "Staccato {n} cavo", "Staccati {n} cavi"))
        self.annota(testo, prima)
        self.dici(testo, suono="tutti_i_cavi_tolti")

    def apri_cartella_rack(self):
        """Dalla 1.21.0: la cartella utente di Rack per SoundClay, in Esplora risorse, col log.txt
        di Rack e i salvataggi automatici."""
        cartella = percorsi.cartella_rack()
        if not os.path.isdir(cartella):
            self.dici(_("La cartella utente di Rack non c'è ancora: nasce al primo avvio di Rack"), suono="azione_impossibile")
            return
        try:
            os.startfile(cartella)  # noqa: S606 - è la cartella di SoundClay, aperta da chi la chiede
        except OSError as problema:
            self.dici(_("Non riesco ad aprire la cartella utente di Rack: {problema}").format(problema=problema), suono="azione_impossibile")
            return
        self.dici(_("Apro la cartella utente di Rack"), suono="cartella_rack_aperta")

    def cerca_aggiornamento_rack(self):
        """Dalla 1.21.0: chiede all'API di VCV, come Rack, l'ultima versione di VCV Rack Free, e
        la confronta con quella installata. Rack si aggiorna a mano, dal sito."""
        import threading

        import libreria
        import rack
        tua = rack.versione_installata(getattr(self.vivo, "eseguibile", None) or rack.RACK_PREDEFINITO)

        def lavoro():
            try:
                nuova = libreria.richiesta("GET", "/version", {"edition": "free"}).get("version")
                problema = None if isinstance(nuova, str) and nuova else _("il server di VCV non ha detto la versione")
            except libreria.ErroreLibreria as errore:
                nuova, problema = None, str(errore)
            wx.CallAfter(self._aggiornamento_di_rack, tua, nuova, problema)
        threading.Thread(target=lavoro, name="SoundClay aggiornamento di Rack", daemon=True).start()

    def _aggiornamento_di_rack(self, tua, nuova, problema):
        if not self:
            return
        import libreria
        if problema is not None:
            self.dici(_("Non so se c'è un Rack nuovo: {problema}").format(problema=problema), suono="azione_impossibile")
            return
        if not libreria.piu_nuova(nuova, tua):
            self.dici(_("Hai l'ultima versione di VCV Rack, la {versione}").format(versione=tua), suono="rack_aggiornato")
            return
        import webbrowser
        suoni.suona("rack_nuovo")
        testo = _("È uscita VCV Rack {nuova}; tu hai la {tua}. Si installa dal sito di VCV, come la prima volta.").format(nuova=nuova, tua=tua)
        with wx.MessageDialog(self, testo, _("Aggiornamento di Rack"), wx.OK | wx.CANCEL | wx.CANCEL_DEFAULT | wx.ICON_INFORMATION) as dialogo:
            dialogo.SetOKCancelLabels(_("Apri la &pagina di VCV Rack"), _("&Chiudi"))
            if dialogo.ShowModal() == wx.ID_OK:
                webbrowser.open(PAGINA_DI_RACK)
        self.area.SetFocus()

    def riavvia_rack(self, annuncia=True):
        """Avvia Rack, o lo riavvia ricreando gli oggetti della griglia."""
        if self.vivo is None:
            self.dici(_("Rack non è collegato"), suono="azione_impossibile")
            return
        self.stato_rack = _("Rack in avvio")
        self.aggiorna_stato()
        if annuncia:
            self.dici(_("Riavvio Rack"), suono="rack_in_riavvio")
        self.vivo.avvia(self.griglia)
        self._sorveglia_l_avvio()

    def _sorveglia_l_avvio(self):
        """Se Rack tarda a partire, dopo ATTESA_RACK millisecondi lo si dice: di solito è Windows,
        che al primo programma MIDI dopo l'accensione avvia il suo servizio MIDI."""
        if self._attesa_rack is not None:
            self._attesa_rack.Stop()
        self._attesa_rack = wx.CallLater(ATTESA_RACK, self._rack_tarda)
        self._rack_parte = True

    def _rack_tarda(self):
        if not self:
            return
        self._attesa_rack = None
        if self.vivo is not None and getattr(self.vivo, "stato_rack", "") == IN_AVVIO:
            self.dici(_("Rack si sta ancora avviando. La prima volta dopo l'accensione Windows prepara il servizio MIDI: "
                        "può volerci una decina di secondi"), suono="rack_tarda")

    def evento_rack(self, evento, dati):
        """Le notizie del collegamento dal vivo, già nel filo di wx."""
        if not self:
            return
        if evento in ("avviato", "non_avviato", "rack_assente", "caduto", "imprevisto") and self._attesa_rack is not None:
            self._attesa_rack.Stop()
            self._attesa_rack = None
        if evento in ("avviato", "non_avviato", "rack_assente", "caduto", "imprevisto"):
            self._rack_parte = False
        if evento in ("caduto", "imprevisto") and self._brani_da_dire[1]:
            # Senza Rack pronto si dicono dopo l'annuncio, o dopo l'avviso: la playlist si sistema anche senza Rack.
            wx.CallAfter(self._dici_i_brani)
        if evento == "avviato":
            self.stato_rack = _("Rack in funzione")
            testo = _("Rack pronto") if not dati["moduli"] else plurale(dati["moduli"], "Rack pronto, {n} oggetto ricreato", "Rack pronto, {n} oggetti ricreati")
            tastiera = dati.get("tastiera")
            if tastiera is not None:
                nome, trovata = tastiera
                testo += ". " + (_("La tastiera MIDI {nome} la usa un altro programma") if trovata == OCCUPATA else _("Tastiera MIDI: {nome}") if trovata
                                 else _("La tastiera MIDI {nome} non è collegata")).format(nome=nome)
            if dati.get("scheda"):
                testo += ". " + self._testo_scheda_assente(dati["scheda"])
            if self._scheda_muta:
                testo += ". " + self._scheda_muta
            if self._schede_da_dire:
                testo, self._schede_da_dire = testo + ". " + self._schede_da_dire, ""
            passati = self._passati_da_dire + list(dati.get("passati") or [])
            if passati:
                testo += ". " + self._testo_passati(passati)
            # Con la scheda che manca suona l'avviso: Rack pronto lo dice la voce.
            suono = "scheda_assente" if dati.get("scheda") or self._scheda_muta else "rack_pronto"
            self._scheda_muta = ""
            da_leggere = cache_nomi.e_vuota(self.cache) or cache_nomi.senza_i_moduli_di_soundclay(self.cache, dati.get("ponte"))
            # Se la libreria dei plugin ha intanto fermato Rack, la lettura aspetta il prossimo avviato.
            si_legge = (da_leggere and self.vivo is not None and self.vivo.stato_rack == IN_FUNZIONE
                        and self._nomi_in_lettura is None and not self._nomi_da_soli)
            self._passati_da_dire = passati if si_legge else []
            if not si_legge:
                # I brani che mancano nella sessione riaperta: all'avvio la finestra non c'era ancora.
                frase = self._prendi_i_brani()
                if frase:
                    testo = self._con_in_coda(testo, frase)
            if self._nomi_appena_letti:
                # La voce sta ancora dicendo i nomi letti al primo avvio.
                self._nomi_appena_letti = False
                self.accoda(testo, suono=suono)
            elif si_legge:
                self.leggi_i_nomi_da_soli()
            else:
                self.dici(testo, suono=suono)
            if not si_legge:
                # Una finestra dell'oggetto aperta mentre Rack era fermo torna a lavorare con lui.
                for figlia in self.GetChildren():
                    if hasattr(figlia, "rack_e_tornato"):
                        figlia.rack_e_tornato()
        elif evento == "non_avviato":
            self.stato_rack = _("Rack non avviato")
            suoni.suona("rack_non_avviato")
            wx.MessageBox(_("Rack non si è avviato: {motivo}. La griglia funziona lo stesso; Riavvia Rack, nel menu Rack, riprova.").format(motivo=dati),
                          _("SoundClay"), wx.OK | wx.ICON_WARNING, self)
            self._dici_i_brani()
        elif evento == "rack_assente":
            self.stato_rack = _("Rack non installato")
            suoni.suona("rack_non_avviato")
            wx.MessageBox(_("VCV Rack 2 Free non è installato: non trovo {percorso}. SoundClay ne ha bisogno per suonare. "
                            "Scaricalo gratis da vcvrack.com, nella pagina Download, e installalo nella cartella che propone; "
                            "poi scegli Riavvia Rack nel menu Rack. Intanto la griglia e i preset funzionano lo stesso.").format(percorso=dati),
                          _("SoundClay"), wx.OK | wx.ICON_WARNING, self)
            self._dici_i_brani()
        elif evento == "caduto":
            self.stato_rack = _("Rack caduto")
            self.dici(_("Rack è caduto. Riavvialo dal menu Rack"), suono="rack_caduto")
        elif evento == "imprevisto":
            self.stato_rack = _("Rack caduto")
            self.dici(_("Errore imprevisto: {testo}. Rack è stato chiuso. Riavvialo dal menu Rack").format(testo=dati), suono="rack_caduto")
        elif evento in ("errore", "non_creato"):
            if evento == "non_creato":
                oggetto, dati = dati
                if any(o is oggetto for o in self._assenti_detti):
                    # Dalla 2.21.0: un modulo non installato lo ha detto l'apertura della patch, e ripeterlo copriva
                    # il resto di quell'annuncio, come i brani che mancano.
                    self._assenti_detti = [o for o in self._assenti_detti if o is not oggetto]
                    return
            self.dici(_("Errore di Rack: {testo}").format(testo=dati), suono="azione_impossibile")
        elif evento == "fermato":
            self.stato_rack = _("Rack fermo")
        elif evento == "lavoro":
            risultato, problema = dati
            self.stato_rack = _("Rack in avvio")
            self._sorveglia_l_avvio()
            self._nomi_aggiornati(risultato, problema)
        elif evento == "stato":
            self.dici(self._testo_stato(dati))
        elif evento == "sovraccarico":
            # Dalla 1.20.0, scelta di Gabriele: lo si dice da sé; dalla 1.22.0 col suo suono, e dalla
            # 2.10.0 solo se la casella delle Impostazioni è accesa.
            if self.avvisa_del_processore():
                self.dici(_("Processore sopra il 100%"), suono="processore_sovraccarico")
        elif evento == "apparecchi":
            self._dici_gli_apparecchi(dati)
        elif evento == "scheda_audio":
            # Scelta nel Fronte: la finestra dell'oggetto l'ha già detta.
            self.impostazioni["scheda_audio"] = dati
            self._scrivi_impostazioni()
        elif evento == "musica_partita":
            # Dopo Registrazione avviata, che la voce può stare ancora dicendo. Nei titoli C4 è una nota.
            import opzioni_moduli
            self.accoda(opzioni_moduli.testo_della_musica(dati), come_scritto=True)
        elif evento == "musica_sfuma":
            self.dici(_("La musica sfuma, poi la registrazione si ferma"))
        elif evento == "scheda_muta":
            # Dalla 2.21.2: la scheda ricordata era un microfono, e si dimentica.
            self.impostazioni["scheda_audio"] = None
            self._scrivi_impostazioni()
            testo = _("La scheda ricordata, {nome}, è un microfono: scegli da dove sentire nel Fronte dell'Audio 2").format(nome=dati)
            if self._rack_parte:
                # Rack pronto, che arriva fra un attimo, la interromperebbe.
                self._scheda_muta = testo
            else:
                self.accoda(testo, suono="scheda_assente")
        elif evento == "schede_accordate":
            if self._rack_parte:
                self._schede_da_dire = self._testo_schede_accordate(dati)
            else:
                self.accoda(self._testo_schede_accordate(dati), suono="scheda_assente" if dati["discordi"] else None)
        elif evento == "scheda_assente":
            self.dici(self._testo_scheda_assente(dati), suono="scheda_assente")
        elif evento == "tastiere_passate":
            # Dopo il preset aperto, che la voce sta ancora dicendo.
            self.accoda(self._testo_passati(dati))
        self.aggiorna_stato()

    def _testo_passati(self, passati):
        """Dalla 2.4.0: i moduli MIDI passati alla tastiera di SoundClay, o dalla 2.17.0 a SoundClay controller,
        con le loro case."""
        return _("Passati a SoundClay, perché il loro apparecchio MIDI qui non c'è: {elenco}").format(
            elenco=", ".join(f"{g.coordinata(*casa)} {nome}" for casa, nome in passati))

    def _casa_e_nome(self, oggetto):
        """"A1 Microfono": due Audio 2 senza un nome tuo si distinguono dalla casa."""
        casa = self.griglia.dove(oggetto)
        nome = oggetto.proprio or oggetto.nome
        return f"{g.coordinata(*casa)} {nome}" if casa is not None else nome

    def _testo_schede_accordate(self, dati):
        """Dalla 3.2.0: che cosa SoundClay ha cambiato perché due dispositivi audio insieme non gracchino. Dispositivi e
        non schede, come ha chiesto Gabriele: in un portatile la scheda è una, e Windows tiene separati casse e microfono."""
        if dati["discordi"]:
            return _("{n} dispositivi audio senza una frequenza in comune: il suono può gracchiare").format(n=dati["schede"])
        cambi = [pezzo for si, pezzo in ((dati["frequenza"], _("tutti a {hz} Hz").format(hz=round(dati["frequenza"] or 0))),
                                         (dati["blocco"], _("blocco {n} per {chi}").format(n=dati["blocco"], chi=_(" e ").join(self._casa_e_nome(o) for o in dati["chi"])))) if si]
        return _("{n} dispositivi audio insieme: {cambi}, perché il suono non gracchi").format(n=dati["schede"], cambi=", ".join(cambi))

    def _testo_scheda_assente(self, nome):
        return _("La scheda audio {nome} non c'è: scegline una nel Fronte dell'Audio").format(nome=nome)

    def _testo_stato(self, dati):
        if dati.get("stato") != IN_FUNZIONE:
            return _("Rack: {stato}").format(stato=nome_stato(dati.get("stato")))
        return _("Rack in funzione a {frequenza} Hz, {moduli}").format(
            frequenza=round(dati.get("frequenza") or 0), moduli=plurale(dati.get("moduli", 0), "{n} modulo", "{n} moduli"))

    def alla_chiusura(self, evento):
        if self._attesa_rack is not None:
            self._attesa_rack.Stop()
            self._attesa_rack = None
        self._annulla_casa_scritta()
        # La AI che lavora ancora non tocca più la griglia.
        self.ricomincia_ai()
        componente_nvda.componente().togli_il_segno(self.area)
        # Qualunque cosa succeda salvando o chiudendo Rack, la finestra si chiude: senza
        # evento.Skip resterebbe aperta per sempre.
        try:
            self.SetStatusText(_("Salvo il lavoro in corso..."))
            try:
                self.salva_in_chiusura()
            except Exception as problema:  # noqa: BLE001 - un errore imprevisto salvando non deve impedire di uscire
                suoni.suona("preset_non_salvato")
                wx.MessageBox(_("Il lavoro in corso non si è salvato: {motivo}").format(motivo=f"{type(problema).__name__}: {problema}"),
                              _("SoundClay"), wx.OK | wx.ICON_ERROR, self)
            if self.vivo is not None:
                self.SetStatusText(_("Chiudo Rack..."))
                self.vivo.chiudi()
        finally:
            evento.Skip()

    # Plugin e aiuto

    def installa_componente_nvda(self):
        """Il pacchetto del componente di NVDA, aperto: NVDA chiede se installarlo."""
        try:
            componente_nvda.componente().installa()
        except OSError as errore:
            wx.MessageBox(_("Il componente per NVDA non si è aperto: {motivo}").format(motivo=errore),
                          _("SoundClay"), wx.OK | wx.ICON_ERROR, self)

    def libreria_plugin(self, installa=None):
        """Ctrl+L, la libreria dei plugin. installa, dalla 1.27.0, sono gli slug dei plugin
        mancanti di una patch: la libreria li installa da sola, e i nomi si aggiornano dopo."""
        from finestre_libreria import FinestraLibreria
        # Rack tiene in uso le DLL dei plugin: per installarli e aggiornarli si ferma, e riparte dopo.
        if self.vivo is not None and self.vivo.stato_rack in (IN_FUNZIONE, IN_AVVIO):
            self.SetStatusText(_("Fermo Rack per la libreria dei plugin..."))
            if not self.vivo.ferma():
                # Rack, ancora in avvio, non si è fermato in tempo: la richiesta resta in coda e
                # lo fermerà, quindi lo si fa ripartire subito dopo, e la libreria si apre un'altra volta.
                self.vivo.avvia(self.griglia)
                self._sorveglia_l_avvio()
                self.dici(_("Rack non si è ancora fermato. Riprova fra qualche secondo"), suono="azione_impossibile")
                return
        finestra = FinestraLibreria(self, installa=installa)
        try:
            finestra.ShowModal()
            cambiati = finestra.cambiati
        finally:
            finestra.Destroy()
        # Coi plugin di una patch i nomi si aggiornano senza chiedere: Gabriele ha già detto sì.
        if cambiati and (installa or wx.MessageBox(_("I plugin sono cambiati. Aggiorno adesso i nomi dei moduli?"), _("SoundClay"),
                                                   wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION, self) == wx.YES):
            self.aggiorna_nomi()
        elif self.vivo is not None:
            self.vivo.avvia(self.griglia)
            self._sorveglia_l_avvio()

    def _lavoro_nomi(self):
        return cache_nomi.aggiorna_cartella(percorsi.cartella_rack(), percorsi.ponte_compilato())

    def aggiorna_nomi_dal_menu(self):
        if self._nomi_in_lettura:
            self.dici(_("Sto già leggendo i nomi dei moduli"), suono="azione_impossibile")
            return
        self.aggiorna_nomi()

    def aggiorna_nomi(self):
        """Rilegge con Rack senza finestra i nomi di tutti i moduli installati. Col collegamento
        dal vivo lo fa il suo filo, fermando Rack e riaprendolo dopo; senza, un filo a parte."""
        import threading

        from rack import PonteCaduto, RackGiaAperto
        self.SetStatusText(_("Aggiorno i nomi dei moduli con Rack senza finestra..."))
        self._nomi_in_lettura = "a richiesta"
        self.dici(_("Aggiorno i nomi dei moduli, attendi"), suono="nomi_in_aggiornamento")
        if self.vivo is not None:
            self.vivo.pausa(self._lavoro_nomi, self.griglia)
            return

        def lavoro():
            try:
                wx.CallAfter(self._nomi_aggiornati, self._lavoro_nomi(), None)
            except (RackGiaAperto, PonteCaduto, RuntimeError, OSError) as problema:
                wx.CallAfter(self._nomi_aggiornati, None, problema)
        threading.Thread(target=lavoro, daemon=True).start()

    def leggi_i_nomi_da_soli(self):
        """Dalla 2.11.1, issue 13: al primo avvio, appena Rack è pronto, i nomi dei moduli si leggono
        senza aspettare che l'utente trovi la voce del menu Plugin. Anche il risultato lo dice la
        voce, senza finestre; Rack pronto si dice dopo, quando Rack riparte. Dalla 2.14.0 anche dopo un
        aggiornamento di SoundClay che porta moduli suoi, come la Sorgente app: gli altri plugin non si
        rileggono, e ci vuole un paio di secondi."""
        self._nomi_da_soli = True
        self._nomi_in_lettura = "da soli"
        testo = _("Primo avvio: leggo i nomi dei moduli installati, attendi qualche secondo")
        if not cache_nomi.e_vuota(self.cache):
            testo = _("SoundClay è aggiornato: leggo i nomi dei suoi moduli, attendi qualche secondo")
            if cache_nomi.da_rileggere_tutta(self.cache):
                testo = _("SoundClay è aggiornato: rileggo i nomi dei moduli, può volerci mezzo minuto")
        self.dici(testo, suono="nomi_in_aggiornamento")
        self.SetStatusText(_("Leggo i nomi dei moduli con Rack senza finestra..."))
        self.vivo.pausa(self._lavoro_nomi, self.griglia)

    def _nomi_aggiornati(self, risultato, problema):
        if not self:
            return
        da_soli, self._nomi_in_lettura = self._nomi_in_lettura == "da soli", None
        self.aggiorna_stato()
        if problema is not None:
            testo = _("Nomi non aggiornati: {motivo}").format(motivo=problema)
            if da_soli:
                testo += "\n" + _("Puoi riprovare con Aggiorna i nomi dei moduli, nel menu Plugin.")
            wx.MessageBox(testo, _("SoundClay"), wx.OK | wx.ICON_ERROR, self)
            return
        nuova, resoconto = risultato
        vecchia, self.cache = self.cache, nuova
        completati = self._completa_gli_oggetti(vecchia)
        # Con altri nomi un modulo può essere diventato un espansore, o non esserlo più.
        if espansori.soli(self.griglia.case, nuova) != self.griglia.soli:
            self.disegna()
        if cache_nomi.e_vuota(vecchia) and not self.griglia.quanti() and self.preset is None:
            self._posa_l_audio_che_mancava()
        moduli = sum(len(p["modelli"]) for p in nuova["plugin"].values())
        quanti = {"plugin": plurale(len(nuova["plugin"]), "{n} plugin", "{n} plugin"), "moduli": plurale(moduli, "{n} modulo", "{n} moduli")}
        if da_soli:
            testo = _("Nomi letti: {plugin}, {moduli}.").format(**quanti)
        else:
            testo = _("Nomi aggiornati: {plugin}, {moduli}; descritti di nuovo {descritti}, tolti {tolti}.").format(
                descritti=len(resoconto["descritti"]), tolti=len(resoconto["tolti"]), **quanti)
        if completati:
            testo += " " + plurale(completati, "{n} oggetto della griglia ora ha le sue prese.", "{n} oggetti della griglia ora hanno le loro prese.")
        mancanti = self._moduli_ignoti() if cache_nomi.e_vuota(vecchia) else []
        if mancanti:
            testo += " " + _("Moduli non installati: {elenco}.").format(elenco=", ".join(mancanti))
        if da_soli:
            self._nomi_appena_letti = True
            self.dici(testo)
        else:
            wx.MessageBox(testo, _("SoundClay"), wx.OK | wx.ICON_INFORMATION, self)
        self._controlla_i_mancanti(mancanti)

    def _posa_l_audio_che_mancava(self):
        """La griglia nuova, nata quando i nomi non c'erano, non aveva potuto prendere il suo Audio 2:
        lo si posa adesso, nell'ultima casa della riga 1."""
        audio = self._audio_nuovo()
        if audio is None:
            return
        prima, colonna = self.istantanea(), self.griglia.colonne - 1
        self.griglia.metti(colonna, 0, audio)
        if self.vivo is not None:
            self.vivo.aggiungi(audio, self.griglia)
        self.disegna()
        # Un passo suo, così annullando un'azione di prima l'Audio 2 non se ne va in silenzio con lei.
        self.annota(_("{nome} posato in {casa}").format(nome=audio.detto, casa=g.coordinata(colonna, 0)), prima)

    def _moduli_ignoti(self):
        """I moduli della griglia che la cache non conosce, "plugin modello" come li dà
        preset.griglia_da_patch, nell'ordine delle case."""
        return [f"{oggetto.plugin} {oggetto.modello}" for _casa, oggetto in sorted(self.griglia.case.items())
                if cache_nomi.cerca_modello(self.cache, oggetto.plugin, oggetto.modello) is None]

    def _completa_gli_oggetti(self, vecchia):
        """Dalla 1.27.0: gli oggetti che la cache vecchia non conosceva, come i moduli di un plugin
        appena installato, prendono dalla nuova il nome e le prese. Rack, ripartito dopo i nomi,
        li ha già creati dal modulo salvato; i cavi c'erano già. Restituisce quanti sono."""
        intatta = not self.modificato()
        completati = 0
        nella_griglia = {id(oggetto) for oggetto in self.griglia.case.values()}
        for oggetto in self._oggetti_conosciuti():
            descrizione = cache_nomi.cerca_modello(self.cache, oggetto.plugin, oggetto.modello)
            if descrizione is None or cache_nomi.cerca_modello(vecchia, oggetto.plugin, oggetto.modello) is not None:
                continue
            oggetto.nome = descrizione.get("nome") or oggetto.modello
            oggetto.ingressi, oggetto.uscite = descrizione.get("ingressi") or [], descrizione.get("uscite") or []
            completati += id(oggetto) in nella_griglia
        if completati:
            if intatta:
                self.ricorda_salvata()
            self.disegna()
        return completati

    def _oggetti_conosciuti(self):
        """Gli oggetti che possono tornare in vista, una volta sola: quelli della griglia, quelli che la
        cronologia può rimettere e quello copiato, o il suo gruppo."""
        tutti = list(self.griglia.case.values())
        for passo in self.cronologia.indietro + self.cronologia.avanti:
            tutti += [oggetto for oggetto, _stato in passo.stato.stati.values()]
        if isinstance(self.copiato, g.Gruppo):
            tutti += [oggetto for _colonna, _riga, oggetto in self.copiato.oggetti]
        elif self.copiato is not None:
            tutti.append(self.copiato)
        return list({id(oggetto): oggetto for oggetto in tutti}.values())

    def percorso_del_segnale(self):
        """Ctrl+P: il racconto dei collegamenti, dall'uscita alle sorgenti o, togliendo la spunta,
        dalle sorgenti all'uscita."""
        import percorso
        dialogo = DialogoPercorso(self, _("Percorso del segnale"),
                                  lambda a_ritroso: "\n".join(percorso.racconto(self.griglia, self.nomi, a_ritroso=a_ritroso)))
        dialogo.ShowModal()
        dialogo.Destroy()
        self.area.SetFocus()

    def comandi(self):
        dialogo = DialogoTesto(self, _("Comandi della griglia"), testo_dei_comandi())
        dialogo.ShowModal()
        dialogo.Destroy()

    def manuale(self):
        """Maiusc+F1: il manuale nel browser predefinito; se manca, o Windows non lo apre, lo dice."""
        percorso = percorsi.percorso_risorsa("manuale.html")
        if not os.path.isfile(percorso):
            self.dici(_("Il manuale non c'è: dovrebbe essere il file {percorso}.").format(percorso=percorso), suono="azione_impossibile")
            return
        try:
            os.startfile(percorso)  # noqa: S606 - si apre col browser che Windows associa all'HTML
        except OSError as errore:
            self.dici(_("Non riesco ad aprire il manuale: {motivo}").format(motivo=errore), suono="azione_impossibile")

    def manuale_oggetto(self):
        """Ctrl+F1: il manuale del modulo della casa, nel browser."""
        oggetto = self.griglia.oggetto(self.colonna, self.riga)
        if oggetto is None:
            self.dici(_("Casa vuota"), suono="azione_impossibile")
            return
        import manuali
        self.dici_manuale(*manuali.di_chi(oggetto), oggetto.proprio or oggetto.nome)

    def dici_manuale(self, plugin, modello, nome):
        """Apre il manuale del modulo e dice com'è andata; serve anche alla libreria dei moduli e alla finestra dell'oggetto.
        Dalla 3.3.2 prima si guarda, in un filo a parte, se la pagina c'è ancora; se ci mette tanto, lo si dice. Premuto
        di nuovo sullo stesso modulo mentre cerca, non fa niente; su un altro, cerca anche il suo."""
        import manuali
        chi = plugin, modello
        if chi in self._manuali_cercati:
            return
        self._manuali_cercati[chi] = wx.CallLater(ATTESA_DEL_MANUALE, lambda: self and self.dici(_("Cerco il manuale di {nome}").format(nome=nome)))

        def trovato(che_cosa):
            if not self:
                return
            self._manuali_cercati.pop(chi).Stop()
            testo, riuscito = manuali.apri_trovato(che_cosa, nome)
            self.dici(testo, suono="manuale_aperto" if riuscito else "azione_impossibile")
        manuali.cerca(plugin, modello, lambda che_cosa: wx.CallAfter(trovato, che_cosa))

    def novita(self):
        """Le novità: il changelog che viaggia col programma, in una finestra da leggere."""
        import novita
        percorso = percorsi.percorso_risorsa("CHANGELOG.md")
        if not os.path.isfile(percorso):
            self.dici(_("Le novità non ci sono: dovrebbe esserci il file {percorso}.").format(percorso=percorso), suono="azione_impossibile")
            return
        try:
            with open(percorso, encoding="utf-8") as f:
                testo = novita.leggibile(f.read())
        except (OSError, UnicodeDecodeError) as errore:
            self.dici(_("Non riesco a leggere le novità: {motivo}").format(motivo=errore), suono="azione_impossibile")
            return
        dialogo = DialogoTesto(self, _("Novità di SoundClay"), testo)
        dialogo.ShowModal()
        dialogo.Destroy()
        self.area.SetFocus()

    # Il PUB, il caffè e l'aggiornamento automatico, come negli altri programmi del parco

    def entra_al_pub(self):
        """Entra al PUB: la mail che iscrive al gruppo di supporto."""
        import pub
        self._mail_al_pub(pub.mail_d_iscrizione())

    def chiedi_aiuto_al_pub(self):
        """Chiedi aiuto al PUB: la mail al gruppo, con la versione, Rack e il computer."""
        import sys

        from GBUtils import informazioni_di_sistema

        import pub
        import rack
        eseguibile = self.vivo.eseguibile if self.vivo is not None else rack.RACK_PREDEFINITO
        versione_rack = (_("Rack 2 Free {versione}").format(versione=rack.versione_installata(eseguibile)) if os.path.isfile(eseguibile)
                         else _("non installato"))
        self._mail_al_pub(pub.mail_d_aiuto(VERSIONE, bool(getattr(sys, "frozen", False)), informazioni_di_sistema(","), versione_rack))

    def _mail_al_pub(self, mail):
        from GBwx import finestra_mail

        import pub
        finestra_mail(self, mail["titolo"], mail["destinatario"], mail["oggetto"], mail["corpo"], mail["spiegazione"], mail["passi"],
                      pub.PULSANTI, pub.SENZA_POSTA)
        self.area.SetFocus()

    def caffe(self):
        """Offrimi un caffè: l'invito, solo a richiesta, con Dona con PayPal e Chiudi, il predefinito."""
        import webbrowser

        from GBUtils import Donazione
        invito = Donazione(lang="it", probabilita=100, stampa=False) or _("Grazie se vorrai offrire un caffè all'autore.")
        # OK e Annulla, non Sì e No: Esc chiude come Chiudi, che è anche il predefinito.
        with wx.MessageDialog(self, invito, _("Offrimi un caffè"), wx.OK | wx.CANCEL | wx.CANCEL_DEFAULT | wx.ICON_INFORMATION) as dialogo:
            dialogo.SetOKCancelLabels(_("Dona con &PayPal"), _("&Chiudi"))
            if dialogo.ShowModal() == wx.ID_OK:
                webbrowser.open(PAYPAL)
        self.area.SetFocus()

    def proponi_l_aggiornamento(self, versione_attuale, versione_nuova, note, attesa=None):
        """La proposta dell'aggiornamento, con le note della release: vero se si sceglie Aggiorna.
        Con attesa, in secondi, la domanda lasciata senza risposta si chiude da sola come Non adesso."""
        testo = _("È uscito SoundClay {nuova}; tu hai la {attuale}. Aggiornando, SoundClay salva il lavoro, si chiude e si riapre da solo.").format(
            nuova=versione_nuova, attuale=versione_attuale)
        if attesa:
            testo += "\n" + _("Se non rispondi entro {attesa}, questa finestra si chiude da sola e te lo ripropongo al prossimo avvio.").format(
                attesa=durata_dell_attesa(attesa))
        if note and note.strip():
            testo += "\n" + _("Novità:") + "\n" + note.strip()
        dialogo = DialogoAggiornamento(self, testo, attesa)
        try:
            scelta = dialogo.ShowModal() == wx.ID_OK
            scaduta = dialogo.scaduta
            dialogo.ferma()
        finally:
            dialogo.Destroy()
        if scelta:
            self.SetStatusText(_("Scarico SoundClay {versione}...").format(versione=versione_nuova))
        elif scaduta:
            self.dici(_("La proposta di SoundClay {versione} è scaduta: te la ripropongo al prossimo avvio.").format(versione=versione_nuova))
        return scelta

    def avvisa_dell_aggiornamento(self, testo):
        """Un esito dell'aggiornamento, in un messaggio che aspetta l'OK."""
        wx.MessageBox(testo, _("Aggiornamento di SoundClay"), wx.OK | wx.ICON_INFORMATION, self)

    def chiudi_per_aggiornare(self, tentativi=60):
        """GBUtils sta per sostituire SoundClay: i dialoghi aperti si chiudono come annullati, poi la
        finestra si chiude, salvando il lavoro e chiudendo Rack come sempre."""
        if not self:
            return
        aperti = [d for d in wx.GetTopLevelWindows() if isinstance(d, wx.Dialog) and d.IsModal()]
        for dialogo in aperti:
            dialogo.EndModal(wx.ID_CANCEL)
        if aperti and tentativi > 0:
            wx.CallLater(250, self.chiudi_per_aggiornare, tentativi - 1)
            return
        self.Close(force=True)

    def informazioni(self):
        testo = "\n".join([
            _("SoundClay {versione}, un'interfaccia accessibile per VCV Rack.").format(versione=VERSIONE),
            _("Di Gabriele Battaglia (IZ4APU) e ClaudIA."),
            _("VCV è un marchio di VCV; SoundClay non è un prodotto ufficiale VCV."),
            _("Licenza GPL-3.0."),
        ])
        dialogo = DialogoTesto(self, _("Informazioni su SoundClay"), testo)
        dialogo.ShowModal()
        dialogo.Destroy()
