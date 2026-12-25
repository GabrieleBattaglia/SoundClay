"""Prove della lettura e scrittura delle patch .vcv.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import io
import json
import tarfile

import pytest
from compression import zstd

import patch_vcv


def test_scrive_e_rilegge(tmp_path):
    percorso = str(tmp_path / "prova.vcv")
    patch = patch_vcv.patch_col_ponte("2.6.4", "2.1.0")
    patch["modules"].append({"id": 7, "plugin": "Fundamental", "model": "VCO", "params": [{"id": 0, "value": 0.5}], "pos": [4, 0]})
    patch_vcv.scrivi(percorso, patch)
    assert patch_vcv.leggi(percorso) == patch


def test_legge_le_patch_di_rack_1_in_chiaro(tmp_path):
    percorso = tmp_path / "vecchia.vcv"
    percorso.write_text(json.dumps({"version": "1.1.6", "modules": [], "cables": []}), encoding="utf-8")
    assert patch_vcv.leggi(str(percorso))["version"] == "1.1.6"


def test_riconosce_il_ponte():
    ponte, = patch_vcv.patch_col_ponte("2.6.4", "2.1.0")["modules"]
    assert patch_vcv.e_il_ponte(ponte)
    # Un id che le patch non usano, e che un numero di JSON tiene intero.
    assert ponte["id"] == 9007199254740991
    assert not patch_vcv.e_il_ponte({"plugin": "Fundamental", "model": "VCO"})
    # Dalla 2.14.0 il plugin ha anche la Sorgente app, che resta nelle patch.
    assert not patch_vcv.e_il_ponte({"plugin": patch_vcv.SORGENTE_APP[0], "model": patch_vcv.SORGENTE_APP[1]})


def test_i_file_dei_moduli_vanno_e_tornano(tmp_path):
    """Dalla 2.6.0: i campioni e le wavetable stanno nel .vcv, in ./modules/ID/nome, come in Rack."""
    percorso = str(tmp_path / "prova.vcv")
    patch = {"version": "2.6.6", "modules": [{"id": 7}], "cables": []}
    lungo = "cartella/" + "campione molto lungo " * 6 + "è.wav"
    file = {7: {"wavetable.wav": b"RIFF" + bytes(range(256)) * 20, lungo: b"", "sotto/a.dat": b"1"}, 9007199254740990: {"b.wav": b"2"}}
    patch_vcv.scrivi(percorso, patch, file)
    assert patch_vcv.leggi_tutto(percorso) == (patch, file) and patch_vcv.leggi(percorso) == patch
    with open(percorso, "rb") as f, tarfile.open(fileobj=io.BytesIO(zstd.decompress(f.read()))) as tar:
        nomi = tar.getnames()
    # Le cartelle vengono prima dei loro file, e una volta sola.
    assert nomi[0] == "." and nomi.index("./modules") < nomi.index("./modules/7") < nomi.index("./modules/7/wavetable.wav")
    assert nomi.count("./modules/7") == 1 and nomi[-1] == "./patch.json"


@pytest.mark.parametrize("nome", ["./modules/7/../../fuori.dll", "./modules/7/C:/fuori.dll", "./modules/7//fuori.dll", "./modules/7/a\\b.dll",
                                  "../modules/7/a.wav", "/modules/7/a.wav", "./modules/sette/a.wav", "./modules/7/._a.wav", "./modules/7/nul.wav",
                                  "./modules/7/a.", "./altro/7/a.wav", "./.patch.json.swp", "./modules/a.wav"])
def test_i_nomi_scomodi_si_saltano(tmp_path, nome):
    """Un archivio può venire da chiunque: un nome non deve portare a scrivere fuori dalla cartella."""
    percorso = tmp_path / "prova.vcv"
    tampone = io.BytesIO()
    with tarfile.open(fileobj=tampone, mode="w") as tar:
        for voce, dati in ((nome, b"male"), ("./modules/7/bene.wav", b"bene"), ("./patch.json", b"{}")):
            membro = tarfile.TarInfo(voce)
            membro.size = len(dati)
            tar.addfile(membro, io.BytesIO(dati))
        legame = tarfile.TarInfo("./modules/7/legame.wav")
        legame.type, legame.linkname = tarfile.SYMTYPE, "../../fuori.dll"
        tar.addfile(legame)
    percorso.write_bytes(zstd.compress(tampone.getvalue()))
    assert patch_vcv.leggi_tutto(str(percorso)) == ({}, {7: {"bene.wav": b"bene"}})
