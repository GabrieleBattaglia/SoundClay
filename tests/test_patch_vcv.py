"""Prove della lettura e scrittura delle patch .vcv.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import json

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
