"""Prova di fattibilità del ponte di SoundClay, tappa 1.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nata il 3 dicembre 2026.

Lancia VCV Rack 2 senza finestra, con una cartella utente sua (Rack, aprendo e salvando, passa
per la cartella dell'autosave, e quella del Rack normale non va toccata), carica una patch che
contiene solo il modulo Bridge e parla col ponte: aggiunge un VCO e l'uscita audio, li collega,
regola i parametri, controlla che il motore giri, salva la patch e la rilegge. Il volume
dell'uscita resta a zero: non si sente niente.

Con --ascolto, alla fine fa sentire qualche nota: va lanciata solo quando Gabriele è pronto.

Uso: python strumenti/prova_ponte.py [--ascolto] [--periferica PARTE_DEL_NOME] [--cartella CARTELLA_UTENTE]
"""

import argparse
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tarfile
import time

from compression import zstd

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RACK = r"C:\Program Files\VCV\Rack2Free\Rack.exe"
PONTE_COMPILATO = os.path.join(RADICE, "bridge", "dist", "SoundClay")
CARTELLA_PREDEFINITA = r"E:\git\tmp\soundclay_rack2"
ATTESA_AVVIO = 90.0
ATTESA_RISPOSTA = 30.0


class Ponte:
    """Il cliente del ponte: una richiesta JSON per riga, una risposta per riga."""

    def __init__(self, porta, scadenza):
        self.numero = 0
        self.resto = b""
        while True:
            try:
                self.presa = socket.create_connection(("127.0.0.1", porta), timeout=2)
                break
            except OSError:
                if time.monotonic() > scadenza:
                    raise
                time.sleep(0.3)
        self.presa.settimeout(ATTESA_RISPOSTA)

    def chiedi(self, cmd, **argomenti):
        self.numero += 1
        richiesta = {"cmd": cmd, "n": self.numero, **argomenti}
        self.presa.sendall(json.dumps(richiesta).encode("utf-8") + b"\n")
        while b"\n" not in self.resto:
            blocco = self.presa.recv(65536)
            if not blocco:
                raise ConnectionError("il ponte ha chiuso il canale")
            self.resto += blocco
        riga, self.resto = self.resto.split(b"\n", 1)
        risposta = json.loads(riga)
        if risposta.get("n") != self.numero:
            raise RuntimeError(f"risposta fuori ordine: {risposta}")
        return risposta

    def esigi(self, cmd, **argomenti):
        risposta = self.chiedi(cmd, **argomenti)
        if not risposta.get("ok"):
            raise RuntimeError(f"{cmd}: {risposta.get('errore')}")
        return risposta

    def chiudi(self):
        self.presa.close()


