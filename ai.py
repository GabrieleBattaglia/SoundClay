"""Chiedi alla AI: il dialogo con Gemini di Google, che guarda la griglia e la cambia.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 21 dicembre 2026 con la 2.0.0, issue 12 di Gabriele.

Decisioni di Gabriele del 21 dicembre 2026: solo Gemini, che ha un piano gratuito, con la
libreria ufficiale google-genai; il ciclo fra il modello e gli strumenti lo fa girare SoundClay;
la AI agisce da sola e Ctrl+Z annulla in un passo tutto quello che ha fatto per una domanda; la
chiave si salva cifrata per l'utente di Windows; il dialogo continua finché non si apre o si crea
un altro preset; ogni azione si dice a voce.

Qui non c'è wx: gli strumenti li esegue chi chiama, con esegui(nome, argomenti), che restituisce
un dizionario. La conversazione si tiene intera, coi contenuti del modello così come arrivano:
le firme dei pensieri di Gemini devono tornargli uguali, se no rifiuta la chiamata seguente.
"""

import base64
import ctypes
import sys
from ctypes import wintypes

from lingua import _

# Quante volte, per una domanda, il modello può chiedere strumenti prima di dover rispondere.
GIRI_MASSIMI = 40
# Il tempo di una chiamata all'API, in millisecondi, come lo vuole la libreria.
ATTESA_API = 120_000

ISTRUZIONI = """Sei l'assistente di SoundClay, un programma che rende VCV Rack 2 accessibile a chi usa uno screen reader.
L'utente è cieco e ascolta le tue risposte con la sintesi vocale. Rispondi sempre in italiano, in testo semplice: niente markdown, niente asterischi, niente tabelle, niente elenchi con simboli e niente linee di separazione. Usa frasi brevi, ognuna chiusa dal punto. Se servono più punti, mettili in frasi o in righe separate.
La patch è una griglia di case, come una scacchiera. Le colonne sono lettere a partire da A, le righe numeri a partire da 1: la casa A1 è la prima in basso a sinistra, B1 quella alla sua destra, A2 quella sopra A1. In ogni casa c'è al più un oggetto, cioè un modulo di Rack. Gli oggetti nella griglia non devono stare in un ordine: i cavi decidono dove va il segnale.
Un cavo va da un'uscita di un oggetto a un ingresso di un altro, o dello stesso. Un ingresso può ricevere più cavi, e Rack ne somma le tensioni: collegarne un altro non toglie quelli di prima. Per cambiare la sorgente di un ingresso stacca il cavo vecchio, poi collega il nuovo. Anche da un'uscita partono quanti cavi vuoi, e il colore dei cavi lo decide SoundClay: conta il capo del cavo che ne ha di più, l'uscita o l'ingresso: nero se il cavo è l'unico da tutte e due le parti, poi rosso per due, giallo per tre.
In Rack i segnali sono tensioni. Le note sono 1V/octave, con 0 V il Do centrale; i gate e i trigger vanno a 10 V; l'audio sta fra -5 e 5 V. Il modulo Audio divide per 10, e oltre i 10 V la scheda satura. La patch suona solo se un segnale arriva agli ingressi di un modulo Audio del Core e Rack è in funzione. Rack gira senza la sua finestra, e la tastiera QWERTY di Rack non suona. I moduli MIDI suonano se ascoltano SoundClay keyboard, la tastiera di SoundClay che l'utente apre con Ctrl+K, o una tastiera MIDI vera: leggi_oggetto dice quale ascoltano. I moduli che imparano un controllo, cioè MIDI Map, MIDI-CAT, MIDI CC to CV e MIDI to Gate, ascoltano invece SoundClay controller, dove arrivano tutti gli apparecchi MIDI collegati, tastiera compresa: va bene così. Il driver e il dispositivo si cambiano nel Fronte del modulo, e tu non puoi cambiarli: dillo all'utente.
Prima di rispondere su una patch guardala con gli strumenti: leggi_patch per gli oggetti e i cavi, leggi_oggetto per i parametri e le prese di un oggetto, misura per i segnali delle sue uscite collegate, cerca_moduli per i moduli installati. Scrivi i nomi delle prese e dei parametri come li danno gli strumenti.
Cambia la patch solo se l'utente te lo chiede, per esempio con correggi, collega, togli o aggiungi; a una domanda come perché non suona rispondi spiegando, e proponi i cambi senza farli. Ogni cambio che fai SoundClay lo dice a voce, e Ctrl+Z li annulla tutti insieme.
Quando hai finito, rispondi in poche frasi: che cosa hai trovato e che cosa hai cambiato. Se uno strumento risponde con un errore, dillo con parole semplici e non inventare risultati.
Se vuoi proporre all'utente come continuare, non scrivere le proposte nella risposta: chiama suggerisci_domande con al più tre domande brevi, scritte come le direbbe l'utente, per esempio Aggiungi un'eco al basso. SoundClay le mostra come pulsanti sotto la risposta, e un pulsante premuto te la manda come domanda nuova."""


