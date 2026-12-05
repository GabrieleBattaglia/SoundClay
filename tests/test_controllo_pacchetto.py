"""Prove di controllo_pacchetto: la dist compilata è quella dei sorgenti di adesso? Rilievo M11.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
"""

import os

import pytest

import controllo_pacchetto


def _scrivi(radice, nome, ora):
    percorso = radice / nome
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text("x", encoding="utf-8")
    os.utime(percorso, (ora, ora))


@pytest.fixture
def progetto(tmp_path):
    """Un progetto finto, compilato all'ora 1000 da sorgenti dell'ora 900."""
    for nome in ("soundclay.py", "finestra.py", "manuale.html", "CHANGELOG.md", "examples/01.json",
                 "nvda_addon/manifest.ini", "bridge/dist/SoundClay/plugin.dll", "zip_maker.py"):
        _scrivi(tmp_path, nome, 900)
    _scrivi(tmp_path, "dist/SoundClay/SoundClay.exe", 1000)
    return tmp_path


def test_dist_fresca(progetto):
    assert controllo_pacchetto.piu_nuovi_del_pacchetto(str(progetto)) == []
    assert controllo_pacchetto.avviso_se_vecchio(str(progetto)) is None


def test_dist_piu_vecchia_dei_sorgenti(progetto):
    _scrivi(progetto, "finestra.py", 2000)
    _scrivi(progetto, "bridge/dist/SoundClay/plugin.dll", 3000)
    _scrivi(progetto, "examples/02.json", 1500)
    # Dal più recente; gli script che fanno il pacchetto e la cache di Python non contano.
    _scrivi(progetto, "zip_maker.py", 4000)
    _scrivi(progetto, "nvda_addon/__pycache__/x.pyc", 4000)
    assert controllo_pacchetto.piu_nuovi_del_pacchetto(str(progetto)) == [
        os.path.join("bridge", "dist", "SoundClay", "plugin.dll"), "finestra.py", os.path.join("examples", "02.json")]
    avviso = controllo_pacchetto.avviso_se_vecchio(str(progetto), quanti=2)
    assert "plugin.dll, finestra.py e altri 1" in avviso
    assert "--lo-stesso" in avviso


def test_tolleranza_di_due_secondi(progetto):
    _scrivi(progetto, "finestra.py", 1001.5)
    assert controllo_pacchetto.piu_nuovi_del_pacchetto(str(progetto)) == []


def test_senza_eseguibile(tmp_path):
    with pytest.raises(FileNotFoundError):
        controllo_pacchetto.piu_nuovi_del_pacchetto(str(tmp_path))


@pytest.mark.parametrize("modulo", ["zip_maker", "setup_maker"])
def test_gli_script_si_fermano_sulla_dist_vecchia(modulo, monkeypatch, capsys):
    import importlib
    script = importlib.import_module(modulo)
    monkeypatch.setattr(script.controllo_pacchetto, "avviso_se_vecchio", lambda: "la cartella dist è più vecchia dei sorgenti")
    monkeypatch.setattr(script.sys, "argv", [modulo + ".py"])
    if modulo == "setup_maker":
        monkeypatch.setattr(script, "compilatore", lambda: "ISCC.exe")
        monkeypatch.setattr(script.os.path, "isfile", lambda percorso: True)
    assert script.main() == 1
    assert "non creato: la cartella dist è più vecchia" in capsys.readouterr().out


@pytest.fixture
def ponte(tmp_path):
    """Un ponte finto: sorgenti dell'ora 900, compilato all'ora 1000, versione 2.11.6 dappertutto."""
    import json
    for nome in ("bridge/Makefile", "bridge/src/ponte.cpp", "bridge/src/rete.cpp"):
        _scrivi(tmp_path, nome, 900)
    for nome in ("bridge/plugin.json", "bridge/dist/SoundClay/plugin.json"):
        _scrivi(tmp_path, nome, 900)
        (tmp_path / nome).write_text(json.dumps({"version": "2.11.6"}), encoding="utf-8")
        os.utime(tmp_path / nome, (900, 900))
    _scrivi(tmp_path, "bridge/dist/SoundClay/plugin.dll", 1000)
    return tmp_path


def test_ponte_compilato_dai_sorgenti(ponte):
    assert controllo_pacchetto.avviso_sul_ponte(str(ponte)) is None


def test_ponte_non_compilato(ponte):
    os.remove(ponte / "bridge" / "dist" / "SoundClay" / "plugin.dll")
    assert "manca il ponte compilato" in controllo_pacchetto.avviso_sul_ponte(str(ponte))


def test_ponte_di_un_altra_versione(ponte):
    import json
    (ponte / "bridge" / "plugin.json").write_text(json.dumps({"version": "2.11.7"}), encoding="utf-8")
    os.utime(ponte / "bridge" / "plugin.json", (900, 900))
    avviso = controllo_pacchetto.avviso_sul_ponte(str(ponte))
    assert "2.11.6" in avviso and "2.11.7" in avviso


def test_ponte_piu_vecchio_dei_sorgenti(ponte):
    _scrivi(ponte, "bridge/src/ponte.cpp", 2000)
    avviso = controllo_pacchetto.avviso_sul_ponte(str(ponte))
    assert os.path.join("bridge", "src", "ponte.cpp") in avviso and "rete.cpp" not in avviso


def test_il_ponte_vero_e_quello_dei_sorgenti():
    """Il ponte in bridge/dist, quello che SoundClay usa dai sorgenti, è compilato dai sorgenti di adesso."""
    if not os.path.isfile(os.path.join(controllo_pacchetto.RADICE, "bridge", "dist", "SoundClay", "plugin.dll")):
        pytest.skip("il ponte non è compilato su questa macchina")
    assert controllo_pacchetto.avviso_sul_ponte() is None
