"""La tastiera virtuale: il computer suona come una tastiera MIDI, attraverso il ponte.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 9, nella 0.12.0.

La mappa e i cambi d'ottava sono quelli della Tastiera di Chitabry: la riga di Z, X, C, coi
diesis su S, D, G, è l'ottava base; la riga di Q, W, E, coi diesis sui numeri, l'ottava sopra.
Shift sposta di un'altra ottava, sotto per la riga di Z e sopra per la riga di Q; da F1 a F8 si
sceglie l'ottava base, da 2 a 9, e all'apertura è la 3. La nota è 12 più i semitoni più 12 per
l'ottava: con l'ottava base 3, Z è la nota 48, il Do sotto il Do centrale, e Q la 60.

I tasti si riconoscono dalla posizione, dalla 1.4.3: conta il codice di scansione, che è lo stesso
con qualunque disposizione di tastiera, e non il carattere. Le mappe sono scritte coi caratteri
della tastiera italiana, per leggerle, e SCANSIONE dice dove sta ogni tasto. Prima contava il
carattere, e con un'altra disposizione i segni tacevano e le lettere spostate, come Y e Z sulla
tedesca, portavano le note con sé. La nota suona finché il tasto è giù, alla forza massima, 127; le
ripetizioni di Windows si ignorano, e anche quelle che arrivano come rilascio e nuova pressione:
un rilascio vale solo se lo stesso tasto non torna giù entro la grazia, come in Chitabry.

Le note vanno a SoundClay keyboard, il dispositivo del driver MIDI SoundClay del ponte: le sente
ogni modulo MIDI che lo ascolta, come i MIDI to CV nuovi.

Dalla 0.16.0 la tastiera ha i controlli di una tastiera vera, chiesti da Gabriele: il pitch bend a
molla su Pagina su e Pagina giù, che piega finché il tasto è giù e torna al centro quando si lascia;
la rotella di modulazione, che resta dove la si lascia, prima su Shift+Pagina su e Shift+Pagina giù; il
pedale del sustain, Ctrl tenuto; il volume su Home e Fine, cioè il Level degli Audio 2 della
griglia; la trasposizione a semitoni su F11 e F12; il latch su F9, che lascia accese le note
finché non si ripremono. Rotelle e pedale sono messaggi MIDI, che il ponte 2.10.0 porta a
SoundClay keyboard col comando messaggio.

Dalla 0.16.1 i comandi stanno in un elenco, non in un campo di testo: nei campi NVDA ha comandi
suoi su Pagina su, Pagina giù, Home e Fine, e leggeva la riga a ogni pitch bend.

Dalla 0.19.0 F10 accende e spegne la registrazione dei Recorder, come Ctrl+Shift+R nella griglia.
Il tasto si prende anche quando si alza: lasciato a Windows, F10 aprirebbe il menu di sistema.

Dalla 1.5.1, chiesto da Gabriele il 9 dicembre 2026, la rotella di modulazione sta su due tasti senza
modificatori, uno sopra l'altro a sinistra, dove le tastiere vere hanno le rotelle: il tasto a sinistra
dell'1, la barra rovesciata sulla tastiera italiana, la alza, e Tab la abbassa. Il tasto in alto
conta per posizione, come le note. L'elenco nasce con WANTS_CHARS, perché Tab arrivi a lui e non
alla navigazione del dialogo; Shift+Tab porta ancora al pulsante Chiudi.

Dalla 2.7.0, chiesto da Gabriele il 23 dicembre 2026, la rotella si muove finché il suo tasto è giù,
come il pitch bend, e si ferma appena lo si lascia; prima faceva un passo del 6% a ogni pressione.
La posizione si ricava dal tempo passato, non dal numero dei passi: l'orologio di Windows ne salta, e
così la corsa è dritta lo stesso. Mentre si muove parla solo il braille, la voce quando si ferma.

Dalla 2.8.0 le velocità del pitch bend e della modulazione si scelgono nella finestra Impostazioni, in
percentuale: al 100% sono uguali, quella che il pitch bend ha sempre avuto. Anche il pitch bend va
col tempo passato.

Dalla 3.1.0, chieste da Gabriele il 27 dicembre 2026, ci sono tre manopole, su tre coppie di tasti che non
sono note: 1 e A, 4 e F, 8 e K. Il numero alza e la lettera, due righe sotto, abbassa, finché il tasto è giù,
come la rotella di modulazione, coi suoi stessi bip in fondo alla corsa. Con Shift gli stessi tasti cambiano
la velocità, una per manopola, che SoundClay ricorda. Mandano i CC di manopole.py: arrivano ai cavi dal
MIDI CC to CV di Rack, e ai parametri con Ctrl+M. Che cosa muovono lo sa la finestra principale. Dalla 3.5.0,
issue 27, sono cinque: apostrofo e à, Backspace e Invio, altre due coppie con la stessa forma che non sono note.
"""

import ctypes
import functools
import math
import os
import time

import wx

import manopole
import segnali
from lingua import _, plurale
from numeri import leggibile

