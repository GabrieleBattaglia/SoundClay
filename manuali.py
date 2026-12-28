"""Il manuale di un modulo: l'indirizzo che il suo sviluppatore ha scritto nel plugin.json.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 2 del piano preso da RackAccess, chiuso con la 1.22.0.

Come fa Rack: vale il manualUrl del modulo, e se manca quello del plugin. I plugin installati
stanno nella cartella plugin del Rack di SoundClay; Core, che è dentro Rack, ha il suo Core.json
accanto a Rack.exe. Il manuale si apre nel browser, che sa andare al capitolo indicato dopo il
cancelletto e, se si vuole, tradurlo: scelta di Gabriele del 10 dicembre 2026.

Dalla 3.3.2, chiesto da Gabriele, Ctrl+F1 apre qualcosa per ogni oggetto. I moduli di SoundClay hanno il loro capitolo nel
manuale di SoundClay. Chi un manuale non ce l'ha, o ne ha uno che non esiste più, apre la sua pagina nella libreria di VCV,
o quelle del plugin, e la voce lo dice. Su 702 moduli installati erano 167 senza manuale, e sei con un indirizzo morto.
"""

import contextlib
import ctypes
import http.client
import json
import os
import pathlib
import queue
import socket
import subprocess
import threading
import urllib.error
import urllib.request
import webbrowser
from urllib.parse import quote

import percorsi
import rack
from lingua import _

# I capitoli del manuale di SoundClay per i suoi oggetti: i due moduli del ponte, e i due moduli di Rack che la libreria posa
# già pronti, coi nomi che hanno lì.
CAPITOLI = {("SoundClay", "Player"): "player", ("SoundClay", "SorgenteApp"): "sorgente-app",
            ("SoundClay", "Tastiera"): "tastiera-virtuale", ("SoundClay", "Manopole"): "manopole"}
MANUALE_DI_CORE = "https://vcvrack.com/manual/Core"
# Quanti secondi si aspetta di sapere se una pagina c'è ancora.
ATTESA_DELLA_PAGINA = 3
# E quanti in tutto. Il limite di una pagina non vale mentre si cerca il nome del sito: con la linea caduta ogni nome può
# prendersi più di dieci secondi, e gli indirizzi da provare sono fino a quattro.
ATTESA_IN_TUTTO = 5
# Che cosa ha trovato dove_aprire.
CAPITOLO, MANUALE, SENZA, MORTO, NIENTE = "capitolo", "manuale", "senza", "morto", "niente"
# Quello che dà apri quando il nostro manuale si è aperto, ma non al suo capitolo.
DALL_INIZIO = "dall'inizio"


def file_del_plugin(plugin):
    """Il plugin.json del plugin, o None se non si trova."""
    if plugin == "Core":
        percorso = os.path.join(os.path.dirname(rack.RACK_PREDEFINITO), "Core.json")
    else:
        percorso = os.path.join(percorsi.cartella_plugin(), plugin, "plugin.json")
    return percorso if os.path.isfile(percorso) else None


def _dati_del_plugin(plugin, file_plugin=None):
    """Quello che dice il plugin.json, o un dizionario vuoto se non c'è o è guasto."""
    percorso = file_plugin or file_del_plugin(plugin)
    if percorso is None:
        return {}
    try:
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
    except (OSError, ValueError):
        return {}
    return dati if isinstance(dati, dict) else {}


def _testo(dati, chiave):
    valore = dati.get(chiave)
    return valore.strip() if isinstance(valore, str) else ""


def informazioni(plugin, modello, file_plugin=None):
    """Dalla 2.18.0, issue 21: quello che Rack mostra sotto Info nel menu del modulo, da (righe, pagine): le righe
    da leggere, e le pagine come coppie (titolo, indirizzo). Si mostrano solo quelle che ci sono, e fra gli
    indirizzi solo le pagine web: li ha scritti lo sviluppatore del plugin."""
    dati = _dati_del_plugin(plugin, file_plugin)
    modulo = next((m for m in dati.get("modules") or [] if isinstance(m, dict) and m.get("slug") == modello), {})
    etichette = [e for e in modulo.get("tags") or [] if isinstance(e, str)]
    righe = [testo.format(valore=valore) for testo, valore in (
        (_("Che cos'è: {valore}"), _testo(modulo, "description")), (_("Plugin: {valore}"), _testo(dati, "name")),
        (_("Versione: {valore}"), _testo(dati, "version")), (_("Autore: {valore}"), _testo(dati, "author")),
        (_("Licenza: {valore}"), _testo(dati, "license")), (_("Categorie: {valore}"), ", ".join(etichette))) if valore]
    pagine = [(_("Manuale"), _testo(modulo, "manualUrl") or _testo(dati, "manualUrl")), (_("Sito del plugin"), _testo(dati, "pluginUrl")),
              (_("Libreria di VCV"), pagina_della_libreria(plugin, modello) if dati else ""),
              (_("Novità delle versioni"), _testo(dati, "changelogUrl")), (_("Codice sorgente"), _testo(dati, "sourceUrl")),
              (_("Sito dell'autore"), _testo(dati, "authorUrl")), (_("ModularGrid"), _testo(modulo, "modularGridUrl")),
              (_("Donazione all'autore"), _testo(dati, "donateUrl"))]
    pagine = [(titolo, url) for titolo, url in pagine if url.startswith(("https://", "http://"))]
    if (plugin, modello) in CAPITOLI:
        pagine.insert(0, (_("Manuale"), indirizzo_del_capitolo(CAPITOLI[plugin, modello])))
    return righe, pagine


