"""Prove del manuale dell'oggetto: l'indirizzo dal plugin.json e l'apertura nel browser.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 2 del piano preso da RackAccess.
"""

import json
import os

import pytest

import manuali


def _plugin(cartella, slug, dati):
    os.makedirs(cartella / slug, exist_ok=True)
    (cartella / slug / "plugin.json").write_text(json.dumps(dati), encoding="utf-8")


def test_indirizzo_dal_modulo_o_dal_plugin(tmp_path, monkeypatch):
    monkeypatch.setattr(manuali.percorsi, "cartella_plugin", lambda: str(tmp_path))
    _plugin(tmp_path, "Fundamental", {"manualUrl": "https://vcvrack.com/Free#manual", "modules": [
        {"slug": "VCO", "manualUrl": "https://vcvrack.com/Free#VCO"}, {"slug": "VCF"}, {"slug": "LFO", "manualUrl": "  "}]})
    _plugin(tmp_path, "Muto", {"modules": [{"slug": "Niente"}]})
    assert manuali.indirizzo("Fundamental", "VCO") == "https://vcvrack.com/Free#VCO"
    # Come fa Rack: senza il manuale del modulo vale quello del plugin.
    assert manuali.indirizzo("Fundamental", "VCF") == "https://vcvrack.com/Free#manual"
    assert manuali.indirizzo("Fundamental", "LFO") == "https://vcvrack.com/Free#manual"
    assert manuali.indirizzo("Muto", "Niente") is None
    assert manuali.indirizzo("Assente", "X") is None
    (tmp_path / "Muto" / "plugin.json").write_text("{guasto", encoding="utf-8")
    assert manuali.indirizzo("Muto", "Niente") is None


def test_core_accanto_a_rack(tmp_path, monkeypatch):
    (tmp_path / "Core.json").write_text(json.dumps({"modules": [{"slug": "AudioInterface2", "manualUrl": "https://vcvrack.com/manual/Core#Audio"}]}),
                                        encoding="utf-8")
    monkeypatch.setattr(manuali.rack, "RACK_PREDEFINITO", str(tmp_path / "Rack.exe"))
    assert manuali.indirizzo("Core", "AudioInterface2") == "https://vcvrack.com/manual/Core#Audio"


def _installa(tmp_path, monkeypatch, morte=()):
    """Tre plugin, uno col manuale, uno senza e uno senza niente; le pagine morte non rispondono. Dà quelle guardate."""
    monkeypatch.setattr(manuali.percorsi, "cartella_plugin", lambda: str(tmp_path))
    _plugin(tmp_path, "Fundamental", {"manualUrl": "https://vcvrack.com/Free", "pluginUrl": "https://vcvrack.com/", "modules": [{"slug": "VCO", "manualUrl": "https://vcvrack.com/Free#VCO"}]})
    _plugin(tmp_path, "NYSTHI", {"pluginUrl": "https://sito/", "sourceUrl": "https://codice/", "modules": [{"slug": "Hot Tuna"}]})
    _plugin(tmp_path, "Strano", {"manualUrl": "file:///C:/Windows/system32/calc.exe", "modules": [{"slug": "X"}]})
    guardate = []
    monkeypatch.setattr(manuali, "_c_e_ancora", lambda url: guardate.append(url) or url not in morte)
    return guardate


def test_dove_aprire(tmp_path, monkeypatch):
    """Dalla 3.3.2, chiesto da Gabriele: ogni oggetto apre qualcosa, il manuale o la pagina più vicina."""
    libreria = "https://library.vcvrack.com/NYSTHI/Hot%20Tuna"
    guardate = _installa(tmp_path, monkeypatch)
    assert manuali.dove_aprire("Fundamental", "VCO") == ("manuale", "", "https://vcvrack.com/Free#VCO")
    assert manuali.dove_aprire("NYSTHI", "Hot Tuna") == ("senza", "la sua pagina nella libreria di VCV", libreria)
    # Un modulo che non è installato, di una patch presa da fuori, ha la sua pagina lo stesso.
    assert manuali.dove_aprire("Assente", "Y")[2] == "https://library.vcvrack.com/Assente/Y"
    # Quello che uno sviluppatore ha scritto e non è una pagina web non si apre.
    assert manuali.dove_aprire("Strano", "X") == ("senza", "la sua pagina nella libreria di VCV", "https://library.vcvrack.com/Strano/X")
    assert not any(url.startswith("file:") for url in guardate)
    # Un indirizzo morto lascia il posto alla pagina dopo.
    _installa(tmp_path, monkeypatch, {"https://vcvrack.com/Free#VCO"})
    assert manuali.dove_aprire("Fundamental", "VCO") == ("morto", "la sua pagina nella libreria di VCV", "https://library.vcvrack.com/Fundamental/VCO")
    _installa(tmp_path, monkeypatch, {libreria})
    assert manuali.dove_aprire("NYSTHI", "Hot Tuna") == ("senza", "il sito del plugin", "https://sito/")
    # Senza rete non risponde nessuno: si prova col manuale, o con la prima pagina, e il problema lo spiega il browser.
    monkeypatch.setattr(manuali, "_c_e_ancora", lambda url: False)
    assert manuali.dove_aprire("Fundamental", "VCO")[::2] == ("manuale", "https://vcvrack.com/Free#VCO")
    assert manuali.dove_aprire("NYSTHI", "Hot Tuna")[::2] == ("senza", libreria)


