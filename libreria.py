"""Il gestore della libreria di VCV: catalogo, account, download, aggiornamenti e rimozione.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 3.

L'API è quella che usano Rack e il sito della libreria, su api.vcvrack.com:
    POST /token {email, password}          il token dell'account, o {error}
    GET  /user                             l'account, col cookie token
    GET  /library/manifests?version=2      il catalogo, senza account
    GET  /modules                          i plugin dell'account: slug -> true, o l'elenco dei moduli
    POST /plugins {pluginSlug}             aggiunge un plugin all'account, come Subscribe nel sito
    DELETE /plugins {pluginSlug}           lo toglie
    GET  /download?slug&version&arch       il pacchetto .vcvplugin, col cookie token
Il token è un cookie, "token=...". La password non si salva mai: serve solo a chiedere il token.

Rack scarica il pacchetto fra i plugin e lo estrae al lancio seguente, sopra la cartella vecchia.
SoundClay lo estrae subito, in una cartella pulita, e solo dopo la scambia con la vecchia: un
aggiornamento non lascia file orfani, e la cache dei nomi vede subito il plugin nuovo. Con Rack
aperto la DLL del plugin è in uso e lo scambio non riesce: si fa a Rack chiuso.
"""

import json
import os
import re
import shutil
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

import file_json
from lingua import _
from patch_vcv import PLUGIN_PONTE
from rack import VERSIONE_DI_RISERVA

API = "https://api.vcvrack.com"
ARCHITETTURA = "win-x64"
# La versione di Rack per cui si chiede il catalogo quando quella installata non si conosce.
VERSIONE_RACK = VERSIONE_DI_RISERVA
ATTESA = 30
# Il ponte di SoundClay non viene dalla libreria: lo installa il programma.
# Il ponte di SoundClay sta fra i plugin di Rack ma non viene dalla libreria.
PLUGIN_PROPRIO = PLUGIN_PONTE
_PREFISSO_LAVORO = ".soundclay_"


class ErroreLibreria(Exception):
    """Una richiesta all'API non è andata. codice è lo stato HTTP, o None senza risposta."""

    def __init__(self, messaggio, codice=None):
        super().__init__(messaggio)
        self.codice = codice


class _NessunRinvio(urllib.request.HTTPRedirectHandler):
    # Il cookie del token non deve seguire un rinvio: l'API non ne fa, e uno inatteso è un errore.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _apri(richiesta, attesa):
    from GBUtils import contesto_ssl
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=contesto_ssl()), _NessunRinvio())
    return opener.open(richiesta, timeout=attesa)


def _intestazioni(token=None):
    intestazioni = {"Accept": "application/json", "User-Agent": "SoundClay"}
    if token:
        intestazioni["Cookie"] = "token=" + token
    return intestazioni


def richiesta(metodo, percorso, dati=None, token=None, attesa=ATTESA):
    """Una chiamata all'API; restituisce il JSON della risposta.

    Solleva ErroreLibreria se la rete non risponde, se lo stato HTTP è un errore o se la
    risposta contiene "error", col messaggio del server quando c'è.
    """
    url = API + percorso
    corpo = None
    intestazioni = _intestazioni(token)
    if metodo == "GET":
        if dati:
            url += "?" + urllib.parse.urlencode(dati)
    elif dati is not None:
        corpo = json.dumps(dati).encode("utf-8")
        intestazioni["Content-Type"] = "application/json"
    # L'indirizzo comincia sempre con API, in https: nessuno schema file o altro.
    domanda = urllib.request.Request(url, data=corpo, headers=intestazioni, method=metodo)  # noqa: S310
    try:
        with _apri(domanda, attesa) as risposta:
            testo = risposta.read()
    except urllib.error.HTTPError as problema:
        try:
            testo = problema.read()
        except (OSError, ValueError, AttributeError):
            testo = b""
        finally:
            problema.close()
        raise ErroreLibreria(_messaggio_del_server(testo) or _("il server ha risposto {codice}").format(codice=problema.code), problema.code) from None
    except (urllib.error.URLError, OSError) as problema:
        raise ErroreLibreria(_("il server di VCV non risponde: {motivo}").format(motivo=getattr(problema, 'reason', problema))) from None
    try:
        risposta = json.loads(testo)
    except ValueError:
        raise ErroreLibreria(_("il server di VCV ha risposto con qualcosa che non è JSON")) from None
    if isinstance(risposta, dict) and risposta.get("error"):
        raise ErroreLibreria(str(risposta["error"]))
    return risposta