class ErroreAI(Exception):
    """Un problema da dire all'utente, già in parole sue."""


class Fermata(Exception):
    """Dalla 2.1.0: l'esecutore degli strumenti è fermo, perché la finestra del dialogo si è
    chiusa: il ciclo della domanda finisce subito, senza altre richieste a Google."""


# La chiave salvata: cifrata con la protezione dei dati di Windows, per l'utente che la salva.

class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


_SENZA_DOMANDE = 0x01  # CRYPTPROTECT_UI_FORBIDDEN


def _blob(dati):
    memoria = ctypes.create_string_buffer(dati, len(dati))
    return _Blob(len(dati), ctypes.cast(memoria, ctypes.POINTER(ctypes.c_char))), memoria


def _leggi_blob(blob):
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob.pbData)


def proteggi(testo):
    """Il testo cifrato per l'utente di Windows, in base64 da scrivere in un file."""
    if sys.platform != "win32":
        raise ErroreAI(_("La chiave si salva cifrata solo su Windows"))
    entrata, _memoria = _blob(testo.encode("utf-8"))
    uscita = _Blob()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(entrata), "SoundClay", None, None, None, _SENZA_DOMANDE,
                                                  ctypes.byref(uscita)):
        raise ErroreAI(_("Windows non ha cifrato la chiave"))
    return base64.b64encode(_leggi_blob(uscita)).decode("ascii")


def svela(cifrato):
    """Il testo di proteggi, o ErroreAI se non si legge: un'altra macchina o un altro utente."""
    if sys.platform != "win32":
        raise ErroreAI(_("La chiave si legge solo su Windows"))
    try:
        dati = base64.b64decode(cifrato.encode("ascii"), validate=True)
    except (ValueError, UnicodeEncodeError) as problema:
        raise ErroreAI(_("La chiave salvata è rovinata: reincollala in Configura AI")) from problema
    entrata, _memoria = _blob(dati)
    uscita = _Blob()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(entrata), None, None, None, None, _SENZA_DOMANDE,
                                                    ctypes.byref(uscita)):
        raise ErroreAI(_("La chiave salvata non si legge su questo computer: reincollala in Configura AI"))
    return _leggi_blob(uscita).decode("utf-8")


# La chiave sta in settings/secrets.json, accanto al token di VCV, ma cifrata.
VOCE_DEI_SEGRETI = "gemini_chiave"


def carica_chiave(percorso):
    """La chiave salvata, in chiaro, o "" se non c'è; ErroreAI se c'è ma non si legge."""
    import file_json
    dati, _copia = file_json.leggi(percorso)
    cifrata = dati.get(VOCE_DEI_SEGRETI) if isinstance(dati, dict) else None
    return svela(cifrata) if isinstance(cifrata, str) and cifrata else ""


def salva_chiave(percorso, chiave):
    """Salva la chiave cifrata, tenendo le altre voci del file; vuota la toglie."""
    import file_json
    dati, _copia = file_json.leggi(percorso)
    if not isinstance(dati, dict):
        dati = {}
    if chiave:
        dati[VOCE_DEI_SEGRETI] = proteggi(chiave)
    else:
        dati.pop(VOCE_DEI_SEGRETI, None)
    file_json.scrivi(percorso, dati)


# Gli errori della libreria, in parole dell'utente.