FORZA = 127
OTTAVA_INIZIALE = 3
OTTAVA_MINIMA, OTTAVA_MASSIMA = 1, 9
# Per ogni tasto, col carattere che porta sulla tastiera italiana, i semitoni dal Do dell'ottava
# della riga.
NOTE_BASE = {"z": 0, "s": 1, "x": 2, "d": 3, "c": 4, "v": 5, "g": 6, "b": 7, "h": 8, "n": 9, "j": 10, "m": 11,
             ",": 12, "l": 13, ".": 14, "ò": 15, "-": 16}
NOTE_SOPRA = {"q": 0, "2": 1, "w": 2, "3": 3, "e": 4, "r": 5, "5": 6, "t": 7, "6": 8, "y": 9, "7": 10, "u": 11,
              "i": 12, "9": 13, "o": 14, "0": 15, "p": 16, "è": 17, "ì": 18, "+": 19}
# Dove sta ognuno di quei tasti: il codice di scansione, che dice la posizione e non cambia con la
# disposizione. Sulla tastiera tedesca il tasto 0x15, qui la Y, porta la Z, e suona lo stesso La.
SCANSIONE = {"z": 0x2C, "x": 0x2D, "c": 0x2E, "v": 0x2F, "b": 0x30, "n": 0x31, "m": 0x32, ",": 0x33, ".": 0x34, "-": 0x35,
             "s": 0x1F, "d": 0x20, "g": 0x22, "h": 0x23, "j": 0x24, "l": 0x26, "ò": 0x27,
             "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14, "y": 0x15, "u": 0x16, "i": 0x17, "o": 0x18, "p": 0x19,
             "è": 0x1A, "+": 0x1B, "2": 0x03, "3": 0x04, "5": 0x06, "6": 0x07, "7": 0x08, "9": 0x0A, "0": 0x0B, "ì": 0x0D}
# Le due righe per posizione: codice di scansione e semitoni.
RIGA_BASE = {SCANSIONE[carattere]: semitoni for carattere, semitoni in NOTE_BASE.items()}
RIGA_SOPRA = {SCANSIONE[carattere]: semitoni for carattere, semitoni in NOTE_SOPRA.items()}
OTTAVE_FUNZIONE = {wx.WXK_F1 + i: 2 + i for i in range(8)}
# I tasti che l'elenco dei comandi riceve: le frecce per leggerlo.
TASTI_DELL_ELENCO = (wx.WXK_UP, wx.WXK_DOWN, wx.WXK_LEFT, wx.WXK_RIGHT)
# Il tasto a sinistra dell'1, la barra rovesciata italiana, alza la rotella di modulazione; Tab, sotto, la abbassa.
MODULAZIONE_SU = 0x29
NOMI_NOTE = ("Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si")
GRAZIA_MINIMA = 0.06
# Il pitch bend: da 0 a 16383, al centro 8192.
BEND_CENTRO, BEND_MASSIMO = 8192, 16383
# Le rotelle si muovono a ogni giro di un orologio di TICK_BEND millisecondi, che per Windows sono circa
# 31. CORSA sono i secondi di una corsa intera, da un estremo all'altro, al 100%: è la velocità che il
# pitch bend aveva coi passi fissi, misurata il 23 dicembre 2026; dal centro in fondo, la metà.
TICK_BEND = 20
CORSA = 0.94
# Le velocità, in percentuale, della finestra Impostazioni, e il passo delle frecce nei suoi campi.
VELOCITA_MINIMA, VELOCITA_MASSIMA, VELOCITA_NORMALE, PASSO_VELOCITA = 10, 1000, 100, 10
# La rotella di modulazione, il controllo 1, da 0 a 127; il pedale del sustain è il controllo 64.
CC_MODULAZIONE, CC_PEDALE = 1, 64
MODULAZIONE_MASSIMA = 127
# I tasti delle manopole di manopole.py, per posizione: quello di sopra alza, quello due righe sotto abbassa. 1 e A, 4 e
# F, 8 e K, apostrofo e à, Backspace e Invio.
TASTI_DELLE_MANOPOLE = {0x02: (0, 1), 0x1E: (0, -1), 0x05: (1, 1), 0x21: (1, -1), 0x09: (2, 1), 0x25: (2, -1), 0x0C: (3, 1), 0x28: (3, -1),
                        0x0E: (4, 1), 0x1C: (4, -1)}
# Quanti secondi può durare la corsa intera di una manopola, dalla più veloce, e quella di partenza.
CORSE_DELLE_MANOPOLE = (0.5, 1, 2, 5, 10, 20, 40)
CORSA_DI_PARTENZA = 2
# Quanti millisecondi dopo che la manopola si è fermata si chiede a Rack il valore: il MIDI Map lo raggiunge piano.
ATTESA_DEL_VALORE = 250
TRASPOSIZIONE_MASSIMA = 12
# Il volume: il Level dell'Audio 2 va da 0 a 2, e in dB vale 40 per il logaritmo; sotto
# VOLUME_MINIMO_DB si spegne.
PASSO_VOLUME_DB = 3.0
VOLUME_MINIMO_DB = -60.0
LEVEL_MASSIMO = 2.0
_SPI_GETKEYBOARDSPEED = 0x000A
_MAPVK_VK_TO_VSC = 0
# Nei dati di Windows per un tasto: il codice di scansione dal bit 16, e il bit dei tasti estesi.
_BIT_DELLA_SCANSIONE = 16
_TASTO_ESTESO = 1 << 24
# I tasti del tastierino numerico, da 0 alla barra: non suonano.
_VK_NUMPAD0, _VK_DIVIDE = 0x60, 0x6F


