"""Prove del menu del modulo come righe del Fronte, con le voci come le dà il ponte 2.13.0.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import griglia as g
import menu_modulo as mm


def _voce(testo, posto, **altro):
    return {"tipo": "voce", "testo": testo, "posto": posto, **altro}


# Il menu di Plateau, di Valley: etichette seguite dalle loro scelte.
PLATEAU = [
    {"tipo": "separatore", "posto": 0},
    {"tipo": "etichetta", "testo": "Panel style", "posto": 1}, _voce("Dark", 2, spuntata=True), _voce("Light", 3),
    {"tipo": "separatore", "posto": 4},
    {"tipo": "etichetta", "testo": "Input Sensitivity", "posto": 9}, _voce("0 dB", 10), _voce("-18 dB", 11),
]

# Parti del menu di Clocked, di Impromptu: un'etichetta seguita da sottomenu e interruttori.
CLOCKED = [
    {"tipo": "etichetta", "testo": "Settings", "posto": 3},
    {"tipo": "sottomenu", "testo": "On Start", "posto": 4, "voci": [_voce("Do internal reset", 0), _voce("Send reset pulse", 1)]},
    _voce("Outputs high on reset when not running", 6, spuntata=True),
    {"tipo": "sottomenu", "testo": "BPM Input when CV mode", "posto": 10,
     "voci": [{"tipo": "cursore", "testo": "Scale", "posto": 0, "valore": "100.0"}]},
    {"tipo": "campo", "testo": "Name", "posto": 11, "valore": ""},
    _voce("Add expander (4HP right side)", 14, disabilitata=True),
]


def test_percorsi():
    voci = mm.con_percorsi(CLOCKED)
    assert voci[1]["percorso"] == [4]
    assert [v["percorso"] for v in voci[1]["voci"]] == [[4, 0], [4, 1]]
    # L'originale resta senza.
    assert "percorso" not in CLOCKED[1]


def test_etichette_che_diventano_scelte():
    righe = mm.righe(PLATEAU)
    assert [mm.testo_riga(r) for r in righe] == ["Panel style: Dark", "Input Sensitivity: nessuna"]
    assert [v["percorso"] for v in righe[0]["voci"]] == [[2], [3]]


def test_sottomenu_voci_cursori_e_campi():
    righe = mm.righe(CLOCKED)
    # Un sottomenu di due voci senza spunta, o con dentro altro, è un sottomenu; l'etichetta
    # Settings non raccoglie niente, e sparisce.
    assert [mm.testo_riga(r) for r in righe] == [
        "On Start, sottomenu", "Outputs high on reset when not running, attiva", "BPM Input when CV mode, sottomenu", "Name: vuoto",
        "Add expander (4HP right side), non disponibile"]
    assert [r["tipo"] for r in righe] == ["sottomenu", "voce", "sottomenu", "campo", "voce"]


def test_scelta_detta_a_destra_e_interruttori():
    voci = [
        {"tipo": "sottomenu", "testo": "Oversampling", "posto": 2, "destra": "x4", "voci": [_voce("x2", 0), _voce("x4", 1, spuntata=True)]},
        {"tipo": "sottomenu", "testo": "Hardware compatibility", "posto": 1,
         "voci": [_voce("Remove DC", 0, spuntata=True), _voce("Limit pulsewidth", 1, spuntata=True)]},
        {"tipo": "cursore", "testo": "Drift", "posto": 5, "valore": "0", "completo": "Drift: 0 %"},
    ]
    righe = mm.righe(voci, esclusi={"Drift"})
    assert [mm.testo_riga(r) for r in righe] == ["Oversampling: x4", "Hardware compatibility, sottomenu"]
    assert mm.riga_della_voce(righe, [2, 1]) is righe[0]
    assert mm.riga_della_voce(righe, [7]) is None


def test_passi_di_una_scelta():
    riga = mm.righe([{"tipo": "sottomenu", "testo": "Oversampling", "posto": 2, "destra": "x4",
                      "voci": [_voce("Off", 0), _voce("x4", 1, spuntata=True), _voce("x8", 2)]}])[0]
    assert mm.passo(riga, True)["testo"] == "x8"
    assert mm.passo(riga, False)["testo"] == "Off"
    assert mm.estremo(riga, True)["testo"] == "x8" and mm.estremo(riga, False)["testo"] == "Off"
    ultima = mm.righe([{"tipo": "sottomenu", "testo": "O", "posto": 2, "voci": [_voce("Off", 0), _voce("x8", 1, spuntata=True)]}])[0]
    assert mm.passo(ultima, True) is None
    nessuna = mm.righe(PLATEAU)[1]
    assert mm.passo(nessuna, True)["testo"] == "0 dB" and mm.passo(nessuna, False)["testo"] == "-18 dB"


def test_righe_del_recorder_senza_doppioni():
    import opzioni_moduli
    # Il menu del Recorder come lo dà il ponte: il file, i formati audio e video, il campionamento.
    voci = [
        {"tipo": "etichetta", "testo": "Output file", "posto": 1}, _voce("Select...", 2), _voce("Append -001, -002, etc.", 3, spuntata=True),
        {"tipo": "separatore", "posto": 4},
        {"tipo": "etichetta", "testo": "Audio formats", "posto": 5}, _voce("WAV (.wav)", 6, spuntata=True), _voce("MP3 (.mp3)", 10),
        {"tipo": "separatore", "posto": 12},
        {"tipo": "etichetta", "testo": "Video formats", "posto": 13}, _voce("MPEG-2 video (.mpg)", 14),
        _voce("FFV1 (lossless) (.avi)", 15),
        {"tipo": "sottomenu", "testo": "Sample rate", "posto": 19, "destra": "44.1 kHz", "voci": [_voce("44.1 kHz", 0, spuntata=True)]},
        {"tipo": "sottomenu", "testo": "Bit depth", "posto": 20, "destra": "16 bit", "voci": [_voce("16 bit", 0, spuntata=True)]},
        {"tipo": "sottomenu", "testo": "Bit rate", "posto": 21, "destra": "128 kbps", "voci": [_voce("128 kbps", 0, spuntata=True)]},
    ]
    esclusi = opzioni_moduli.nomi_nel_menu(opzioni_moduli.RECORDER)
    assert [mm.testo_riga(r) for r in mm.righe(voci, esclusi)] == ["Video formats: nessuna", "Sample rate: 44.1 kHz"]


def test_titolo():
    assert mm.titolo(1) == "Menu del modulo, 1 voce"
    assert mm.titolo(12) == "Menu del modulo, 12 voci"


def test_ricorda_dati_e_parametri():
    oggetto = g.Oggetto("Befaco", "EvenVCO", "EvenVCO")
    prima = {"data": {"oversampling": 4, "midi": {"driver": 1}, "dc": True}, "params": [{"id": 0, "value": 0.5}, {"id": 1, "value": 1.0}]}
    dopo = {"data": {"oversampling": 8, "midi": {"driver": 2}, "dc": True}, "params": [{"id": 0, "value": 0.5}, {"id": 1, "value": 0.0}]}
    assert mm.ricorda(oggetto, prima, dopo) == 2
    assert oggetto.opzioni == {"oversampling": 8}
    assert oggetto.valori == {1: 0.0}
    assert mm.ricorda(oggetto, None, dopo) == 0


def test_ricorda_lascia_le_porte():
    """Le porte audio e MIDI le tiene Oggetto.periferiche: Initialize le cambia nei dati, ma fra
    le opzioni non entrano."""
    oggetto = g.Oggetto("Core", "AudioInterface2", "Audio")
    prima = {"data": {"audio": {"driver": 7}, "dim": False}, "params": []}
    dopo = {"data": {"audio": {"driver": 6}, "dim": True}, "params": []}
    assert mm.ricorda(oggetto, prima, dopo) == 1 and oggetto.opzioni == {"dim": True}