def pagina_della_libreria(plugin, modello):
    """La pagina del modulo nella libreria di VCV, o vuoto per chi lì non c'è."""
    return f"https://library.vcvrack.com/{quote(plugin)}/{quote(modello)}" if plugin not in ("Core", "SoundClay") else ""


def indirizzo_del_capitolo(capitolo):
    """Il manuale di SoundClay sul disco, a quel capitolo."""
    return pathlib.Path(percorsi.percorso_risorsa("manuale.html")).absolute().as_uri() + "#" + capitolo


def indirizzo(plugin, modello, file_plugin=None):
    """L'indirizzo del manuale del modulo, o None se né il modulo né il plugin ne hanno uno."""
    dati = _dati_del_plugin(plugin, file_plugin)
    for m in dati.get("modules") or []:
        if isinstance(m, dict) and m.get("slug") == modello and isinstance(m.get("manualUrl"), str) and m["manualUrl"].strip():
            return m["manualUrl"].strip()
    url = dati.get("manualUrl")
    return url.strip() if isinstance(url, str) and url.strip() else None


def apri(url):
    """Apre l'indirizzo nel browser predefinito; vero se Windows lo ha preso."""
    if url.startswith("file:"):
        return _apri_un_file(url)
    return webbrowser.open(url)


def _browser():
    """Il programma che Windows apre per le pagine web, o vuoto."""
    lungo = ctypes.c_ulong(1024)
    testo = ctypes.create_unicode_buffer(lungo.value)
    # ASSOCSTR_EXECUTABLE.
    esito = ctypes.windll.shlwapi.AssocQueryStringW(0, 2, "https", "open", testo, ctypes.byref(lungo))
    return testo.value if esito == 0 and os.path.isfile(testo.value) else ""


def _apri_un_file(url):
    """Una pagina sul disco. Aprendola come un file Windows butta via il capitolo dopo il cancelletto: la si dà al browser, e
    solo se non si trova si apre dall'inizio."""
    browser = _browser()
    if browser:
        try:
            subprocess.Popen([browser, url], close_fds=True)  # noqa: S603 - il browser di Windows, sul nostro manuale
            return True
        except OSError:
            pass
    os.startfile(percorsi.percorso_risorsa("manuale.html"))  # noqa: S606 - si apre col programma che Windows associa all'HTML
    return DALL_INIZIO


def _c_e_ancora(url):
    """Falso se quella pagina di sicuro non esiste più: il server lo dice, o il sito non c'è. Nel dubbio, vero: un sito
    lento, o che ai programmi non risponde, il browser può aprirlo lo stesso."""
    try:
        richiesta = urllib.request.Request(quote(url, safe=":/?&=%#+~@!$'()*,;"), headers={"User-Agent": "Mozilla/5.0"})  # noqa: S310 - si passano solo pagine web
        with urllib.request.urlopen(richiesta, timeout=ATTESA_DELLA_PAGINA):  # noqa: S310 - come sopra
            return True
    except urllib.error.HTTPError as errore:
        return errore.code not in (404, 410)
    except urllib.error.URLError as errore:
        return not isinstance(errore.reason, socket.gaierror)
    except (OSError, ValueError, http.client.HTTPException):
        return True


def _di_riserva(plugin, modello):
    """Le pagine da aprire al posto del manuale, dalla più vicina al modulo: coppie (come si chiama, indirizzo)."""
    if plugin == "Core":
        return [(_("il manuale dei moduli di Rack"), MANUALE_DI_CORE)]
    dati = _dati_del_plugin(plugin)
    pagine = [(_("la sua pagina nella libreria di VCV"), pagina_della_libreria(plugin, modello)), (_("il sito del plugin"), _testo(dati, "pluginUrl")),
              (_("la pagina del codice sorgente"), _testo(dati, "sourceUrl"))]
    return [(nome, url) for nome, url in pagine if url.startswith(("https://", "http://"))]


