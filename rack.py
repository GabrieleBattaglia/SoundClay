"""Lanciare VCV Rack 2 senza finestra e parlare col ponte.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 2, dal codice della prova del ponte della tappa 1.

Rack parte con -h, senza finestra, e con -u, una cartella utente sua: aprendo e salvando Rack
passa per la cartella dell'autosave, e quella del Rack normale non va toccata. La porta del
ponte arriva in SOUNDCLAY_PORTA, e in SOUNDCLAY_CHIAVE una chiave casuale, nuova a ogni avvio,
che il cliente manda per prima riga: il ponte chiude il canale a chi non la conosce. Rack si
chiude in ordine ricevendo un Invio sullo stdin.
"""

import contextlib
import ctypes
import json
import os
import secrets
import shutil
import socket
import subprocess
import time

import file_json
from lingua import _
from patch_vcv import PLUGIN_PONTE

# Dove l'installatore di VCV mette Rack 2 Free: nei Programmi a 64 bit, che non stanno per forza
# in C:. Lo stesso percorso che SoundClay.iss cerca con {commonpf64}.
RACK_PREDEFINITO = os.path.join(os.environ.get("PROGRAMW6432") or os.environ.get("PROGRAMFILES") or r"C:\Program Files",
                                "VCV", "Rack2Free", "Rack.exe")
# Rack su Windows crea un mutex col nome dell'applicazione e, se c'è già, mostra un messaggio
# e si chiude: lo si cerca prima di lanciarlo.
NOME_MUTEX = "VCV Rack"
# La versione di Rack 2 Free con cui SoundClay è provato, se quella installata non si legge.
VERSIONE_DI_RISERVA = "2.6.6"
# Il ponte più vecchio con cui questo SoundClay sa parlare: sale ogni volta che il programma
# comincia a usare qualcosa che il ponte di prima non ha. Dalla 2.11.6 il canale chiede la chiave; col
# 2.22.0 aprire il Fronte di un modulo di Sapphire faceva cadere Rack.
PONTE_MINIMO = "2.29.1"
ATTESA_AVVIO = 90.0
ATTESA_RISPOSTA = 30.0
ATTESA_CHIUSURA = 20.0


class RackGiaAperto(RuntimeError):
    """Un altro Rack è aperto: Rack ammette una sola istanza."""


class RackAssente(FileNotFoundError):
    """Rack.exe non c'è: VCV Rack 2 Free non è installato, o non nella cartella di serie."""


class PonteCaduto(ConnectionError):
    """Il canale col ponte si è chiuso o non risponde: di solito Rack è caduto."""


class PonteVecchio(PonteCaduto):
    """Il ponte è più vecchio di PONTE_MINIMO: con lui non si parla, e chi aspetta un ponte
    caduto prende anche questo."""


def rack_aperto():
    """Vero se un Rack ufficiale è in esecuzione, cercando il suo mutex."""
    from ctypes import wintypes
    sincronizza = 0x00100000
    # Una maniglia è grande quanto un puntatore: senza i tipi ctypes la taglierebbe a 32 bit.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenMutexW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.OpenMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    maniglia = kernel.OpenMutexW(sincronizza, False, NOME_MUTEX)
    if maniglia:
        kernel.CloseHandle(maniglia)
        return True
    return False


def versione_installata(eseguibile=RACK_PREDEFINITO, riserva=VERSIONE_DI_RISERVA):
    """La versione del Rack installato, dal primo titolo del CHANGELOG.html che gli sta accanto.

    Rack.exe non porta la versione nelle sue proprietà, e lanciarlo per chiederla costa un
    avvio: il changelog dell'installazione basta. Se manca, la versione di riserva.
    """
    import re
    try:
        with open(os.path.join(os.path.dirname(eseguibile), "CHANGELOG.html"), encoding="utf-8", errors="replace") as f:
            inizio = f.read(4000)
    except OSError:
        return riserva
    trovata = re.search(r"<h3>\s*(\d+\.\d+\.\d+)", inizio)
    return trovata.group(1) if trovata else riserva


