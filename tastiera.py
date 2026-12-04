"""La tastiera virtuale: il computer suona come una tastiera MIDI, attraverso il ponte.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 9, nella 0.12.0.

La mappa e i cambi d'ottava sono quelli della Tastiera di Chitabry: la riga di Z, X, C, coi
diesis su S, D, G, è l'ottava base; la riga di Q, W, E, coi diesis sui numeri, l'ottava sopra.
Shift sposta di un'altra ottava, sotto per la riga di Z e sopra per la riga di Q; da F1 a F8 si
sceglie l'ottava base, da 2 a 9, e all'apertura è la 3. La nota è 12 più i semitoni più 12 per
l'ottava: con l'ottava base 3, Z è la nota 48, il Do sotto il Do centrale, e Q la 60.

I tasti si riconoscono dal carattere che danno senza Shift, nella disposizione di tastiera in uso:
la mappa è quella italiana. La nota suona finché il tasto è giù, alla forza massima, 127; le
ripetizioni di Windows si ignorano, e anche quelle che arrivano come rilascio e nuova pressione:
un rilascio vale solo se lo stesso tasto non torna giù entro la grazia, come in Chitabry.

Le note vanno a SoundClay keyboard, il dispositivo del driver MIDI SoundClay del ponte: le sente
ogni modulo MIDI che lo ascolta, come i MIDI to CV nuovi.
"""

import ctypes
import os

import wx

from lingua import _

FORZA = 127
OTTAVA_INIZIALE = 3
OTTAVA_MINIMA, OTTAVA_MASSIMA = 1, 9
# Per ogni tasto, col suo carattere senza Shift, i semitoni dal Do dell'ottava della riga.
RIGA_BASE = {"z": 0, "s": 1, "x": 2, "d": 3, "c": 4, "v": 5, "g": 6, "b": 7, "h": 8, "n": 9, "j": 10, "m": 11,
             ",": 12, "l": 13, ".": 14, "ò": 15, "-": 16}
RIGA_SOPRA = {"q": 0, "2": 1, "w": 2, "3": 3, "e": 4, "r": 5, "5": 6, "t": 7, "6": 8, "y": 9, "7": 10, "u": 11,
              "i": 12, "9": 13, "o": 14, "0": 15, "p": 16, "è": 17, "ì": 18, "+": 19}
OTTAVE_FUNZIONE = {wx.WXK_F1 + i: 2 + i for i in range(8)}
NOMI_NOTE = ("Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si")
GRAZIA_MINIMA = 0.06
_SPI_GETKEYBOARDSPEED = 0x000A
_MAPVK_VK_TO_CHAR = 2


def nota_del_tasto(carattere, shift, ottava):
    """La nota MIDI del tasto, o None se il tasto non suona o la nota esce dal MIDI."""
    if carattere in RIGA_BASE:
        semitoni, scarto = RIGA_BASE[carattere], -1 if shift else 0
    elif carattere in RIGA_SOPRA:
        semitoni, scarto = RIGA_SOPRA[carattere], 2 if shift else 1
    else:
        return None
    ottava = min(OTTAVA_MASSIMA, max(OTTAVA_MINIMA, ottava + scarto))
    nota = 12 + semitoni + 12 * ottava
    return nota if nota <= 127 else None


def nome_nota(nota):
    """Il nome della nota, col numero d'ottava: la 60, il Do centrale, è Do4."""
    return f"{NOMI_NOTE[nota % 12]}{nota // 12 - 1}"


def frequenza(nota):
    return 440.0 * 2 ** ((nota - 69) / 12)


def grazia_del_rilascio():
    """L'attesa prima di dare per lasciato un tasto, in secondi: una volta e mezza l'intervallo
    di ripetizione scelto in Windows, almeno GRAZIA_MINIMA."""
    if os.name != "nt":
        return GRAZIA_MINIMA
    velocita = ctypes.c_uint(31)
    try:
        ctypes.windll.user32.SystemParametersInfoW(_SPI_GETKEYBOARDSPEED, 0, ctypes.byref(velocita), 0)
    except (AttributeError, OSError):
        return GRAZIA_MINIMA
    # Da 0, circa 2,5 ripetizioni al secondo, a 31, circa 30.
    ripetizioni = 2.5 + min(31, velocita.value) * 27.5 / 31
    return max(GRAZIA_MINIMA, 1.5 / ripetizioni)


def carattere_del_tasto(evento):
    """Il carattere del tasto senza Shift, nella disposizione in uso, minuscolo; "" se non ne dà."""
    if os.name == "nt":
        tasto = evento.GetRawKeyCode()
        try:
            valore = ctypes.windll.user32.MapVirtualKeyW(tasto, _MAPVK_VK_TO_CHAR) & 0x7FFFFFFF
        except (AttributeError, OSError):
            valore = 0
        if valore:
            return chr(valore).lower()
    codice = evento.GetUnicodeKey()
    return chr(codice).lower() if codice not in (wx.WXK_NONE, 0) else ""


def testo_dei_comandi():
    return "\n".join([
        _("Tastiera virtuale: suona finché il tasto è giù, alla forza massima, e la sente ogni modulo MIDI che ascolta SoundClay keyboard."),
        _("Z, X, C, V, B, N, M, virgola, punto e trattino: Do, Re, Mi, Fa, Sol, La, Si, poi Do, Re e Mi sopra; S, D, G, H, J, L e ò i diesis."),
        _("Q, W, E, R, T, Y, U, I, O, P, è e più: un'ottava sopra, da Do fino al Sol; i diesis sui numeri 2, 3, 5, 6, 7, 9, 0 e ì."),
        _("Shift: un'ottava sotto sulla riga di Z, un'ottava sopra sulla riga di Q."),
        _("Da F1 a F8: l'ottava base, da 2 a 9; all'apertura è la 3, e Z suona il Do sotto il Do centrale."),
        _("Spazio: spegne tutte le note. Esc chiude la tastiera."),
        _("Le frecce leggono questo testo; il display braille mostra la nota suonata."),
    ])