def _messaggio_del_server(testo):
    try:
        risposta = json.loads(testo)
    except ValueError:
        return None
    return str(risposta["error"]) if isinstance(risposta, dict) and risposta.get("error") else None


# L'account

def accedi(email, password):
    """Il token dell'account. La password si usa qui e non si conserva."""
    risposta = richiesta("POST", "/token", {"email": email, "password": password})
    token = risposta.get("token") if isinstance(risposta, dict) else None
    if not token:
        raise ErroreLibreria(_("il server non ha dato il token"))
    return token


def utente(token):
    """I dati dell'account; un token scaduto o sbagliato dà ErroreLibreria con codice 401."""
    return richiesta("GET", "/user", token=token)


def nome_utente(dati):
    """Il nome dell'account da mostrare, dai dati di utente, qualunque forma abbiano."""
    if not isinstance(dati, dict):
        return ""
    voce = dati.get("user") if isinstance(dati.get("user"), dict) else dati
    for chiave in ("name", "username", "email"):
        if voce.get(chiave):
            return str(voce[chiave])
    return ""


# Slug e versioni arrivano dal server ed entrano nei nomi di file e cartelle: lettere, cifre e i
# segni che Rack ammette, mai un separatore di percorso, una risalita o un punto in testa.
_NOME_SICURO = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{0,99}")


def nome_sicuro(testo):
    """Vero se lo slug o la versione può entrare in un nome di file senza uscire dalla sua cartella."""
    return isinstance(testo, str) and _NOME_SICURO.fullmatch(testo) is not None and ".." not in testo


def _esigi_nomi_sicuri(slug, versione=None):
    if not nome_sicuro(slug) or (versione is not None and not nome_sicuro(versione)):
        raise ErroreLibreria(_("nome o versione non validi per un plugin: {slug} {versione}").format(slug=slug, versione=versione or "").rstrip())


def _dizionario(risposta, chiave):
    """Il dizionario sotto quella chiave nella risposta del server; se manca, vuoto. ErroreLibreria
    se la risposta non ha la forma attesa."""
    valore = risposta.get(chiave, {}) if isinstance(risposta, dict) else None
    if not isinstance(valore, dict):
        raise ErroreLibreria(_("il server di VCV ha dato una risposta che SoundClay non capisce"))
    return valore


def posseduti(token):
    """I plugin dell'account: slug -> True se c'è tutto, o l'insieme dei moduli scelti."""
    moduli = _dizionario(richiesta("GET", "/modules", token=token), "modules")
    return {slug: True if valore is True else set(valore) if isinstance(valore, (list, tuple, dict)) else set()
            for slug, valore in moduli.items() if nome_sicuro(slug)}


def iscrivi(token, slug):
    """Aggiunge all'account un plugin gratuito, come Subscribe nel sito della libreria."""
    richiesta("POST", "/plugins", {"pluginSlug": slug}, token=token)


def disiscrivi(token, slug):
    """Toglie un plugin dall'account. I file installati restano."""
    richiesta("DELETE", "/plugins", {"pluginSlug": slug}, token=token)


def token_del_rack_normale(cartella):
    """Il token salvato dal Rack di tutti i giorni, o "" se non c'è.

    Il file si legge soltanto: serve ad accedere senza riscrivere email e password, quando
    Gabriele lo sceglie.
    """
    dati, _copia = _leggi_senza_toccare(os.path.join(cartella, "settings.json"))
    token = dati.get("token") if isinstance(dati, dict) else None
    return token if isinstance(token, str) else ""


def _leggi_senza_toccare(percorso):
    # file_json.leggi metterebbe da parte un file guasto: questo non è di SoundClay.
    try:
        with open(percorso, encoding="utf-8-sig") as f:
            return json.load(f), None
    except (OSError, ValueError):
        return None, None


# Il catalogo

def manifesti(attesa=ATTESA):
    """Il catalogo della libreria: slug -> manifesto del plugin, senza i moduli."""
    catalogo = _dizionario(richiesta("GET", "/library/manifests", {"version": 2}, attesa=attesa), "manifests")
    # Una voce con uno slug che non può fare da nome di cartella, o che non è un manifesto, si salta.
    return {slug: manifesto for slug, manifesto in catalogo.items() if nome_sicuro(slug) and isinstance(manifesto, dict)}


