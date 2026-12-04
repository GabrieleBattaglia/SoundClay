"""Prove delle parti di rack.py che non lanciano Rack."""

import pytest

import rack


def test_rack_assente(tmp_path):
    with pytest.raises(rack.RackAssente):
        rack.Rack(str(tmp_path / "utente"), str(tmp_path / "Rack.exe")).avvia(str(tmp_path / "patch.vcv"))
    assert not (tmp_path / "utente").exists()


def test_versione_installata(tmp_path):
    eseguibile = tmp_path / "Rack.exe"
    assert rack.versione_installata(str(eseguibile)) == rack.VERSIONE_DI_RISERVA
    (tmp_path / "CHANGELOG.html").write_text("<h1>Changelog</h1>\n<h3>2.6.7 (2026-03-01)</h3>\n<h3>2.6.6</h3>", encoding="utf-8")
    assert rack.versione_installata(str(eseguibile)) == "2.6.7"