def spiega(problema):
    """Il testo da dire per un'eccezione della libreria di Google o della rete."""
    from google.genai import errors
    if isinstance(problema, ErroreAI):
        return str(problema)
    if isinstance(problema, errors.APIError):
        codice, stato, messaggio = problema.code, problema.status or "", problema.message or ""
        if codice in (401, 403) or "API_KEY" in stato or "API key" in messaggio:
            return _("Google non accetta la chiave: controlla di averla copiata intera, in Configura AI")
        if codice == 404:
            return _("Google non conosce il modello scelto: scegline un altro in Configura AI")
        if codice == 429:
            return _("Hai superato i limiti del piano gratuito di Google: riprova fra un po', o scegli un altro modello")
        if codice >= 500:
            return _("Il servizio di Google non risponde adesso: riprova fra poco")
        return _("Google ha rifiutato la domanda: {messaggio}").format(messaggio=messaggio or codice)
    nome = type(problema).__name__
    if "Timeout" in nome:
        return _("Google non ha risposto in tempo: riprova")
    if "Connect" in nome or "Network" in nome or isinstance(problema, OSError):
        return _("Non riesco a raggiungere Google: controlla la rete")
    return _("Problema imprevisto con la AI: {problema}").format(problema=problema)


def cliente(chiave):
    from google import genai
    from google.genai import types
    return genai.Client(api_key=chiave, http_options=types.HttpOptions(timeout=ATTESA_API))


# I modelli che rispondono ma non servono a un dialogo con gli strumenti: voce, immagini, vettori.
NON_ADATTI = ("tts", "image", "embedding", "audio", "live", "robotics", "computer-use", "aqa")


def adatto(nome):
    """Vero per un modello di Gemini che sa dialogare e usare gli strumenti."""
    nome = nome.casefold()
    return nome.startswith("gemini") and not any(parola in nome for parola in NON_ADATTI)


def modelli(chiave, fabbrica=cliente):
    """I modelli che la chiave può usare per rispondere, come coppie (nome per l'API, nome da
    dire), in ordine di nome. Serve anche a verificare la chiave: ErroreAI se non va.
    Dalla 2.0.1 il client si tiene finché la lettura non è finita, poi si chiude: buttato via subito,
    la libreria chiude il suo collegamento, e la richiesta partiva su un collegamento già chiuso."""
    servizio = None
    try:
        servizio = fabbrica(chiave)
        elenco = list(servizio.models.list())
    except Exception as problema:
        raise ErroreAI(spiega(problema)) from problema
    finally:
        if servizio is not None and hasattr(servizio, "close"):
            servizio.close()
    scelti = []
    for modello in elenco:
        if "generateContent" not in (modello.supported_actions or []):
            continue
        nome = (modello.name or "").removeprefix("models/")
        if adatto(nome):
            scelti.append((nome, modello.display_name or nome))
    if not scelti:
        raise ErroreAI(_("Con questa chiave Google non offre modelli che rispondono"))
    return sorted(scelti, key=lambda coppia: coppia[1].casefold())


def _stringa(descrizione):
    return {"type": "string", "description": descrizione}


def _oggetto(proprieta, obbligatorie=None):
    return {"type": "object", "properties": proprieta, "required": list(proprieta) if obbligatorie is None else obbligatorie}


CASA = _stringa("La casa della griglia, come A1 o C3.")
# Dalla 2.5.0 una presa può avere più cavi in entrata e in uscita: l'altro capo dice quale.
ALTRO_CAPO = {
    "altra_casa": _stringa("Facoltativa: la casa dell'oggetto all'altro capo. Senza, valgono tutti i cavi della presa."),
    "altra_presa": _stringa("Facoltativa, insieme ad altra_casa: la presa all'altro capo, se fra i due oggetti ci sono più cavi."),
}