def chiave_versione(versione):
    """Una chiave per ordinare le versioni: i pezzi numerici come numeri, gli altri come testo."""
    pezzi = []
    for pezzo in str(versione).split("."):
        pezzi.append((0, int(pezzo), "") if pezzo.isdigit() else (1, 0, pezzo))
    return tuple(pezzi)


def piu_nuova(a, b):
    """Vero se la versione a è più nuova di b."""
    return chiave_versione(a) > chiave_versione(b)


def installati(cartella):
    """I plugin nella cartella: slug -> {"versione", "nome", "cartella"}.

    Si legge il plugin.json di ogni sottocartella; quelle senza, e le cartelle di lavoro di
    SoundClay, non contano.
    """
    trovati = {}
    try:
        voci = os.listdir(cartella)
    except FileNotFoundError:
        return trovati
    for voce in voci:
        percorso = os.path.join(cartella, voce)
        if voce.startswith(_PREFISSO_LAVORO) or not os.path.isdir(percorso):
            continue
        dati, _copia = _leggi_senza_toccare(os.path.join(percorso, "plugin.json"))
        if not isinstance(dati, dict) or not dati.get("slug"):
            continue
        trovati[dati["slug"]] = {"versione": str(dati.get("version", "")), "nome": dati.get("name", dati["slug"]), "cartella": percorso}
    return trovati


# Gli stati di un plugin nel gestore.
INSTALLATO = "installato"
AGGIORNABILE = "aggiornabile"
DA_SCARICARE = "da scaricare"
GRATUITO = "gratuito"
A_PAGAMENTO = "a pagamento"
NON_PER_WINDOWS = "non per Windows"
RACK_TROPPO_VECCHIO = "richiede un Rack più nuovo"
SOLO_QUI = "solo qui"
STATI = (INSTALLATO, AGGIORNABILE, DA_SCARICARE, GRATUITO, A_PAGAMENTO, NON_PER_WINDOWS, RACK_TROPPO_VECCHIO, SOLO_QUI)


def nome_stato(stato):
    """Lo stato come si legge nel gestore, tradotto."""
    return {
        INSTALLATO: _("installato"),
        AGGIORNABILE: _("aggiornabile"),
        DA_SCARICARE: _("nell'account, da scaricare"),
        GRATUITO: _("gratuito"),
        A_PAGAMENTO: _("a pagamento"),
        NON_PER_WINDOWS: _("non per Windows"),
        RACK_TROPPO_VECCHIO: _("richiede un Rack più nuovo"),
        SOLO_QUI: _("installato, fuori dal catalogo"),
    }.get(stato, stato)


@dataclass
class Voce:
    """Un plugin come lo vede il gestore."""

    slug: str
    nome: str
    marca: str
    autore: str
    descrizione: str
    versione: str
    installata: str
    premium: bool
    posseduto: bool | None
    stato: str
    popolarita: int = 0


def _stato(manifesto, installato, posseduto, versione_rack):
    if manifesto is None:
        return SOLO_QUI
    compatibile = ARCHITETTURA in (manifesto.get("arches") or [])
    minimo = manifesto.get("minRackVersion")
    if installato:
        if compatibile and piu_nuova(manifesto.get("version", ""), installato["versione"]):
            if minimo and piu_nuova(minimo, versione_rack):
                return INSTALLATO
            return AGGIORNABILE
        return INSTALLATO
    if not compatibile:
        return NON_PER_WINDOWS
    if minimo and piu_nuova(minimo, versione_rack):
        return RACK_TROPPO_VECCHIO
    if posseduto:
        return DA_SCARICARE
    return A_PAGAMENTO if manifesto.get("premium") else GRATUITO