def nota_del_tasto(posizione, shift, ottava):
    """La nota MIDI del tasto in quella posizione, cioè con quel codice di scansione, o None se il
    tasto non suona o la nota esce dal MIDI."""
    if posizione in RIGA_BASE:
        semitoni, scarto = RIGA_BASE[posizione], -1 if shift else 0
    elif posizione in RIGA_SOPRA:
        semitoni, scarto = RIGA_SOPRA[posizione], 2 if shift else 1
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


def level_dopo(level, passo_db):
    """Il Level dell'Audio 2 dopo un passo in dB; None se è già al limite. Da spento, alzando,
    riparte da VOLUME_MINIMO_DB; sotto quello, si spegne."""
    if level <= 0:
        return 10 ** (VOLUME_MINIMO_DB / 40) if passo_db > 0 else None
    if passo_db > 0 and level >= LEVEL_MASSIMO:
        return None
    db = 40 * math.log10(level) + passo_db
    if db < VOLUME_MINIMO_DB:
        return 0.0
    return min(LEVEL_MASSIMO, 10 ** (db / 40))


def adesso():
    """I secondi dell'orologio che misura la corsa delle rotelle; le prove ne mettono uno loro."""
    return time.monotonic()


def velocita_valida(valore):
    """La velocità letta dalle impostazioni; quella normale se manca, o se il file dice altro."""
    buona = isinstance(valore, int) and not isinstance(valore, bool) and VELOCITA_MINIMA <= valore <= VELOCITA_MASSIMA
    return valore if buona else VELOCITA_NORMALE


def secondi_della_corsa(velocita):
    """Quanto dura la corsa intera di una rotella a quella velocità, in percentuale."""
    return CORSA * VELOCITA_NORMALE / velocita_valida(velocita)


def corse_valide(corse):
    """Le corse lette dalle impostazioni, in secondi; quella di partenza dove manca o dice altro."""
    lette = corse if isinstance(corse, list) else []
    return [lette[n] if n < len(lette) and lette[n] in CORSE_DELLE_MANOPOLE and not isinstance(lette[n], bool) else CORSA_DI_PARTENZA
            for n in range(len(manopole.NOMI))]


def testo_della_corsa(secondi):
    if secondi == 0.5:
        return _("corsa in mezzo secondo")
    return plurale(secondi, "corsa in {n} secondo", "corsa in {n} secondi")


def byte_del_bend(valore):
    """Il messaggio del pitch bend, sul canale 1: 14 bit, prima i 7 bassi."""
    return 0xE0, valore & 0x7F, valore >> 7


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


def posizione_del_tasto(evento):
    """La posizione del tasto sulla tastiera: il suo codice di scansione, lo stesso con qualunque
    disposizione; 0 se il tasto non ne ha una fra quelle delle note. Windows lo dà insieme al
    tasto; i tasti estesi, come la barra del tastierino, dividono il codice con un tasto delle
    note, e non contano. Un evento senza i dati di Windows, come quelli delle prove, lo ricava dal
    tasto virtuale, nella disposizione in uso. Fuori da Windows vale il carattere, con la mappa
    italiana."""
    if os.name != "nt":
        codice = evento.GetUnicodeKey()
        return SCANSIONE.get(chr(codice).lower(), 0) if codice not in (wx.WXK_NONE, 0) else 0
    dati = evento.GetRawKeyFlags()
    scansione = (dati >> _BIT_DELLA_SCANSIONE) & 0xFF
    if scansione:
        return 0 if dati & _TASTO_ESTESO else scansione
    tasto = evento.GetRawKeyCode()
    if _VK_NUMPAD0 <= tasto <= _VK_DIVIDE:
        return 0
    try:
        return ctypes.windll.user32.MapVirtualKeyW(tasto, _MAPVK_VK_TO_VSC) & 0xFF
    except (AttributeError, OSError):
        return 0