def _manuale_web(plugin, modello):
    """L'indirizzo del manuale, se è una pagina web: lo ha scritto lo sviluppatore del plugin."""
    manuale = indirizzo(plugin, modello)
    return manuale if manuale is not None and manuale.startswith(("https://", "http://")) else None


def _senza_guardare(plugin, modello):
    """Che cosa aprire quando la rete non dice se le pagine ci sono: di solito è lei che manca, e il browser lo spiega meglio."""
    if (plugin, modello) in CAPITOLI:
        return CAPITOLO, "", indirizzo_del_capitolo(CAPITOLI[plugin, modello])
    manuale = _manuale_web(plugin, modello)
    if manuale is not None:
        return MANUALE, "", manuale
    riserve = _di_riserva(plugin, modello)
    return (SENZA, *riserve[0]) if riserve else (NIENTE, "", None)


def dove_aprire(plugin, modello):
    """Che cosa apre Ctrl+F1, da (che cosa si è trovato, come si chiama la pagina di riserva, indirizzo). Chiede alla rete se
    le pagine ci sono ancora: va chiamata fuori dal filo della finestra."""
    if (plugin, modello) in CAPITOLI:
        return _senza_guardare(plugin, modello)
    manuale = _manuale_web(plugin, modello)
    if manuale is not None and _c_e_ancora(manuale):
        return MANUALE, "", manuale
    for nome, url in _di_riserva(plugin, modello):
        if _c_e_ancora(url):
            return SENZA if manuale is None else MORTO, nome, url
    return _senza_guardare(plugin, modello)


def apri_trovato(trovato, nome):
    """Apre quello che dove_aprire ha trovato. Restituisce (testo da dire, riuscito)."""
    che_cosa, pagina, url = trovato
    if che_cosa == NIENTE:
        return _("{nome} non ha un manuale, e nemmeno una pagina").format(nome=nome), False
    try:
        aperto = apri(url)
    except OSError:
        aperto = False
    if not aperto:
        return _("Non riesco ad aprire il manuale di {nome}: {indirizzo}").format(nome=nome, indirizzo=url), False
    if aperto == DALL_INIZIO:
        return _("Apro il manuale di SoundClay dall'inizio: cerca il capitolo su {nome}").format(nome=nome), True
    if che_cosa == CAPITOLO:
        return _("Apro il capitolo su {nome} nel manuale di SoundClay").format(nome=nome), True
    if che_cosa == SENZA:
        return _("{nome} non ha un manuale: apro {pagina}").format(nome=nome, pagina=pagina), True
    if che_cosa == MORTO:
        return _("Il manuale di {nome} non c'è più: apro {pagina}").format(nome=nome, pagina=pagina), True
    return _("Apro il manuale di {nome} nel browser").format(nome=nome), True


def cerca(plugin, modello, richiamo):
    """dove_aprire fuori dal filo della finestra; richiamo riceve quello che ha trovato, da un altro filo, una volta sola e in
    ogni caso. Se in ATTESA_IN_TUTTO secondi la rete non ha detto niente si apre senza guardare, e la risposta in ritardo si
    lascia cadere."""
    risposta = queue.SimpleQueue()

    def guarda():
        try:
            risposta.put(dove_aprire(plugin, modello))
        except Exception:  # noqa: BLE001 - chi ha premuto Ctrl+F1 deve sapere comunque com'è andata
            risposta.put(None)

    def lavoro():
        trovato = None
        with contextlib.suppress(queue.Empty):
            trovato = risposta.get(timeout=ATTESA_IN_TUTTO)
        if trovato is None:
            try:
                trovato = _senza_guardare(plugin, modello)
            except Exception:  # noqa: BLE001 - come sopra
                trovato = NIENTE, "", None
        richiamo(trovato)
    threading.Thread(target=guarda, name="SoundClay pagine del manuale", daemon=True).start()
    threading.Thread(target=lavoro, name="SoundClay manuale", daemon=True).start()


def di_chi(oggetto):
    """Il plugin e il modello di cui aprire il manuale, per un oggetto della griglia: il MIDI CC to CV con le manopole della
    tastiera virtuale è un oggetto di SoundClay, e di quelle il manuale di Rack non parla."""
    import manopole
    return ("SoundClay", "Manopole") if manopole.le_ascolta(oggetto) else (oggetto.plugin, oggetto.modello)