def elenco(catalogo, presenti, account=None, versione_rack=VERSIONE_RACK):
    """Le voci del gestore, in ordine di nome: catalogo e plugin installati insieme.

    account è il risultato di posseduti, o None senza login: allora posseduto resta None.
    """
    voci = []
    for slug in sorted(set(catalogo) | set(presenti)):
        if slug == PLUGIN_PROPRIO:
            continue
        manifesto = catalogo.get(slug)
        installato = presenti.get(slug)
        posseduto = None if account is None else slug in account
        stato = _stato(manifesto, installato, posseduto, versione_rack)
        m = manifesto or {}
        voci.append(Voce(
            slug=slug,
            nome=m.get("name") or (installato or {}).get("nome") or slug,
            marca=m.get("brand") or m.get("name") or "",
            autore=m.get("author") or "",
            descrizione=m.get("description") or "",
            versione=m.get("version") or "",
            installata=installato["versione"] if installato else "",
            premium=bool(m.get("premium")),
            posseduto=posseduto,
            stato=stato,
            popolarita=int(m.get("popularity") or 0),
        ))
    voci.sort(key=lambda v: (v.nome.casefold(), v.slug))
    return voci


def riepilogo(voci):
    """Quante voci per stato, per le statistiche del gestore."""
    conti = {}
    for voce in voci:
        conti[voce.stato] = conti.get(voce.stato, 0) + 1
    return conti


# Installare e rimuovere

def nome_pacchetto(slug, versione):
    """Il nome che Rack dà al pacchetto scaricato."""
    return f"{slug}-{versione}-{ARCHITETTURA}.vcvplugin"


def scarica_pacchetto(token, slug, versione, destinazione, avanzamento=None, fermata=None):
    """Scarica il .vcvplugin nel file destinazione. ErroreLibreria se non arriva tutto."""
    from GBUtils import scarica
    url = API + "/download?" + urllib.parse.urlencode({"slug": slug, "version": versione, "arch": ARCHITETTURA})
    intestazioni = _intestazioni(token)
    intestazioni["Accept"] = "*/*"
    esito = scarica(url, destinazione, avanzamento=avanzamento, fermata=fermata, intestazioni=intestazioni, intervallo=0.5)
    if esito:
        return
    if os.path.exists(destinazione):
        os.remove(destinazione)
    codice = getattr(esito.errore, "code", None)
    if codice == 403:
        raise ErroreLibreria(_("{slug} non è nell'account: aggiungilo prima, o acquistalo se è a pagamento").format(slug=slug), codice)
    if codice == 401:
        raise ErroreLibreria(_("il token non vale più: rifai l'accesso"), codice)
    if esito.motivo == "fermato":
        raise ErroreLibreria(_("scaricamento fermato"))
    # str(errore) può contenere l'indirizzo: qui l'indirizzo non porta il token, che sta nel cookie.
    raise ErroreLibreria(_("scaricamento di {slug} non riuscito: {motivo} {errore}").format(slug=slug, motivo=esito.motivo, errore=esito.errore or "").rstrip(), codice)


# Windows nega per un momento il cambio di nome di una cartella appena scritta, finché l'antivirus
# ne sta leggendo i file: si riprova per un paio di secondi prima di arrendersi.
TENTATIVI_DI_SPOSTAMENTO = 10
PAUSA_FRA_I_TENTATIVI = 0.2


def _sposta(da, a):
    """os.replace, che davanti a un accesso negato riprova: di solito è l'antivirus, e passa."""
    for tentativo in range(TENTATIVI_DI_SPOSTAMENTO):
        try:
            os.replace(da, a)
            return
        except PermissionError:
            if tentativo == TENTATIVI_DI_SPOSTAMENTO - 1:
                raise
            time.sleep(PAUSA_FRA_I_TENTATIVI)