def porta_libera():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def versione_ponte(compilato):
    """La versione del ponte compilato, dal suo plugin.json."""
    with open(os.path.join(compilato, "plugin.json"), encoding="utf-8") as f:
        return json.load(f)["version"]


def _numeri(versione):
    """(2, 11, 6) da "2.11.6"; un pezzo che non è un numero vale zero."""
    return tuple(int(pezzo) if pezzo.isdigit() else 0 for pezzo in str(versione).split("."))


def ponte_vecchio(versione):
    """Vero se la versione del ponte è più vecchia di quella che SoundClay richiede."""
    return _numeri(versione) < _numeri(PONTE_MINIMO)


def controlla_ponte(compilato):
    """PonteVecchio se il ponte compilato è più vecchio di PONTE_MINIMO: capita dai sorgenti,
    quando bridge/dist è rimasta da una compilazione precedente."""
    versione = versione_ponte(compilato)
    if ponte_vecchio(versione):
        raise PonteVecchio(_("il ponte compilato è la versione {trovata}, serve almeno la {minima}: ricompilalo con make dist, nella cartella bridge").format(
            trovata=versione, minima=PONTE_MINIMO))


def _file_di(cartella):
    """I file di una cartella, a qualunque profondità, coi percorsi relativi, in ordine."""
    return sorted(os.path.relpath(os.path.join(dove, nome), cartella) for dove, _cartelle, file in os.walk(cartella) for nome in file)


def _uguali(compilato, destinazione):
    """Vero se la copia installata ha gli stessi file, byte per byte, del ponte compilato, anche
    nelle sottocartelle, come la res di un plugin di Rack."""
    import filecmp
    if not os.path.isdir(destinazione):
        return False
    nomi = _file_di(compilato)
    if nomi != _file_di(destinazione):
        return False
    return all(filecmp.cmp(os.path.join(compilato, n), os.path.join(destinazione, n), shallow=False) for n in nomi)


def installa_ponte(cartella_utente, compilato, tentativi=6):
    """Copia il ponte compilato, la cartella dist/SoundClay, fra i plugin di Rack.

    Se la copia installata è già uguale non si tocca: appena copiata, la DLL può restare
    bloccata per qualche istante, per esempio dall'antivirus, e cancellarla darebbe Accesso
    negato. Quando va cambiata, un blocco si riprova qualche volta prima di arrendersi.
    """
    plugin = os.path.join(cartella_utente, "plugins-win-x64")
    os.makedirs(plugin, exist_ok=True)
    destinazione = os.path.join(plugin, PLUGIN_PONTE)
    if not _uguali(compilato, destinazione):
        for tentativo in range(tentativi):
            try:
                if os.path.isdir(destinazione):
                    shutil.rmtree(destinazione)
                shutil.copytree(compilato, destinazione)
                break
            except PermissionError:
                if tentativo == tentativi - 1:
                    raise
                time.sleep(0.5)
    # Un pacchetto .vcvplugin del ponte lasciato lì Rack lo aprirebbe all'avvio, sopra la copia.
    for nome in os.listdir(plugin):
        if nome.startswith(PLUGIN_PONTE + "-") and nome.endswith(".vcvplugin"):
            os.remove(os.path.join(plugin, nome))


def spegni_il_controllo_degli_aggiornamenti(cartella_utente):
    """Issue 28: all'avvio Rack lancia un filo che aspetta quattro secondi e poi cerca gli aggiornamenti. Se lo si chiude
    prima, circa quattro volte su dieci il processo non esce: distrugge la variabile su cui quel filo aspettava, e resta
    lì. Senza finestra il suo esito non si vede, e SoundClay ha la sua voce di menu: il controllo si spegne, nella cartella di Rack che è solo sua. Le
    altre impostazioni restano. Un file guasto, o che non si scrive, si lascia com'è: Rack parte lo stesso."""
    percorso = os.path.join(cartella_utente, "settings.json")
    try:
        with open(percorso, encoding="utf-8-sig") as f:
            dati = json.load(f)
    except FileNotFoundError:
        dati = {}
    except (OSError, ValueError):
        return
    if not isinstance(dati, dict) or dati.get("autoCheckUpdates") is False:
        return
    with contextlib.suppress(OSError):
        file_json.scrivi(percorso, {**dati, "autoCheckUpdates": False})


