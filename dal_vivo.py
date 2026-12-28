"""Il collegamento dal vivo: la griglia comanda Rack attraverso il ponte.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 5.

Tutto il traffico col ponte passa da un filo solo, che prende le richieste da una coda e le
esegue in ordine: la finestra non aspetta mai Rack, nemmeno all'avvio, che con cinquanta plugin
dura qualche secondo. Le notizie tornano alla finestra con la funzione notifica, chiamata dal
filo del collegamento: la finestra la avvolge in wx.CallAfter.

Ogni richiesta porta una fotografia della griglia presa al momento: il filo non legge mai la
griglia mentre la finestra la cambia. La disposizione in Rack segue le colonne: ogni colonna
comincia dove finisce la più larga della colonna precedente, e una colonna vuota occupa
LARGHEZZA_VUOTA HP. Così nella patch l'ordine da sinistra è quello delle colonne, e i buchi
restano. Dalla 2.6.1, in una riga, un modulo con un vicino nella casa a sinistra non parte
dall'inizio della colonna ma lo tocca: un espansore parla solo col modulo a cui è attaccato, e un
vuoto, dove la colonna era più larga di lui, li staccava. La riga più alta della griglia è la prima fila di Rack; il ponte sta in una fila sua,
sopra le altre.

I cavi, dalla tappa 7, seguono gli oggetti: si collegano dopo che i due moduli sono nati, e al
riavvio rinascono dopo tutti gli oggetti. Togliendo un modulo, Rack toglie da sé i suoi cavi.

Dalla 0.9.0, i preset: esporta chiede a Rack la patch intera, col suo stato, e carica mette in
Rack la griglia di un preset aperto. Un oggetto aperto da un preset nasce dal suo modulo salvato,
coi parametri e i dati, poi riprende i valori cambiati.

Dalla 0.12.0 un modulo MIDI nuovo nasce in ascolto di SoundClay keyboard, la tastiera virtuale,
e le porte audio e MIDI scelte nel Fronte restano nell'oggetto: rinascendo, il modulo le riprende.
Il comando nota porta a Rack le note della tastiera virtuale.

Dalla 0.13.0, col ponte 2.9.0, SoundClay keyboard raccoglie anche una tastiera MIDI vera: il
comando tastiera la sceglie, e il ponte ne inoltra i messaggi. La scelta si ricorda per nome, in
tastiera_vera, e a ogni avvio di Rack si cerca la tastiera con quel nome fra quelle collegate.

Dalla 0.14.0 la scheda audio scelta nel Fronte di un modulo audio si ricorda, per nome, in
scheda_audio, e i moduli audio nuovi, come l'Audio 2 delle griglie nuove, nascono su di lei.

Dalla 0.16.0, col ponte 2.10.0, il comando messaggio porta a SoundClay keyboard le rotelle e il
pedale della tastiera virtuale, e opzioni cambia le voci del menu dei moduli, come la polifonia
del MIDI to CV; l'oggetto le ricorda in opzioni, e rinascendo il modulo le riprende.

Dalla 0.19.0, col ponte 2.11.0, registra accende e spegne i VCV Recorder: il ponte simula il
clic sul loro pulsante Record, che il Recorder non legge come parametro. Se uno registra già,
registra li spegne tutti; altrimenti li accende tutti, dopo aver creato la cartella del file.
Un modulo nuovo, non da un preset, nasce con le opzioni di partenza di opzioni_moduli, come il
file del Recorder.

Dalla 0.19.2 i testi dei valori e dei display che arrivano da Rack perdono gli zeri inutili dei
decimali, come 3.000 Hz, che NVDA leggeva tremila: lo fa leggibile, di numeri.py.

Dalla 2.4.0, prima di far nascere in Rack gli oggetti di un preset, si guarda che cosa ascoltano
i loro ingressi MIDI: la tastiera QWERTY di Rack, che senza la sua finestra non suona, nessun
dispositivo, o uno che su questo computer non c'è, diventano SoundClay keyboard.

Notizie: avviato {rack, moduli, tastiera, scheda, passati}, tastiere_passate [(casa, nome)...], non_avviato motivo, rack_assente percorso, caduto motivo, errore testo, stato {...},
caricato numero, scheda_audio {...}, scheda_assente {...}, schede_accordate {...}, chiuso.
"""

import collections
import contextlib
import copy
import os
import queue
import re
import secrets
import threading
import time
import traceback

import manopole
import mappature
import menu_modulo
import opzioni_moduli
import patch_vcv
import playlist
from lingua import _, plurale
from numeri import leggibile
from rack import (
    PONTE_MINIMO,
    RACK_PREDEFINITO,
    PonteCaduto,
    Rack,
    RackAssente,
    RackGiaAperto,
    controlla_ponte,
    installa_ponte,
    ponte_vecchio,
    versione_installata,
    versione_ponte,
)

LARGHEZZA_VUOTA = 4
RIGA_DEL_PONTE = -1
# Dalla 2.6.1 un modulo nasce lontano da tutti, in una fila sua da questa in poi, e _disponi lo porta
# al suo posto: nascendo accanto a uno qualunque, un espansore gli si attaccherebbe per un momento.
FILA_DI_ATTESA = 1000
NOME_PATCH = "soundclay_sessione.vcv"
# Gli stati di Rack, in stato_rack: chi li confronta usa queste costanti, e il testo da mostrare
# lo dà nome_stato.
FERMO, IN_AVVIO, IN_FUNZIONE, CADUTO, NON_AVVIATO = "fermo", "in avvio", "in funzione", "caduto", "non avviato"
# Le tracce degli errori imprevisti del filo, nella cartella utente di Rack per SoundClay.
FILE_ERRORI = "errori_soundclay.txt"
# Quanto resta giù un pulsante premuto con Spazio, in secondi.
# F8: quanti secondi si aspetta prima di leggere una misura cominciata, e quante volte al massimo.
ATTESA_MISURA, MISURE_AL_MASSIMO = 0.4, 3
# I LED, per F9: ogni quanto si guarda se la misura basta, e per quante volte. Il ponte ne tiene quattro secondi.
ATTESA_LED, LETTURE_DEI_LED = 0.2, 26
TEMPO_PULSANTE = 0.1
# Il Recorder cambia stato al passo seguente del motore, e la sua luce poco dopo: si guarda
# di nuovo dopo questo tempo, in secondi.
TEMPO_REGISTRAZIONE = 0.3
# Ogni quanti secondi si guarda se un Player è partito, o se ha finito di sfumare, e quante volte per la partenza. La
# dissolvenza arriva a 10 secondi: oltre l'attesa più lunga la registrazione si ferma lo stesso.
ATTESA_DEL_PLAYER = 0.15
PROVE_DEL_PLAYER = 10
SFUMATURA_PIU_LUNGA = 12
# Quanto si aspetta una voce del menu del modulo: può aprire un dialogo di Windows, come quello per
# scegliere un file, che resta aperto quanto vuole chi lo usa. Dieci minuti, poi Rack è caduto.
ATTESA_MENU = 600.0
# Dalla 1.20.0, voce 13 del piano: ogni quanti secondi il filo guarda il carico del motore, per
# dire da solo quando supera il 100%, e quanti secondi devono passare fra un avviso e l'altro.
# None spegne la sorveglianza: le prove che non la riguardano non la vogliono.
OGNI_QUANTO_IL_CARICO = 2.0
AVVISO_DEL_CARICO = 10.0
# Dalla 1.21.0, voce 14 del piano: le frequenze del motore del menu Engine di Rack, 44.1 e 48 kHz
# per le potenze di 2 da un quarto a sedici volte, da 11.025 a 768 kHz; 0 è Automatica.
FREQUENZE_DEL_MOTORE = tuple(base * 2.0 ** potenza for potenza in range(-2, 5) for base in (44100.0, 48000.0))


def testo_frequenza(frequenza):
    """Dalla 1.21.0: "Automatica, come la scheda audio", o la frequenza come la scrive Rack, "44.1 kHz"."""
    if not frequenza:
        return _("Automatica, come la scheda audio")
    return f"{frequenza / 1000:g} kHz"