class FinestraTastiera(wx.Dialog):
    """La tastiera virtuale. suona(nota, forza) manda la nota a Rack; forza 0 la spegne. dici e
    braille sono gli annunci della finestra principale."""

    def __init__(self, genitore, suona, dici, braille, grazia=None):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=_("Tastiera virtuale"), style=STILE_ADATTABILE)
        self.suona, self.dici, self.braille = suona, dici, braille
        self.grazia = grazia_del_rilascio() if grazia is None else grazia
        self.ottava = OTTAVA_INIZIALE
        # Il tasto, per codice di Windows, e la sua nota; le note accese, quante volte; i
        # rilasci che aspettano la fine della grazia.
        self.tasti = {}
        self.accese = {}
        self.sospesi = {}
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(pannello, label=_("Tastiera:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        self.area = wx.TextCtrl(pannello, value=testo_dei_comandi(), style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP)
        self.area.SetMinSize(self.FromDIP(wx.Size(600, 300)))
        sizer.Add(self.area, 1, wx.EXPAND | wx.ALL, 6)
        chiudi = wx.Button(pannello, wx.ID_CLOSE, label=_("Chiudi"))
        sizer.Add(chiudi, 0, wx.ALL, 6)
        pannello.SetSizer(sizer)
        self.SetEscapeId(wx.ID_CLOSE)
        chiudi.Bind(wx.EVT_BUTTON, lambda _e: self.chiudi())
        self.area.Bind(wx.EVT_KEY_DOWN, self.giu)
        self.area.Bind(wx.EVT_KEY_UP, self.su)
        self.area.Bind(wx.EVT_KILL_FOCUS, self._fuoco_perso)
        self.Bind(wx.EVT_CLOSE, lambda _e: self.chiudi())
        adatta_finestra(self, pannello, (640, 480))
        self.Maximize()
        self.area.SetInsertionPoint(0)
        self.area.SetFocus()

    # I tasti

    def giu(self, evento):
        codice = evento.GetKeyCode()
        if codice == wx.WXK_ESCAPE:
            self.chiudi()
            return
        if evento.ControlDown() or evento.AltDown() or evento.MetaDown():
            evento.Skip()
            return
        if codice in OTTAVE_FUNZIONE:
            self.cambia_ottava(OTTAVE_FUNZIONE[codice])
            return
        if codice == wx.WXK_SPACE:
            if not evento.IsAutoRepeat():
                self.spegni_tutto()
                self.dici(_("Note spente"))
            return
        nota = nota_del_tasto(carattere_del_tasto(evento), evento.ShiftDown(), self.ottava)
        if nota is None:
            evento.Skip()
            return
        self.premi(evento.GetRawKeyCode(), nota, evento.IsAutoRepeat())

    def su(self, evento):
        if not self.lascia(evento.GetRawKeyCode()):
            evento.Skip()

    def premi(self, tasto, nota, ripetizione=False):
        """Un tasto giù: suona la sua nota, se non è già giù. Restituisce la nota accesa, o None."""
        sospeso = self.sospesi.pop(tasto, None)
        if sospeso is not None:
            # Torna giù dentro la grazia: era una ripetizione, e la nota continua.
            sospeso.Stop()
            return None
        if ripetizione or tasto in self.tasti:
            return None
        self.tasti[tasto] = nota
        self.accendi(nota)
        self.braille(_("{nota}, {hz} Hz, ottava {ottava}").format(nota=nome_nota(nota), hz=f"{frequenza(nota):.1f}", ottava=self.ottava))
        return nota

    def lascia(self, tasto):
        """Un tasto su: il rilascio vale dopo la grazia. Falso se il tasto non suonava."""
        if tasto not in self.tasti or tasto in self.sospesi:
            return tasto in self.tasti
        self.sospesi[tasto] = wx.CallLater(max(1, round(self.grazia * 1000)), self.rilascia, tasto)
        return True

    def rilascia(self, tasto):
        self.sospesi.pop(tasto, None)
        nota = self.tasti.pop(tasto, None)
        if nota is not None:
            self.spegni(nota)

    # Le note

    def accendi(self, nota):
        # Due tasti possono dare la stessa nota, come la virgola e la Q: si spegne con l'ultimo.
        self.accese[nota] = self.accese.get(nota, 0) + 1
        if self.accese[nota] == 1:
            self.suona(nota, FORZA)

    def spegni(self, nota):
        quante = self.accese.get(nota, 0) - 1
        if quante > 0:
            self.accese[nota] = quante
            return
        self.accese.pop(nota, None)
        self.suona(nota, 0)

    def spegni_tutto(self):
        for sospeso in self.sospesi.values():
            sospeso.Stop()
        self.sospesi.clear()
        self.tasti.clear()
        for nota in list(self.accese):
            self.suona(nota, 0)
        self.accese.clear()

    def cambia_ottava(self, ottava):
        self.ottava = ottava
        self.dici(_("Ottava base {ottava}").format(ottava=ottava))

    def _fuoco_perso(self, evento):
        # Con il fuoco altrove i rilasci non arrivano più: niente note appese.
        self.spegni_tutto()
        evento.Skip()

    def chiudi(self):
        self.spegni_tutto()
        if self.IsModal():
            self.EndModal(wx.ID_CLOSE)
        else:
            self.Destroy()