# Gli strumenti: nome, descrizione e parametri. Li esegue strumenti_ai.Esecutore.
STRUMENTI = (
    ("leggi_patch", "Gli oggetti della griglia, con la casa, il modulo e le prese, e tutti i cavi con le loro porte e il colore.",
     _oggetto({})),
    ("leggi_oggetto", "Di un oggetto: i parametri coi valori come li mostra Rack, i limiti e le posizioni degli interruttori, le prese coi cavi, e le porte audio e MIDI col driver e il dispositivo che ascoltano.",
     _oggetto({"casa": CASA})),
    ("misura", "Le letture del Display di un oggetto: i testi del pannello, i LED col colore e col lampeggio, e i segnali delle prese collegate, uscite e ingressi, coi volt più bassi e più alti e, se si ripetono, la frequenza. Un'onda più lenta di 4 Hz può non averla. Dura circa due secondi, e fino a cinque se un LED lampeggia piano.",
     _oggetto({"casa": CASA})),
    ("cerca_moduli", "Cerca fra i moduli installati per nome, plugin, descrizione o etichetta, come VCO, filtro, Befaco. Dà plugin e modello da usare con aggiungi_modulo.",
     _oggetto({"testo": _stringa("Le parole da cercare.")})),
    ("collega", "Collega un cavo da un'uscita a un ingresso. Le prese si scrivono col nome che danno leggi_patch o leggi_oggetto, o col loro numero.",
     _oggetto({"da": _stringa("La casa dell'oggetto da cui parte il cavo."), "uscita": _stringa("L'uscita di partenza."),
               "a": _stringa("La casa dell'oggetto d'arrivo."), "ingresso": _stringa("L'ingresso d'arrivo.")})),
    ("stacca", "Toglie i cavi di una presa, tutti, o con altra_casa solo quelli da o verso quell'oggetto.",
     _oggetto({"casa": CASA, "presa": _stringa("Il nome o il numero della presa."),
               "tipo": {"type": "string", "enum": ["ingresso", "uscita"], "description": "Se la presa è un ingresso o un'uscita."},
               **ALTRO_CAPO}, ["casa", "presa", "tipo"])),
    ("colora_cavo", "Dà un colore ai cavi che arrivano a un ingresso, tutti, o con altra_casa solo a quelli da quell'oggetto; o li riporta alla regola di SoundClay.",
     _oggetto({"casa": CASA, "ingresso": _stringa("L'ingresso dove arriva il cavo."),
               "colore": _stringa("Un colore: nero, rosso, giallo, verde, blu, viola, arancione, azzurro, rosa, bianco, grigio, marrone; oppure regola."),
               **ALTRO_CAPO}, ["casa", "ingresso", "colore"])),
    ("imposta_parametro", "Cambia un parametro, come una manopola o un interruttore. Il valore si scrive come lo mostra Rack, con l'unità se c'è, come 440 Hz o 50%, o col nome della posizione di un interruttore.",
     _oggetto({"casa": CASA, "parametro": _stringa("Il nome o il numero del parametro."), "valore": _stringa("Il valore nuovo.")})),
    ("premi_pulsante", "Preme e rilascia un pulsante del pannello, come Reset o Trigger.",
     _oggetto({"casa": CASA, "parametro": _stringa("Il nome o il numero del pulsante.")})),
    ("aggiungi_modulo", "Posa un modulo installato in una casa vuota. Senza casa, usa la prima vuota, e se non ce n'è allarga la griglia a destra.",
     _oggetto({"plugin": _stringa("Il plugin, come lo dà cerca_moduli."), "modello": _stringa("Il modello, come lo dà cerca_moduli."),
               "casa": _stringa("La casa vuota dove posarlo; facoltativa.")}, ["plugin", "modello"])),
    ("togli_oggetto", "Toglie l'oggetto di una casa, coi suoi cavi.", _oggetto({"casa": CASA})),
    ("rinomina_oggetto", "Dà all'oggetto un nome proprio, come Basso, detto prima del nome del modulo. Il nome vuoto lo toglie.",
     _oggetto({"casa": CASA, "nome": _stringa("Il nome nuovo, o vuoto.")})),
    ("suggerisci_domande", "Propone all'utente fino a tre domande brevi per continuare il dialogo: SoundClay le mostra come pulsanti "
                           "sotto la risposta, e non le legge. Non cambia la patch.",
     _oggetto({"domande": {"type": "array", "items": {"type": "string"}, "description": "Da una a tre domande, come le direbbe l'utente."}})),
)

# Gli strumenti che cambiano la patch: li si dice a voce, e finiscono nel passo di Ctrl+Z.
CHE_CAMBIANO = {"collega", "stacca", "colora_cavo", "imposta_parametro", "premi_pulsante", "aggiungi_modulo", "togli_oggetto",
                "rinomina_oggetto"}


