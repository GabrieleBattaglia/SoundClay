"""Prove dei nomi dati con F2."""

import os

import pytest

import nomi_personali as np_


def test_rinomina_e_mostra(tmp_path):
    nomi = np_.vuoti()
    assert np_.rinomina(nomi, "NYSTHI", "Mixer", "ingressi", 2, "  Sinistro  ") is None
    assert np_.nome(nomi, "NYSTHI", "Mixer", "ingressi", 2) == "Sinistro"
    assert np_.nome_da_mostrare(nomi, "NYSTHI", "Mixer", "ingressi", 2, "#3") == "Sinistro"
    assert np_.nome_da_mostrare(nomi, "NYSTHI", "Mixer", "uscite", 0, "#1") == "#1"
    assert np_.rinomina(nomi, "NYSTHI", "Mixer", "ingressi", 2, "Destro") == "Sinistro"
    np_.rinomina(nomi, "NYSTHI", "Mixer", "parametri", 0, "Volume")
    assert np_.conta(nomi) == {"parametri": 1, "ingressi": 1, "uscite": 0}
    percorso = str(tmp_path / "nomi.json")
    np_.salva(percorso, nomi)
    riletti, copia = np_.carica(percorso)
    assert riletti == nomi and copia is None
    np_.rinomina(riletti, "NYSTHI", "Mixer", "ingressi", 2, "")
    np_.rinomina(riletti, "NYSTHI", "Mixer", "parametri", 0, " ")
    assert riletti == np_.vuoti()


def test_tipo_sconosciuto():
    with pytest.raises(ValueError):
        np_.rinomina(np_.vuoti(), "a", "b", "prese", 0, "x")


def test_senza_nome():
    assert np_.senza_nome("#12")
    assert np_.senza_nome("")
    assert not np_.senza_nome("Cutoff #2")


def test_file_guasto_va_da_parte(tmp_path):
    percorso = tmp_path / "nomi.json"
    percorso.write_text("{guasto", encoding="utf-8")
    nomi, copia = np_.carica(str(percorso))
    assert nomi == np_.vuoti()
    assert copia and os.path.basename(copia).startswith("nomi.json.danneggiato-")
    percorso.write_text('{"versione": 99, "plugin": {}}', encoding="utf-8")
    nomi, copia = np_.carica(str(percorso))
    assert nomi == np_.vuoti() and copia
    assert np_.carica(str(tmp_path / "manca.json")) == (np_.vuoti(), None)


def test_prese_degli_audio_in_italiano():
    nomi = np_.vuoti()
    assert np_.nome_presa(nomi, "Core", "AudioInterface2", "ingressi", 0, 'To "device output 1"') == "Canale 1 verso la scheda"
    assert np_.nome_presa(nomi, "Core", "AudioInterface2", "uscite", 1, 'From "device input 2"') == "Canale 2 dalla scheda"
    assert np_.in_italiano('To "Speakers"') == "Verso Speakers"
    assert np_.in_italiano("Sine") == "Sine"
    # Un nome dato con F2 vince sempre.
    np_.rinomina(nomi, "Core", "AudioInterface2", "ingressi", 0, "Sinistro")
    assert np_.nome_presa(nomi, "Core", "AudioInterface2", "ingressi", 0, 'To "device output 1"') == "Sinistro"
