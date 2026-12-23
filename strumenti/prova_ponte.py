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
import os
import sys
import tempfile
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)

import patch_vcv  # noqa: E402
from rack import Ponte, PonteCaduto, Rack, RackGiaAperto, installa_ponte, versione_installata, versione_ponte  # noqa: E402

PONTE_COMPILATO = os.path.join(RADICE, "bridge", "dist", "SoundClay")
# La cartella utente di Rack per la prova: fra i file temporanei di Gabriele, se ci sono, altrimenti
# fra quelli di Windows. Con --cartella se ne sceglie un'altra.
TEMPORANEI_DI_GABRIELE = r"E:\git\tmp"
CARTELLA_PREDEFINITA = os.path.join(TEMPORANEI_DI_GABRIELE if os.path.isdir(TEMPORANEI_DI_GABRIELE) else tempfile.gettempdir(),
                                    "soundclay_rack2")


def prepara_cartella(cartella):
    installa_ponte(cartella, PONTE_COMPILATO)
    patch = os.path.join(cartella, "ponte_solo.vcv")
    patch_vcv.scrivi(patch, patch_vcv.patch_col_ponte(versione_installata(), versione_ponte(PONTE_COMPILATO)))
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
    # Una scheda e un driver che non ci sono: il ponte lo dice, e la porta resta sulla scheda di prima.
    prima = ponte.esigi("periferiche", id=uscita_audio["id"])["porte"][0]
    for scelta in ({"dispositivo": 9999}, {"driver": 9999}):
        rifiuto = ponte.chiedi("periferica", id=uscita_audio["id"], indice=prima["indice"], **scelta)
        dopo = rifiuto.get("porta", {})
        if rifiuto.get("ok") or any(dopo.get(k) != prima[k] for k in ("driver", "dispositivo", "frequenza", "blocco")):
            raise RuntimeError(f"periferica inesistente non rifiutata, o porta cambiata: {scelta}, {rifiuto.get('errore')}, {[dopo.get(k) for k in ('driver', 'dispositivo', 'frequenza', 'blocco')]}")
        print(f"   {scelta} rifiutato: {rifiuto['errore']}", flush=True)
    print(f"   la porta resta su {prima['nome_dispositivo']}, {prima['frequenza']:.0f} Hz, blocco {prima['blocco']}", flush=True)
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
    cavi = ponte.esigi("cavi")["cavi"]
    sul_primo = [c for c in cavi if c["a"] == uscita_audio["id"] and c["ingresso"] == info_audio["ingressi"][0]["indice"]]
    passo(14, f"il triangolo si aggiunge sul primo ingresso: ora ha {len(sul_primo)} cavi")
    if len(sul_primo) != 2:
        raise RuntimeError("il cavo nuovo ha tolto quello che c'era")
    ancora = ponte.esigi("collega", da=vco["id"], uscita=triangolo["indice"], a=uscita_audio["id"], ingresso=info_audio["ingressi"][0]["indice"])
    if not ancora["c_era"] or ancora["cavo"]["id"] != r["cavo"]["id"]:
        raise RuntimeError("lo stesso cavo si è collegato due volte")
    ponte.esigi("scollega", id=r["cavo"]["id"])
    dopo = ponte.esigi("cavi")["cavi"]
    passo(15, f"cavi: {len(cavi)} prima di scollegare, {len(dopo)} dopo")
    # Un modulo tiene l'id chiesto, se è libero: è così che gli altri moduli lo ritrovano.
    tenuto = ponte.esigi("aggiungi", plugin="Fundamental", modello="VCO", hp=60, riga=0, id=7)["modulo"]["id"]
    preso = ponte.esigi("aggiungi", plugin="Fundamental", modello="VCO", hp=80, riga=0, id=7)["modulo"]["id"]
    if tenuto != 7 or preso == 7:
        raise RuntimeError(f"l'id chiesto non è rispettato: {tenuto}, e con lo stesso id {preso}")
    # La cartella coi file di un modulo: togliere la lascia, come Rack; con dimentica se ne va.
    cartelle = [os.path.join(cartella, "autosave", "modules", str(numero)) for numero in (tenuto, preso)]
    for una in cartelle:
        os.makedirs(una, exist_ok=True)
    ponte.esigi("togli", id=tenuto, dimentica=True)
    ponte.esigi("togli", id=preso)
    rimaste = [os.path.isdir(una) for una in cartelle]
    if rimaste != [False, True]:
        raise RuntimeError(f"cartelle dei moduli tolti: {rimaste}, attese [False, True]")
    os.rmdir(cartelle[1])
    print("   aggiungi con l'id: tenuto se è libero, nuovo se è preso; dimentica toglie la cartella del modulo", flush=True)
    # Disporre i moduli fa ricalcolare i vicini: affiancati, il VCO ha l'Audio alla sua destra;
    # rimessi dov'erano, non ha più nessuno. Rack lo scrive nella patch, in rightModuleId.
    def vicino_a_destra_del_vco():
        patch = ponte.esigi("esporta")["patch"]
        return next(m for m in patch["modules"] if m["id"] == vco["id"]).get("rightModuleId")
    posti = [{"id": vco["id"], "hp": vco["hp"], "riga": 0}, {"id": uscita_audio["id"], "hp": vco["hp"] + vco["larghezza"], "riga": 0}]
    ponte.esigi("disponi", moduli=posti)
    affiancato = vicino_a_destra_del_vco()
    posti[1]["hp"] = uscita_audio["hp"]
    ponte.esigi("disponi", moduli=posti)
    separato = vicino_a_destra_del_vco()
    if affiancato != uscita_audio["id"] or separato is not None:
        raise RuntimeError(f"disponi non ricalcola i vicini: affiancato {affiancato}, separato {separato}, atteso {uscita_audio['id']} e None")
    print("   disponi: affiancati, il VCO ha l'Audio a destra; separati, nessuno", flush=True)
    moduli = ponte.esigi("moduli")["moduli"]
    bridge = next(m for m in moduli if m["ponte"])
    r = ponte.chiedi("togli", id=bridge["id"])
    passo(16, f"togliere il ponte è rifiutato: {r.get('errore')}")
    r = ponte.chiedi("aggiungi", plugin="Inesistente", modello="Niente")
    passo(17, f"modulo inesistente: {r.get('errore')}")
    riletta = ponte.esigi("esporta")["patch"]
    nomi = [f"{m['plugin']} {m['model']} pos {m.get('pos')}" for m in riletta["modules"]]
    passo(18, f"patch esportata: {len(riletta['modules'])} moduli ({'; '.join(nomi)}), {len(riletta['cables'])} cavi")
    r = ponte.chiedi("salva", percorso=os.path.join(cartella, "prova_ponte.vcv"))
    if r.get("ok"):
        raise RuntimeError("il comando salva, tolto dal ponte 2.11.6, risponde ancora")
    passo(19, f"il comando salva non c'è più: {r.get('errore')}")
    dal_ponte = {m["id"]: [m["hp"], m["riga"]] for m in ponte.esigi("moduli")["moduli"]}
    for m in riletta["modules"]:
        if dal_ponte.get(m["id"]) != m.get("pos"):
            raise RuntimeError(f"posizione diversa per {m['model']}: ponte {dal_ponte.get(m['id'])}, patch {m.get('pos')}")
    if ascolto:
        ascolta(ponte, vco, frequenza, uscita_audio, livello)
    ponte.esigi("param", id=uscita_audio["id"], indice=livello["indice"], valore=0.0)


