"""Prove di Chiedi alla AI, dalla 2.0.0, e dalla 2.1.0 del dialogo in una finestra sola: con un cliente finto di Gemini e un Rack finto, niente
va in rete e niente suona.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import sys

import pytest
import wx
from google.genai import errors, types

import ai
import finestra as f
import finestre_ai
import griglia as g
import nomi_personali
import strumenti_ai
from dal_vivo import IN_FUNZIONE

VCO = {"nome": "VCO", "descrizione": "Oscillatore", "etichette": ["Oscillator"], "nascosto": False, "parametri": [],
       "ingressi": [{"indice": 0, "nome": "1V/octave pitch"}, {"indice": 1, "nome": "#2"}], "uscite": [{"indice": 0, "nome": "Sine"}]}
VCF = {"nome": "VCF", "descrizione": "Filtro", "etichette": ["Filter"], "nascosto": False, "parametri": [],
       "ingressi": [{"indice": 0, "nome": "Audio"}], "uscite": [{"indice": 0, "nome": "Lowpass filter"}]}
CACHE = {"versione_cache": 1, "rack": "VCV Rack 2.6.6", "plugin": {
    "Fundamental": {"versione": "2.6.4", "nome": "VCV Free", "marca": "VCV", "modelli": {"VCO": VCO, "VCF": VCF}}}, "scartati": []}


class SintesiFinta:
    def __init__(self):
        self.detti = []

    def dici(self, testo, *argomenti, **opzioni):
        self.detti.append((testo, opzioni.get("interrompi")))


class VivoAI:
    """Rack finto: risponde subito, nello stesso filo, come farebbe Rack dal suo."""

    def __init__(self):
        self.stato_rack = IN_FUNZIONE
        self.chiamate = []
        self.periferiche_finte = []
        self.parametri = [
            {"indice": 0, "nome": "Frequency", "valore": 0.0, "min": -54.0, "max": 54.0, "testo": "261.63", "unita": " Hz",
             "sul_pannello": True},
            {"indice": 1, "nome": "Sync", "valore": 0.0, "min": 0.0, "max": 1.0, "testo": "", "unita": "", "posizioni": [],
             "sul_pannello": True},
            {"indice": 2, "nome": "Reset", "valore": 0.0, "min": 0.0, "max": 1.0, "testo": "0", "unita": "", "pulsante": True,
             "sul_pannello": True},
            {"indice": 3, "nome": "Nascosto", "valore": 0.0, "min": 0.0, "max": 1.0, "testo": "0", "unita": "", "sul_pannello": False},
        ]

    def info(self, oggetto, richiamo):
        richiamo({"parametri": [dict(p) for p in self.parametri]}, None)

    def periferiche(self, oggetto, richiamo):
        richiamo([dict(p) for p in self.periferiche_finte], None)

    def param(self, oggetto, indice, richiamo, valore=None, testo=None, cerca=None):
        self.chiamate.append(("param", indice, valore, testo))
        p = self.parametri[indice]
        if testo is not None:
            try:
                valore = float(testo.split()[0])
            except ValueError:
                valore = p["valore"]
        p["valore"] = valore
        p["testo"] = f"{valore:g}" if p.get("testo") else ""
        oggetto.valori[indice] = valore
        richiamo(dict(p), None)

    def premi(self, oggetto, indice, minimo, massimo, richiamo):
        self.chiamate.append(("premi", indice, minimo, massimo))
        richiamo(dict(self.parametri[indice]), None)

    def letture(self, oggetto, richiamo):
        self.chiamate.append("letture")
        richiamo({"testi": [], "luci": [], "prese": [{"tipo": "uscita", "indice": 0, "nome": "Sine", "collegato": True, "canali": 1,
                                                       "misure": [{"adesso": 0.0, "min": -5.0, "max": 5.0, "frequenza": 261.6}]}]}, None)

    def __getattr__(self, nome):
        return lambda *argomenti, **opzioni: self.chiamate.append(nome)


@pytest.fixture
def finestra(app_wx, senza_avvisi, monkeypatch):
    nomi = nomi_personali.vuoti()
    nomi_personali.rinomina(nomi, "Fundamental", "VCO", "ingressi", 1, "FM")
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    monkeypatch.setattr(strumenti_ai, "PAUSA_CAMBIO", 0)
    monkeypatch.setattr(strumenti_ai, "PAUSA_MISURA", 0)
    finestra = f.Finestra(cache=CACHE, nomi=nomi, sintesi=SintesiFinta())
    yield finestra
    finestra.Destroy()


def _esecutore(finestra):
    esecutore = strumenti_ai.Esecutore(finestra, finestra._nel_filo_principale)
    esecutore.nuova_domanda(1)
    return esecutore


def _risposta(*parti, motivo=types.FinishReason.STOP):
    return types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(role="model", parts=list(parti)),
                                                                     finish_reason=motivo)])


def _chiamata(strumento, numero="c1", **argomenti):
    return types.Part(function_call=types.FunctionCall(name=strumento, args=argomenti, id=numero))


class ClienteFinto:
    def __init__(self, risposte=(), elenco=()):
        self.risposte = list(risposte)
        self.elenco = list(elenco)
        self.richieste = []
        self.models = self

    def generate_content(self, model, contents, config):
        self.richieste.append((model, list(contents), config))
        risposta = self.risposte.pop(0)
        if isinstance(risposta, Exception):
            raise risposta
        return risposta

    def list(self):
        return iter(self.elenco)


# Il dialogo col modello


def test_il_ciclo_esegue_gli_strumenti_e_risponde():
    cliente = ClienteFinto([_risposta(_chiamata("leggi_patch"), _chiamata("misura", "c2", casa="A1")),
                            _risposta(types.Part(text="Pensiero", thought=True), types.Part(text="Suona. Il VCO è collegato."))])
    eseguiti = []
    assistente = ai.Assistente("chiave", "gemini-3.8-flash", fabbrica=lambda chiave: cliente)
    risposta = assistente.chiedi("Perché non suona?", lambda nome, argomenti: eseguiti.append((nome, argomenti)) or {"fatto": nome})
    assert risposta == "Suona. Il VCO è collegato."
    assert eseguiti == [("leggi_patch", {}), ("misura", {"casa": "A1"})]
    modello, contenuti, config = cliente.richieste[1]
    assert modello == "gemini-3.8-flash"
    assert [c.role for c in contenuti] == ["user", "model", "user"]
    risposte = contenuti[2].parts
    assert [(p.function_response.name, p.function_response.id, p.function_response.response) for p in risposte] == [
        ("leggi_patch", "c1", {"fatto": "leggi_patch"}), ("misura", "c2", {"fatto": "misura"})]
    assert config.automatic_function_calling.disable is True
    assert {d.name for d in config.tools[0].function_declarations} == {voce[0] for voce in ai.STRUMENTI}
    # Il dialogo continua: la domanda seguente porta con sé tutta la storia, coi contenuti del modello uguali.
    assert len(assistente.storia) == 4 and assistente.storia[1] is cliente.richieste[1][1][1]
    cliente.risposte.append(_risposta(types.Part(text="Sì.")))
    assert assistente.chiedi("E adesso?", lambda *a: {}) == "Sì."
    assert len(cliente.richieste[2][1]) == 5
    assistente.ricomincia()
    assert assistente.storia == []


def test_uno_strumento_rotto_non_ferma_il_dialogo():
    cliente = ClienteFinto([_risposta(_chiamata("leggi_patch")), _risposta(types.Part(text="Fatto."))])

    def esegui(nome, argomenti):
        raise RuntimeError("rotto")

    assert ai.Assistente("k", "m", fabbrica=lambda chiave: cliente).chiedi("?", esegui) == "Fatto."
    assert cliente.richieste[1][1][2].parts[0].function_response.response == {"errore": "rotto"}


def test_errori_in_parole_e_storia_intatta():
    quota = errors.APIError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})
    cliente = ClienteFinto([quota])
    assistente = ai.Assistente("k", "m", fabbrica=lambda chiave: cliente)
    with pytest.raises(ai.ErroreAI, match="limiti del piano gratuito"):
        assistente.chiedi("?", lambda *a: {})
    assert assistente.storia == []
    chiave = errors.APIError(400, {"error": {"code": 400, "message": "API key not valid. Please pass a valid API key.", "status": "INVALID_ARGUMENT"}})
    assert "non accetta la chiave" in ai.spiega(chiave)
    assert "modello" in ai.spiega(errors.APIError(404, {"error": {"code": 404, "message": "no", "status": "NOT_FOUND"}}))
    assert "non risponde adesso" in ai.spiega(errors.APIError(503, {"error": {"code": 503, "message": "no", "status": "UNAVAILABLE"}}))
    assert "rete" in ai.spiega(ConnectionError("giù"))
    bloccata = ClienteFinto([types.GenerateContentResponse(candidates=[], prompt_feedback=types.GenerateContentResponsePromptFeedback(
        block_reason=types.BlockedReason.SAFETY))])
    with pytest.raises(ai.ErroreAI, match="sicurezza"):
        ai.Assistente("k", "m", fabbrica=lambda chiave: bloccata).chiedi("?", lambda *a: {})
    tagliata = ClienteFinto([_risposta(types.Part(text=""), motivo=types.FinishReason.MAX_TOKENS)])
    with pytest.raises(ai.ErroreAI, match="troppo lunga"):
        ai.Assistente("k", "m", fabbrica=lambda chiave: tagliata).chiedi("?", lambda *a: {})


def test_troppi_giri(monkeypatch):
    monkeypatch.setattr(ai, "GIRI_MASSIMI", 3)
    cliente = ClienteFinto([_risposta(_chiamata("leggi_patch")) for _volta in range(3)])
    with pytest.raises(ai.ErroreAI, match="troppi strumenti"):
        ai.Assistente("k", "m", fabbrica=lambda chiave: cliente).chiedi("?", lambda *a: {})


def test_modelli_della_chiave():
    elenco = [types.Model(name="models/gemini-3.8-flash", display_name="Gemini 3.8 Flash", supported_actions=["generateContent"]),
              types.Model(name="models/gemini-embedding-2", display_name="Embedding", supported_actions=["embedContent"]),
              types.Model(name="models/gemini-3.8-flash-tts", display_name="TTS", supported_actions=["generateContent"]),
              types.Model(name="models/gemma-4", display_name="Gemma", supported_actions=["generateContent"]),
              types.Model(name="models/gemini-helium", display_name="Gemini Helium", supported_actions=["generateContent", "countTokens"])]
    assert ai.modelli("k", lambda chiave: ClienteFinto(elenco=elenco)) == [("gemini-3.8-flash", "Gemini 3.8 Flash"),
                                                                           ("gemini-helium", "Gemini Helium")]
    with pytest.raises(ai.ErroreAI, match="non offre modelli"):
        ai.modelli("k", lambda chiave: ClienteFinto(elenco=elenco[1:2]))

    class Rifiuta:
        def __init__(self, chiave):
            self.models = self

        def list(self):
            raise errors.APIError(403, {"error": {"code": 403, "message": "permission", "status": "PERMISSION_DENIED"}})

    with pytest.raises(ai.ErroreAI, match="non accetta la chiave"):
        ai.modelli("k", Rifiuta)


@pytest.mark.skipif(sys.platform != "win32", reason="la protezione dei dati è di Windows")
def test_chiave_cifrata_nei_segreti(tmp_path):
    percorso = str(tmp_path / "secrets.json")
    cifrata = ai.proteggi("AIza-segreta")
    assert "AIza" not in cifrata and ai.svela(cifrata) == "AIza-segreta"
    ai.salva_chiave(percorso, "AIza-segreta")
    with open(percorso, encoding="utf-8") as file:
        assert "AIza-segreta" not in file.read()
    assert ai.carica_chiave(percorso) == "AIza-segreta"
    ai.salva_chiave(percorso, "")
    assert ai.carica_chiave(percorso) == ""
    with pytest.raises(ai.ErroreAI, match="rovinata"):
        ai.svela("non è base64!")


# Gli strumenti sulla griglia


def test_strumenti_cambiano_la_griglia_in_un_passo(finestra, monkeypatch):
    detti = []
    monkeypatch.setattr(finestra, "accoda", lambda testo, suono=None: detti.append((testo, suono)))
    finestra.vivo = VivoAI()
    esecutore = _esecutore(finestra)
    trovati = esecutore.esegui("cerca_moduli", {"testo": "oscillator"})
    assert [(m["plugin"], m["modello"]) for m in trovati["moduli"]] == [("Fundamental", "VCO")]
    assert esecutore.esegui("aggiungi_modulo", {"plugin": "Fundamental", "modello": "VCO", "casa": "A1"})["fatto"] == "VCO posato in A1"
    assert esecutore.esegui("aggiungi_modulo", {"plugin": "fundamental", "modello": "vco"})["fatto"] == "VCO posato in B1"
    assert "occupata" in esecutore.esegui("aggiungi_modulo", {"plugin": "Fundamental", "modello": "VCF", "casa": "A1"})["errore"]
    assert "non è installato" in esecutore.esegui("aggiungi_modulo", {"plugin": "Befaco", "modello": "ABC"})["errore"]
    # Uno solo da guardare c'è, e non si posa: la AI non deve dire che manca.
    esecutore.f.cache["plugin"]["Fundamental"]["modelli"]["Viz"] = {"nome": "Viz", "da_guardare": True}
    try:
        for esito in (esecutore.esegui("aggiungi_modulo", {"plugin": "fundamental", "modello": "viz"})["errore"], esecutore.esegui("cerca_moduli", {"testo": "Viz"})["nota"]):
            assert "è solo da guardare" in esito and esito.startswith("Viz, ")
    finally:
        del esecutore.f.cache["plugin"]["Fundamental"]["modelli"]["Viz"]
    collegato = esecutore.esegui("collega", {"da": "A1", "uscita": "Sine", "a": "b1", "ingresso": "FM"})
    assert collegato["fatto"].startswith("Collegato. Da A1 VCO, Out Sine. A B1 VCO, In FM.")
    assert len(finestra.griglia.cavi) == 1
    assert "Già collegati" in esecutore.esegui("collega", {"da": "A1", "uscita": "1", "a": "B1", "ingresso": "2"})["fatto"]
    assert "non ha l'ingresso" in esecutore.esegui("collega", {"da": "A1", "uscita": "Sine", "a": "B1", "ingresso": "Gate"})["errore"]
    assert "fuori dalla griglia" in esecutore.esegui("collega", {"da": "Z9", "uscita": "Sine", "a": "B1", "ingresso": "FM"})["errore"]
    assert esecutore.esegui("colora_cavo", {"casa": "B1", "ingresso": "FM", "colore": "Blu"})["fatto"].startswith("Il cavo ora è BLU")
    assert finestra.griglia.cavi[0].a_mano is True
    assert esecutore.esegui("imposta_parametro", {"casa": "A1", "parametro": "frequency", "valore": "12 Hz"})["fatto"] == "Frequency: da 261.63 Hz a 12 Hz"
    assert esecutore.esegui("imposta_parametro", {"casa": "A1", "parametro": "Sync", "valore": "acceso"})["fatto"].startswith("Sync: da spento a")
    assert ("param", 1, 1.0, None) in finestra.vivo.chiamate
    assert "pulsante" in esecutore.esegui("imposta_parametro", {"casa": "A1", "parametro": "Reset", "valore": "1"})["errore"]
    assert esecutore.esegui("premi_pulsante", {"casa": "A1", "parametro": "3"})["fatto"] == "Premuto A1 Reset"
    assert esecutore.esegui("rinomina_oggetto", {"casa": "A1", "nome": "  Basso  "})["fatto"] == "VCO ora si chiama Basso"
    patch = esecutore.esegui("leggi_patch", {})
    assert [o["nome"] for o in patch["oggetti"]] == ["Basso, VCO", "VCO"]
    assert patch["cavi"] == [{"da": "A1 Basso, VCO, Out Sine", "a": "B1 VCO, In FM", "colore": "BLU"}]
    oggetto = esecutore.esegui("leggi_oggetto", {"casa": "A1"})
    assert [p["nome"] for p in oggetto["parametri"]] == ["Frequency", "Sync", "Reset"]
    assert oggetto["parametri"][1]["posizioni"] == ["spento", "acceso"] and oggetto["parametri"][2]["pulsante"] is True
    assert oggetto["uscite"] == [{"numero": 1, "nome": "Sine", "collegata a": ["B1 VCO, In FM"]}]
    # Dalla 2.3.0 le porte audio e MIDI, se il modulo ne ha.
    assert "periferiche" not in oggetto
    finestra.vivo.periferiche_finte = [{"tipo": "midi", "ingresso": True, "nome_driver": "Computer keyboard/mouse", "nome_dispositivo": "QWERTY keyboard (US)",
                                        "nome_canale": "All channels"},
                                       {"tipo": "audio", "nome_driver": "Windows WASAPI", "nome_dispositivo": ""}]
    assert esecutore.esegui("leggi_oggetto", {"casa": "A1"})["periferiche"] == [
        {"tipo": "MIDI in ingresso", "driver": "Computer keyboard/mouse", "dispositivo": "QWERTY keyboard (US)", "canale": "All channels"},
        {"tipo": "audio", "driver": "Windows WASAPI", "dispositivo": "nessuno"}]
    finestra.vivo.periferiche_finte = []
    assert esecutore.esegui("misura", {"casa": "A1"})["letture"] == ["Out Sine: da -5 a 5 V, 261.6 Hz"]
    assert esecutore.esegui("stacca", {"casa": "A1", "presa": "Sine", "tipo": "uscita"})["fatto"].startswith("Tolti: Da A1 Basso, VCO")
    assert finestra.griglia.cavi == []
    assert esecutore.esegui("togli_oggetto", {"casa": "B1"})["fatto"] == "VCO tolto da B1"
    assert "strumento sconosciuto" in esecutore.esegui("formatta_disco", {})["errore"]
    assert "argomenti sbagliati" in esecutore.esegui("misura", {"oggetto": "A1"})["errore"]
    # Ogni cambio si è detto in coda, col suono della stessa azione a mano; la pressione no.
    assert [suono for _testo, suono in detti] == ["oggetto_posato", "oggetto_posato", "cavo_collegato", "colore_cambiato", None, None,
                                                  None, "nome_dato", "cavo_tolto", "oggetto_tolto"]
    assert detti[2][0] == "Collegato A1 a B1"
    # Tutti i cambi della domanda sono un passo solo, e Ctrl+Z li annulla insieme.
    assert len(finestra.cronologia.indietro) == 1
    assert finestra.cronologia.indietro[0].nome == "9 cambi della AI"
    finestra.annulla()
    assert finestra.griglia.case == {}


def test_piu_cavi_su_un_ingresso(finestra, monkeypatch):
    """Dalla 2.5.0 collegare un ingresso occupato aggiunge il cavo; stacca e colora_cavo, con
    altra_casa, scelgono quale."""
    detti = []
    monkeypatch.setattr(finestra, "accoda", lambda testo, suono=None: detti.append((testo, suono)))
    finestra.vivo = VivoAI()
    for colonna in range(3):
        finestra.griglia.metti(colonna, 0, g.Oggetto("Fundamental", "VCO", "VCO", ingressi=VCO["ingressi"], uscite=VCO["uscite"]))
    esecutore = _esecutore(finestra)
    esecutore.esegui("collega", {"da": "A1", "uscita": "Sine", "a": "C1", "ingresso": "FM"})
    aggiunto = esecutore.esegui("collega", {"da": "B1", "uscita": "Sine", "a": "C1", "ingresso": "FM"})
    assert aggiunto["fatto"] == "Collegato. Da B1 VCO, Out Sine. A C1 VCO, In FM. Cavo rosso. Ora In FM ha 2 cavi."
    assert detti[-1] == ("Collegato B1 a C1. Ora In FM ha 2 cavi.", "cavo_aggiunto")
    primo, secondo = finestra.griglia.cavi
    ingresso = {"casa": "C1", "ingresso": "FM"}
    assert esecutore.esegui("colora_cavo", {**ingresso, "colore": "blu", "altra_casa": "B1"})["fatto"].startswith("Il cavo ora è BLU")
    assert not primo.a_mano and secondo.a_mano
    assert esecutore.esegui("colora_cavo", {**ingresso, "colore": "verde"})["fatto"].startswith("Colorati 2 cavi. Da A1")
    assert detti[-1][0] == "2 cavi, colore VERDE, per C1" and primo.colore == secondo.colore
    assert esecutore.esegui("colora_cavo", {**ingresso, "colore": "regola"})["fatto"].startswith("Colorati 2 cavi.")
    assert (primo.colore, secondo.colore, primo.a_mano, secondo.a_mano) == ("#f3374b", "#f3374b", False, False)
    presa = {"casa": "C1", "presa": "FM", "tipo": "ingresso"}
    assert "serve anche altra_casa" in esecutore.esegui("stacca", {**presa, "altra_presa": "Sine"})["errore"]
    assert esecutore.esegui("stacca", {**presa, "altra_casa": "C1"})["errore"] == "Nessun cavo fra C1 VCO, In FM e C1 VCO"
    assert esecutore.esegui("stacca", {**presa, "altra_casa": "A1", "altra_presa": "Sine"})["fatto"].startswith("Tolti: Da A1 VCO")
    assert finestra.griglia.cavi == [secondo]
    # Senza altra_casa si tolgono tutti, e gli schemi dicono facoltativo l'altro capo.
    esecutore.esegui("collega", {"da": "A1", "uscita": "Sine", "a": "C1", "ingresso": "FM"})
    assert esecutore.esegui("stacca", presa)["fatto"].count("Da ") == 2 and finestra.griglia.cavi == []
    schemi = {nome: parametri for nome, _descrizione, parametri in ai.STRUMENTI}
    assert schemi["stacca"]["required"] == ["casa", "presa", "tipo"] and "altra_casa" in schemi["stacca"]["properties"]


def test_annullare_rimette_i_valori_di_prima(finestra, monkeypatch):
    monkeypatch.setattr(finestra, "accoda", lambda testo, suono=None: None)
    finestra.vivo = VivoAI()
    vco = g.Oggetto("Fundamental", "VCO", "VCO", ingressi=VCO["ingressi"], uscite=VCO["uscite"])
    finestra.griglia.metti(0, 0, vco)
    esecutore = _esecutore(finestra)
    esecutore.esegui("imposta_parametro", {"casa": "A1", "parametro": "Frequency", "valore": "7"})
    assert vco.valori == {0: 7.0}
    # Gabriele fa qualcosa nel mezzo: i cambi della AI che seguono sono un passo nuovo.
    prima = finestra.istantanea()
    vco.proprio = "Mio"
    finestra.annota("nome", prima)
    esecutore.esegui("rinomina_oggetto", {"casa": "A1", "nome": "Basso"})
    assert [passo.nome for passo in finestra.cronologia.indietro] == ["un cambio della AI", "nome", "2 cambi della AI"]
    finestra.annulla()
    assert vco.proprio == "Mio"
    finestra.annulla()
    finestra.annulla()
    assert vco.valori == {0: 0.0} and vco.proprio == ""
    assert ("param", 0, 0.0, None) in finestra.vivo.chiamate


def test_senza_rack_e_con_l_oggetto_sollevato(finestra, monkeypatch):
    monkeypatch.setattr(finestra, "accoda", lambda testo, suono=None: None)
    finestra.griglia.metti(0, 0, g.Oggetto("Fundamental", "VCO", "VCO", ingressi=VCO["ingressi"], uscite=VCO["uscite"]))
    esecutore = _esecutore(finestra)
    assert "non è in funzione" in esecutore.esegui("leggi_oggetto", {"casa": "A1"})["parametri"]
    assert "non è in funzione" in esecutore.esegui("misura", {"casa": "A1"})["errore"]
    assert "vuota" in esecutore.esegui("togli_oggetto", {"casa": "B2"})["errore"]
    finestra.sollevato = finestra.griglia.togli(0, 0)
    assert "sollevato" in esecutore.esegui("aggiungi_modulo", {"plugin": "Fundamental", "modello": "VCF"})["errore"]
    finestra.sollevato = None
    esecutore.fermo = True
    with pytest.raises(ai.Fermata):
        esecutore.esegui("leggi_patch", {})


def test_griglia_piena_si_allarga(finestra, monkeypatch):
    monkeypatch.setattr(finestra, "accoda", lambda testo, suono=None: None)
    for colonna in range(finestra.griglia.colonne):
        for riga in range(finestra.griglia.righe):
            finestra.griglia.metti(colonna, riga, g.Oggetto("Fundamental", "VCF", "VCF", ingressi=VCF["ingressi"], uscite=VCF["uscite"]))
    fatto = _esecutore(finestra).esegui("aggiungi_modulo", {"plugin": "Fundamental", "modello": "VCO"})["fatto"]
    assert fatto == "VCO posato in D1. La griglia era piena: ora ha 4 colonne"


# La finestra


class DialogoFinto:
    """La finestra del dialogo, per le prove della finestra principale."""

    def __init__(self):
        self.risposte, self.rimesse = [], []

    def mostra_risposta(self, scambi, suggerimenti=()):
        self.risposte.append((list(scambi), list(suggerimenti)))

    def rimetti_domanda(self, domanda):
        self.rimesse.append(domanda)


def test_la_domanda_dalla_finestra(finestra, monkeypatch, suonati):
    monkeypatch.setattr(finestra, "accoda", lambda testo, suono=None: None)
    finestra.griglia.metti(0, 0, g.Oggetto("Fundamental", "VCO", "VCO", ingressi=VCO["ingressi"], uscite=VCO["uscite"]))
    # La risposta arriva insieme alle domande suggerite, e dopo il modello non scrive altro.
    cliente = ClienteFinto([_risposta(_chiamata("rinomina_oggetto", casa="A1", nome="Basso")),
                            _risposta(types.Part(text="Rinominato."),
                                      _chiamata("suggerisci_domande", "c2", domande=["Collegalo all'Audio", "collegalo all'audio", "Togli il nome"])),
                            _risposta()])
    dialogo = DialogoFinto()
    finestra._dialogo_ai = dialogo
    assistente, esecutore = finestra._prepara_la_ai("Chiamalo Basso", "k", "gemini-3.8-flash", fabbrica=lambda chiave: cliente)
    assert finestra._ai_al_lavoro and finestra.ultimo_annuncio == "La AI pensa"
    risposta, problema = f.Finestra.risposta_della_ai(assistente, esecutore, "Chiamalo Basso")
    finestra._ai_ha_finito(assistente, "Chiamalo Basso", risposta, problema, list(esecutore.suggerimenti))
    assert not finestra._ai_al_lavoro
    assert dialogo.risposte == [([("Chiamalo Basso", "Rinominato.")], ["Collegalo all'Audio", "Togli il nome"])]
    assert finestra.griglia.oggetto(0, 0).proprio == "Basso"
    assert suonati[0] == "ai_al_lavoro" and suonati[-1] == "ai_ha_risposto"
    # Il turno vuoto del modello diventa il testo della risposta, che si può rimandare a Google.
    assert assistente.storia[-1].parts[0].text == "Rinominato."
    # Lo stesso modello e la stessa chiave: il dialogo continua, e intanto un'altra domanda non parte.
    assert finestra._prepara_la_ai("E poi?", "k", "gemini-3.8-flash")[0] is assistente
    assert not finestra.domanda_dalla_finestra("Ancora?", "k", "gemini-3.8-flash")
    assert finestra.ultimo_annuncio == "La AI sta ancora lavorando alla domanda di prima"
    # La finestra si chiude: la AI dimentica e si ferma, e la risposta in ritardo non arriva.
    finestra.ricomincia_ai()
    assert finestra.assistente is None and finestra._ai_scambi == [] and not finestra._ai_al_lavoro and esecutore.fermo
    with pytest.raises(ai.Fermata):
        esecutore.esegui("leggi_patch", {})
    finestra._ai_ha_finito(assistente, "E poi?", "tardi", None)
    assert len(dialogo.risposte) == 1
    # Un errore si dice, col suono d'errore, e la domanda torna nel campo.
    nuovo, esecutore_nuovo = finestra._prepara_la_ai("Suona?", "k", "m", fabbrica=lambda chiave: ClienteFinto([ConnectionError("giù")]))
    finestra._ai_ha_finito(nuovo, "Suona?", *f.Finestra.risposta_della_ai(nuovo, esecutore_nuovo, "Suona?"))
    assert "rete" in finestra.ultimo_annuncio and suonati[-1] == "azione_impossibile" and dialogo.rimesse == ["Suona?"]
    assert not finestra.domanda_dalla_finestra("   ", "k", "m")
    assert finestra.ultimo_annuncio == "Scrivi la domanda, poi Invio"


def test_la_ai_si_ferma_con_la_finestra():
    cliente = ClienteFinto([_risposta(_chiamata("leggi_patch")), _risposta(types.Part(text="Mai."))])

    def esegui(nome, argomenti):
        raise ai.Fermata()

    with pytest.raises(ai.ErroreAI, match="si è fermata"):
        ai.Assistente("k", "m", fabbrica=lambda chiave: cliente).chiedi("?", esegui)
    assert len(cliente.richieste) == 1


def test_domande_suggerite(finestra):
    esecutore = _esecutore(finestra)
    fatto = esecutore.esegui("suggerisci_domande", {"domande": [" Aggiungi   un'eco ", "aggiungi un'eco", "", "Togli il VCF", "Più basso", "Quarta"]})
    assert "pulsanti" in fatto["fatto"]
    assert esecutore.suggerimenti == ["Aggiungi un'eco", "Togli il VCF", "Più basso"]
    assert "Nessuna" in esecutore.esegui("suggerisci_domande", {"domande": []})["errore"]
    assert finestra.cronologia.indietro == []
    esecutore.nuova_domanda(2)
    assert esecutore.suggerimenti == []


def test_barra_e_ai_da_configurare(finestra, monkeypatch):
    chieste = []
    monkeypatch.setattr(finestra, "chiedi_alla_ai", lambda: chieste.append(True))
    evento = wx.KeyEvent(wx.wxEVT_CHAR)
    evento.SetUnicodeKey(ord("/"))
    finestra._carattere(evento)
    evento = wx.KeyEvent(wx.wxEVT_CHAR)
    evento.SetUnicodeKey(ord("a"))
    finestra._carattere(evento)
    assert chieste == [True]
    monkeypatch.undo()
    domande = []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **k: domande.append(testo) or wx.NO)
    finestra.chiedi_alla_ai()
    assert domande and "non è ancora configurata" in domande[0]


def test_la_finestra_del_dialogo_dalla_barra(finestra, monkeypatch):
    finestra._chiave_delle_prove = "AIza-prova"
    finestra.impostazioni["ai_modello"] = "gemini-3.8-flash"
    mandate = []
    monkeypatch.setattr(finestra, "manda_alla_ai", lambda domanda, chiave, modello: mandate.append((domanda, chiave, modello)))
    finestra._ai_scambi = [("Vecchia?", "Vecchia.")]

    def mostra(dialogo):
        # Ogni finestra comincia una conversazione nuova.
        assert finestra._dialogo_ai is dialogo and finestra._ai_scambi == []
        assert dialogo.GetTitle() == "Dialogo con la AI, gemini-3.8-flash"
        dialogo.campo.SetValue("  Perché   non suona? ")
        dialogo.campo.ProcessEvent(wx.CommandEvent(wx.wxEVT_TEXT_ENTER, dialogo.campo.GetId()))
        assert dialogo.campo.GetValue() == ""
        finestra._ai_al_lavoro = True
        return wx.ID_CLOSE

    monkeypatch.setattr(finestre_ai.DialogoAI, "ShowModal", mostra)
    finestra.chiedi_alla_ai()
    assert mandate == [("Perché non suona?", "AIza-prova", "gemini-3.8-flash")]
    assert finestra._dialogo_ai is None and not finestra._ai_al_lavoro
    assert finestra.ultimo_annuncio == "Dialogo chiuso: la AI si ferma"


def test_finestre_della_ai(finestra, monkeypatch):
    testo, inizio = finestre_ai.testo_del_dialogo([("Uno?", "Sì."), ("Due?", "Prima riga.\nSeconda riga.")])
    assert testo == "Domanda: Uno?\nRisposta: Sì.\nDomanda: Due?\nRisposta: Prima riga.\nSeconda riga."
    assert testo[inizio:].startswith("Risposta: Prima riga.")
    mandate, accetta = [], [True]
    dialogo = finestre_ai.DialogoAI(finestra, "gemini-3.8-flash", lambda domanda: mandate.append(domanda) or accetta[0])
    dialogo.mostra_risposta([("Uno?", "Sì." * 200), ("Due?", "Ultima.")], ["Aggiungi un'eco", "Basso & batteria"])
    posto = dialogo.area.GetInsertionPoint()
    assert dialogo.area.GetRange(posto, posto + 17) == "Risposta: Ultima."
    # Tab va dal testo al campo, ai pulsanti delle domande suggerite e a Chiudi.
    ordine = [figlio for figlio in dialogo.pannello.GetChildren() if not isinstance(figlio, wx.StaticText) and figlio.IsShown()]
    assert ordine == [dialogo.area, dialogo.campo, *dialogo.suggerimenti, dialogo.chiudi]
    assert [pulsante.GetLabelText() for pulsante in dialogo.suggerimenti] == ["Aggiungi un'eco", "Basso & batteria"]
    # Un pulsante manda subito la sua domanda, e i pulsanti se ne vanno.
    premuto = dialogo.suggerimenti[1]
    premuto.ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, premuto.GetId()))
    assert mandate == ["Basso & batteria"] and dialogo.suggerimenti == [] and not premuto.IsShown()
    # Una domanda che non parte resta nel campo; una che non è andata ci torna.
    accetta[0] = False
    dialogo.campo.SetValue("Riprova")
    assert not dialogo.chiedi("Riprova") and dialogo.campo.GetValue() == "Riprova"
    dialogo.rimetti_domanda("Suona?")
    assert dialogo.campo.GetValue() == "Suona?"
    dialogo.Destroy()
    wx.Yield()
    assert finestre_ai.preferito(["gemini-x", "gemini-helium", "gemini-3.8-flash"]) == "gemini-3.8-flash"
    assert finestre_ai.preferito(["gemini-x", "gemini-helium"], "gemini-x") == "gemini-x"
    assert finestre_ai.preferito(["gemini-pro", "gemini-z-flash"]) == "gemini-z-flash"
    assert finestre_ai.voce_del_modello("gemini-helium", "Gemini Helium") == "Gemini Helium, gemini-helium"
    elenco = [types.Model(name="models/gemini-3.8-flash", display_name="Gemini 3.8 Flash", supported_actions=["generateContent"])]
    configura = finestre_ai.DialogoConfiguraAI(finestra, fabbrica=lambda chiave: ClienteFinto(elenco=elenco))
    esiti = []
    monkeypatch.setattr(configura, "EndModal", esiti.append)
    avvisi = []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **k: avvisi.append(testo))
    configura.campo.SetValue("AIza-nuova")
    configura.conferma()
    assert "Verifica prima" in avvisi[-1] and esiti == []
    configura._verificato("AIza-nuova", ai.modelli("AIza-nuova", lambda chiave: ClienteFinto(elenco=elenco)), None)
    assert configura.modello_scelto() == "gemini-3.8-flash"
    configura.conferma()
    assert esiti == [wx.ID_OK] and (configura.chiave, configura.modello) == ("AIza-nuova", "gemini-3.8-flash")
    configura.Destroy()
    # Con chiave e modello già salvati, Salva li tiene senza verificare.
    salvata = finestre_ai.DialogoConfiguraAI(finestra, "AIza-vecchia", "gemini-helium")
    monkeypatch.setattr(salvata, "EndModal", esiti.append)
    salvata.conferma()
    assert (salvata.chiave, salvata.modello) == (None, "gemini-helium")
    salvata.Destroy()


def test_con_la_libreria_vera_e_la_rete_finta():
    """La libreria di Google vera, con un trasporto finto al posto della rete: le richieste come
    partono davvero, con la chiave nell'intestazione, gli strumenti e la firma dei pensieri."""
    import json

    import httpx2
    from google import genai

    richieste = []
    risposte = [
        {"candidates": [{"content": {"role": "model", "parts": [{"functionCall": {"name": "misura", "args": {"casa": "A1"}, "id": "x1"},
                                                                "thoughtSignature": "c2lnbmF0dXJh"}]}, "finishReason": "STOP"}]},
        {"candidates": [{"content": {"role": "model", "parts": [{"text": "Il VCO suona a 261 Hz."}]}, "finishReason": "STOP"}]},
    ]

    def gestore(richiesta):
        richieste.append((richiesta.method, richiesta.headers.get("x-goog-api-key"), json.loads(richiesta.content) if richiesta.content else None))
        if richiesta.method == "GET":
            return httpx2.Response(200, json={"models": [{"name": "models/gemini-3.8-flash", "displayName": "Gemini 3.8 Flash",
                                                          "supportedGenerationMethods": ["generateContent"]}]})
        return httpx2.Response(200, json=risposte.pop(0))

    def fabbrica(chiave):
        # Dalla 2.0.1 il collegamento lo crea la libreria, come nel programma, e solo il trasporto è
        # finto: così, se il client si butta via troppo presto, la libreria chiude il collegamento e
        # la prova se ne accorge. Un httpx_client dato da noi, invece, non lo chiude mai.
        return genai.Client(api_key=chiave, http_options=types.HttpOptions(client_args={"transport": httpx2.MockTransport(gestore)}))

    assert ai.modelli("AIza-finta", fabbrica) == [("gemini-3.8-flash", "Gemini 3.8 Flash")]
    risposta = ai.Assistente("AIza-finta", "gemini-3.8-flash", fabbrica).chiedi("Che cosa esce da A1?", lambda nome, argomenti: {"letture": ["Sine"]})
    assert risposta == "Il VCO suona a 261 Hz."
    assert [(metodo, chiave) for metodo, chiave, _corpo in richieste] == [("GET", "AIza-finta"), ("POST", "AIza-finta"), ("POST", "AIza-finta")]
    corpo = richieste[2][2]
    assert corpo["systemInstruction"]["parts"][0]["text"] == ai.ISTRUZIONI
    assert len(corpo["tools"][0]["functionDeclarations"]) == len(ai.STRUMENTI)
    assert corpo["contents"][1]["parts"][0]["thoughtSignature"] == "c2lnbmF0dXJh"
    assert corpo["contents"][2]["parts"][0]["functionResponse"] == {"id": "x1", "name": "misura", "response": {"letture": ["Sine"]}}
