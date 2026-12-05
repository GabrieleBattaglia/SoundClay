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


def test_scrittura_sicura_lascia_il_file_di_prima(tmp_path):
    """Rilievo B7: la sola scrittura sicura del programma. Se la scrittura inciampa a metà, il file
    di prima resta com'era e il temporaneo sparisce."""
    import file_json
    percorso = tmp_path / "dati" / "preset.vcv"

    def intero(temporaneo):
        with open(temporaneo, "w", encoding="utf-8") as f:
            f.write("buono")
    file_json.scrivi_sicuro(str(percorso), intero)
    assert percorso.read_text(encoding="utf-8") == "buono"

    def a_meta(temporaneo):
        with open(temporaneo, "w", encoding="utf-8") as f:
            f.write("mezzo")
        raise OSError("disco pieno")
    with pytest.raises(OSError, match="disco pieno"):
        file_json.scrivi_sicuro(str(percorso), a_meta)
    assert percorso.read_text(encoding="utf-8") == "buono"
    assert [p.name for p in percorso.parent.iterdir()] == ["preset.vcv"]
    # Il file JSON passa dalla stessa strada.
    file_json.scrivi(str(tmp_path / "dati" / "nomi.json"), {"nome": "è"})
    assert file_json.leggi(str(tmp_path / "dati" / "nomi.json")) == ({"nome": "è"}, None)


def test_un_nome_solo_per_il_ponte():
    """Rilievo B7: il nome del plugin del ponte e la versione di riserva di Rack hanno una sola fonte."""
    import cache_nomi
    import libreria
    import patch_vcv
    import rack
    assert cache_nomi.PLUGIN_PROPRIO is patch_vcv.PLUGIN_PONTE and libreria.PLUGIN_PROPRIO is patch_vcv.PLUGIN_PONTE
    assert libreria.VERSIONE_RACK is rack.VERSIONE_DI_RISERVA