def porta_libera():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def scrivi_patch(percorso, patch):
    """Un .vcv di Rack 2: un tar con ./patch.json, compresso con zstd."""
    contenuto = json.dumps(patch, indent=1).encode("utf-8")
    tampone = io.BytesIO()
    with tarfile.open(fileobj=tampone, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        cartella = tarfile.TarInfo(".")
        cartella.type = tarfile.DIRTYPE
        cartella.mode = 0o755
        tar.addfile(cartella)
        voce = tarfile.TarInfo("./patch.json")
        voce.size = len(contenuto)
        voce.mode = 0o644
        tar.addfile(voce, io.BytesIO(contenuto))
    with open(percorso, "wb") as f:
        f.write(zstd.compress(tampone.getvalue()))


def leggi_patch(percorso):
    with open(percorso, "rb") as f:
        grezzo = zstd.decompress(f.read())
    with tarfile.open(fileobj=io.BytesIO(grezzo)) as tar:
        membro = next(n for n in tar.getnames() if n.endswith("patch.json"))
        return json.load(tar.extractfile(membro))


def prepara_cartella(cartella):
    plugin = os.path.join(cartella, "plugins-win-x64")
    os.makedirs(plugin, exist_ok=True)
    destinazione = os.path.join(plugin, "SoundClay")
    if os.path.isdir(destinazione):
        shutil.rmtree(destinazione)
    shutil.copytree(PONTE_COMPILATO, destinazione)
    patch = os.path.join(cartella, "ponte_solo.vcv")
    scrivi_patch(patch, {
        "version": "2.6.4",
        "modules": [{"id": 1, "plugin": "SoundClay", "model": "Bridge", "version": "2.0.0", "params": [], "pos": [0, 0]}],
        "cables": [],
    })
    return patch


def cerca(elenco, parola):
    for voce in elenco:
        if parola.lower() in voce["nome"].lower():
            return voce
    raise LookupError(f"nessuna voce con {parola!r} in {[v['nome'] for v in elenco]}")


def passo(numero, testo):
    print(f"{numero}. {testo}", flush=True)


def prova(ponte, cartella, ascolto, periferica):
    r = ponte.esigi("ping")
    passo(1, f"ping: ponte {r['ponte']}, {r['rack']}, senza finestra {r['headless']}")
    catalogo = ponte.esigi("catalogo")["plugin"]
    modelli = sum(len(p["modelli"]) for p in catalogo)
    passo(2, f"catalogo: {len(catalogo)} plugin, {modelli} moduli")
    driver = ponte.esigi("audio")["driver"]
    passo(3, "audio: " + "; ".join(f"{d['nome']} {len(d['dispositivi'])} dispositivi" for d in driver))
    wasapi = cerca(driver, "wasapi")
    print("   uscite WASAPI: " + "; ".join(d["nome"] for d in wasapi["dispositivi"] if d["uscite"] > 0), flush=True)
    if periferica:
        dispositivo = cerca([d for d in wasapi["dispositivi"] if d["uscite"] > 0], periferica)
    else:
        dispositivo = next((d for d in wasapi["dispositivi"] if d["id"] == wasapi["predefinito"]), None)
        if dispositivo is None:
            dispositivo = next(d for d in wasapi["dispositivi"] if d["uscite"] >= 2)
    passo(4, f"uscita scelta: {wasapi['nome']}, {dispositivo['nome']}")
    vco = ponte.esigi("aggiungi", plugin="Fundamental", modello="VCO", hp=4, riga=0)["modulo"]
    uscita_audio = ponte.esigi("aggiungi", plugin="Core", modello="AudioInterface2", hp=20, riga=0)["modulo"]
    passo(5, f"aggiunti: {vco['nome']} id {vco['id']} a {vco['hp']} HP, {uscita_audio['nome']} id {uscita_audio['id']} a {uscita_audio['hp']} HP")
    info_vco = ponte.esigi("info", id=vco["id"])
    passo(6, "parametri del VCO: " + ", ".join(f"{p['nome']} {p['testo']} {p['unita']}".strip() for p in info_vco["parametri"]))
    passo(7, "porte del VCO: in " + ", ".join(p["nome"] for p in info_vco["ingressi"]) + "; out " + ", ".join(p["nome"] for p in info_vco["uscite"]))
    info_audio = ponte.esigi("info", id=uscita_audio["id"])
    livello = info_audio["parametri"][0]
    ponte.esigi("param", id=uscita_audio["id"], indice=livello["indice"], valore=0.0)
    passo(8, f"volume dell'uscita a zero: {livello['nome']}")
    dati = {"audio": {"driver": wasapi["id"], "deviceName": dispositivo["nome"], "sampleRate": 48000.0, "blockSize": 256, "inputOffset": 0, "outputOffset": 0}, "dcFilter": True}
    letti = ponte.esigi("dati", id=uscita_audio["id"], dati=dati)["dati"]
    passo(9, f"scheda audio impostata: {letti['audio']['deviceName']}, driver {letti['audio']['driver']}")
    seno = cerca(info_vco["uscite"], "sin")
    for ingresso in info_audio["ingressi"][:2]:
        ponte.esigi("collega", da=vco["id"], uscita=seno["indice"], a=uscita_audio["id"], ingresso=ingresso["indice"])
    passo(10, f"collegati {seno['nome']} del VCO ai due ingressi dell'uscita audio")
    frequenza = cerca(info_vco["parametri"], "freq")
    r = ponte.esigi("param", id=vco["id"], indice=frequenza["indice"], testo="440")
    passo(11, f"frequenza scritta come testo: {r['parametro']['testo']} {r['parametro']['unita']}")
    primo = ponte.esigi("stato")
    time.sleep(1.0)
    secondo = ponte.esigi("stato")
    campioni = secondo["frame"] - primo["frame"]
    passo(12, f"il motore gira: {campioni} campioni in un secondo, a {secondo['frequenza']:.0f} Hz, principale {secondo['principale']}")
    if campioni < 1000:
        raise RuntimeError("il motore non avanza")
    tensioni = [round(p["tensione"], 2) for p in ponte.esigi("info", id=vco["id"])["uscite"]]
    passo(13, f"tensioni delle uscite del VCO in questo istante: {tensioni}")
    triangolo = cerca(info_vco["uscite"], "tri")
    r = ponte.esigi("collega", da=vco["id"], uscita=triangolo["indice"], a=uscita_audio["id"], ingresso=info_audio["ingressi"][0]["indice"])
    passo(14, f"sostituzione: il triangolo prende il primo ingresso, tolto {len(r['sostituiti'])} cavo")
    if len(r["sostituiti"]) != 1:
        raise RuntimeError("la sostituzione non ha tolto il cavo vecchio")
    cavi = ponte.esigi("cavi")["cavi"]
    ponte.esigi("scollega", id=r["cavo"]["id"])
    dopo = ponte.esigi("cavi")["cavi"]
    passo(15, f"cavi: {len(cavi)} prima di scollegare, {len(dopo)} dopo")
    ponte.esigi("collega", da=vco["id"], uscita=seno["indice"], a=uscita_audio["id"], ingresso=info_audio["ingressi"][0]["indice"])
    moduli = ponte.esigi("moduli")["moduli"]
    bridge = next(m for m in moduli if m["ponte"])
    r = ponte.chiedi("togli", id=bridge["id"])
    passo(16, f"togliere il ponte è rifiutato: {r.get('errore')}")
    r = ponte.chiedi("aggiungi", plugin="Inesistente", modello="Niente")
    passo(17, f"modulo inesistente: {r.get('errore')}")
    salvata = os.path.join(cartella, "prova_ponte.vcv")
    ponte.esigi("salva", percorso=salvata)
    riletta = leggi_patch(salvata)
    nomi = [f"{m['plugin']} {m['model']} pos {m.get('pos')}" for m in riletta["modules"]]
    passo(18, f"patch salvata e riletta: {len(riletta['modules'])} moduli ({'; '.join(nomi)}), {len(riletta['cables'])} cavi")
    dal_ponte = {m["id"]: [m["hp"], m["riga"]] for m in ponte.esigi("moduli")["moduli"]}
    for m in riletta["modules"]:
        if dal_ponte.get(m["id"]) != m.get("pos"):
            raise RuntimeError(f"posizione diversa per {m['model']}: ponte {dal_ponte.get(m['id'])}, patch {m.get('pos')}")
    if ascolto:
        ascolta(ponte, vco, frequenza, uscita_audio, livello)
    ponte.esigi("param", id=uscita_audio["id"], indice=livello["indice"], valore=0.0)


def ascolta(ponte, vco, frequenza, uscita_audio, livello):
    """Qualche nota, a volume moderato: la prova per le orecchie di Gabriele."""
    ponte.esigi("param", id=uscita_audio["id"], indice=livello["indice"], testo="-18")
    for nota in ("262", "330", "392", "523"):
        ponte.esigi("param", id=vco["id"], indice=frequenza["indice"], testo=nota)
        time.sleep(0.5)
    ponte.esigi("param", id=uscita_audio["id"], indice=livello["indice"], valore=0.0)
    passo(19, "ascolto: do, mi, sol, do, mezzo secondo ciascuna")


def lancia_rack(cartella, patch, porta, registro):
    ambiente = dict(os.environ, SOUNDCLAY_PORTA=str(porta))
    # L'eseguibile è un percorso fisso, gli argomenti li compone lo script: niente di esterno.
    return subprocess.Popen(  # noqa: S603
        [RACK, "-h", "-u", cartella.replace("\\", "/"), patch.replace("\\", "/")],
        stdin=subprocess.PIPE, stdout=registro, stderr=subprocess.STDOUT, env=ambiente,
        creationflags=subprocess.CREATE_NO_WINDOW)


def chiudi_rack(rack):
    """Rack senza finestra aspetta un Invio sullo stdin per chiudersi in ordine."""
    try:
        rack.stdin.write(b"\n")
        rack.stdin.flush()
        rack.stdin.close()
    except OSError:
        pass
    try:
        codice = rack.wait(timeout=20)
        print(f"Rack chiuso da solo, codice {codice}", flush=True)
        return True
    except subprocess.TimeoutExpired:
        rack.kill()
        rack.wait(timeout=10)
        print("Rack non si chiudeva: terminato", flush=True)
        return False


# I guasti che la prova sa raccontare: rete, risposte sbagliate del ponte, voci che mancano.
GUASTI = (OSError, RuntimeError, LookupError, StopIteration, ValueError)


def principale():
    analizzatore = argparse.ArgumentParser(description="Prova di fattibilità del ponte di SoundClay")
    analizzatore.add_argument("--ascolto", action="store_true", help="alla fine fa sentire qualche nota")
    analizzatore.add_argument("--cartella", default=CARTELLA_PREDEFINITA, help="cartella utente di Rack per la prova")
    analizzatore.add_argument("--periferica", help="parte del nome dell'uscita WASAPI; senza, la predefinita di Windows")
    argomenti = analizzatore.parse_args()
    cartella = os.path.abspath(argomenti.cartella)
    if not os.path.isdir(PONTE_COMPILATO):
        sys.exit("Manca il ponte compilato: make dist nella cartella bridge.")
    patch = prepara_cartella(cartella)
    porta = porta_libera()
    esito = 1
    with open(os.path.join(cartella, "uscita_rack.txt"), "wb") as registro:
        inizio = time.monotonic()
        rack = lancia_rack(cartella, patch, porta, registro)
        print(f"Rack avviato, porta {porta}, cartella {cartella}", flush=True)
        ponte = None
        try:
            ponte = Ponte(porta, inizio + ATTESA_AVVIO)
            print(f"Ponte raggiunto in {time.monotonic() - inizio:.1f} secondi", flush=True)
            prova(ponte, cartella, argomenti.ascolto, argomenti.periferica)
            esito = 0
            print("Prova riuscita.", flush=True)
        except GUASTI as problema:
            print(f"Prova fallita: {problema!r}", flush=True)
        finally:
            if ponte:
                ponte.chiudi()
            if not chiudi_rack(rack):
                esito = 1
    return esito


if __name__ == "__main__":
    sys.exit(principale())