class Ponte:
    """Il cliente del ponte: una richiesta JSON per riga, una risposta per riga."""

    def __init__(self, porta, scadenza, processo=None, attesa_risposta=ATTESA_RISPOSTA, annulla=None, chiave=None):
        self.numero = 0
        self.resto = b""
        while True:
            if processo is not None and processo.poll() is not None:
                raise PonteCaduto(_("Rack si è chiuso prima di aprire il ponte, codice {codice}").format(codice=processo.returncode))
            # Chi chiude SoundClay mentre Rack si avvia non aspetta il ponte: annulla() lo dice.
            if annulla is not None and annulla():
                raise PonteCaduto(_("avvio annullato"))
            try:
                self.presa = socket.create_connection(("127.0.0.1", porta), timeout=2)
                break
            except OSError as problema:
                if time.monotonic() > scadenza:
                    raise PonteCaduto(_("il ponte non risponde: manca il modulo Bridge nella patch?")) from problema
                time.sleep(0.3)
        self.attesa_risposta = attesa_risposta
        self.presa.settimeout(attesa_risposta)
        # La chiave è la prima riga, e non ha risposta: se è sbagliata il ponte chiude il canale.
        if chiave:
            try:
                self.presa.sendall(chiave.encode("ascii") + b"\n")
            except OSError as problema:
                raise PonteCaduto(_("il ponte non risponde: manca il modulo Bridge nella patch?")) from problema

    def chiedi(self, cmd, *, attesa=None, **argomenti):
        """La risposta del ponte, anche se dice ok falso. PonteCaduto se il canale cade. attesa,
        in secondi, sostituisce per questa richiesta l'attesa solita della risposta: serve per
        una voce di menu che apre un dialogo di Windows, che resta aperto quanto vuole chi lo usa."""
        richiesta = {"cmd": cmd, "n": self.numero + 1, **argomenti}
        try:
            # Un valore che non è un numero finito il ponte non lo leggerebbe: json lo scriverebbe
            # NaN, che non è JSON. La richiesta non parte, ed è un errore di questo comando solo.
            riga = json.dumps(richiesta, allow_nan=False).encode("utf-8") + b"\n"
        except ValueError as problema:
            return {"ok": False, "errore": _("richiesta non valida: {problema}").format(problema=problema)}
        self.numero += 1
        if attesa is not None:
            self.presa.settimeout(attesa)
        try:
            self.presa.sendall(riga)
            while b"\n" not in self.resto:
                blocco = self.presa.recv(1 << 20)
                if not blocco:
                    raise PonteCaduto(_("il ponte ha chiuso il canale durante {cmd}").format(cmd=cmd))
                self.resto += blocco
        except OSError as problema:
            raise PonteCaduto(_("il ponte non risponde durante {cmd}: {problema}").format(cmd=cmd, problema=problema)) from problema
        finally:
            if attesa is not None:
                with contextlib.suppress(OSError):
                    self.presa.settimeout(self.attesa_risposta)
        riga, self.resto = self.resto.split(b"\n", 1)
        risposta = json.loads(riga)
        # Una richiesta che il ponte non è riuscito a leggere torna senza il numero: è un errore
        # di quel comando, non un canale fuori ordine.
        if "n" not in risposta and not risposta.get("ok"):
            return risposta
        if risposta.get("n") != self.numero:
            raise PonteCaduto(_("risposta fuori ordine durante {cmd}").format(cmd=cmd))
        return risposta

    def esigi(self, cmd, **argomenti):
        """Come chiedi, ma un ok falso diventa RuntimeError."""
        risposta = self.chiedi(cmd, **argomenti)
        if not risposta.get("ok"):
            raise RuntimeError(f"{cmd}: {risposta.get('errore')}")
        return risposta

    def chiudi(self):
        with contextlib.suppress(OSError):
            self.presa.close()