def massimo_fili():
    """Dalla 1.21.0: quanti fili di calcolo offre Rack, due per core, contando i core come la metà
    dei processori logici."""
    return max(1, 2 * ((os.cpu_count() or 2) // 2))


def testo_del_carico(dati):
    """Dalla 1.20.0: "Processore 12.3% medio, 18.1% di picco. Dall'avvio: picco 45.2%, 2 secondi
    sopra il 100%." La prima frase sta nei primi 40 caratteri, per la barra braille."""
    def percento(chiave):
        return f"{(dati.get(chiave) or 0) * 100:.1f}%"
    adesso = _("Processore {medio} medio, {picco} di picco.").format(medio=percento("medio"), picco=percento("picco"))
    dall_avvio = _("Dall'avvio: picco {picco}, {secondi} sopra il 100%.").format(
        picco=percento("picco_massimo"), secondi=plurale(dati.get("sopra") or 0, "{n} secondo", "{n} secondi"))
    return f"{adesso} {dall_avvio}"


def permetti_il_primo_piano(rack):
    """Permette a Rack di portare in primo piano un suo dialogo: Windows lo concede solo se il
    programma che sta davanti, qui SoundClay, lo autorizza. Senza Windows, o senza Rack, niente."""
    processo = getattr(rack, "processo", None)
    if processo is None or os.name != "nt":
        return
    import ctypes
    with contextlib.suppress(OSError, AttributeError):
        ctypes.windll.user32.AllowSetForegroundWindow(processo.pid)


# Windows MIDI scrive in fondo al nome il numero della porta, "microKEY2 Air 0", che cambia se
# cambiano i dispositivi collegati: per ritrovare la tastiera ricordata conta il nome senza.
_NUMERO_DI_PORTA = re.compile(r" \d+$")
# Il driver MIDI del ponte e i suoi dispositivi: SoundClay keyboard, che si suona, e dalla 2.17.0 SoundClay
# controller, che raccoglie tutti gli apparecchi collegati per i moduli che imparano.
DRIVER_TASTIERA = "SoundClay"
DISPOSITIVI_DI_SOUNDCLAY = ("SoundClay keyboard", "SoundClay controller")
# L'esito di _collega_la_tastiera quando la tastiera c'è ma la usa un altro programma.
OCCUPATA = "occupata"
# Che cosa di una porta si ricorda, nell'ordine in cui si rimette: il driver cambia i dispositivi.
SCELTE_AUDIO = ("driver", "dispositivo", "frequenza", "blocco")
SCELTE_MIDI = ("driver", "dispositivo", "canale")
# I moduli di Rack che aprono una scheda audio.
MODULI_AUDIO = {("Core", "AudioInterface2"), ("Core", "AudioInterface"), ("Core", "AudioInterface16")}
# Dalla 3.2.0, con due dispositivi audio insieme, anche della stessa scheda, come le casse e il microfono di un portatile, che
# Windows tiene separati: uno solo dà il tempo al motore, e per l'altro Rack tiene da parte meno di due blocchi, e butta via
# tutto quando sono di più. Windows consegna l'audio a scatti di 10 ms, circa 441 campioni: a chi non dà il tempo servono
# blocchi da 1024, che da 64 sono tutto un gracchio e da 256 lasciano qualche scatto; chi lo dà è pulito anche a 64.
# Misurato il 27 dicembre 2026, e confermato all'orecchio da Gabriele.
BLOCCO_CON_PIU_SCHEDE = 1024
# Quanti secondi si aspetta che il tempo al motore lo prenda il dispositivo da cui si sente: di solito pochi centesimi.
ATTESA_DEL_TEMPO = 0.5
# Driver e dispositivo si ricordano anche per nome: i numeri cambiano quando si collega o si
# scollega una periferica, e alla rinascita del modulo vale il nome.
NOMI_DELLE_SCELTE = ("nome_driver", "nome_dispositivo")


def cerca_per_nome(elenco, nome, chiave="nome"):
    """La voce dell'elenco con quel nome; se non c'è, quella che ha lo stesso nome senza il
    numero di porta in fondo. None se non c'è nemmeno quella."""
    trovata = next((v for v in elenco if v.get(chiave) == nome), None)
    if trovata is None:
        radice = _NUMERO_DI_PORTA.sub("", nome)
        trovata = next((v for v in elenco if _NUMERO_DI_PORTA.sub("", v.get(chiave, "")) == radice), None)
    return trovata


def senza_numero(nome):
    """Il nome di un apparecchio MIDI senza il numero di porta che Windows mette in fondo."""
    return _NUMERO_DI_PORTA.sub("", nome)


def passa_alla_tastiera(oggetto, collegate=None):
    """Dalla 2.4.0: mette su SoundClay keyboard gli ingressi MIDI di un oggetto aperto da un
    preset che qui non sentono niente, cambiando il suo stato salvato, da cui Rack lo fa nascere.
    collegate sono le tastiere di questo computer, come le dice il ponte; None se non si sanno, e
    allora un dispositivo col nome resta com'è. Una tastiera collegata si tiene, anche se il
    numero di porta in fondo al nome è cambiato, che Rack da solo non ritrova. Restituisce vero
    se almeno un ingresso è passato. Dalla 2.17.0 un modulo che impara, come MIDI Map, va su SoundClay
    controller, e ci va in silenzio se nel preset ascoltava SoundClay keyboard: lì sente quello di prima, e in
    più gli altri apparecchi."""
    dati = (oggetto.salvato or {}).get("data")
    nostre = [(p["driver"], p["deviceName"]) for p in (opzioni_moduli.TASTIERA_DI_SOUNDCLAY, opzioni_moduli.CONTROLLER_DI_SOUNDCLAY)]
    voluta = opzioni_moduli.porta_di_soundclay(oggetto.plugin, oggetto.modello)
    passata = False
    for chiave in opzioni_moduli.porte_in_ascolto(oggetto.plugin, oggetto.modello, dati):
        porta = dati[chiave]
        driver, nome = porta.get("driver"), porta.get("deviceName")
        if driver != opzioni_moduli.DRIVER_QWERTY and nome and isinstance(nome, str):
            if (driver, nome) in nostre:
                # Un modulo che si suona, messo apposta su SoundClay controller, ci resta.
                if voluta is opzioni_moduli.CONTROLLER_DI_SOUNDCLAY:
                    porta["deviceName"] = voluta["deviceName"]
                continue
            if collegate is None:
                continue
            trovata = cerca_per_nome(collegate, nome, "nome_dispositivo")
            if trovata is not None:
                porta["driver"], porta["deviceName"] = trovata["driver"], trovata["nome_dispositivo"]
                continue
        dati[chiave] = dict(voluta)
        passata = True
    return passata


def nome_stato(stato):
    """Lo stato di Rack come si dice all'utente."""
    return {FERMO: _("fermo"), IN_AVVIO: _("in avvio"), IN_FUNZIONE: _("in funzione"), CADUTO: _("caduto"),
            NON_AVVIATO: _("non avviato")}.get(stato, stato)


def _il_controllo(controllo):
    """La manopola o la presa, (tipo, indice), come argomento del ponte; niente per il menu del modulo."""
    return {"controllo": {"tipo": controllo[0], "indice": controllo[1]}} if controllo is not None else {}


def scelte_della_porta(porta):
    """Le scelte di una porta audio o MIDI come le descrive il ponte, coi nomi di driver e
    dispositivo: come l'oggetto le ricorda, e come _rimetti_la_porta le rimette."""
    chiavi = SCELTE_AUDIO if porta.get("tipo") == "audio" else SCELTE_MIDI
    return {k: porta[k] for k in chiavi + NOMI_DELLE_SCELTE if porta.get(k) is not None}


def fotografia(griglia):
    """Quello che il filo deve sapere della griglia: gli oggetti con la casa, i cavi, la misura e,
    dalla 1.15.0, le mappature."""
    return {"case": [(o, c, r) for (c, r), o in griglia.case.items()], "cavi": list(griglia.cavi),
            "colonne": griglia.colonne, "righe": griglia.righe, "mappe": list(getattr(griglia, "mappe", []))}


def disposizione(foto):
    """Le posizioni in Rack: un elenco di (oggetto, hp, fila), senza sovrapposizioni. Le case vicine
    di una riga si toccano; una casa vuota lascia sempre un vuoto."""
    larghezze = [LARGHEZZA_VUOTA] * foto["colonne"]
    occupate = set()
    for oggetto, colonna, _riga in foto["case"]:
        larghezza = max(1, oggetto.larghezza or 1)
        larghezze[colonna] = larghezza if colonna not in occupate else max(larghezze[colonna], larghezza)
        occupate.add(colonna)
    inizi, posizione = [], 0
    for larghezza in larghezze:
        inizi.append(posizione)
        posizione += larghezza
    # Da sinistra: chi ha un vicino comincia dove finisce lui, che non va mai oltre la sua colonna.
    hp, fini = {}, {}
    for oggetto, colonna, riga in sorted(foto["case"], key=lambda voce: voce[1]):
        hp[oggetto] = fini.get((colonna - 1, riga), inizi[colonna])
        fini[colonna, riga] = hp[oggetto] + max(1, oggetto.larghezza or 1)
    return [(oggetto, hp[oggetto], foto["righe"] - 1 - riga) for oggetto, _colonna, riga in foto["case"]]


def _testo_leggibile(parametro):
    """Il testo del valore senza gli zeri inutili dei decimali; restituisce il parametro."""
    if isinstance(parametro, dict) and "testo" in parametro:
        parametro["testo"] = leggibile(parametro["testo"])
    return parametro


class Collegamento:
    """Rack senza finestra, comandato da un filo con la sua coda."""

    def __init__(self, notifica, cartella, ponte_compilato, eseguibile=RACK_PREDEFINITO, fabbrica=Rack):
        self.notifica = notifica
        self.cartella = cartella
        self.ponte_compilato = ponte_compilato
        self.eseguibile = eseguibile
        self.fabbrica = fabbrica
        self.coda = queue.Queue()
        self.rack = None
        self.ponte = None
        self.id_ponte = None
        # Dalla 2.6.0, gli id dei moduli che stanno in Rack adesso.
        self._presi = set()
        # Dalla 3.2.0, i moduli audio che stanno in Rack, per id, e se si è già detto che le schede non vanno d'accordo; le
        # porte, (id, indice), a cui SoundClay ha alzato il blocco, e le schede, (driver, dispositivo), che non lo cambiano.
        self._audio, self._discordi, self._alzate, self._fisse = {}, False, set(), set()
        self.stato_rack = FERMO
        # Gli apparecchi MIDI collegati, come li dice il ponte, o None se non si sanno; e i nomi, senza numero,
        # di quelli che SoundClay controller non deve ascoltare, perché li usa un altro programma.
        self.apparecchi = None
        self._occupati_detti = collections.Counter()
        # Vero mentre _avvia ricrea la griglia, fino alla notizia avviato.
        self._sta_nascendo = False
        self.controller_esclusi = []
        # La tastiera MIDI vera da inoltrare: {"nome_driver", "nome_dispositivo"}, o None.
        self.tastiera_vera = None
        # L'oggetto della finestra aperta, che il ponte osserva per il Display, e il numero dell'ultima misura di F8.
        self._osservato, self._misura, self._lettura = None, 0, 0
        # Dalla 3.1.0: l'ultimo valore mandato da ogni manopola della tastiera virtuale, per CC. I valori li ha il modulo in
        # Rack, e un modulo che rinasce ha quelli dell'ultimo salvataggio: glieli si rimanda.
        self._cc_manopole = {}
        # La scheda audio dei moduli nuovi: {"nome_driver", "nome_dispositivo", "frequenza",
        # "blocco"}, o None. È l'ultima scelta nel Fronte di un modulo audio.
        self.scheda_audio = None
        # Dalla 1.21.0, la frequenza e i fili del motore scelti nel menu Rack: {"frequenza", "fili"},
        # o None. Rack senza finestra non li salva: si rimandano a ogni avvio.
        self.motore_scelto = None
        self._assenti = None
        # Dalla 1.20.0 la sorveglianza del carico: quando guardare la prossima volta, le finestre
        # sopra il 100% già viste, None finché Rack non ha dato la prima misura, e l'ultimo avviso.
        self._carico_alle = 0.0
        self._sopra_visti = None
        self._ultimo_avviso = None
        # I Player che sfumano prima di fermare la registrazione, finché non hanno finito; e a che volta si è arrivati con
        # registra: chi aspettava di sapere che cosa suona, se intanto si è ripremuto, tace.
        self._sfumano, self._giro_di_registrazione = [], 0
        # Dalla 3.3.0: vero mentre la registrazione aspetta quello che nelle uscite Ducking dei Player è ancora per strada;
        # e i Player che stanno in Rack, per id.
        self._in_coda, self._player_in_rack = False, {}
        # Alzata da chiudi: un Rack che si sta avviando smette di aspettare il ponte.
        self._in_chiusura = threading.Event()
        self.filo = threading.Thread(target=self._lavora, name="SoundClay Rack", daemon=True)
        self.filo.start()

    # Le richieste della finestra

    def avvia(self, griglia=None):
        self.stato_rack = IN_AVVIO
        self.coda.put(("avvia", fotografia(griglia) if griglia is not None else None))

    def aggiungi(self, oggetto, griglia):
        self.coda.put(("aggiungi", oggetto, fotografia(griglia)))

    def togli(self, oggetto, griglia):
        self.coda.put(("togli", oggetto, fotografia(griglia)))

    def disponi(self, griglia):
        self.coda.put(("disponi", fotografia(griglia)))

    def collega(self, cavo):
        """Crea in Rack il cavo appena messo nella griglia; Rack toglie da sé quello che occupava
        l'ingresso."""
        self.coda.put(("collega", cavo))

    def scollega(self, cavo):
        self.coda.put(("scollega", cavo))

    def colora(self, cavo):
        """Dà in Rack al cavo il colore che ha nella griglia."""
        self.coda.put(("colora", cavo))

    def svuota(self, oggetti):
        self.coda.put(("svuota", list(oggetti)))

    def mappe(self, griglia):
        """Dalla 1.15.0: riscrive in Rack le mappature dei MIDI-Map della griglia, con gli id
        del momento."""
        self.coda.put(("mappe", fotografia(griglia)))

    def ascolta(self, acceso=True):
        """Dal ponte 2.16.0: SoundClay keyboard comincia ad ascoltare, dimenticando quello che
        aveva sentito, o con acceso falso smette. Serve a imparare un CC o una nota."""
        self.coda.put(("ascolta", acceso))

    def controller(self, richiamo):
        """Dal ponte 2.23.0: gli apparecchi MIDI collegati, aprendo quelli che servono a SoundClay controller.
        dati è l'elenco, coi campi nome, nome_driver e stato."""
        self.coda.put(("controller", richiamo))

    def ascoltato(self, richiamo):
        """Quello che l'ascolto ha sentito: dati è {"ascolto", "cc", "nota"}, coi numeri del
        primo CC e della prima nota, o None."""
        self.coda.put(("ascoltato", richiamo))

    def chiedi_stato(self):
        self.coda.put(("stato",))

    def motore(self, richiamo):
        """Dal ponte 2.19.0: manda a Rack la frequenza e i fili di motore_scelto. dati è la
        risposta del ponte: frequenza, fili, frequenza_motore, quella in uso, e massimo_fili."""
        self.coda.put(("motore", richiamo))

    def carico(self, richiamo):
        """Dal ponte 2.18.0, voce 13 del piano: il carico del processore del motore di Rack.
        dati ha medio e picco dell'ultimo secondo, picco_massimo e sopra, le finestre di un secondo
        col picco sopra il 100%, dall'avvio di Rack; sono frazioni, 1 vuol dire il 100%."""
        self.coda.put(("carico", richiamo))

    def carica(self, vecchi, griglia):
        """Toglie da Rack gli oggetti vecchi e crea quelli della griglia, aperta da un preset."""
        self.coda.put(("carica", list(vecchi), fotografia(griglia)))

    def esporta(self, griglia, richiamo):
        """La patch di Rack com'è adesso, per salvare un preset: richiamo((patch, foto), problema),
        chiamato dal filo; foto è la fotografia della griglia presa con la richiesta."""
        self.coda.put(("esporta", fotografia(griglia), richiamo))

    def esporta_e_aspetta(self, griglia, attesa=10.0):
        """Come esporta, ma aspetta: (patch, foto), o None se Rack non risponde in tempo."""
        risultato = {}
        fatto = threading.Event()

        def richiamo(dati, problema):
            risultato["dati"] = dati
            fatto.set()
        self.esporta(griglia, richiamo)
        if not fatto.wait(attesa):
            return None
        return risultato.get("dati")

    # Per la finestra dell'oggetto: la risposta arriva a richiamo(dati, problema), chiamato dal
    # filo; chi lo passa lo avvolge in wx.CallAfter. problema è un testo, o None.

    def info(self, oggetto, richiamo):
        """Parametri, prese e dati del modulo, letti da Rack."""
        self.coda.put(("info", oggetto, richiamo))

    def param(self, oggetto, indice, richiamo, valore=None, testo=None, cerca=None):
        """Cambia un parametro, con un valore o con un testo come "440"; dati è il parametro nuovo.
        Con cerca, se il testo resta quello di prima, Rack continua a passi di cerca finché cambia."""
        self.coda.put(("param", oggetto, indice, valore, testo, richiamo, cerca))

    def regola(self, oggetto, indice, funzione, richiamo):
        """Cambia un parametro partendo dal valore che ha in Rack: funzione(valore) dà il nuovo,
        o None se resta com'è. dati è il parametro dopo, con "limite" vero se non è cambiato."""
        self.coda.put(("regola", oggetto, indice, funzione, richiamo))

    def premi(self, oggetto, indice, minimo, massimo, richiamo):
        """Preme un pulsante: il valore va al massimo per un attimo, poi torna al minimo."""
        self.coda.put(("premi", oggetto, indice, minimo, massimo, richiamo))

    def letture(self, oggetto, richiamo, osserva=True):
        """I display del modulo: testi, luci e segnali delle prese collegate, dal ponte 2.24.0 anche degli
        ingressi, nel campo prese. Da qui il Bridge osserva il modulo, e i segnali sono quelli dell'ultimo mezzo
        secondo; la prima volta non ce ne sono ancora. Senza osserva bastano i testi e i LED, e la risposta aspetta che
        siano stati guardati abbastanza da dire se lampeggiano."""
        self.coda.put(("letture", oggetto, richiamo, osserva))

    def segnali(self, oggetto, richiamo, tutte=False, attacca=None):
        """Dalla 2.19.0, issue 19: le prese del modulo coi loro segnali, misurati per qualche decimo di secondo. Con
        tutte anche quelle senza cavo. attacca è l'indice di un'uscita senza cavo da misurare davvero: il ponte le
        attacca un cavo suo per il tempo della misura. dati è l'elenco delle prese, da dire con segnali.py."""
        self.coda.put(("segnali", oggetto, richiamo, tutte, attacca))

    def player(self, oggetto, richiamo, vai=None):
        """Dal ponte 2.25.0, issue 17: come sta un Player. dati ha stato, cioè fermo, suona, pausa o si_ferma, l'id del
        brano, posizione e durata in secondi, e brani, coi campi id, file, durata e stato. Con vai, l'id di un brano,
        lo fa partire."""
        self.coda.put(("player", oggetto, richiamo, vai))

    def apparecchi_in_uso(self, griglia, richiamo):
        """Dalla 2.19.0, F11: le porte audio dei moduli della griglia e gli apparecchi MIDI collegati. dati è
        (elenco di (oggetto, porta), elenco degli apparecchi come lo dà controller)."""
        self.coda.put(("apparecchi_in_uso", list(griglia.case.values()), richiamo))

    def smetti_di_osservare(self):
        self.coda.put(("osserva_niente",))

    def campi(self, oggetto, richiamo):
        """Dal ponte 2.17.0, i campi di testo del pannello, come quello del modulo Notes: per
        ognuno indice, etichetta, cioè il segnaposto di Rack, multiriga, password e testo, che in
        un campo password è vuoto. dati è l'elenco; un modulo senza campi dà un elenco vuoto."""
        self.coda.put(("campi", oggetto, richiamo))

    def scrivi_campo(self, oggetto, campo, testo, richiamo):
        """Scrive il testo in un campo del pannello, ritrovato con indice ed etichetta. dati è la
        risposta del ponte: il campo dopo, e il modulo prima e dopo. Quello che il testo ha
        cambiato nei dati del modulo resta nell'oggetto, come per le voci del menu."""
        self.coda.put(("scrivi_campo", oggetto, campo["indice"], campo.get("etichetta", ""), testo, richiamo))

    def periferiche(self, oggetto, richiamo):
        """Le porte audio e MIDI del modulo, come quelle dei Core Audio e MIDI-CV: per ognuna il
        driver, il dispositivo, e per l'audio frequenza e blocco, per il MIDI il canale, con le
        scelte possibili. dati è l'elenco delle porte; un modulo senza dà un elenco vuoto."""
        self.coda.put(("periferiche", oggetto, richiamo))

    def periferica(self, oggetto, indice, richiamo, **scelte):
        """Cambia una porta audio o MIDI: driver, dispositivo, frequenza, blocco o canale, per id.
        dati è la porta com'è dopo il cambio."""
        self.coda.put(("periferica", oggetto, indice, scelte, richiamo))

    def rimetti_porta(self, oggetto, indice, scelte):
        """Rimette una porta come l'oggetto la ricorda, ritrovando driver e dispositivo per
        nome: serve ad annulla e ripeti."""
        self.coda.put(("rimetti_porta", oggetto, indice, dict(scelte)))

    def nota(self, nota, velocita):
        """Una nota della tastiera virtuale, da 0 a 127; velocita 0 la spegne."""
        self.coda.put(("nota", nota, velocita))

    def messaggio(self, *byte):
        """Un messaggio MIDI della tastiera virtuale, da uno a tre byte, come il pitch bend."""
        self.coda.put(("messaggio", list(byte)))

    def opzioni(self, oggetto, scelte, richiamo, ricorda=True):
        """Cambia voci del menu del modulo, come Polyphony channels del MIDI to CV: scelte ha le
        chiavi dei dati del modulo in Rack. dati sono i dati del modulo dopo il cambio. ricorda, dalla 2.21.0, è
        falso se l'oggetto è già stato aggiornato da chi chiama: riscriverlo quando Rack risponde rimetterebbe un
        valore che intanto può essere cambiato ancora."""
        self.coda.put(("opzioni", oggetto, dict(scelte), richiamo, ricorda))

    def menu(self, oggetto, richiamo, controllo=None):
        """Il menu del modulo, cioè le voci che lo sviluppatore aggiunge al menu del tasto destro.
        dati è la lista delle voci, come la descrive menu_modulo. Dal ponte 2.24.0, con controllo, che è
        (tipo, indice), quelle di una manopola o di una presa: tipo è parametro, ingresso o uscita."""
        self.coda.put(("menu", oggetto, richiamo, controllo))

    def menu_dei_controlli(self, oggetto, richiamo):
        """Quali manopole e prese del modulo hanno voci loro: dati è l'insieme dei (tipo, indice)."""
        self.coda.put(("menu_dei_controlli", oggetto, richiamo))

    def scegli_menu(self, oggetto, voce, richiamo, valore=None, controllo=None, voluta=None):
        """Sceglie una voce del menu del modulo, col suo percorso e il suo testo; valore è il testo
        da scrivere in un cursore o in un campo. dati è la risposta del ponte: il modulo prima e
        dopo, e le voci del menu di nuovo. Quello che la scelta ha cambiato resta nell'oggetto.
        controllo è quello di menu. voluta è come deve diventare la spunta di un interruttore: se è già così non si
        sceglie niente."""
        self.coda.put(("scegli_menu", oggetto, list(voce["percorso"]), voce.get("testo", ""), valore, richiamo, controllo, voluta))

    def inizializza(self, oggetto, richiamo, casuali=False):
        """Inizializza il modulo, o con casuali gli dà valori casuali, come Initialize e Randomize
        del menu di Rack. dati è la risposta del ponte, col modulo prima e dopo; quello che è
        cambiato resta nell'oggetto, come per le voci di menu. Le porte audio e MIDI restano
        quelle di prima, come ha scelto Gabriele: Rack le rimetterebbe senza scheda e senza
        tastiera."""
        self.coda.put(("inizializza", oggetto, casuali, richiamo))

    def incolla(self, oggetto, modulo, richiamo, ricorda=True):
        """Incolla sul modulo lo stato di un altro dello stesso tipo, come Paste di Rack: modulo è
        come lo scrive la patch, senza le porte, da preset.stato_del_modulo. Le porte audio e MIDI
        restano quelle del modulo, come ha scelto Gabriele; quello che cambia resta nell'oggetto,
        come per le voci di menu, se non si dice di no con ricorda: annullando, l'oggetto ricorda già
        quello che ricordava prima."""
        self.coda.put(("incolla", oggetto, copy.deepcopy(modulo), richiamo, ricorda))

    def spegni(self, oggetto, spento):
        """Spegne il modulo senza toglierlo, il bypass di Rack, o lo riaccende."""
        self.coda.put(("spegni", oggetto, spento))

    def gemello(self, originale, gemello, griglia):
        """Crea in Rack il gemello appena messo nella griglia, dallo stato intero che Rack
        conosce dell'originale, anche quello che non passa dal Fronte: serve a Ctrl+D."""
        self.coda.put(("gemello", originale, gemello, fotografia(griglia)))

    def registra(self, oggetti, richiamo, player=()):
        """Accende o spegne la registrazione dei Recorder dati. dati ha "accesa", vero se ora
        registrano, "quanti", i Recorder cambiati, e "problemi", un elenco di testi. Dalla 2.22.0 partono e si fermano
        anche i Player dati, quelli con la riga Parte con la registrazione sul sì: che cosa suona lo dice, appena si sa,
        la notizia musica_partita, come la legge opzioni_moduli.testo_della_musica. Per fermarsi la musica sfuma, e la
        registrazione si ferma dopo di lei: intanto arriva la notizia musica_sfuma, e un'altra chiamata ferma tutto
        subito."""
        self.coda.put(("registra", list(oggetti), richiamo, list(player)))

    def tastiera(self, richiamo, driver=None, dispositivo=None):
        """La tastiera MIDI vera che SoundClay keyboard raccoglie. Senza argomenti la legge; con
        driver e dispositivo la sceglie; con dispositivo -1 la lascia. dati è lo stato del ponte:
        driver, dispositivo e i loro nomi, e i dispositivi che si possono scegliere."""
        scelte = {k: v for k, v in (("driver", driver), ("dispositivo", dispositivo)) if v is not None}
        self.coda.put(("tastiera", scelte, richiamo))

    def ferma(self, attesa=30.0):
        """Chiude Rack e aspetta che sia chiuso, per esempio prima di installare plugin, la
        cui DLL Rack terrebbe in uso. Il filo resta vivo: avvia lo riapre."""
        fatto = threading.Event()
        self.coda.put(("ferma_richiesto", fatto))
        return fatto.wait(attesa)

    def pausa(self, lavoro, griglia):
        """Chiude Rack, esegue lavoro() nel filo e riapre Rack con la griglia. Il risultato arriva
        con la notizia lavoro: (risultato, None), o (None, problema)."""
        self.coda.put(("pausa", lavoro, fotografia(griglia)))

    def chiudi(self, attesa=30.0):
        """Chiude Rack e il filo, aspettando al più attesa secondi. Se Rack si sta avviando, il
        filo smette di aspettare il ponte e passa subito alla chiusura."""
        self._in_chiusura.set()
        self.coda.put(("chiudi",))
        self.filo.join(attesa)

    # Il filo

    def _lavora(self):
        while True:
            richiesta = self._prossima_richiesta()
            nome = richiesta[0]
            try:
                if nome == "chiudi":
                    self._ferma()
                    self.notifica("chiuso", None)
                    return
                getattr(self, "_" + nome)(*richiesta[1:])
            except PonteCaduto as problema:
                self._ferma()
                self.stato_rack = CADUTO
                self.notifica("caduto", str(problema))
            except RuntimeError as problema:
                self.notifica("errore", str(problema))
            except Exception as problema:  # noqa: BLE001 - il filo non deve morire in silenzio: lo racconta e resta in ascolto
                self._imprevisto(problema)
                if nome == "chiudi":
                    self.notifica("chiuso", None)
                    return

    def _prossima_richiesta(self):
        """La prossima richiesta della coda; dalla 1.20.0, quando è ora, la sorveglianza del
        carico, che passa davanti alla coda ma non la interrompe."""
        if OGNI_QUANTO_IL_CARICO is None:
            return self.coda.get()
        attesa = self._carico_alle - time.monotonic()
        if attesa > 0:
            try:
                return self.coda.get(timeout=attesa)
            except queue.Empty:
                pass
        self._carico_alle = time.monotonic() + OGNI_QUANTO_IL_CARICO
        return ("sorveglia",)

    def _imprevisto(self, problema):
        """Un errore che nessuno aspettava, per esempio una risposta del ponte senza una chiave. La
        traccia va in FILE_ERRORI; Rack si chiude, perché il suo stato non è più certo, e la finestra
        lo sa con la notizia imprevisto. Il filo resta vivo: Riavvia Rack riparte."""
        traccia = traceback.format_exc()
        try:
            os.makedirs(self.cartella, exist_ok=True)
            with open(os.path.join(self.cartella, FILE_ERRORI), "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n" + traccia + "\n")
        except OSError:
            pass
        try:
            self._ferma()
        except Exception:  # noqa: BLE001 - anche la chiusura può inciampare: Rack si dà per perso
            self.rack, self.ponte, self.id_ponte = None, None, None
        self.stato_rack = CADUTO
        self.notifica("imprevisto", f"{type(problema).__name__}: {problema}")

    def _ferma(self):
        if self.rack is not None:
            self.rack.chiudi()
        self.rack, self.ponte, self.id_ponte = None, None, None
        self._audio, self._discordi, self._alzate, self._fisse = {}, False, set(), set()
        self._sopra_visti = None
        self.apparecchi = None
        self._occupati_detti = collections.Counter()
        # Chi aspettava che la musica sfumasse, o partisse, non aspetta più.
        self._sfumano, self._giro_di_registrazione, self._in_coda, self._player_in_rack = [], self._giro_di_registrazione + 1, False, {}
        if self.stato_rack != CADUTO:
            self.stato_rack = FERMO

    def _avvia(self, foto):
        self._ferma()
        # Dalla 2.11.1: chi vuole Rack fermo, come la libreria dei plugin, deve sapere che sta partendo.
        self.stato_rack = IN_AVVIO
        try:
            controlla_ponte(self.ponte_compilato)
            installa_ponte(self.cartella, self.ponte_compilato)
            patch = os.path.join(self.cartella, NOME_PATCH)
            patch_vcv.scrivi(patch, patch_vcv.patch_col_ponte(versione_installata(self.eseguibile), versione_ponte(self.ponte_compilato)))
            self.rack = self.fabbrica(self.cartella, self.eseguibile)
            self.rack.annulla = self._in_chiusura.is_set
            self.ponte = self.rack.avvia(patch)
        except RackAssente:
            self._ferma()
            self.stato_rack = NON_AVVIATO
            self.notifica("rack_assente", self.eseguibile)
            return
        except (RackGiaAperto, PonteCaduto, OSError) as problema:
            self._ferma()
            self.stato_rack = NON_AVVIATO
            # Chi chiude il programma mentre Rack parte non vuole sentirsi dire che non è partito.
            if not self._in_chiusura.is_set():
                self.notifica("non_avviato", str(problema))
            return
        ping = self.ponte.esigi("ping")
        # Rack deve aver caricato il ponte appena installato, non uno più vecchio.
        if ponte_vecchio(ping.get("ponte", "0")):
            self._ferma()
            self.stato_rack = NON_AVVIATO
            self.notifica("non_avviato", _("Rack ha caricato il ponte {trovata}, serve almeno la {minima}").format(
                trovata=ping.get("ponte", "?"), minima=PONTE_MINIMO))
            return
        nome = ping.get("rack", "")
        moduli = self.ponte.esigi("moduli")["moduli"]
        self.id_ponte = next((m["id"] for m in moduli if m.get("ponte")), None)
        self._presi = {m["id"] for m in moduli}
        self.stato_rack = IN_FUNZIONE
        self._rimetti_il_motore()
        tastiera = self._collega_la_tastiera()
        # La scheda audio che manca all'avvio si dice insieme a Rack pronto.
        self._assenti = []
        passati = []
        try:
            if foto is not None:
                self._sta_nascendo = True
                passati = self._ricrea(foto)
        finally:
            self._sta_nascendo = False
            assenti, self._assenti = self._assenti, None
        self.notifica("avviato", {"rack": nome, "ponte": ping.get("ponte"), "moduli": len(foto["case"]) if foto else 0, "tastiera": tastiera,
                                "scheda": assenti[0] if assenti else None, "passati": passati})

    def _collega_la_tastiera(self):
        """All'avvio: la tastiera vera ricordata, cercata per nome. Restituisce None se non ce n'è
        una da cercare, altrimenti (nome, esito): vero se suona, falso se non è collegata, OCCUPATA se la usa un
        altro programma, e allora il ponte la riprende da sé quando si libera."""
        voluta = self.tastiera_vera
        if not voluta:
            return None
        nome = voluta.get("nome_dispositivo", "")
        risposta = self.ponte.chiedi("tastiera")
        dispositivi = risposta.get("tastiera", {}).get("dispositivi", []) if risposta.get("ok") else []
        stessi = [d for d in dispositivi if d.get("nome_driver") == voluta.get("nome_driver")]
        trovato = cerca_per_nome(stessi, nome, "nome_dispositivo")
        if trovato is None:
            return (nome, False)
        risposta = self.ponte.chiedi("tastiera", driver=trovato["driver"], dispositivo=trovato["dispositivo"], ricorda=True)
        return (nome, True if risposta.get("ok") else OCCUPATA)

    def _ricrea(self, foto):
        """Fa nascere in Rack gli oggetti e i cavi della fotografia. Dalla 2.5.1 i moduli riprendono
        il loro id, se è libero, come quando Rack apre una patch; i cavi ne prendono uno nuovo.
        Restituisce le case e i nomi degli oggetti passati a SoundClay keyboard."""
        passati = self._passa_alla_tastiera(foto)
        for oggetto, _colonna, _riga in foto["case"]:
            oggetto.id = None
            self._crea(oggetto)
        self._disponi(foto)
        for cavo in foto.get("cavi", []):
            cavo.id = None
            self._collega(cavo)
        self._scrivi_mappe(foto)
        self._rimetti_le_manopole()
        self._di_le_schede(self._accorda_le_schede())
        return passati

    def _rimetti_le_manopole(self):
        for cc, valore in self._cc_manopole.items():
            self.ponte.chiedi("messaggio", byte=[0xB0, cc, valore])

    def _passa_alla_tastiera(self, foto):
        """Gli oggetti dei preset i cui ingressi MIDI qui non sentono niente, in ordine di riga e
        colonna, passati a SoundClay keyboard. Le porte scelte nel Fronte in questa sessione, in
        periferiche, non si toccano: le rimette _crea."""
        in_ascolto = [((colonna, riga), o) for o, colonna, riga in foto["case"] if o.salvato and not o.periferiche
                      and opzioni_moduli.porte_in_ascolto(o.plugin, o.modello, o.salvato.get("data"))]
        if not in_ascolto:
            return []
        risposta = self.ponte.chiedi("tastiera")
        collegate = (risposta.get("tastiera") or {}).get("dispositivi") if risposta.get("ok") else None
        in_ascolto.sort(key=lambda voce: (voce[0][1], voce[0][0]))
        return [(casa, o.detto) for casa, o in in_ascolto if passa_alla_tastiera(o, collegate)]

    def _carica(self, vecchi, foto):
        # Un'altra patch ha le sue posizioni.
        self._cc_manopole.clear()
        if self.ponte is None:
            return
        self._discordi = False
        self._svuota(vecchi)
        passati = self._ricrea(foto)
        self.notifica("caricato", len(foto["case"]))
        if passati:
            self.notifica("tastiere_passate", passati)

    def _esporta(self, foto, richiamo):
        if self.ponte is None:
            richiamo(None, _("Rack non è in funzione"))
            return
        try:
            risposta = self.ponte.chiedi("esporta")
        except PonteCaduto as problema:
            richiamo(None, str(problema))
            raise
        if risposta.get("ok"):
            # Gli id di adesso, insieme alla patch: chi compone il file li legge da qui, perché
            # quelli degli oggetti cambiano se intanto il filo carica un'altra griglia.
            foto["id"] = {oggetto: oggetto.id for oggetto, _colonna, _riga in foto["case"]}
            foto["id_cavi"] = {cavo: cavo.id for cavo in foto["cavi"]}
            # Dalla 2.6.0 anche i file dei moduli, che esporta ha appena fatto scrivere a ognuno.
            foto["file"] = {oggetto: self._leggi_i_file(oggetto) for oggetto, _colonna, _riga in foto["case"] if oggetto.id is not None}
            richiamo((risposta["patch"], foto), None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _ferma_richiesto(self, fatto):
        self._ferma()
        self.stato_rack = FERMO
        fatto.set()
        self.notifica("fermato", None)

    def _pausa(self, lavoro, foto):
        self._ferma()
        # Rack lavora per leggere i nomi, e poi riparte: chi lo vuole fermo deve aspettarlo.
        self.stato_rack = IN_AVVIO
        try:
            esito = (lavoro(), None)
        except Exception as problema:  # noqa: BLE001 - il lavoro è di chi chiama: qualunque suo errore torna a lui, e Rack riparte
            esito = (None, problema)
        if self._in_chiusura.is_set():
            return
        self.notifica("lavoro", esito)
        self._avvia(foto)

    def _crea(self, oggetto):
        # Un oggetto aperto da un preset nasce col suo stato salvato; un MIDI-Map senza le
        # mappature, che hanno gli id di allora: le scrive _scrivi_mappe, dalla griglia.
        salvato = mappature.senza_mappe(oggetto, oggetto.salvato)
        argomenti = {"json": salvato} if salvato else {}
        # L'id va a parte: quello dentro salvato, in un gemello, è dell'originale.
        numero = self._metti_i_file(oggetto)
        if numero is not None:
            argomenti["id"] = numero
        risposta = self.ponte.chiedi("aggiungi", plugin=oggetto.plugin, modello=oggetto.modello, hp=0,
                                     riga=FILA_DI_ATTESA + len(self._presi), **argomenti)
        if not risposta.get("ok"):
            # Un evento suo, dalla 2.21.0: chi ha appena aperto la patch può averlo già detto.
            self.notifica("non_creato", (oggetto, f"{oggetto.detto}: {risposta.get('errore', '')}"))
            return
        modulo = risposta["modulo"]
        oggetto.id = oggetto.numero = modulo["id"]
        self._presi.add(oggetto.id)
        if (oggetto.plugin, oggetto.modello) in MODULI_AUDIO:
            self._audio[oggetto.id] = oggetto
        if playlist.e_il_player(oggetto):
            self._player_in_rack[oggetto.id] = oggetto
        oggetto.larghezza = modulo.get("larghezza") or 1
        if not oggetto.salvato:
            for chiave, valore in opzioni_moduli.opzioni_di_partenza(oggetto.plugin, oggetto.modello).items():
                oggetto.opzioni.setdefault(chiave, valore)
        # Un modulo che rinasce, dopo un riavvio di Rack, riprende i valori che aveva.
        for indice, valore in sorted(oggetto.valori.items()):
            self.ponte.chiedi("param", id=oggetto.id, indice=indice, valore=valore)
        if oggetto.opzioni:
            self._metti_opzioni(oggetto, oggetto.opzioni)
        # Spento nella griglia, o spento nel preset e riacceso dopo.
        if oggetto.spento or (oggetto.salvato or {}).get("bypass"):
            self.ponte.chiedi("spegni", id=oggetto.id, spento=oggetto.spento)
        # E le porte audio e MIDI scelte nel Fronte; un modulo nuovo, che non viene da un
        # preset, ascolta la tastiera virtuale e suona sulla scheda audio ricordata. Un modulo
        # da un preset tiene le sue porte, ma se l'audio non ha una scheda prende quella.
        if oggetto.periferiche:
            for indice, scelte in sorted(oggetto.periferiche.items()):
                risposta = self._rimetti_la_porta(oggetto, indice, scelte)
                # Una scheda ricordata che non si riapre, occupata o scollegata, si dice.
                if not risposta.get("ok") and (risposta.get("porta") or {}).get("tipo") == "audio":
                    self._scheda_assente({"nome_dispositivo": risposta.get("chiesto") or ""})
        else:
            self._prepara_le_porte(oggetto, da_preset=bool(oggetto.salvato))
        if (oggetto.plugin, oggetto.modello) in opzioni_moduli.CHE_IMPARANO:
            # Adesso gli apparecchi servono: si aprono subito, senza aspettare la sorveglianza.
            self._controller(None)

    # I file dei moduli, dalla 2.6.0: Rack li tiene in autosave/modules/ID, nella sua cartella utente.

    def _cartella_dei_file(self, numero):
        return os.path.join(self.cartella, "autosave", "modules", str(numero))

    def _metti_i_file(self, oggetto):
        """Prima che il modulo nasca, mette i suoi file dove li cercherà, e restituisce l'id da
        chiedere al ponte, o None. Un modulo coi file deve sapere prima il suo id: se non ne ha uno,
        come una copia, o se è preso, se ne sceglie uno a caso, come fa Rack. Se la cartella ha già
        dei file li lascia: sono quelli del modulo tolto che torna con Ctrl+Z, i più nuovi."""
        numero = oggetto.numero
        if not oggetto.file:
            return numero
        while numero is None or numero in self._presi:
            numero = secrets.randbelow(patch_vcv.ID_DEL_PONTE)
        cartella = self._cartella_dei_file(numero)
        if os.path.isdir(cartella) and os.listdir(cartella):
            return numero
        try:
            for nome, contenuto in oggetto.file.items():
                percorso = os.path.join(cartella, *nome.split("/"))
                os.makedirs(os.path.dirname(percorso), exist_ok=True)
                with open(percorso, "wb") as f:
                    f.write(contenuto)
        except OSError as problema:
            self.notifica("errore", _("{nome}, i file della patch: {problema}").format(nome=oggetto.detto, problema=problema))
        return numero

    def _leggi_i_file(self, oggetto):
        """I file che il modulo ha adesso in Rack, per nome. Uno che non si legge, perché un altro
        programma lo tiene, resta com'era."""
        cartella = self._cartella_dei_file(oggetto.id)
        file = {}
        for radice, _cartelle, nomi in os.walk(cartella):
            for nome in nomi:
                percorso = os.path.join(radice, nome)
                relativo = os.path.relpath(percorso, cartella).replace(os.sep, "/")
                if not patch_vcv.nome_di_un_file(relativo):
                    continue
                try:
                    with open(percorso, "rb") as f:
                        file[relativo] = f.read()
                except OSError:
                    if relativo in oggetto.file:
                        file[relativo] = oggetto.file[relativo]
        return file

    def _rimetti_la_porta(self, oggetto, indice, scelte):
        """Rimette su un modulo che rinasce una porta scelta nel Fronte; restituisce la risposta
        del ponte. Driver e dispositivo si ritrovano per nome fra quelli di adesso. Un dispositivo
        che non c'è più non si sostituisce con quello che ha preso il suo numero: la porta resta
        senza, e il ponte lo racconta come una scheda che non si apre."""
        scelte = dict(scelte)
        nome_driver, nome_dispositivo = scelte.pop("nome_driver", None), scelte.pop("nome_dispositivo", None)
        if not nome_driver:
            # Ricordata prima della 1.0.25, coi soli numeri.
            return self.ponte.chiedi("periferica", id=oggetto.id, indice=indice, **scelte)
        risposta = self.ponte.chiedi("periferiche", id=oggetto.id)
        porta = next((p for p in risposta.get("porte", []) if p.get("indice") == indice), None) if risposta.get("ok") else None
        if porta is None:
            return self.ponte.chiedi("periferica", id=oggetto.id, indice=indice, **scelte)
        driver = next((d["id"] for d in porta.get("drivers", []) if d.get("nome") == nome_driver), None)
        if driver is None:
            # Come la risposta del ponte per una scheda che non si apre; l'errore resta qui, chi chiama dice il nome chiesto.
            return {"ok": False, "errore": "driver assente", "chiesto": nome_dispositivo or "", "porta": porta}
        if porta.get("driver") != driver:
            # I dispositivi sono quelli del driver: prima lo si mette, poi si cerca il nome.
            risposta = self.ponte.chiedi("periferica", id=oggetto.id, indice=indice, driver=driver)
            if not risposta.get("ok"):
                return risposta
            porta = risposta["porta"]
        scelte.pop("driver", None)
        if scelte.get("dispositivo", -1) >= 0 and nome_dispositivo:
            dispositivo = cerca_per_nome(porta.get("dispositivi", []), nome_dispositivo)
            if dispositivo is None:
                return {"ok": False, "errore": "dispositivo assente", "chiesto": nome_dispositivo, "porta": porta}
            scelte["dispositivo"] = dispositivo["id"]
        if not scelte:
            return {"ok": True, "porta": porta}
        return self.ponte.chiedi("periferica", id=oggetto.id, indice=indice, **scelte)

    def _prepara_le_porte(self, oggetto, da_preset=False):
        """Mette sulla tastiera virtuale gli ingressi MIDI del modulo, o su SoundClay controller se
        impara, e sulla scheda audio ricordata le sue porte audio. Da un preset, solo le porte audio senza dispositivo."""
        if da_preset and not self.scheda_audio:
            return
        risposta = self.ponte.chiedi("periferiche", id=oggetto.id)
        for porta in risposta.get("porte", []) if risposta.get("ok") else []:
            if porta.get("tipo") == "audio":
                if not da_preset or porta.get("dispositivo", -1) < 0:
                    self._metti_la_scheda(oggetto, porta)
                continue
            if da_preset or porta.get("tipo") != "midi" or not porta.get("ingresso"):
                continue
            driver = next((d["id"] for d in porta.get("drivers", []) if d.get("nome") == DRIVER_TASTIERA), None)
            voluto = DISPOSITIVI_DI_SOUNDCLAY.index(opzioni_moduli.porta_di_soundclay(oggetto.plugin, oggetto.modello)["deviceName"])
            if driver is not None and (porta.get("driver"), porta.get("dispositivo")) != (driver, voluto):
                self.ponte.chiedi("periferica", id=oggetto.id, indice=porta["indice"], driver=driver, dispositivo=voluto)

    def _metti_la_scheda(self, oggetto, porta):
        """La scheda audio ricordata, cercata per nome: prima il driver, che cambia l'elenco dei
        dispositivi, poi il dispositivo, poi frequenza e blocco se il dispositivo li offre. Se la
        scheda non c'è, la porta resta com'è e lo si dice."""
        voluta = self.scheda_audio
        if not voluta:
            return
        indice = porta["indice"]
        driver = next((d["id"] for d in porta.get("drivers", []) if d.get("nome") == voluta.get("nome_driver")), None)
        if driver is None:
            self._scheda_assente(voluta)
            return
        if porta.get("driver") != driver:
            risposta = self.ponte.chiedi("periferica", id=oggetto.id, indice=indice, driver=driver)
            if not risposta.get("ok"):
                self._scheda_assente(voluta)
                return
            porta = risposta["porta"]
        dispositivo = cerca_per_nome(porta.get("dispositivi", []), voluta.get("nome_dispositivo", ""))
        if dispositivo is None:
            self._scheda_assente(voluta)
            return
        if dispositivo.get("uscite") == 0:
            # Un microfono, ricordato prima della 2.21.2: da lì non si sente niente.
            self.scheda_audio = None
            self.notifica("scheda_muta", dispositivo["nome"])
            return
        if porta.get("dispositivo") != dispositivo["id"]:
            risposta = self.ponte.chiedi("periferica", id=oggetto.id, indice=indice, dispositivo=dispositivo["id"])
            if not risposta.get("ok"):
                self._scheda_assente(voluta)
                return
            porta = risposta["porta"]
        scelte = {}
        if voluta.get("frequenza") in porta.get("frequenze", []) and voluta["frequenza"] != porta.get("frequenza"):
            scelte["frequenza"] = voluta["frequenza"]
        if voluta.get("blocco") in porta.get("blocchi", []) and voluta["blocco"] != porta.get("blocco"):
            scelte["blocco"] = voluta["blocco"]
        if scelte:
            self.ponte.chiedi("periferica", id=oggetto.id, indice=indice, **scelte)

    def _accorda_le_schede(self, guida=None):
        """Dalla 3.2.0, chiesto da Gabriele: con due o più dispositivi audio diversi nella griglia, perché il suono non
        gracchi li porta tutti alla stessa frequenza; il tempo al motore lo dà quello da cui si sente, che tiene il suo
        blocco e quindi il suo ritardo, e gli altri hanno blocchi di almeno BLOCCO_CON_PIU_SCHEDE. La frequenza è quella
        di guida, (oggetto, indice), la porta appena cambiata; senza, quella del dispositivo da cui si sente. Se un
        dispositivo non ce l'ha, vale la più vicina fra quelle che hanno tutti. None con un dispositivo solo; altrimenti
        {"porte": {(id, indice): porta}, quelle cambiate, "notizia": che cosa è cambiato, o None}."""
        oggetti = [o for numero, o in self._audio.items() if numero in self._presi and o.id == numero]
        if self.ponte is None or len(oggetti) < 2:
            self._discordi = False
            return None
        porte = []
        for oggetto in oggetti:
            risposta = self.ponte.chiedi("periferiche", id=oggetto.id)
            porte += [(oggetto, p) for p in (risposta.get("porte", []) if risposta.get("ok") else [])
                      if p.get("tipo") == "audio" and p.get("dispositivo", -1) >= 0]

        def scheda(p):
            return p.get("driver"), p["dispositivo"]
        schede = {scheda(p) for _oggetto, p in porte}
        if len(schede) < 2:
            self._discordi = False
            return None

        def si_sente(p):
            return any(d.get("id") == p["dispositivo"] and d.get("uscite") for d in p.get("dispositivi", []))
        prima = next((p for _o, p in porte if si_sente(p)), porte[0][1])
        voluta = next((p.get("frequenza") for o, p in porte if guida is not None and (o, p["indice"]) == guida), prima.get("frequenza"))
        # Un dispositivo che non dice le sue frequenze, perché ha un problema, non decide per gli altri.
        elenchi = [set(p["frequenze"]) for _o, p in porte if p.get("frequenze")]
        comuni = set.intersection(*elenchi) if elenchi else set()
        frequenza = min(comuni, key=lambda f: abs(f - (voluta or 48000.0)), default=None)
        cambiate, frequenze, alzati = {}, False, []

        def accorda(posto, anche_il_blocco):
            nonlocal frequenze
            oggetto, p = porte[posto]
            scelte = {}
            if frequenza is not None and p.get("frequenza") != frequenza:
                scelte["frequenza"] = frequenza
            if (anche_il_blocco and (p.get("blocco") or 0) < BLOCCO_CON_PIU_SCHEDE and BLOCCO_CON_PIU_SCHEDE in p.get("blocchi", [])
                    and scheda(p) not in self._fisse):
                scelte["blocco"] = BLOCCO_CON_PIU_SCHEDE
            risposta = self.ponte.chiedi("periferica", id=oggetto.id, indice=p["indice"], **scelte) if scelte else {}
            if not risposta.get("ok"):
                return
            porte[posto] = oggetto, risposta["porta"]
            cambiate[oggetto.id, p["indice"]] = risposta["porta"]
            frequenze = frequenze or "frequenza" in scelte
            if "blocco" in scelte and (risposta["porta"].get("blocco") or 0) >= BLOCCO_CON_PIU_SCHEDE:
                alzati.append(oggetto)
                self._alzate.add((oggetto.id, p["indice"]))
            elif "blocco" in scelte:
                # Un driver ASIO può avere un blocco solo suo: non glielo si richiede ogni volta, che lo riaprirebbe.
                self._fisse.add(scheda(p))
            # Quello che l'oggetto ricorda è quello che rinasce col modulo.
            if p["indice"] in oggetto.periferiche:
                oggetto.periferiche[p["indice"]] = scelte_della_porta(risposta["porta"])
        in_ascolto = [posto for posto, (_o, p) in enumerate(porte) if scheda(p) == scheda(prima)]
        altri = [posto for posto in range(len(porte)) if posto not in in_ascolto]
        for posto in range(len(porte)):
            accorda(posto, posto in altri)
        # Per ultimo: un dispositivo che cambia frequenza o blocco si riapre, e lascia il posto a un altro.
        if not self._passa_il_tempo({porte[posto][0].id for posto in in_ascolto}, [porte[posto] for posto in altri]):
            for posto in in_ascolto:
                accorda(posto, True)
        discordi, gia_detto = bool(elenchi) and frequenza is None, self._discordi
        self._discordi = discordi
        notizia = None
        if frequenze or alzati or (discordi and not gia_detto):
            notizia = {"schede": len(schede), "frequenza": frequenza if frequenze else None,
                       "blocco": BLOCCO_CON_PIU_SCHEDE if alzati else None, "chi": alzati, "discordi": discordi}
        return {"porte": cambiate, "notizia": notizia}

    def _passa_il_tempo(self, in_ascolto, altre):
        """Fa dare il tempo al motore a uno dei moduli in_ascolto, per id. Rack lo dà al primo dispositivo che gli chiede
        dei campioni quando il posto è libero: si chiudono gli altri, (oggetto, porta), si aspetta, e si riaprono com'erano.
        Falso se in ATTESA_DEL_TEMPO secondi non è riuscito."""
        def chi():
            return self.ponte.chiedi("stato").get("principale")
        if chi() in in_ascolto:
            return True
        for oggetto, p in altre:
            self.ponte.chiedi("periferica", id=oggetto.id, indice=p["indice"], dispositivo=-1)
        fine = time.monotonic() + ATTESA_DEL_TEMPO
        while not (riuscito := chi() in in_ascolto) and time.monotonic() < fine:
            time.sleep(0.01)
        for oggetto, p in altre:
            scelte = {k: p[k] for k in ("dispositivo", "frequenza", "blocco") if p.get(k) is not None}
            if not self.ponte.chiedi("periferica", id=oggetto.id, indice=p["indice"], **scelte).get("ok"):
                self._scheda_assente({"nome_dispositivo": p.get("nome_dispositivo") or ""})
        return riuscito

    def _dopo_un_modulo_audio(self, oggetto):
        """Dopo un comando che può riaprire la porta di un modulo audio, o cambiare chi dà il tempo dal suo menu."""
        if oggetto.id in self._audio:
            self._di_le_schede(self._accorda_le_schede())

    def _di_le_schede(self, esito):
        if esito is not None and esito["notizia"] is not None:
            self.notifica("schede_accordate", esito["notizia"])

    def _vivo_per(self, oggetto, richiamo):
        if self.ponte is None or oggetto.id is None:
            richiamo(None, _("Rack non è in funzione"))
            return False
        return True

    def _info(self, oggetto, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("info", id=oggetto.id)
        if risposta.get("ok"):
            for parametro in risposta.get("parametri", []):
                _testo_leggibile(parametro)
            richiamo(risposta, None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _param(self, oggetto, indice, valore, testo, richiamo, cerca=None):
        if not self._vivo_per(oggetto, richiamo):
            return
        argomenti = {"testo": testo} if testo is not None else {"valore": valore}
        if cerca and testo is None:
            argomenti["cerca"] = cerca
        risposta = self.ponte.chiedi("param", id=oggetto.id, indice=indice, **argomenti)
        if not risposta.get("ok"):
            richiamo(None, risposta.get("errore", ""))
            return
        parametro = _testo_leggibile(risposta["parametro"])
        oggetto.valori[indice] = parametro["valore"]
        richiamo(parametro, None)

    def _regola(self, oggetto, indice, funzione, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("info", id=oggetto.id)
        if not risposta.get("ok"):
            richiamo(None, risposta.get("errore", ""))
            return
        parametro = next((p for p in risposta.get("parametri", []) if p.get("indice") == indice), None)
        if parametro is None:
            richiamo(None, f"Il modulo non ha il parametro {indice}")
            return
        nuovo = funzione(parametro["valore"])
        if nuovo is None:
            richiamo(_testo_leggibile(dict(parametro, limite=True)), None)
            return
        self._param(oggetto, indice, nuovo, None, richiamo)

    def _premi(self, oggetto, indice, minimo, massimo, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        self.ponte.esigi("param", id=oggetto.id, indice=indice, valore=massimo)
        # Il motore deve vedere il pulsante giù per qualche blocco audio, pochi millisecondi.
        time.sleep(TEMPO_PULSANTE)
        risposta = self.ponte.esigi("param", id=oggetto.id, indice=indice, valore=minimo)
        richiamo(_testo_leggibile(risposta["parametro"]), None)

    def _segnali(self, oggetto, richiamo, tutte, attacca, numero=None, volte=0):
        """La misura vuole il suo tempo, e questo filo non dorme, perché ci passano anche le note della tastiera
        virtuale: la prima richiesta la comincia, e un orologio rimette in coda quella che la legge. Il ponte ne fa
        una alla volta: una richiesta nuova prende il posto di quella che aspettava, che tace. Anche di una di F9."""
        if numero is None:
            self._misura = numero = self._misura + 1
            self._lettura += 1
        elif numero != self._misura:
            return
        if not self._vivo_per(oggetto, richiamo):
            return
        # L'uscita da misurare si attacca una volta sola, e il ponte la stacca alla prima lettura buona.
        ultima = volte == MISURE_AL_MASSIMO
        argomenti = {"comincia": True} if volte == 0 else {"ultima": True} if ultima else {}
        if attacca is not None and volte == 0:
            argomenti["attacca"] = attacca
        risposta = self.ponte.chiedi("segnali", id=oggetto.id, tutte=tutte, **argomenti)
        if risposta.get("ok") and not risposta["completa"] and not ultima:
            # Un cavo o un canale nuovo fanno ricominciare la misura: si aspetta ancora, ma non per sempre.
            orologio = threading.Timer(ATTESA_MISURA, self.coda.put, [("segnali", oggetto, richiamo, tutte, attacca, numero, volte + 1)])
            orologio.daemon = True
            orologio.start()
            return
        self._torna_a_osservare(oggetto)
        if not risposta.get("ok"):
            richiamo(None, risposta.get("errore", ""))
        elif not risposta["durata"] and any(p["collegato"] or p["attaccato"] for p in risposta["prese"]):
            richiamo(None, _("la misura non è riuscita, riprova"))
        else:
            richiamo(risposta["prese"], None)

    def _torna_a_osservare(self, misurato):
        """Dopo una misura fatta dalla griglia si torna a osservare l'oggetto della finestra aperta, o nessuno."""
        if self._osservato is None or self._osservato.id is None:
            self.ponte.chiedi("osserva")
        elif self._osservato is not misurato:
            self.ponte.chiedi("osserva", id=self._osservato.id)

    def _player(self, oggetto, richiamo, vai=None):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("player", id=oggetto.id, **({"vai": vai} if vai is not None else {}))
        if risposta.get("ok"):
            richiamo(risposta["player"], None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _apparecchi_in_uso(self, oggetti, richiamo):
        if self.ponte is None:
            richiamo(None, _("Rack non è in funzione"))
            return
        porte = []
        for oggetto in oggetti:
            if oggetto.id is not None:
                risposta = self.ponte.chiedi("periferiche", id=oggetto.id)
                porte += [(oggetto, p) for p in risposta.get("porte", []) if p.get("tipo") == "audio"]
        self._controller(lambda apparecchi, _problema: richiamo((porte, apparecchi or []), None))

    def _letture(self, oggetto, richiamo, osserva=True, numero=None, volte=0):
        """Dal Fronte, con osserva, la risposta è subito quella che c'è. Per F9 si aspetta come in _segnali, senza
        dormire: una richiesta nuova prende il posto di quella che aspettava, che tace, anche di una di F8."""
        if osserva and oggetto is not self._osservato:
            # Si è aperta la finestra di un altro oggetto: F9, se aspettava, gli ruberebbe la misura dei LED.
            self._lettura += 1
        if not osserva:
            if numero is None:
                self._lettura = numero = self._lettura + 1
                self._misura += 1
            elif numero != self._lettura:
                return
        if not self._vivo_per(oggetto, richiamo):
            return
        if osserva:
            self._osservato = oggetto
        try:
            risposta = self.ponte.chiedi("letture", id=oggetto.id, **({} if osserva else {"osserva": False, "led": True}))
        except PonteCaduto as problema:
            # Il Fronte legge due volte al secondo, ed è quasi sempre lui a scoprire che Rack è caduto.
            richiamo(None, str(problema))
            raise
        if not osserva:
            if risposta.get("ok") and not risposta.get("led_completi", True) and volte < LETTURE_DEI_LED:
                orologio = threading.Timer(ATTESA_LED, self.coda.put, [("letture", oggetto, richiamo, osserva, numero, volte + 1)])
                orologio.daemon = True
                orologio.start()
                return
            self._torna_a_osservare(oggetto)
        if risposta.get("ok"):
            risposta["testi"] = [leggibile(testo) for testo in risposta.get("testi", [])]
            richiamo(risposta, None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _campi(self, oggetto, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("campi", id=oggetto.id)
        if risposta.get("ok"):
            richiamo(risposta.get("campi") or [], None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _scrivi_campo(self, oggetto, indice, etichetta, testo, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("scrivi_campo", id=oggetto.id, indice=indice, etichetta=etichetta, testo=testo)
        if risposta.get("ok"):
            menu_modulo.ricorda(oggetto, risposta.get("prima"), risposta.get("modulo"))
            richiamo(risposta, None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _periferiche(self, oggetto, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("periferiche", id=oggetto.id)
        if risposta.get("ok"):
            richiamo(risposta["porte"], None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _periferica(self, oggetto, indice, scelte, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("periferica", id=oggetto.id, indice=indice, **scelte)
        if risposta.get("ok"):
            porta = risposta["porta"]
            oggetto.periferiche[indice] = scelte_della_porta(porta)
            esito = self._accorda_le_schede((oggetto, indice) if "frequenza" in scelte else None)
            self._ricorda_la_scheda(porta, alzata=(oggetto.id, indice) in self._alzate)
            # Chi ha scelto sente prima com'è la porta adesso, e poi perché.
            richiamo(esito["porte"].get((oggetto.id, indice), porta) if esito is not None else porta, None)
            self._di_le_schede(esito)
        else:
            # Il ponte rimette la porta com'era e la descrive: chi chiama la rilegge da lì. Riaprendosi ha lasciato il
            # posto di chi dà il tempo.
            richiamo(risposta.get("porta"), risposta.get("errore", ""))
            self._di_le_schede(self._accorda_le_schede())

    def _rimetti_porta(self, oggetto, indice, scelte):
        if self.ponte is None or oggetto.id is None:
            return
        risposta = self._rimetti_la_porta(oggetto, indice, scelte)
        if not risposta.get("ok") and (risposta.get("porta") or {}).get("tipo") == "audio":
            self._scheda_assente({"nome_dispositivo": risposta.get("chiesto") or ""})
        # La frequenza che torna con Ctrl+Z comanda, come quando la si sceglie: le altre l'avevano seguita.
        self._di_le_schede(self._accorda_le_schede((oggetto, indice) if "frequenza" in scelte else None))

    def _scheda_assente(self, voluta):
        """La scheda ricordata non c'è: all'avvio si dice con Rack pronto, poi subito."""
        nome = voluta.get("nome_dispositivo", "")
        if self._assenti is None:
            self.notifica("scheda_assente", nome)
        elif nome not in self._assenti:
            self._assenti.append(nome)

    def _metti_opzioni(self, oggetto, scelte):
        """Scrive le opzioni nei dati del modulo, sopra quelli che ha: certi moduli, come il MIDI
        to CV, rimettono al valore di partenza le chiavi che mancano. La porta MIDI resta fuori,
        perché riscriverla la riaprirebbe. Restituisce la risposta del ponte."""
        risposta = self.ponte.chiedi("info", id=oggetto.id)
        if not risposta.get("ok"):
            return risposta
        dati = dict(risposta.get("dati") or {})
        dati.pop("midi", None)
        dati.update(scelte)
        return self.ponte.chiedi("dati", id=oggetto.id, dati=dati)

    def _opzioni(self, oggetto, scelte, richiamo, ricorda=True):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self._metti_opzioni(oggetto, scelte)
        if risposta.get("ok"):
            if ricorda:
                oggetto.opzioni.update(scelte)
            richiamo(risposta.get("dati") or {}, None)
            self._dopo_un_modulo_audio(oggetto)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _porte_di(self, oggetto):
        """Le scelte delle porte audio e MIDI del modulo, per indice."""
        elenco = self.ponte.chiedi("periferiche", id=oggetto.id)
        return {p["indice"]: scelte_della_porta(p) for p in elenco.get("porte", [])} if elenco.get("ok") else {}

    def _rimetti_le_porte(self, oggetto, prima):
        """Dopo un comando sul modulo, rimette le porte che il comando ha cambiato."""
        if not prima:
            return
        dopo = self._porte_di(oggetto)
        for indice, scelte in sorted(prima.items()):
            if dopo.get(indice) != scelte:
                self._rimetti_la_porta(oggetto, indice, scelte)

    def _inizializza(self, oggetto, casuali, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        porte = {} if casuali else self._porte_di(oggetto)
        risposta = self.ponte.chiedi("casuali" if casuali else "inizializza", id=oggetto.id)
        if not risposta.get("ok"):
            richiamo(None, risposta.get("errore", ""))
            return
        self._rimetti_le_porte(oggetto, porte)
        if not casuali:
            self._rimetti_le_porte_nei_dati(oggetto, risposta)
        menu_modulo.ricorda(oggetto, risposta.get("prima"), risposta.get("modulo"))
        richiamo(risposta, None)
        self._dopo_un_modulo_audio(oggetto)

    def _rimetti_le_porte_nei_dati(self, oggetto, risposta):
        """Dalla 1.16.0: le porte MIDI che un modulo tiene nei dati, come quelle di MIDI-CAT,
        tornano quelle di prima dopo Initialize, come le porte del Core. Il modulo di dopo, nella
        risposta, le riprende: così non si ricordano quelle di partenza."""
        chiavi = opzioni_moduli.porte_nei_dati(oggetto.plugin, oggetto.modello)
        prima = (risposta.get("prima") or {}).get("data")
        dopo = (risposta.get("modulo") or {}).get("data")
        if not chiavi or not isinstance(prima, dict) or not isinstance(dopo, dict):
            return
        rimesse = {chiave: prima[chiave] for chiave in chiavi if chiave in prima and dopo.get(chiave) != prima[chiave]}
        if rimesse and self.ponte.chiedi("dati", id=oggetto.id, dati=rimesse).get("ok"):
            dopo.update(rimesse)

    def _incolla(self, oggetto, modulo, richiamo, ricorda=True):
        if not self._vivo_per(oggetto, richiamo):
            return
        try:
            porte = self._porte_di(oggetto)
            risposta = self.ponte.chiedi("incolla", id=oggetto.id, json=modulo)
            if risposta.get("ok"):
                self._rimetti_le_porte(oggetto, porte)
                self._rimetti_le_porte_nei_dati(oggetto, risposta)
        except PonteCaduto as problema:
            # Un modulo può far cadere Rack ricevendo uno stato: chi aspetta la risposta lo deve sapere.
            richiamo(None, str(problema))
            raise
        if not risposta.get("ok"):
            richiamo(None, risposta.get("errore", ""))
            return
        if ricorda:
            menu_modulo.ricorda(oggetto, risposta.get("prima"), risposta.get("modulo"))
        richiamo(risposta, None)

    def _spegni(self, oggetto, spento):
        if self.ponte is None or oggetto.id is None:
            return
        risposta = self.ponte.chiedi("spegni", id=oggetto.id, spento=spento)
        if not risposta.get("ok"):
            self.notifica("errore", f"{oggetto.detto}: {risposta.get('errore', '')}")

    def _gemello(self, originale, gemello, foto):
        if self.ponte is None:
            return
        if originale.id is not None:
            risposta = self.ponte.chiedi("esporta")
            moduli = (risposta.get("patch") or {}).get("modules", []) if risposta.get("ok") else []
            modulo = next((m for m in moduli if isinstance(m, dict) and m.get("id") == originale.id), None)
            if modulo is not None:
                gemello.salvato = copy.deepcopy(modulo)
                gemello.file = self._leggi_i_file(originale)
        self._crea(gemello)
        self._disponi(foto)
        self._scrivi_mappe(foto)
        self._di_le_schede(self._accorda_le_schede())

    def _menu(self, oggetto, richiamo, controllo=None):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("menu", id=oggetto.id, **_il_controllo(controllo))
        if risposta.get("ok"):
            richiamo(risposta.get("voci") or [], None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _menu_dei_controlli(self, oggetto, richiamo):
        if not self._vivo_per(oggetto, richiamo):
            return
        risposta = self.ponte.chiedi("menu_dei_controlli", id=oggetto.id)
        if risposta.get("ok"):
            richiamo({(c["tipo"], c["indice"]) for c in risposta.get("controlli", [])}, None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _scegli_menu(self, oggetto, percorso, testo, valore, richiamo, controllo=None, voluta=None):
        if not self._vivo_per(oggetto, richiamo):
            return
        if voluta is not None:
            # Annullando mentre Rack riparte, il modulo può essere rinato con la spunta già a posto.
            menu = self.ponte.chiedi("menu", id=oggetto.id, **_il_controllo(controllo))
            adesso = menu_modulo.riletta({"tipo": "voce", "testo": testo, "percorso": percorso}, menu.get("voci"))
            if adesso is None or bool(adesso.get("spuntata")) == voluta:
                richiamo(None, None)
                return
        # Una voce può aprire un dialogo di Windows, come quello per caricare un campione: lo apre
        # Rack, che gira senza finestra e in secondo piano, e ha bisogno del permesso di chi sta
        # davanti per portarlo in primo piano. Intanto il ponte aspetta che il dialogo si chiuda.
        permetti_il_primo_piano(self.rack)
        argomenti = {**_il_controllo(controllo), **({"valore": valore} if valore is not None else {})}
        risposta = self.ponte.chiedi("scegli_menu", id=oggetto.id, percorso=percorso, testo=testo, attesa=ATTESA_MENU, **argomenti)
        if risposta.get("ok"):
            menu_modulo.ricorda(oggetto, risposta.get("prima"), risposta.get("modulo"))
            richiamo(risposta, None)
            self._dopo_un_modulo_audio(oggetto)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _registra(self, oggetti, richiamo, player=()):
        if self.ponte is None:
            richiamo(None, _("Rack non è in funzione"))
            return
        stati, problemi = self._stati_dei_recorder(oggetti)
        if not stati:
            richiamo(None, problemi[0] if problemi else _("nessun Recorder in Rack"))
            return
        accendere = not any(registrava for _o, registrava in stati)
        if self._sfumano:
            if accendere:
                # Un altro Recorder, dal suo Fronte: chi aspetta la musica non va abbandonato, o non si fermerebbe più.
                richiamo(None, _("la musica sta ancora sfumando"))
                return
            # Ripremuto mentre la musica sfuma: un secondo stop la taglia, e chi aspettava ferma i Recorder.
            for uno in self._sfumano:
                self._premi_un_player(uno, "stop")
            return
        if self._in_coda and accendere:
            # Come qui sopra: chi aspetta la coda non va abbandonato.
            richiamo(None, _("la registrazione si sta ancora fermando"))
            return
        self._giro_di_registrazione += 1
        # Ripremuto mentre si aspetta la coda: si ferma subito.
        subito, self._in_coda = self._in_coda, False
        if not accendere and not subito:
            self._sfumano = [p for p in self._da_registrare(player) if self._ferma_un_player(p)]
            coda = self._coda_del_ducking()
            if self._sfumano:
                self._aspetta_la_musica(oggetti, richiamo, time.monotonic() + SFUMATURA_PIU_LUNGA, self._giro_di_registrazione, coda)
                return
            if coda:
                self._aspetta_la_coda(oggetti, richiamo, self._giro_di_registrazione, coda)
                return
        self._registra_davvero(accendere, stati, problemi, richiamo, player)

    def _stati_dei_recorder(self, oggetti):
        """Per ogni Recorder in Rack, (oggetto, se registra), e i problemi di chi non risponde."""
        stati, problemi = [], []
        for oggetto in oggetti:
            if oggetto.id is None:
                continue
            risposta = self.ponte.chiedi("registra", id=oggetto.id, premi=False)
            if risposta.get("ok") and risposta.get("dal_gate"):
                # Qui non si può né accendere né spegnere: si sa prima di toccare la musica.
                problemi.append(_("{nome}: lo comanda il cavo nel suo Gate").format(nome=oggetto.detto))
            elif risposta.get("ok"):
                stati.append((oggetto, bool(risposta.get("registrava"))))
            else:
                problemi.append(f"{oggetto.detto}: {risposta.get('errore', '')}")
        return stati, problemi

    def _registra_davvero(self, accendere, stati, problemi, richiamo, player):
        premuti = []
        for oggetto, registrava in stati:
            if registrava == accendere:
                continue
            if accendere:
                self._prepara_il_recorder(oggetto)
            risposta = self.ponte.chiedi("registra", id=oggetto.id)
            if risposta.get("ok"):
                premuti.append(oggetto)
            else:
                problemi.append(f"{oggetto.detto}: {risposta.get('errore', '')}")
        if premuti:
            time.sleep(TEMPO_REGISTRAZIONE)
        quanti = 0
        for oggetto in premuti:
            risposta = self.ponte.chiedi("registra", id=oggetto.id, premi=False)
            if risposta.get("ok") and bool(risposta.get("registrava")) == accendere:
                quanti += 1
            elif accendere:
                problemi.append(_("{nome}: la registrazione non è partita").format(nome=oggetto.detto))
            else:
                problemi.append(f"{oggetto.detto}: la registrazione non si è fermata")
        richiamo({"accesa": accendere, "quanti": quanti, "problemi": problemi}, None)
        partiti = self._da_registrare(player) if accendere and quanti else []
        for uno in partiti:
            # Dalla 3.3.1, chiesto da Gabriele: col Casuale ogni registrazione ha un ordine nuovo, dal primo brano. Prima il
            # Player ripartiva da quello su cui si era fermato. Lo guarda lui, se è fermo e se il Casuale è acceso.
            self.ponte.chiedi("player", id=uno.id, mescola=True)
            self._premi_un_player(uno, "play")
        if partiti:
            self._guarda_se_suonano(partiti, self._giro_di_registrazione, PROVE_DEL_PLAYER)

    def _da_registrare(self, player):
        """Dei Player dati, quelli che partono e si fermano con la registrazione."""
        scelti = []
        for oggetto in player:
            risposta = self.ponte.chiedi("info", id=oggetto.id) if oggetto.id is not None else {}
            valori = {p.get("indice"): p.get("valore") for p in risposta.get("parametri", [])}
            if (valori.get(playlist.CON_LA_REGISTRAZIONE) or 0) > 0.5:
                scelti.append(oggetto)
        return scelti

    def _premi_un_player(self, oggetto, pulsante):
        indice = playlist.PULSANTI[pulsante]
        self.ponte.chiedi("param", id=oggetto.id, indice=indice, valore=1.0)
        time.sleep(TEMPO_PULSANTE)
        self.ponte.chiedi("param", id=oggetto.id, indice=indice, valore=0.0)

    def _stato_del_player(self, oggetto):
        risposta = self.ponte.chiedi("player", id=oggetto.id) if oggetto.id is not None else {}
        return risposta.get("player") or {}

    def _ferma_un_player(self, oggetto):
        """Preme il suo Stop. Vero se adesso sta sfumando. Anche se dice di essere fermo: può avere un file che si sta
        aprendo piano, e la musica partirebbe a registrazione finita."""
        self._premi_un_player(oggetto, "stop")
        return self._stato_del_player(oggetto).get("stato") == "si_ferma"

    def _rimanda(self, attesa, *lavoro):
        """Rimette un lavoro in coda fra un po': questo filo non dorme, perché ci passano anche le note."""
        orologio = threading.Timer(attesa, self.coda.put, [lavoro])
        orologio.daemon = True
        orologio.start()

    def _coda_del_ducking(self):
        """Dalla 3.3.0: i secondi che la registrazione deve aspettare prima di fermarsi, perché nel file ci sia anche
        l'ultima parola: l'anticipo più lungo fra i Player che mandano le voci alla registrazione, dalle uscite Ducking.
        Si guardano tutti quelli della griglia, anche se la registrazione si ferma dal Fronte del Recorder, che la
        musica non la tocca. Uno spento non ritarda."""
        coda = 0.0
        for numero, oggetto in self._player_in_rack.items():
            if numero not in self._presi or oggetto.id != numero or oggetto.spento:
                continue
            risposta = self.ponte.chiedi("info", id=numero)
            if any(u.get("collegato") for u in risposta.get("uscite", []) if u.get("indice") in playlist.USCITE_DUCKING):
                coda = max(coda, *(p.get("valore") or 0.0 for p in risposta.get("parametri", []) if p.get("indice") == playlist.ANTICIPO), 0.0)
        return coda

    def _aspetta_la_coda(self, oggetti, richiamo, giro, coda):
        self._in_coda = True
        self._rimanda(coda, "ferma_i_recorder", oggetti, richiamo, giro)

    def _ferma_i_recorder(self, oggetti, richiamo, giro):
        if self.ponte is None or giro != self._giro_di_registrazione:
            return
        self._in_coda = False
        # Si riguarda: un Recorder che intanto si è fermato da sé, a premerlo ripartirebbe.
        stati, problemi = self._stati_dei_recorder(oggetti)
        if any(registrava for _o, registrava in stati):
            self._registra_davvero(False, stati, problemi, richiamo, ())
        else:
            richiamo({"accesa": False, "quanti": max(1, len(stati)), "problemi": problemi}, None)

    def _aspetta_la_musica(self, oggetti, richiamo, scadenza, giro, coda=0.0, detto=False):
        """La registrazione si ferma quando la musica ha finito di sfumare, così nel file la sfumatura c'è tutta. Se
        intanto Rack si è fermato, l'ha già detto lui."""
        if self.ponte is None or giro != self._giro_di_registrazione:
            return
        if time.monotonic() < scadenza and any(self._stato_del_player(p).get("stato") == "si_ferma" for p in self._sfumano):
            if not detto:
                self.notifica("musica_sfuma", None)
            self._rimanda(ATTESA_DEL_PLAYER, "aspetta_la_musica", oggetti, richiamo, scadenza, giro, coda, True)
            return
        self._sfumano = []
        if coda:
            self._aspetta_la_coda(oggetti, richiamo, giro, coda)
        else:
            self._ferma_i_recorder(oggetti, richiamo, giro)

    def _guarda_se_suonano(self, partiti, giro, volte):
        """Il file si apre in un altro filo: si aspetta un attimo di sapere che cosa suona davvero, e lo si dice."""
        if self.ponte is None or giro != self._giro_di_registrazione:
            return
        musica, si_aspetta = [], False
        for oggetto in partiti:
            stato = self._stato_del_player(oggetto)
            brani = stato.get("brani", [])
            file = next((b["file"] for b in brani if b["id"] == stato.get("brano")), None)
            # Finché di un brano non si sa che manca o che non si legge, può ancora partire.
            buoni = any(b.get("stato") not in ("manca", "non_si_legge") for b in brani)
            esito = "suona" if stato.get("stato") == "suona" else "vuota" if not brani else "si_apre" if buoni else "niente"
            si_aspetta = si_aspetta or esito == "si_apre"
            musica.append((oggetto, esito, file))
        if si_aspetta and volte:
            self._rimanda(ATTESA_DEL_PLAYER, "guarda_se_suonano", partiti, giro, volte - 1)
            return
        self.notifica("musica_partita", musica)

    def _prepara_il_recorder(self, oggetto):
        """La cartella del file del Recorder, se manca: senza, il Recorder non registra. Dalla 3.2.0 anche la sua
        frequenza: il Recorder non converte, scrive nel file quella che ha, e una patch salvata con un'altra scheda può
        avergliene lasciata una che non è quella del motore. Il file suonerebbe più in fretta o più piano."""
        risposta = self.ponte.chiedi("info", id=oggetto.id)
        dati = (risposta.get("dati") or {}) if risposta.get("ok") else {}
        if dati.get("sampleRate"):
            motore = round(self.ponte.chiedi("stato").get("frequenza") or 0)
            if motore and dati["sampleRate"] != motore:
                self._metti_opzioni(oggetto, {"sampleRate": motore})
                if "sampleRate" in oggetto.opzioni:
                    oggetto.opzioni["sampleRate"] = motore
        file = dati.get("path")
        if file:
            # Se non si crea, lo dirà il ponte, che rifiuta un file senza cartella.
            with contextlib.suppress(OSError):
                os.makedirs(os.path.dirname(file), exist_ok=True)

    def _messaggio(self, byte):
        if byte[0] == 0xB0 and byte[1] in manopole.CC:
            self._cc_manopole[byte[1]] = byte[2]
        if self.ponte is not None:
            self.ponte.chiedi("messaggio", byte=byte)

    def _ricorda_la_scheda(self, porta, alzata=False):
        """Una porta audio con un dispositivo scelto nel Fronte diventa la scheda audio dei moduli
        nuovi: la notizia scheda_audio la porta alla finestra, che la scrive nelle impostazioni. Dalla 2.21.2 non un
        microfono: in Windows è quasi sempre una scheda a sé, senza uscite, e le griglie nuove resterebbero mute.
        Dalla 3.2.0, alzata: il blocco grande che le ha dato SoundClay non è quello delle griglie con una scheda sola."""
        if porta.get("tipo") != "audio" or porta.get("dispositivo", -1) < 0 or not porta.get("nome_dispositivo"):
            return
        if any(d.get("id") == porta["dispositivo"] and d.get("uscite") == 0 for d in porta.get("dispositivi", [])):
            return
        scheda = {"nome_driver": porta.get("nome_driver", ""), "nome_dispositivo": porta["nome_dispositivo"]}
        scheda.update({k: porta[k] for k in ("frequenza", "blocco") if porta.get(k) is not None})
        if alzata:
            scheda.pop("blocco", None)
            if (self.scheda_audio or {}).get("blocco") is not None:
                scheda["blocco"] = self.scheda_audio["blocco"]
        if scheda != self.scheda_audio:
            self.scheda_audio = scheda
            self.notifica("scheda_audio", scheda)

    def _tastiera(self, scelte, richiamo):
        if self.ponte is None:
            richiamo(None, _("Rack non è in funzione"))
            return
        risposta = self.ponte.chiedi("tastiera", **scelte)
        if risposta.get("ok"):
            richiamo(risposta["tastiera"], None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _nota(self, nota, velocita):
        if self.ponte is not None:
            self.ponte.chiedi("nota", nota=nota, velocita=velocita)

    def _osserva_niente(self):
        self._osservato = None
        if self.ponte is not None:
            self.ponte.chiedi("osserva")

    def _mappe(self, foto):
        if self.ponte is None:
            return
        self._scrivi_mappe(foto)

    def _scrivi_mappe(self, foto):
        """Scrive nei dati di ogni mappatore della fotografia le sue mappature, con gli id di
        adesso: le mappature verso un modulo che Rack non ha si saltano.

        In Rack un parametro ha una mappatura sola, e il mappatore che lo chiede quando un altro
        lo tiene ancora non lo prende. Così, dalla 1.16.0, con due mappatori o più prima si
        svuotano tutti, poi si scrivono: una mappatura che passa dall'uno all'altro arriva sempre."""
        mappe = foto.get("mappe") or []
        mappatori = [o for o, _colonna, _riga in foto["case"] if mappature.e_mappatore(o) and o.id is not None]
        passate = (mappe,) if len(mappatori) < 2 else ([], mappe)
        for da_scrivere in passate:
            for oggetto in mappatori:
                maps = mappature.maps_per_rack(da_scrivere, oggetto, lambda bersaglio: bersaglio.id, riempi=True)
                risposta = self.ponte.chiedi("dati", id=oggetto.id, dati={"maps": maps})
                if not risposta.get("ok"):
                    self.notifica("errore", f"{oggetto.detto}: {risposta.get('errore', '')}")

    def _ascolta(self, acceso):
        if self.ponte is not None:
            self.ponte.chiedi("ascolta", acceso=bool(acceso))
            # Per ascoltare servono aperti subito. Per chiuderli c'è tempo: la manopola gira ancora.
            if acceso:
                self._controller(None)

    def _ascoltato(self, richiamo):
        if self.ponte is None:
            richiamo(None, _("Rack non è in funzione"))
            return
        risposta = self.ponte.chiedi("ascoltato")
        if risposta.get("ok"):
            richiamo(risposta.get("ascoltato") or {}, None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _aggiungi(self, oggetto, foto):
        if self.ponte is None:
            return
        self._crea(oggetto)
        self._disponi(foto)
        self._scrivi_mappe(foto)
        self._rimetti_le_manopole()
        self._di_le_schede(self._accorda_le_schede())

    def _togli(self, oggetto, foto):
        if self.ponte is None or oggetto.id is None:
            return
        self.ponte.esigi("togli", id=oggetto.id)
        self._presi.discard(oggetto.id)
        oggetto.id = None
        self._disponi(foto)
        # Rack svuota da sé gli slot verso il modulo tolto, ma ne lascia il CC: si riscrivono.
        self._scrivi_mappe(foto)

    def _collega(self, cavo):
        if self.ponte is None or cavo.da.id is None or cavo.a.id is None:
            return
        risposta = self.ponte.chiedi("collega", da=cavo.da.id, uscita=cavo.uscita, a=cavo.a.id, ingresso=cavo.ingresso, colore=cavo.colore)
        if not risposta.get("ok"):
            self.notifica("errore", f"{cavo.da.detto}, {cavo.a.detto}: {risposta.get('errore', '')}")
            return
        cavo.id = risposta["cavo"]["id"]

    def _colora(self, cavo):
        if self.ponte is None or cavo.id is None:
            return
        risposta = self.ponte.chiedi("colora", id=cavo.id, colore=cavo.colore)
        if not risposta.get("ok"):
            self.notifica("errore", risposta.get("errore", ""))

    def _scollega(self, cavo):
        if self.ponte is None or cavo.id is None:
            return
        risposta = self.ponte.chiedi("scollega", id=cavo.id)
        cavo.id = None
        if not risposta.get("ok"):
            self.notifica("errore", risposta.get("errore", ""))

    def _svuota(self, oggetti):
        if self.ponte is None:
            return
        for oggetto in oggetti:
            if oggetto.id is not None:
                # Si apre un'altra griglia: i file di questi moduli non servono più, e un modulo
                # nuovo con lo stesso id non deve ritrovarli.
                self.ponte.esigi("togli", id=oggetto.id, dimentica=True)
                self._presi.discard(oggetto.id)
                oggetto.id = None

    def _disponi(self, foto):
        if self.ponte is None:
            return
        moduli = [{"id": o.id, "hp": hp, "riga": fila} for o, hp, fila in disposizione(foto) if o.id is not None]
        if self.id_ponte is not None:
            moduli.append({"id": self.id_ponte, "hp": 0, "riga": RIGA_DEL_PONTE})
        self.ponte.esigi("disponi", moduli=moduli)

    def _motore(self, richiamo):
        if self.ponte is None:
            richiamo(None, _("Rack non è in funzione"))
            return
        risposta = self.ponte.chiedi("motore", **(self.motore_scelto or {}))
        if risposta.get("ok"):
            richiamo(risposta, None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _rimetti_il_motore(self):
        """All'avvio, la frequenza e i fili scelti: se Rack li rifiuta lo si dice, e Rack parte
        lo stesso, con i suoi."""
        if not self.motore_scelto:
            return
        risposta = self.ponte.chiedi("motore", **self.motore_scelto)
        if not risposta.get("ok"):
            self.notifica("errore", _("Impostazioni del motore: {errore}").format(errore=risposta.get("errore", "")))

    def _carico(self, richiamo):
        if self.ponte is None:
            richiamo(None, _("Rack non è in funzione"))
            return
        risposta = self.ponte.chiedi("carico")
        if risposta.get("ok"):
            richiamo(risposta, None)
        else:
            richiamo(None, risposta.get("errore", ""))

    def _sorveglia(self):
        """Ogni OGNI_QUANTO_IL_CARICO secondi, con Rack in funzione: il carico, e dalla 2.17.0 gli apparecchi MIDI,
        così uno attaccato adesso si trova da solo."""
        self._sorveglia_il_carico()
        if self.ponte is not None and self.stato_rack == IN_FUNZIONE:
            self._controller(None)

    def _controller(self, richiamo):
        if self.ponte is None:
            if richiamo is not None:
                richiamo(None, _("Rack non è in funzione"))
            return
        risposta = self.ponte.chiedi("controller", esclusi=list(self.controller_esclusi))
        if not risposta.get("ok"):
            if richiamo is not None:
                richiamo(None, risposta.get("errore", ""))
            return
        # Mentre Rack parte si apre soltanto: chi manca o è occupato si dice dopo Rack pronto.
        if self.stato_rack == IN_FUNZIONE and not self._sta_nascendo:
            self._confronta_gli_apparecchi((risposta.get("controller") or {}).get("apparecchi") or [])
        if richiamo is not None:
            richiamo(list(self.apparecchi or []), None)

    def _confronta_gli_apparecchi(self, elenco):
        """Dice alla finestra, con la notizia apparecchi, chi è arrivato, chi se n'è andato, chi è occupato da un
        altro programma e chi si è liberato. Si contano per nome senza numero, perché due uguali sono due. Un
        occupato si dice una volta, finché non lo si sente di nuovo o non se ne va: chiuso, quando non serve a
        nessuno, non vuol dire libero. La tastiera ricordata, se c'è e non suona, si collega."""
        def conta(chi, *stati):
            return collections.Counter(senza_numero(a["nome"]) for a in chi or () if not stati or a["stato"] in stati)
        voluta = senza_numero((self.tastiera_vera or {}).get("nome_dispositivo") or "")
        se_c_e = {a["stato"] for a in elenco if senza_numero(a["nome"]) == voluta} if voluta else set()
        # Se è occupata il ponte la tiene già a mente, e la riprende da solo.
        if se_c_e and not conta(elenco, "tastiera") and "occupato" not in se_c_e and (self._collega_la_tastiera() or (None, None))[1] is True:
            next(a for a in elenco if senza_numero(a["nome"]) == voluta)["stato"] = "tastiera"
        prima, self.apparecchi = self.apparecchi, elenco
        adesso, di_prima, occupati, detti = conta(elenco), conta(prima), conta(elenco, "occupato"), self._occupati_detti
        arrivi = adesso - di_prima if prima is not None else collections.Counter()
        persi = di_prima - adesso
        tastiere = conta(elenco, "tastiera") - conta(prima, "tastiera") if prima is not None else collections.Counter()
        da_dire = occupati - detti
        nuovi = arrivi - tastiere - da_dire
        # Quelli che si sentono in più, senza i nuovi arrivati, sono occupati che si sono liberati.
        sentiti = conta(elenco, "aperto", "tastiera") - conta(prima, "aperto", "tastiera") - (arrivi - da_dire)
        liberati = (detti - occupati) & sentiti
        self._occupati_detti = ((detti | occupati) - liberati - persi | occupati) & adesso
        notizia = {"tastiere": tastiere, "nuovi": nuovi, "persi": persi, "occupati": da_dire, "liberi": liberati - tastiere}
        if any(notizia.values()):
            self.notifica("apparecchi", {chiave: list(nomi.elements()) for chiave, nomi in notizia.items()})

    def _sorveglia_il_carico(self):
        """Dalla 1.20.0, scelta di Gabriele: quando il picco di un secondo supera il 100%, e
        l'audio gracchia, la finestra lo sa con la notizia sovraccarico, al massimo una volta
        ogni AVVISO_DEL_CARICO secondi. La prima misura dopo l'avvio fa solo da punto di partenza."""
        if self.ponte is None or self.stato_rack != IN_FUNZIONE:
            return
        risposta = self.ponte.chiedi("carico")
        if not risposta.get("ok"):
            return
        sopra = risposta.get("sopra") or 0
        visti, self._sopra_visti = self._sopra_visti, sopra
        if visti is None or sopra <= visti:
            return
        adesso = time.monotonic()
        if self._ultimo_avviso is not None and adesso - self._ultimo_avviso < AVVISO_DEL_CARICO:
            return
        self._ultimo_avviso = adesso
        self.notifica("sovraccarico", risposta)

    def _stato(self):
        dati = {"stato": self.stato_rack}
        if self.ponte is not None:
            dati.update(self.ponte.esigi("stato"))
            dati["moduli"] = len([m for m in self.ponte.esigi("moduli")["moduli"] if not m.get("ponte")])
        self.notifica("stato", dati)