def test_i_capitoli_dei_nostri_oggetti(monkeypatch):
    """I moduli di SoundClay aprono il loro capitolo, che nel manuale c'è, senza chiedere niente alla rete."""
    from patch_vcv import MODULI_DI_SOUNDCLAY
    assert set(MODULI_DI_SOUNDCLAY) <= set(manuali.CAPITOLI)
    with open(manuali.percorsi.percorso_risorsa("manuale.html"), encoding="utf-8") as f:
        manuale = f.read()
    aperti = []
    monkeypatch.setattr(manuali, "_apri_un_file", lambda url: aperti.append(url) or True)
    for chi, capitolo in manuali.CAPITOLI.items():
        assert f' id="{capitolo}"' in manuale
        trovato = manuali.dove_aprire(*chi)
        assert manuali.apri_trovato(trovato, "Sottofondo") == ("Apro il capitolo su Sottofondo nel manuale di SoundClay", True)
        assert aperti[-1].startswith("file:///") and aperti[-1].endswith(f"/manuale.html#{capitolo}")
    # Anche fra le pagine di Ctrl+Shift+F1.
    assert manuali.informazioni("SoundClay", "Player")[1][0] == ("Manuale", manuali.indirizzo_del_capitolo("player"))


def test_apri_trovato(monkeypatch):
    aperti = []
    monkeypatch.setattr(manuali.webbrowser, "open", lambda url: aperti.append(url) or True)
    assert manuali.apri_trovato(("manuale", "", "https://a#VCO"), "VCO") == ("Apro il manuale di VCO nel browser", True)
    assert manuali.apri_trovato(("senza", "il sito del plugin", "https://b"), "VCF") == ("VCF non ha un manuale: apro il sito del plugin", True)
    assert manuali.apri_trovato(("morto", "la sua pagina nella libreria di VCV", "https://c"), "neóni") == ("Il manuale di neóni non c'è più: apro la sua pagina nella libreria di VCV", True)
    assert aperti == ["https://a#VCO", "https://b", "https://c"]
    assert manuali.apri_trovato(("niente", "", None), "X") == ("X non ha un manuale, e nemmeno una pagina", False)
    # Se il browser non si trova il nostro manuale si apre dall'inizio, e la voce non promette il capitolo.
    monkeypatch.setattr(manuali, "_apri_un_file", lambda url: manuali.DALL_INIZIO)
    assert manuali.apri_trovato(("capitolo", "", "file:///m#player"), "Player") == ("Apro il manuale di SoundClay dall'inizio: cerca il capitolo su Player", True)
    monkeypatch.setattr(manuali.webbrowser, "open", lambda url: False)
    assert manuali.apri_trovato(("manuale", "", "https://a"), "VCO") == ("Non riesco ad aprire il manuale di VCO: https://a", False)


def test_c_e_ancora(monkeypatch):
    """Solo un no sicuro vale come pagina che non c'è più: un sito lento o scontroso il browser può aprirlo lo stesso."""
    import socket
    import urllib.error
    monkeypatch.undo()
    esiti = {}

    def apri(richiesta, timeout):
        esito = esiti[richiesta.full_url]
        if isinstance(esito, Exception):
            raise esito
        import io
        return io.BytesIO(b"")
    monkeypatch.setattr(manuali.urllib.request, "urlopen", apri)
    for esito, atteso in ((None, True), (404, False), (410, False), (403, True), (503, True), (urllib.error.URLError(socket.gaierror(11001, "non c'è")), False),
                          (urllib.error.URLError(ConnectionResetError()), True), (TimeoutError(), True)):
        esiti["https://prova/%C3%A0%20b"] = urllib.error.HTTPError("", esito, "", None, None) if isinstance(esito, int) else esito
        assert manuali._c_e_ancora("https://prova/à b") is atteso, esito


def test_cerca_risponde_sempre(monkeypatch):
    """Una volta sola, anche se qualcosa va storto o la rete tace: con la linea caduta, trovare il nome di un sito può
    prendersi più di dieci secondi, e intanto Ctrl+F1 sembrerebbe rotto."""
    import queue
    import threading
    risposte, linea = queue.Queue(), threading.Event()
    monkeypatch.setattr(manuali, "_dati_del_plugin", lambda *_a: {})
    indirizzi = {"VCO": "https://a", "Strano": "file:///C:/Windows/system32/calc.exe"}
    libreria = "senza", "la sua pagina nella libreria di VCV"

    def prova(attesi):
        for modello, atteso in attesi:
            manuali.cerca("P", modello, risposte.put)
            assert risposte.get(timeout=5) == atteso
    attesi = (("VCO", ("manuale", "", "https://a")), ("X", (*libreria, "https://library.vcvrack.com/P/X")), ("Strano", (*libreria, "https://library.vcvrack.com/P/Strano")))
    monkeypatch.setattr(manuali, "indirizzo", lambda plugin, modello: indirizzi.get(modello))
    monkeypatch.setattr(manuali, "dove_aprire", lambda *_a: 1 / 0)
    prova(attesi)
    monkeypatch.setattr(manuali, "ATTESA_IN_TUTTO", 0.1)
    monkeypatch.setattr(manuali, "dove_aprire", lambda *_a: linea.wait(10) and ("morto", "", "https://tardi"))
    prova(attesi)
    linea.set()
    monkeypatch.setattr(manuali, "dove_aprire", lambda *_a: 1 / 0)
    monkeypatch.setattr(manuali, "indirizzo", lambda *_a: 1 / 0)
    prova([("VCO", ("niente", "", None))])
    with pytest.raises(queue.Empty):
        risposte.get(timeout=0.3)