class Rack:
    """Un Rack senza finestra con il suo ponte. Si usa anche in un blocco with."""

    def __init__(self, cartella_utente, eseguibile=RACK_PREDEFINITO):
        self.cartella = os.path.abspath(cartella_utente)
        self.eseguibile = eseguibile
        self.processo = None
        self.ponte = None
        self.registro = None
        self.porta = None
        self.chiave = None
        # Una funzione che, se dà vero, fa smettere avvia di aspettare il ponte; la mette chi usa
        # Rack da un filo e vuole poterlo chiudere durante l'avvio.
        self.annulla = None

    def avvia(self, patch, attesa=ATTESA_AVVIO):
        """Lancia Rack con la patch, che deve contenere il ponte, e restituisce il Ponte."""
        if not os.path.isfile(self.eseguibile):
            raise RackAssente(self.eseguibile)
        if rack_aperto():
            raise RackGiaAperto(_("c'è già un VCV Rack aperto: chiudilo prima"))
        os.makedirs(self.cartella, exist_ok=True)
        spegni_il_controllo_degli_aggiornamenti(self.cartella)
        # Dopo una caduta il registro di Rack resta tronco, e al lancio seguente Rack chiede con
        # una finestra se ripartire da una patch vuota: senza finestra nessuno risponderebbe.
        # Il registro vecchio si mette da parte, e serve ancora per capire cosa è successo.
        log = os.path.join(self.cartella, "log.txt")
        if os.path.exists(log):
            os.replace(log, os.path.join(self.cartella, "log_precedente.txt"))
        self.porta = porta = porta_libera()
        self.chiave = secrets.token_hex(16)
        ambiente = dict(os.environ, SOUNDCLAY_PORTA=str(porta), SOUNDCLAY_CHIAVE=self.chiave)
        self.registro = open(os.path.join(self.cartella, "uscita_rack.txt"), "wb")  # noqa: SIM115 - resta aperto quanto Rack, lo chiude chiudi()
        inizio = time.monotonic()
        # L'eseguibile è un percorso scelto da SoundClay, gli argomenti li compone SoundClay.
        try:
            self.processo = subprocess.Popen(  # noqa: S603
                [self.eseguibile, "-h", "-u", self.cartella.replace("\\", "/"), os.path.abspath(patch).replace("\\", "/")],
                stdin=subprocess.PIPE, stdout=self.registro, stderr=subprocess.STDOUT, env=ambiente,
                creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            # Rack non è partito: il file della sua uscita non resta aperto.
            self.registro.close()
            self.registro = None
            raise
        try:
            self.ponte = Ponte(porta, inizio + attesa, self.processo, annulla=self.annulla, chiave=self.chiave)
        except PonteCaduto:
            self.chiudi()
            raise
        return self.ponte

    def vivo(self):
        return self.processo is not None and self.processo.poll() is None

    def chiudi(self, attesa=ATTESA_CHIUSURA):
        """Chiude Rack in ordine; se non risponde lo termina. Vero se si è chiuso da solo."""
        if self.ponte:
            self.ponte.chiudi()
            self.ponte = None
        da_solo = True
        if self.processo is not None:
            try:
                self.processo.stdin.write(b"\n")
                self.processo.stdin.flush()
                self.processo.stdin.close()
            except OSError:
                pass
            try:
                self.processo.wait(timeout=attesa)
            except subprocess.TimeoutExpired:
                self.processo.kill()
                self.processo.wait(timeout=10)
                da_solo = False
            self.processo = None
        if self.registro:
            self.registro.close()
            self.registro = None
        return da_solo

    def __enter__(self):
        return self

    def __exit__(self, *dettagli):
        self.chiudi()
