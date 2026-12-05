"""Prove della mappa degli effetti sonori: preset che esistono, tutti diversi, nessuna onda quadra.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import json
import os

import GBUtils

import suoni

COLLEZIONE = os.path.join(os.path.dirname(os.path.abspath(GBUtils.__file__)), "Acu_Collection.json")


def _collezione():
    with open(COLLEZIONE, encoding="utf-8") as file:
        return json.load(file)


def test_preset_che_esistono_senza_onda_quadra():
    collezione = _collezione()
    for evento, preset in suoni.EVENTI.items():
        assert preset in collezione, (evento, preset)
        assert collezione[preset].get("kind", 1) != 2, (evento, preset)


def test_un_preset_per_evento_e_contenuti_diversi():
    collezione = _collezione()
    assert len(set(suoni.EVENTI.values())) == len(suoni.EVENTI)
    contenuti = [json.dumps([collezione[p].get("score"), collezione[p].get("kind", 1)]) for p in suoni.EVENTI.values()]
    assert len(set(contenuti)) == len(contenuti)


def test_azioni_e_coppia_della_registrazione():
    assert set(suoni.AZIONI) == set(suoni.EVENTI) and all(suoni.AZIONI.values())
    assert suoni.EVENTI["registrazione_accesa"] == "spia_che_si_accende"
    assert suoni.EVENTI["registrazione_spenta"] == "spia_che_si_spegne"


def test_evento_sconosciuto_non_suona():
    assert suoni.suona("non_esiste") is False


def test_firma_di_soundclay_sui_preset():
    collezione = _collezione()
    firmati = {nome for nome, preset in collezione.items() if "soundclay" in preset.get("usato_da", [])}
    assert firmati == set(suoni.EVENTI.values())


def test_suona_e_della_registrazione(suonati):
    assert suoni.suona("bordo") is True
    assert suonati == ["bordo"]
    assert suoni.della_registrazione({"quanti": 1, "accesa": True}, None) == "registrazione_accesa"
    assert suoni.della_registrazione({"quanti": 2, "accesa": False}, None) == "registrazione_spenta"
    assert suoni.della_registrazione({"quanti": 0, "accesa": True, "problemi": ["senza file"]}, None) == "registrazione_non_riuscita"
    assert suoni.della_registrazione(None, "Rack non risponde") == "registrazione_non_riuscita"