def rifiutato(ponte, parola, cmd, **argomenti):
    """Il comando dev'essere rifiutato, con un errore che contiene parola: restituisce l'errore."""
    risposta = ponte.chiedi(cmd, **argomenti)
    if risposta.get("ok") or parola not in risposta.get("errore", ""):
        raise RuntimeError(f"{cmd} {argomenti} doveva essere rifiutato con {parola!r}: {risposta}")
    return risposta["errore"]


def prova_i_rifiuti(ponte):
    """Le richieste che il ponte deve rifiutare senza toccare la scena, dai rilievi bassi della revisione 1."""
    prima = len(ponte.esigi("moduli")["moduli"])
    errore = rifiutato(ponte, "pannello", "aggiungi", plugin="Fundamental", modello="VCO", pannello=False)
    print(f"   aggiungi senza pannello: {errore}", flush=True)
    # Rilievo B18: il Bridge sta nella patch una volta sola.
    errore = rifiutato(ponte, "ponte", "aggiungi", plugin="SoundClay", modello="Bridge")
    print(f"   un secondo Bridge: {errore}", flush=True)
    # Rilievo B17: un byte di dati oltre 127 sarebbe un altro stato.
    errore = rifiutato(ponte, "dati", "messaggio", byte=[176, 1, 200])
    ponte.esigi("messaggio", byte=[176, 1, 64])
    print(f"   messaggio MIDI col dato a 200: {errore}", flush=True)
    dopo = len(ponte.esigi("moduli")["moduli"])
    if dopo != prima:
        raise RuntimeError(f"i rifiuti hanno cambiato la scena: {prima} moduli prima, {dopo} dopo")
    passo(20, "i rifiuti non toccano la scena")


