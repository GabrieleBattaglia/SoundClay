"""Prove del manuale dell'oggetto: l'indirizzo dal plugin.json e l'apertura nel browser.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 2 del piano preso da RackAccess.
"""

import json
import os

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


def test_apri_manuale(monkeypatch):
    aperti = []
    monkeypatch.setattr(manuali, "indirizzo", lambda plugin, modello: "https://esempio/manuale#VCO" if modello == "VCO" else None)
    monkeypatch.setattr(manuali.webbrowser, "open", lambda url: aperti.append(url) or True)
    assert manuali.apri_manuale("Fundamental", "VCO", "VCO") == ("Apro il manuale di VCO nel browser", True)
    assert aperti == ["https://esempio/manuale#VCO"]
    assert manuali.apri_manuale("Fundamental", "VCF", "VCF") == ("VCF non ha un manuale", False)
    monkeypatch.setattr(manuali.webbrowser, "open", lambda url: False)
    assert manuali.apri_manuale("Fundamental", "VCO", "VCO") == ("Non riesco ad aprire il manuale di VCO: https://esempio/manuale#VCO", False)
