"""Prove della mappa degli effetti sonori: preset che esistono, tutti diversi, nessuna onda quadra.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import json
import os

import GBUtils

import suoni

COLLEZIONE = os.path.join(os.path.dirname(os.path.abspath(GBUtils.__file__)), "Acu_Collection.json")


# Quella vera: nelle prove conftest.py la sostituisce, perché non suoni niente.
RIPRODUCI = suoni._riproduci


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


def test_ogni_evento_si_suona():
    """Dalla 1.22.0: ogni evento della mappa ha nel programma chi lo suona, oltre alla sua riga."""
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sorgenti = ""
    for nome in sorted(os.listdir(radice)):
        if nome.endswith(".py"):
            with open(os.path.join(radice, nome), encoding="utf-8") as file:
                sorgenti += file.read()
    muti = [evento for evento in suoni.EVENTI if sorgenti.count(f'"{evento}"') < 2]
    assert muti == []


def test_le_proposte_sono_fuori_dalla_collezione_e_ben_fatte():
    """strumenti/suoni_proposti.json, finché c'è: suoni che aspettano l'ascolto di Gabriele.

    Una proposta è un preset nuovo, fuori dalla collezione, o uno che c'è già, con "dalla_collezione";
    in tutti e due i casi non lo usa ancora SoundClay, e due proposte non hanno lo stesso evento.
    """
    percorso = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "strumenti", "suoni_proposti.json")
    if not os.path.exists(percorso):
        return
    with open(percorso, encoding="utf-8") as file:
        proposte = json.load(file)
    collezione = _collezione()
    assert proposte
    proposti = [dati["evento"] for dati in proposte.values()]
    assert len(proposti) == len(set(proposti))
    for nome, dati in proposte.items():
        assert dati["evento"] not in suoni.EVENTI and nome not in suoni.EVENTI.values(), nome
        assert dati["azione"] and dati["descrizione"], nome
        assert all(evento in suoni.EVENTI or evento in proposti for evento in dati["confronti"]), nome
        if dati.get("dalla_collezione"):
            assert nome in collezione and collezione[nome].get("kind") != 2, nome
            continue
        assert nome not in collezione and dati["score"] and dati["kind"] != 2, nome
        assert all(len(quartina) == 4 for quartina in dati["score"]) and len(dati["adsr"]) == 4, nome


def test_evento_sconosciuto_non_suona():
    assert suoni.suona("non_esiste") is False


def test_firma_di_soundclay_sui_preset():
    collezione = _collezione()
    firmati = {nome for nome, preset in collezione.items() if "soundclay" in preset.get("usato_da", [])}
    assert firmati == set(suoni.EVENTI.values())


def test_il_volume_degli_effetti(monkeypatch):
    """Tutte le note in proporzione, anche le scivolate; al 100% come prima, e a zero niente."""
    import GBUtils
    fatti = []

    class Motore:
        def play(self, preset, sync=False):
            fatti.append(("com'è", preset))
            return True

        def preset(self, _nome):
            return ["c4", 0.1, -1, 0.2, "e4", 0.2, (0, 1), (0.4, 0.8), "p", 0.1, 0, 0.0], 1, [0, 0, 100, 0]

        def __call__(self, score, kind, adsr, sync):
            fatti.append(score)
    monkeypatch.setattr(GBUtils, "Acusticator", Motore())
    monkeypatch.setattr(suoni, "_riproduci", RIPRODUCI)
    try:
        assert suoni.suona("bordo") and fatti.pop() == ("com'è", suoni.EVENTI["bordo"])
        suoni.metti_il_volume(50)
        assert suoni.suona("bordo") and fatti.pop() == ["c4", 0.1, -1, 0.1, "e4", 0.2, (0, 1), (0.2, 0.4), "p", 0.1, 0, 0.0]
        # Sopra il massimo del motore non si va; e se ne può provare uno senza cambiare quello scelto.
        assert suoni.suona("bordo", volume=200) and fatti.pop() == ["c4", 0.1, -1, 0.4, "e4", 0.2, (0, 1), (0.8, 1.0), "p", 0.1, 0, 0.0]
        suoni.metti_il_volume(0)
        assert suoni.suona("bordo") is False and fatti == []
        assert [suoni.volume_valido(v) for v in (None, "60", True, -1, 201, 60, 0)] == [100, 100, 100, 100, 100, 60, 0]
    finally:
        suoni.metti_il_volume(None)


def test_suona_e_della_registrazione(suonati):
    assert suoni.suona("bordo") is True
    assert suonati == ["bordo"]
    assert suoni.della_registrazione({"quanti": 1, "accesa": True}, None) == "registrazione_accesa"
    assert suoni.della_registrazione({"quanti": 2, "accesa": False}, None) == "registrazione_spenta"
    assert suoni.della_registrazione({"quanti": 0, "accesa": True, "problemi": ["senza file"]}, None) == "registrazione_non_riuscita"
    assert suoni.della_registrazione(None, "Rack non risponde") == "registrazione_non_riuscita"
