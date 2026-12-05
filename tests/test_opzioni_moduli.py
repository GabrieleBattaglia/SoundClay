"""Prove delle voci del menu dei moduli: il MIDI to CV e il VCV Recorder.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import griglia as g
import opzioni_moduli as om


def test_voci_del_recorder():
    voci = {o["chiave"]: o for o in om.opzioni_del_modello("VCV-Recorder", "Recorder")}
    assert list(voci) == ["path", "format", "depth", "bitRate", "incrementPath"]
    assert voci["path"]["tipo"] == "file"
    assert om.testo_opzione(voci["path"], "C:/Musica/prova.wav") == "C:\\Musica\\prova.wav"
    assert om.testo_opzione(voci["path"], "") == "nessun file"
    assert om.testo_opzione(voci["format"], "flac") == "FLAC (.flac)"
    assert om.testo_opzione(voci["bitRate"], 320000) == "320 kbps"
    assert set(om.ESTENSIONI_DEL_RECORDER) == {valore for _testo, valore in voci["format"]["scelte"]}


def test_opzioni_di_partenza(monkeypatch):
    import percorsi
    monkeypatch.setattr(percorsi, "cartella_documenti", lambda: "D:\\Documenti")
    assert om.opzioni_di_partenza("VCV-Recorder", "Recorder") == {"path": "D:\\Documenti\\My SoundClay Recordings\\Registrazione.wav"}
    assert om.opzioni_di_partenza("Core", "MIDIToCVInterface") == {}
    assert om.e_il_recorder(g.Oggetto("VCV-Recorder", "Recorder", "Recorder"))
    assert not om.e_il_recorder(g.Oggetto("Fundamental", "VCO", "VCO"))


def test_testo_della_registrazione():
    assert om.testo_della_registrazione({"accesa": True, "quanti": 1, "problemi": []}) == "Registrazione avviata"
    assert om.testo_della_registrazione({"accesa": False, "quanti": 2, "problemi": []}) == "Registrazione fermata, 2 Recorder"
    assert om.testo_della_registrazione({"accesa": True, "quanti": 1, "problemi": ["B1: niente"]}) == "Registrazione avviata. Problemi: B1: niente"
    assert om.testo_della_registrazione({"accesa": True, "quanti": 0, "problemi": ["Recorder: senza file"]}) == (
        "La registrazione non è partita: Recorder: senza file")