def prova_la_tastiera(ponte):
    """Rilievo B16: un MIDI to CV sceglie SoundClay keyboard, sente una nota della tastiera virtuale
    e la lascia. Non suona: il modulo non è collegato a niente."""
    midi_cv = ponte.esigi("aggiungi", plugin="Core", modello="MIDIToCVInterface", hp=60, riga=0)["modulo"]
    porta = ponte.esigi("periferiche", id=midi_cv["id"])["porte"][0]
    driver = cerca(ponte.esigi("midi")["driver"], "SoundClay")
    scelta = ponte.esigi("periferica", id=midi_cv["id"], indice=porta["indice"], driver=driver["id"], dispositivo=0)["porta"]
    if "SoundClay" not in scelta["nome_dispositivo"]:
        raise RuntimeError(f"il MIDI to CV non ascolta SoundClay keyboard: {scelta}")
    gate = cerca(ponte.esigi("info", id=midi_cv["id"])["uscite"], "gate")["indice"]

    def tensione():
        time.sleep(0.2)
        return round(ponte.esigi("info", id=midi_cv["id"])["uscite"][gate]["tensione"], 1)
    ponte.esigi("nota", nota=60, velocita=100)
    premuto = tensione()
    ponte.esigi("nota", nota=60, velocita=0)
    lasciato = tensione()
    # Lasciata SoundClay keyboard, la nota non arriva più.
    ponte.esigi("periferica", id=midi_cv["id"], indice=porta["indice"], dispositivo=-1)
    ponte.esigi("nota", nota=62, velocita=100)
    sordo = tensione()
    ponte.esigi("nota", nota=62, velocita=0)
    ponte.esigi("togli", id=midi_cv["id"])
    if (premuto, lasciato, sordo) != (10.0, 0.0, 0.0):
        raise RuntimeError(f"gate del MIDI to CV: {premuto} V a tasto premuto, {lasciato} V lasciato, {sordo} V senza SoundClay keyboard")
    passo(21, f"tastiera virtuale: gate a {premuto} V col tasto premuto, {lasciato} V lasciato, {sordo} V dopo aver lasciato SoundClay keyboard")


def prova_la_chiave(rack):
    """Il canale senza la chiave: il ponte lo chiude senza rispondere. Poi, con la chiave, risponde."""
    import socket
    rack.ponte.chiudi()
    for prima_riga in (b'{"cmd": "ping", "n": 1}', b"chiave sbagliata"):
        with socket.create_connection(("127.0.0.1", rack.porta), timeout=5) as intruso:
            intruso.sendall(prima_riga + b'\n{"cmd": "ping", "n": 2}\n')
            intruso.settimeout(5)
            try:
                risposta = intruso.recv(4096)
            except ConnectionError:
                risposta = b""
            if risposta:
                raise RuntimeError(f"il ponte ha risposto a chi non ha la chiave: {risposta[:80]!r}")
    # Rilievo B13: chi ha la chiave ma manda una riga senza fine, oltre i 64 MB trova il canale chiuso.
    blocco, mandati, chiuso = b"x" * (1 << 20), 0, False
    with socket.create_connection(("127.0.0.1", rack.porta), timeout=5) as prolisso:
        prolisso.sendall(rack.chiave.encode("ascii") + b"\n")
        prolisso.settimeout(10)
        try:
            for _giro in range(80):
                prolisso.sendall(blocco)
                mandati += 1
            chiuso = prolisso.recv(4096) == b""
        except OSError:
            chiuso = True
    if not chiuso:
        raise RuntimeError("il ponte ha accumulato 80 MB di una riga senza fine")
    print(f"   riga senza fine: canale chiuso dopo {mandati} MB", flush=True)
    rack.ponte = Ponte(rack.porta, time.monotonic() + 10, rack.processo, chiave=rack.chiave)
    r = rack.ponte.esigi("ping")
    passo(22, f"senza la chiave il canale si chiude; con la chiave risponde il ponte {r['ponte']}")


def ascolta(ponte, vco, frequenza, uscita_audio, livello):
    """Qualche nota, a volume moderato: la prova per le orecchie di Gabriele."""
    ponte.esigi("param", id=uscita_audio["id"], indice=livello["indice"], testo="-18")
    for nota in ("262", "330", "392", "523"):
        ponte.esigi("param", id=vco["id"], indice=frequenza["indice"], testo=nota)
        time.sleep(0.5)
    ponte.esigi("param", id=uscita_audio["id"], indice=livello["indice"], valore=0.0)
    passo(19, "ascolto: do, mi, sol, do, mezzo secondo ciascuna")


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
    esito = 1
    rack = Rack(cartella)
    inizio = time.monotonic()
    try:
        ponte = rack.avvia(patch)
        print(f"Ponte raggiunto in {time.monotonic() - inizio:.1f} secondi, cartella {cartella}", flush=True)
        prova(ponte, cartella, argomenti.ascolto, argomenti.periferica)
        prova_i_rifiuti(ponte)
        prova_la_tastiera(ponte)
        prova_la_chiave(rack)
        esito = 0
        print("Prova riuscita.", flush=True)
    except (RackGiaAperto, PonteCaduto, *GUASTI) as problema:
        print(f"Prova fallita: {problema!r}", flush=True)
    finally:
        if rack.chiudi():
            print("Rack chiuso da solo.", flush=True)
        else:
            print("Rack non si chiudeva: terminato.", flush=True)
            esito = 1
    return esito


if __name__ == "__main__":
    sys.exit(principale())