def testo_dei_comandi():
    return "\n".join([
        _("Tastiera virtuale: suona finché il tasto è giù, alla forza massima, e la sente ogni modulo MIDI che ascolta SoundClay keyboard."),
        _("Z, X, C, V, B, N, M, virgola, punto e trattino: Do, Re, Mi, Fa, Sol, La, Si, poi Do, Re e Mi sopra; S, D, G, H, J, L e ò i diesis."),
        _("Q, W, E, R, T, Y, U, I, O, P, è e più: un'ottava sopra, da Do fino al Sol; i diesis sui numeri 2, 3, 5, 6, 7, 9, 0 e ì."),
        _("Conta la posizione dei tasti, non la lettera: i nomi sono quelli della tastiera italiana, e con un'altra disposizione suonano i tasti negli stessi posti."),
        _("Shift: un'ottava sotto sulla riga di Z, un'ottava sopra sulla riga di Q."),
        _("Da F1 a F8: l'ottava base, da 2 a 9; all'apertura è la 3, e Z suona il Do sotto il Do centrale."),
        _("F11 e F12: trasposizione di un semitono giù e su, fino a un'ottava."),
        _("Pagina su e Pagina giù: il pitch bend a molla; la nota si piega finché tieni il tasto e torna al centro quando lo lasci."),
        _("Il tasto a sinistra dell'1, la barra rovesciata, e Tab, sotto di lui: alzano e abbassano la rotella di modulazione finché li tieni giù; lasciato il tasto, la rotella resta lì, e la voce dice la percentuale."),
        _("Cinque manopole, da collegare a quello che vuoi: 1 e A muovono la Manopola 1A, 4 e F la 4F, 8 e K la 8K, apostrofo e à la Apice À, Backspace e Invio la Back Invio; il tasto di sopra alza e quello di sotto abbassa, finché li tieni giù."),
        _("Shift con gli stessi tasti: quanto corre quella manopola; col tasto di sopra di più, con quello di sotto di meno."),
        _("La velocità del pitch bend e quella della modulazione si scelgono nel menu File della finestra principale, alla voce Impostazioni."),
        _("Ctrl tenuto: il pedale del sustain; le note lasciate suonano finché non lo lasci."),
        _("F9: il latch; le note restano accese finché non le ripremi, o premi Spazio."),
        _("Home e Fine: il volume, cioè il Level degli Audio 2 della griglia, di 3 dB per volta."),
        _("F10: accende e spegne la registrazione dei Recorder della griglia, in un file."),
        _("Spazio: spegne tutte le note. Esc chiude la tastiera; Shift+Tab porta al pulsante Chiudi."),
        _("Le frecce Su e Giù leggono queste righe; il display braille mostra la nota suonata."),
    ])


class Rotella:
    """Una rotella da 0 a 127, mossa da due tasti, che resta dove la si lascia: quella di modulazione e, dalla
    3.1.0, le manopole. genitore è la finestra, che tiene l'orologio; corsa sono i secondi da un estremo
    all'altro; mosso(valore) arriva a ogni valore nuovo; in_fondo(verso) una volta sola, arrivando a un estremo o
    spingendo quando ci si è già; ferma() quando si ferma in mezzo e la grazia è passata."""

    def __init__(self, genitore, corsa, grazia, mosso, in_fondo, ferma):
        self.corsa, self.grazia = corsa, grazia
        self.mosso, self.in_fondo, self.ferma = mosso, in_fondo, ferma
        # Il valore mandato, e la posizione esatta da cui viene; i tasti giù, 1 per su e -1 per giù, l'ultimo
        # premuto in fondo; quando si è mossa l'ultima volta; il rilascio che aspetta la grazia; la fine della
        # corsa già detta, 1, -1 o 0.
        self.valore = 0
        self.posizione = 0.0
        self.spinte = []
        self.mossa_alle = 0.0
        self.riposo = None
        self.fine_detta = 0
        self.orologio = wx.Timer(genitore)
        genitore.Bind(wx.EVT_TIMER, lambda _e: self.passo(), self.orologio)

    def metti(self, valore):
        """La mette in una posizione senza mandare niente: è quella che ha già chi la ascolta."""
        self.valore = max(0, min(MODULAZIONE_MASSIMA, round(valore)))
        self.posizione = float(self.valore)

    def spingi(self, verso):
        """Un tasto giù: da adesso si muove, 1 verso il massimo e -1 verso zero. Le ripetizioni di Windows non
        cambiano niente. Con tutti e due i tasti giù vale l'ultimo."""
        if self.riposo is not None:
            self.riposo.Stop()
            self.riposo = None
        if self.spinte and self.spinte[-1] == verso:
            return
        # Se andava dall'altra parte, prima arriva fin dove è adesso.
        self.passo()
        self.spinte = [v for v in self.spinte if v != verso] + [verso]
        self._parti()

    def _parti(self):
        self.mossa_alle = adesso()
        self.orologio.Start(TICK_BEND)
        # Se è già in fondo lo dice subito, e si ferma.
        self.passo()

    def passo(self):
        """La porta dove deve essere adesso, secondo il tempo passato."""
        if not self.spinte:
            return
        verso, ora = self.spinte[-1], adesso()
        fine = MODULAZIONE_MASSIMA if verso > 0 else 0
        corsa = MODULAZIONE_MASSIMA * (ora - self.mossa_alle) / self.corsa
        self.mossa_alle = ora
        self.posizione = max(0.0, min(float(MODULAZIONE_MASSIMA), self.posizione + verso * corsa))
        nuovo = round(self.posizione)
        if nuovo != self.valore:
            self.valore = nuovo
            self.mosso(nuovo)
        if self.posizione != fine:
            self.fine_detta = 0
            return
        self.orologio.Stop()
        if self.fine_detta != verso:
            self.fine_detta = verso
            self.in_fondo(verso)

    def lascia(self, verso):
        """Un tasto su: si ferma subito, senza aspettare la grazia, o andrebbe oltre. La voce invece la
        aspetta: se il tasto torna giù era una ripetizione. Con l'altro tasto ancora giù, riparte dalla sua parte."""
        if verso not in self.spinte:
            return
        self.passo()
        self.spinte.remove(verso)
        if self.spinte:
            self._parti()
            return
        self.orologio.Stop()
        self.riposo = wx.CallLater(max(1, round(self.grazia * 1000)), self.e_ferma)

    def e_ferma(self):
        """È ferma davvero: si dice dove, se non si è già detta la fine della corsa."""
        self.riposo = None
        if not self.fine_detta:
            self.ferma()
        self.fine_detta = 0

    def cambia_corsa(self, corsa):
        # Quello che ha già fatto lo ha fatto alla velocità di prima.
        self.passo()
        self.corsa = corsa

    def blocca(self):
        """La ferma dov'è, senza dire niente: il fuoco è altrove, o la finestra si chiude."""
        self.orologio.Stop()
        if self.riposo is not None:
            self.riposo.Stop()
            self.riposo = None
        self.spinte.clear()
        self.fine_detta = 0