def estrai_pacchetto(pacchetto, cartella, slug):
    """Estrae il pacchetto e mette il plugin al posto del vecchio; restituisce la sua cartella.

    Il pacchetto deve contenere una sola cartella, col nome dello slug e un plugin.json. Il
    filtro "data" di tarfile rifiuta percorsi assoluti, risalite e collegamenti fuori posto.
    """
    _esigi_nomi_sicuri(slug)
    lavoro = os.path.join(cartella, _PREFISSO_LAVORO + "nuovo_" + slug)
    vecchio = os.path.join(cartella, _PREFISSO_LAVORO + "vecchio_" + slug)
    finale = os.path.join(cartella, slug)
    for avanzo in (lavoro, vecchio):
        if os.path.isdir(avanzo):
            shutil.rmtree(avanzo)
    try:
        with tarfile.open(pacchetto, "r:zst") as tar:
            membri = tar.getmembers()
            radici = {m.name.replace("\\", "/").lstrip("./").split("/", 1)[0] for m in membri} - {""}
            if radici != {slug}:
                raise ErroreLibreria(_("il pacchetto di {slug} non contiene la cartella {slug}").format(slug=slug))
            tar.extractall(lavoro, filter="data")
    except (tarfile.TarError, OSError, ValueError) as problema:
        if os.path.isdir(lavoro):
            shutil.rmtree(lavoro)
        raise ErroreLibreria(_("il pacchetto di {slug} non si apre: {problema}").format(slug=slug, problema=problema)) from None
    nuovo = os.path.join(lavoro, slug)
    if not os.path.isfile(os.path.join(nuovo, "plugin.json")):
        shutil.rmtree(lavoro)
        raise ErroreLibreria(_("nel pacchetto di {slug} manca plugin.json").format(slug=slug))
    try:
        if os.path.isdir(finale):
            _sposta(finale, vecchio)
        try:
            _sposta(nuovo, finale)
        except OSError:
            if os.path.isdir(vecchio):
                _sposta(vecchio, finale)
            raise
    except OSError as problema:
        shutil.rmtree(lavoro, ignore_errors=True)
        raise ErroreLibreria(_("{slug} non si sostituisce, forse Rack è aperto: {problema}").format(slug=slug, problema=problema)) from None
    shutil.rmtree(lavoro, ignore_errors=True)
    shutil.rmtree(vecchio, ignore_errors=True)
    return finale


def installa(token, slug, versione, cartella, avanzamento=None, fermata=None):
    """Scarica ed estrae un plugin, nuovo o da aggiornare; restituisce la sua cartella."""
    _esigi_nomi_sicuri(slug, versione)
    os.makedirs(cartella, exist_ok=True)
    pacchetto = os.path.join(cartella, _PREFISSO_LAVORO + nome_pacchetto(slug, versione))
    scarica_pacchetto(token, slug, versione, pacchetto, avanzamento, fermata)
    try:
        return estrai_pacchetto(pacchetto, cartella, slug)
    finally:
        if os.path.exists(pacchetto):
            os.remove(pacchetto)


def rimuovi(slug, cartella, finestra=None):
    """Manda nel cestino la cartella del plugin. Vero se è sparita."""
    if slug == PLUGIN_PROPRIO:
        raise ErroreLibreria(_("il ponte di SoundClay non si rimuove dal gestore"))
    presenti = installati(cartella)
    if slug not in presenti:
        raise ErroreLibreria(_("{slug} non è installato").format(slug=slug))
    from GBUtils import nel_cestino
    return bool(nel_cestino(presenti[slug]["cartella"], finestra=finestra))


def pulisci_lavori(cartella):
    """Toglie gli avanzi di un'installazione interrotta: cartelle e pacchetti di lavoro."""
    tolti = 0
    try:
        voci = os.listdir(cartella)
    except FileNotFoundError:
        return 0
    for voce in voci:
        if not voce.startswith(_PREFISSO_LAVORO):
            continue
        percorso = os.path.join(cartella, voce)
        if os.path.isdir(percorso):
            shutil.rmtree(percorso, ignore_errors=True)
        else:
            os.remove(percorso)
        tolti += 1
    return tolti


# Il token, in settings/secrets.json

def carica_token(percorso):
    """Il token salvato, o ""; un file guasto va da parte."""
    dati, _copia = file_json.leggi(percorso)
    token = dati.get("vcv_token") if isinstance(dati, dict) else None
    return token if isinstance(token, str) else ""


def salva_token(percorso, token):
    """Salva il token, tenendo le altre chiavi del file; token vuoto lo toglie."""
    dati, _copia = file_json.leggi(percorso)
    if not isinstance(dati, dict):
        dati = {}
    if token:
        dati["vcv_token"] = token
    else:
        dati.pop("vcv_token", None)
    file_json.scrivi(percorso, dati)


def togli_copie_dei_segreti(percorso):
    """Al logout se ne vanno anche le copie guaste e i temporanei, che tengono il token in chiaro."""
    cartella, nome = os.path.split(percorso)
    tolte = 0
    try:
        voci = os.listdir(cartella)
    except FileNotFoundError:
        return 0
    for voce in voci:
        if voce.startswith(nome + ".") and (".danneggiato-" in voce or voce.endswith(".tmp")):
            try:
                os.remove(os.path.join(cartella, voce))
                tolte += 1
            except OSError:
                continue
    return tolte