def dichiarazioni():
    from google.genai import types
    return [types.Tool(function_declarations=[types.FunctionDeclaration(name=nome, description=descrizione, parameters_json_schema=schema)
                                              for nome, descrizione, schema in STRUMENTI])]


class Assistente:
    """La conversazione con un modello di Gemini. chiedi gira in un filo a parte: blocca finché
    il modello risponde, e intanto esegue gli strumenti che chiede."""

    def __init__(self, chiave, modello, fabbrica=cliente):
        self.chiave = chiave
        self.modello = modello
        self._fabbrica = fabbrica
        self._cliente = None
        self.storia = []

    def ricomincia(self):
        """Un preset nuovo: la AI dimentica il dialogo."""
        self.storia = []

    def _config(self):
        from google.genai import types
        return types.GenerateContentConfig(system_instruction=ISTRUZIONI, tools=dichiarazioni(),
                                           automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))

    def chiedi(self, domanda, esegui):
        """La risposta del modello alla domanda, dopo gli strumenti che ha chiesto. ErroreAI se
        qualcosa va storto: la domanda non resta nella storia, così si può rifarla."""
        from google.genai import types
        if self._cliente is None:
            self._cliente = self._fabbrica(self.chiave)
        storia = [*self.storia, types.Content(role="user", parts=[types.Part.from_text(text=domanda)])]
        config = self._config()
        # Il testo scritto insieme a una chiamata, come la risposta mandata con suggerisci_domande:
        # vale se dopo la chiamata il modello non scrive più niente.
        ultimo_testo = ""
        for _giro in range(GIRI_MASSIMI):
            try:
                risposta = self._cliente.models.generate_content(model=self.modello, contents=storia, config=config)
            except Exception as problema:
                raise ErroreAI(spiega(problema)) from problema
            candidato = risposta.candidates[0] if risposta.candidates else None
            if candidato is None or candidato.content is None:
                if not ultimo_testo:
                    raise ErroreAI(_motivo_del_rifiuto(risposta, candidato))
                storia.append(types.Content(role="model", parts=[types.Part.from_text(text=ultimo_testo)]))
                self.storia = storia
                return ultimo_testo
            storia.append(candidato.content)
            chiamate = [parte.function_call for parte in candidato.content.parts or [] if parte.function_call is not None]
            testo = "".join(parte.text for parte in candidato.content.parts or [] if parte.text and not parte.thought).strip()
            if not chiamate:
                if not testo and ultimo_testo:
                    testo = ultimo_testo
                    # Un contenuto senza parti non si può rimandare a Google: al suo posto il testo.
                    if not candidato.content.parts:
                        storia[-1] = types.Content(role="model", parts=[types.Part.from_text(text=testo)])
                if not testo:
                    raise ErroreAI(_motivo_del_rifiuto(risposta, candidato))
                self.storia = storia
                return testo
            ultimo_testo = testo or ultimo_testo
            risultati = []
            for chiamata in chiamate:
                try:
                    esito = esegui(chiamata.name, dict(chiamata.args or {}))
                except Fermata:
                    raise ErroreAI(_("La AI si è fermata")) from None
                except Exception as problema:  # noqa: BLE001 - uno strumento rotto non deve fermare il dialogo
                    esito = {"errore": str(problema)}
                risultati.append(types.Part.from_function_response(name=chiamata.name, response=esito, id=chiamata.id))
            storia.append(types.Content(role="user", parts=risultati))
        raise ErroreAI(_("La AI ha chiesto troppi strumenti senza rispondere: prova a dividere la domanda"))


def _motivo_del_rifiuto(risposta, candidato):
    motivo = getattr(getattr(candidato, "finish_reason", None), "name", "") or ""
    bloccata = getattr(getattr(risposta, "prompt_feedback", None), "block_reason", None)
    if bloccata is not None or motivo in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"):
        return _("Google ha bloccato la risposta per le sue regole di sicurezza")
    if motivo == "MAX_TOKENS":
        return _("La risposta era troppo lunga e si è interrotta: chiedi qualcosa di più preciso")
    if motivo in ("MALFORMED_FUNCTION_CALL", "UNEXPECTED_TOOL_CALL", "TOO_MANY_TOOL_CALLS"):
        return _("La AI ha sbagliato a usare gli strumenti: riprova, magari con altre parole")
    return _("La AI non ha dato una risposta: riprova")