class FinestraTastiera(wx.Dialog):
    """La tastiera virtuale. suona(nota, forza) manda la nota a Rack; forza 0 la spegne. dici e
    braille sono gli annunci della finestra principale. messaggio(*byte) manda a Rack un messaggio
    MIDI, per rotelle e pedale; volume(passo_db) cambia il volume generale e lo dice; registra()
    accende e spegne i Recorder. velocita_bend e velocita_modulazione sono in percentuale. Dalla 3.1.0
    corse_manopole sono i secondi della corsa di ogni manopola, salva_corse(corse) li ricorda, e
    che_cosa_muove(n, richiamo) chiede che cosa muove la manopola n: richiamo(testo, posizione) riceve quello che ha
    mosso, col valore di adesso, vuoto se esce soltanto da un cavo, None se non va da nessuna parte, e la posizione da 0 a 127, o None se non si sa."""

    def __init__(self, genitore, suona, dici, braille, grazia=None, messaggio=None, volume=None, registra=None,
                 velocita_bend=VELOCITA_NORMALE, velocita_modulazione=VELOCITA_NORMALE, corse_manopole=None, salva_corse=None, che_cosa_muove=None):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=_("Tastiera virtuale"), style=STILE_ADATTABILE)
        self.suona, self.dici, self.braille = suona, dici, braille
        self.messaggio = messaggio or (lambda *_byte: None)
        self.volume = volume
        self.registra = registra
        self.corsa_bend = secondi_della_corsa(velocita_bend)
        self.grazia = grazia_del_rilascio() if grazia is None else grazia
        self.ottava = OTTAVA_INIZIALE
        self.trasposizione = 0
        # Il tasto, per codice di Windows, e la sua nota; le note accese, quante volte; i
        # rilasci che aspettano la fine della grazia.
        self.tasti = {}
        self.accese = {}
        self.sospesi = {}
        # Il latch e le note che tiene accese; il pedale; le rotelle.
        self.latch = False
        self.bloccate = set()
        self.pedale_giu = False
        # Il bend mandato, la posizione esatta da cui viene, e quando si è mosso l'ultima volta.
        self.bend = BEND_CENTRO
        self.posizione_bend = float(BEND_CENTRO)
        self.piegato_alle = 0.0
        self.verso_bend = 0
        self.molla = None
        self.modulazione = Rotella(self, secondi_della_corsa(velocita_modulazione), self.grazia, self._modulazione_mossa, self._modulazione_in_fondo,
                                   lambda: self.dici(self._testo_modulazione()))
        self.salva_corse = salva_corse or (lambda _corse: None)
        self.che_cosa_muove = che_cosa_muove or (lambda _n, richiamo: richiamo(None, None))
        self.manopole = [Rotella(self, corsa, self.grazia, functools.partial(self._manopola_mossa, n), functools.partial(self._manopola_in_fondo, n),
                                 functools.partial(self._di_la_manopola, n)) for n, corsa in enumerate(corse_valide(corse_manopole))]
        # Le manopole già toccate da quando la tastiera è aperta; quelle ferme di cui dire il valore, col verso se sono
        # in fondo; l'attesa prima di chiederlo a Rack; e quelle già chieste, con la frase quando arriva.
        self.toccate = set()
        self.da_dire = {}
        self.attesa_del_valore = None
        self.in_arrivo = {}
        self.orologio_bend = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda _e: self._passo_bend(), self.orologio_bend)
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(pannello, label=_("Tastiera:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        # Un elenco, non un campo di testo: in un campo NVDA ha comandi suoi su Pagina su, Pagina
        # giù, Home e Fine, e dopo il tasto legge la riga anche se il cursore non si muove.
        # WANTS_CHARS: Tab arriva all'elenco, che ne fa la rotella di modulazione, e non al dialogo.
        self.area = wx.ListBox(pannello, choices=testo_dei_comandi().split("\n"), style=wx.LB_SINGLE | wx.WANTS_CHARS)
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
        self.area.SetSelection(0)
        self.area.SetFocus()
        # Le manopole ripartono da dove le ha lasciate la patch: al primo tocco il suono non salta.
        for n in range(len(self.manopole)):
            self.che_cosa_muove(n, functools.partial(self._posizione_della_manopola, n))

    # I tasti

    def giu(self, evento):
        codice = evento.GetKeyCode()
        ripetizione = evento.IsAutoRepeat()
        if codice == wx.WXK_ESCAPE:
            self.chiudi()
            return
        if codice == wx.WXK_CONTROL:
            self.premi_pedale(True)
            return
        # Ctrl è il pedale: con Ctrl giù si suona lo stesso. Alt resta a Windows.
        if evento.AltDown() or evento.MetaDown():
            evento.Skip()
            return
        if codice == wx.WXK_TAB:
            if evento.ShiftDown():
                self.area.Navigate(wx.NavigationKeyEvent.IsBackward)
            else:
                self.modulazione.spingi(-1)
            return
        posizione = posizione_del_tasto(evento)
        if posizione == MODULAZIONE_SU:
            self.modulazione.spingi(1)
            return
        if posizione in TASTI_DELLE_MANOPOLE:
            self.tasto_della_manopola(*TASTI_DELLE_MANOPOLE[posizione], evento.ShiftDown(), ripetizione)
            return
        if codice in (wx.WXK_PAGEUP, wx.WXK_PAGEDOWN):
            self.piega(1 if codice == wx.WXK_PAGEUP else -1)
            return
        if codice in (wx.WXK_HOME, wx.WXK_END):
            self.cambia_volume(1 if codice == wx.WXK_HOME else -1)
            return
        if codice in OTTAVE_FUNZIONE:
            self.cambia_ottava(OTTAVE_FUNZIONE[codice])
            return
        if codice in (wx.WXK_F11, wx.WXK_F12):
            self.trasponi(1 if codice == wx.WXK_F12 else -1)
            return
        if codice == wx.WXK_F9:
            if not ripetizione:
                self.cambia_latch()
            return
        if codice == wx.WXK_F10:
            if not ripetizione:
                self.accendi_registrazione()
            return
        if codice == wx.WXK_SPACE:
            if not ripetizione:
                self.spegni_tutto()
                import suoni
                suoni.suona("note_spente")
                self.dici(_("Note spente"))
            return
        nota = nota_del_tasto(posizione, evento.ShiftDown(), self.ottava)
        if nota is None:
            # All'elenco vanno solo i tasti che lo leggono e Tab: una lettera muta, nell'elenco,
            # salterebbe alla riga che comincia con lei.
            if codice in TASTI_DELL_ELENCO:
                evento.Skip()
            return
        nota += self.trasposizione
        if 0 <= nota <= 127:
            self.premi(evento.GetRawKeyCode(), nota, ripetizione)

    def su(self, evento):
        codice = evento.GetKeyCode()
        if codice == wx.WXK_CONTROL:
            self.premi_pedale(False)
            return
        if codice in (wx.WXK_PAGEUP, wx.WXK_PAGEDOWN):
            self.lascia_bend()
            return
        if codice == wx.WXK_F10:
            return
        posizione = posizione_del_tasto(evento)
        if codice == wx.WXK_TAB or posizione == MODULAZIONE_SU:
            self.modulazione.lascia(-1 if codice == wx.WXK_TAB else 1)
            return
        if posizione in TASTI_DELLE_MANOPOLE:
            n, verso = TASTI_DELLE_MANOPOLE[posizione]
            self.manopole[n].lascia(verso)
            return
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
        if self.latch and nota in self.bloccate:
            # Col latch, ripremere una nota accesa la spegne; il suo rilascio non fa niente.
            self.tasti[tasto] = None
            self.bloccate.discard(nota)
            self.spegni(nota)
            self.braille(_("{nota} spenta").format(nota=nome_nota(nota)))
            return None
        self.tasti[tasto] = nota
        self.accendi(nota)
        if self.latch:
            self.bloccate.add(nota)
        self.braille(_("{nota}, {hz} Hz, ottava {ottava}").format(nota=nome_nota(nota), hz=leggibile(f"{frequenza(nota):.1f}"), ottava=self.ottava))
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
        if nota is None:
            return
        if self.latch:
            # Col latch la nota resta accesa, anche se era giù prima di accenderlo.
            self.bloccate.add(nota)
            return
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
        """Tutto a riposo: note spente, latch vuoto, pedale su, pitch bend al centro. La rotella
        di modulazione resta dov'è, come su una tastiera vera."""
        for sospeso in self.sospesi.values():
            sospeso.Stop()
        self.sospesi.clear()
        self.tasti.clear()
        self.bloccate.clear()
        self.premi_pedale(False)
        if self.molla is not None or self.verso_bend or self.bend != BEND_CENTRO:
            self.al_centro()
        self.ferma_le_rotelle()
        for nota in list(self.accese):
            self.suona(nota, 0)
        self.accese.clear()

    def cambia_ottava(self, ottava):
        import suoni
        if ottava != self.ottava:
            suoni.suona("ottava_su" if ottava > self.ottava else "ottava_giu")
        self.ottava = ottava
        self.dici(_("Ottava base {ottava}").format(ottava=ottava))

    def trasponi(self, verso):
        import suoni
        nuova = max(-TRASPOSIZIONE_MASSIMA, min(TRASPOSIZIONE_MASSIMA, self.trasposizione + verso))
        if nuova == self.trasposizione:
            suoni.suona("limite_parametro")
            self.dici(_("Trasposizione al limite, {n:+d} semitoni").format(n=nuova))
            return
        suoni.suona("trasposizione_su" if nuova > self.trasposizione else "trasposizione_giu")
        self.trasposizione = nuova
        self.dici(_("Trasposizione {n:+d}").format(n=nuova) if nuova else _("Nessuna trasposizione"))

    def cambia_latch(self):
        self.latch = not self.latch
        if not self.latch:
            # Spento il latch, si spengono le note che teneva, non quelle coi tasti ancora giù.
            tenute = set(self.tasti.values())
            for nota in self.bloccate - tenute:
                self.spegni(nota)
            self.bloccate.clear()
        import suoni
        suoni.suona("latch_acceso" if self.latch else "latch_spento")
        self.dici(_("Latch acceso") if self.latch else _("Latch spento"))

    # Il pedale e le rotelle

    def premi_pedale(self, giu):
        if giu == self.pedale_giu:
            return
        self.pedale_giu = giu
        self.messaggio(0xB0, CC_PEDALE, 127 if giu else 0)
        self.braille(_("Pedale giù") if giu else _("Pedale su"))

    def piega(self, verso):
        """Pagina su o giù: il pitch bend comincia a salire o a scendere, finché il tasto è giù.
        Le ripetizioni di Windows, e un ritorno giù dentro la grazia, non cambiano niente."""
        if self.molla is not None:
            self.molla.Stop()
            self.molla = None
        if verso == self.verso_bend:
            return
        # Se andava dall'altra parte, prima arriva fin dove è adesso.
        self._passo_bend()
        self.verso_bend = verso
        self.piegato_alle = adesso()
        if not self.orologio_bend.IsRunning():
            self.orologio_bend.Start(TICK_BEND)

    def _passo_bend(self):
        """Porta il bend dove deve essere adesso, secondo il tempo passato, come la rotella."""
        fine = BEND_MASSIMO if self.verso_bend > 0 else 0
        if self.verso_bend == 0 or self.bend == fine:
            self.orologio_bend.Stop()
            return
        ora = adesso()
        corsa = BEND_MASSIMO * (ora - self.piegato_alle) / self.corsa_bend
        self.piegato_alle = ora
        self.posizione_bend = max(0.0, min(float(BEND_MASSIMO), self.posizione_bend + self.verso_bend * corsa))
        nuovo = round(self.posizione_bend)
        if nuovo == self.bend:
            return
        self.bend = nuovo
        self.messaggio(*byte_del_bend(self.bend))
        self.braille(_("Pitch bend {p:+d}%").format(p=round((self.bend - BEND_CENTRO) / (BEND_MASSIMO - BEND_CENTRO) * 100)))

    def lascia_bend(self):
        """Pagina su o giù lasciata: dopo la grazia, la molla riporta il bend al centro."""
        if self.verso_bend and self.molla is None:
            self.molla = wx.CallLater(max(1, round(self.grazia * 1000)), self.al_centro)

    def al_centro(self):
        if self.molla is not None:
            self.molla.Stop()
            self.molla = None
        self.orologio_bend.Stop()
        self.verso_bend = 0
        self.posizione_bend = float(BEND_CENTRO)
        if self.bend != BEND_CENTRO:
            self.bend = BEND_CENTRO
            self.messaggio(*byte_del_bend(self.bend))
            self.braille(_("Pitch bend al centro"))

    def _modulazione_mossa(self, valore):
        self.messaggio(0xB0, CC_MODULAZIONE, valore)
        self.braille(self._testo_modulazione())

    def _modulazione_in_fondo(self, verso):
        import suoni
        suoni.suona("modulazione_al_massimo" if verso > 0 else "modulazione_a_zero")
        self.dici(_("Modulazione al massimo") if verso > 0 else _("Modulazione a zero"))

    def _testo_modulazione(self):
        return _("Modulazione {p}%").format(p=round(self.modulazione.valore / MODULAZIONE_MASSIMA * 100))

    def ferma_le_rotelle(self):
        self._dimentica_i_valori()
        for rotella in (self.modulazione, *self.manopole):
            rotella.blocca()

    # Le manopole, dalla 3.1.0

    def tasto_della_manopola(self, n, verso, shift, ripetizione):
        if shift:
            # Un colpo, un gradino: tenere il tasto non ne fa altri.
            if not ripetizione:
                self.cambia_corsa(n, verso)
            return
        # Lasciato Shift col tasto ancora giù, Windows continua a ripeterlo: non è una spinta.
        if ripetizione and verso not in self.manopole[n].spinte:
            return
        self.toccate.add(n)
        self.manopole[n].spingi(verso)

    def cambia_corsa(self, n, verso):
        """Shift e un tasto della manopola: 1 la fa correre di più, -1 di meno, un gradino per volta."""
        import suoni
        self._dimentica_i_valori()
        manopola = self.manopole[n]
        nuovo = max(0, min(len(CORSE_DELLE_MANOPOLE) - 1, CORSE_DELLE_MANOPOLE.index(manopola.corsa) - verso))
        manopola.cambia_corsa(CORSE_DELLE_MANOPOLE[nuovo])
        testo = f"{manopole.nome(n)}, {testo_della_corsa(manopola.corsa)}"
        if nuovo == 0 or nuovo == len(CORSE_DELLE_MANOPOLE) - 1:
            suoni.suona("modulazione_al_massimo" if nuovo == 0 else "modulazione_a_zero")
            testo += ", " + (_("la più veloce") if nuovo == 0 else _("la più lenta"))
        self.dici(testo)
        self.salva_corse([m.corsa for m in self.manopole])

    def _testo_manopola(self, n):
        return _("{manopola} {p}%").format(manopola=manopole.nome(n), p=round(self.manopole[n].valore / MODULAZIONE_MASSIMA * 100))

    def _manopola_mossa(self, n, valore):
        # Si muove davvero: quello che si stava per dire di lei è vecchio. Un tasto tenuto in fondo non la muove più.
        self.da_dire.pop(n, None)
        if self.in_arrivo.pop(n, None) is not None:
            self._di_quelle_arrivate()
        self.messaggio(0xB0, manopole.CC[n], valore)
        self.braille(self._testo_manopola(n))

    def _manopola_in_fondo(self, n, verso):
        import suoni
        suoni.suona("modulazione_al_massimo" if verso > 0 else "modulazione_a_zero")
        self._di_la_manopola(n, verso)

    def _di_la_manopola(self, n, verso=0):
        """La manopola si è fermata: la voce dice quello che ha mosso, col valore vero, appena Rack ce l'ha. Se se ne
        fermano più d'una quasi insieme, in una frase sola."""
        self.da_dire[n] = verso
        if self.attesa_del_valore is not None:
            self.attesa_del_valore.Stop()
        self.attesa_del_valore = wx.CallLater(ATTESA_DEL_VALORE, self._chiedi_i_valori)

    def _dimentica_i_valori(self):
        """Di quelle ferme non si dice più niente: è arrivato altro da sentire, o la tastiera si chiude."""
        if self.attesa_del_valore is not None:
            self.attesa_del_valore.Stop()
        self.attesa_del_valore, self.in_arrivo = None, {}
        self.da_dire.clear()

    def _chiedi_i_valori(self):
        self.attesa_del_valore = None
        # Una che non ha ancora avuto risposta si richiede insieme alle altre.
        versi = {**{n: verso for n, (verso, _frase) in self.in_arrivo.items()}, **self.da_dire}
        self.da_dire.clear()
        questi = self.in_arrivo = {n: (verso, None) for n, verso in versi.items()}

        def arrivato(n, testo, _posizione):
            if not self or self.in_arrivo is not questi or n not in questi:
                return
            questi[n] = (versi[n], self._frase_della_manopola(n, versi[n], testo))
            self._di_quelle_arrivate()
        for n in sorted(versi):
            self.che_cosa_muove(n, functools.partial(arrivato, n))

    def _di_quelle_arrivate(self):
        """Quando di tutte quelle chieste c'è la frase, si dicono insieme."""
        frasi = [frase for _n, (_verso, frase) in sorted(self.in_arrivo.items())]
        if frasi and None not in frasi:
            self.in_arrivo = {}
            self.dici(". ".join(frasi))

    def _frase_della_manopola(self, n, verso, testo):
        """"Frequency: 440 Hz", "Frequency: 440 Hz, Manopola 1A al massimo", perché in fondo c'è lei, e non sempre il
        parametro; "Manopola 1A 45%, 4.5 V", "Manopola 1A al massimo, non è collegata". testo è quello
        dei parametri mossi con Ctrl+M, vuoto se la manopola esce soltanto da un cavo, None se non va da nessuna parte."""
        fine = {1: _("al massimo"), -1: _("a zero")}.get(verso, "")
        frase = f"{manopole.nome(n)} {fine}" if fine else self._testo_manopola(n)
        if testo:
            return f"{testo}, {frase}" if fine else testo
        if testo is None:
            return _("{frase}, non è collegata").format(frase=frase)
        return f"{frase}, {segnali.volt(self.manopole[n].valore / MODULAZIONE_MASSIMA * 10)}"

    def _posizione_della_manopola(self, n, _testo, posizione):
        if self and posizione is not None and n not in self.toccate:
            self.manopole[n].metti(posizione)

    def accendi_registrazione(self):
        if self.registra is None:
            self.dici(_("La registrazione non si comanda da qui"))
            return
        self.registra()

    def cambia_volume(self, verso):
        if self.volume is None:
            self.dici(_("Il volume non si regola da qui"))
            return
        self.volume(verso * PASSO_VOLUME_DB)

    def _fuoco_perso(self, evento):
        # Con il fuoco altrove i rilasci non arrivano più: niente note appese.
        self.spegni_tutto()
        evento.Skip()

    def chiudi(self):
        self.spegni_tutto()
        self.orologio_bend.Stop()
        if self.IsModal():
            self.EndModal(wx.ID_CLOSE)
        else:
            self.Destroy()
