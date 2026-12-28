"""Prove dei preset: comporre, scrivere, leggere e rifare la griglia.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import json

import pytest
from compression import zstd

import dal_vivo
import griglia as g
import patch_vcv
import playlist
import preset

CACHE = {"versione_cache": 2, "rack": "VCV Rack 2.6.6", "plugin": {
    "Fundamental": {"versione": "2.6.4", "nome": "VCV Free", "marca": "VCV", "modelli": {
        "VCO": {"nome": "VCO", "ingressi": [{"indice": 0, "nome": "V/Oct"}, {"indice": 1, "nome": ""}],
                "uscite": [{"indice": 0, "nome": "Sine"}]},
        "VCF": {"nome": "VCF", "ingressi": [{"indice": 0, "nome": "Audio"}], "uscite": [{"indice": 0, "nome": "LPF"}]},
    }},
}}


def _griglia():
    griglia = g.Griglia(4, 2)
    vco = g.Oggetto("Fundamental", "VCO", "VCO", ingressi=CACHE["plugin"]["Fundamental"]["modelli"]["VCO"]["ingressi"])
    vcf = g.Oggetto("Fundamental", "VCF", "VCF")
    griglia.metti(0, 1, vco)
    griglia.metti(2, 0, vcf)
    griglia.collega(vco, 0, vcf, 0)
    return griglia, vco, vcf


def test_nome_valido():
    assert preset.nome_valido("  Basso acido. ") == "Basso acido"
    assert preset.nome_valido("") is None
    assert preset.nome_valido("a/b") is None
    assert preset.nome_valido("con") is None
    assert preset.nome_valido("Com1.vcv") is None


def test_componi_senza_rack():
    griglia, vco, vcf = _griglia()
    vco.valori[0] = 0.5
    vcf.salvato = {"id": 40, "plugin": "Fundamental", "model": "VCF", "params": [{"value": 0.2, "id": 0}, {"value": 0.7, "id": 1}],
                   "data": {"modo": 2}, "leftModuleId": 39}
    vcf.valori[1] = 0.9
    patch, numeri, numeri_cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "0.9.0")
    moduli = {m["model"]: m for m in patch["modules"]}
    assert moduli["VCO"]["params"] == [{"value": 0.5, "id": 0}]
    # Lo stato aperto resta, i valori cambiati vincono; i vicini del file vecchio se ne vanno.
    assert moduli["VCF"]["params"] == [{"value": 0.2, "id": 0}, {"value": 0.9, "id": 1}]
    assert moduli["VCF"]["data"] == {"modo": 2} and "leftModuleId" not in moduli["VCF"]
    cavo, = patch["cables"]
    assert (cavo["outputModuleId"], cavo["inputModuleId"]) == (numeri[vco], numeri[vcf])
    assert numeri_cavi[griglia.cavi[0]] == cavo["id"]
    assert patch["soundclay"]["colonne"] == 4 and len(patch["soundclay"]["case"]) == 2
    assert len({m["id"] for m in patch["modules"]} | {cavo["id"]}) == 3


def test_componi_da_rack_toglie_il_ponte():
    griglia, vco, vcf = _griglia()
    vco.id, vcf.id = 5, 6
    griglia.cavi[0].id = 9
    griglia.cavi[0].colore = "#00ff00"
    patch_rack = {"version": "2.6.6", "masterModuleId": 1, "modules": [
        {"id": 1, "plugin": "SoundClay", "model": "Bridge", "pos": [0, 0]},
        {"id": 5, "plugin": "Fundamental", "model": "VCO", "params": [{"value": 1.0, "id": 0}], "pos": [0, 1],
         "leftModuleId": 1, "rightModuleId": 6},
        {"id": 6, "plugin": "Fundamental", "model": "VCF", "params": [], "pos": [13, 2]},
        {"id": 7, "plugin": "Fundamental", "model": "VCF", "params": [], "pos": [30, 2]},
    ], "cables": [{"id": 9, "outputModuleId": 5, "outputId": 0, "inputModuleId": 6, "inputId": 0, "color": "#00ff00"},
                  {"id": 10, "outputModuleId": 5, "outputId": 0, "inputModuleId": 7, "inputId": 0}]}
    patch, numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), patch_rack, "", "0.9.0")
    # Il ponte e quello che la griglia non ha se ne vanno; lo stato di Rack resta intero.
    assert [m["id"] for m in patch["modules"]] == [5, 6]
    assert patch["modules"][0]["params"] == [{"value": 1.0, "id": 0}]
    # Il vicino che era il ponte se ne va; quello che resta nel preset rimane.
    assert "leftModuleId" not in patch["modules"][0] and patch["modules"][0]["rightModuleId"] == 6
    assert patch["cables"] == [patch_rack["cables"][0]]
    assert "masterModuleId" not in patch
    assert numeri == {vco: 5, vcf: 6}
    # La patch di Rack non si tocca.
    assert len(patch_rack["modules"]) == 4


def test_json_commentato_e_due_copie(tmp_path):
    griglia, vco, _vcf = _griglia()
    patch, numeri, numeri_cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "0.9.0")
    testo = preset.testo_json(patch, ["Intestazione."], {numeri[vco]: "A2: VCO."}, {numeri_cavi[griglia.cavi[0]]: "Cavo da A2 a C1."})
    righe = testo.splitlines()
    assert righe[0] == "// Intestazione." and righe[1] == "{"
    assert "\t\t// A2: VCO." in righe and "\t\t// Cavo da A2 a C1." in righe
    assert "\t\"modules\": [" in righe
    preset.scrivi(str(tmp_path / "preset"), "Prova", patch, testo, con_json=True)
    vcv, chiaro = preset.file_del_preset(str(tmp_path / "preset"), "Prova")
    assert patch_vcv.leggi(vcv) == patch
    assert preset.leggi(chiaro) == patch
    assert preset.esiste(str(tmp_path / "preset"), "Prova")
    assert not list((tmp_path / "preset").glob("*.tmp"))
    # Dalla 2.2.0 il .json si scrive solo a richiesta; se c'è già, si tiene allineato.
    import os
    solo = str(tmp_path / "solo")
    preset.scrivi(solo, "Prova", patch, testo)
    vcv, chiaro = preset.file_del_preset(solo, "Prova")
    assert os.path.exists(vcv) and not os.path.exists(chiaro)
    with open(chiaro, "w", encoding="utf-8") as file:
        file.write("vecchio")
    preset.scrivi(solo, "Prova", patch, testo)
    assert preset.leggi(chiaro) == patch
    preset.togli(solo, "Prova")
    assert os.listdir(solo) == []


def test_le_cartelle_dei_preset(tmp_path):
    """Dalla 2.2.0: le tre sottocartelle, e dentro guarda anche più giù, ma non i nomi simili."""
    import os
    preset.prepara(str(tmp_path))
    assert sorted(voce.name for voce in tmp_path.iterdir()) == sorted(preset.SOTTOCARTELLE)
    miei = os.path.join(str(tmp_path), preset.MIEI)
    assert preset.dentro(os.path.join(miei, "Bassi", "Acido.vcv"), miei)
    assert preset.dentro(os.path.join(miei.upper(), "Acido.vcv"), miei)
    assert not preset.dentro(os.path.join(str(tmp_path), preset.SCARICATE, "Acido.vcv"), miei)
    assert not preset.dentro(os.path.join(str(tmp_path), preset.MIEI + " 2", "Acido.vcv"), miei)


def test_griglia_dalle_case_salvate():
    griglia, vco, _vcf = _griglia()
    vco.valori[0] = 0.3
    patch, numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "0.9.0")
    # Ogni parametro su una riga, col suo nome nella riga sopra.
    righe = preset.testo_json(patch, nomi_parametri={numeri[vco]: {0: "Frequenza"}}).splitlines()
    posto = righe.index("\t\t\t\t// Frequenza")
    assert righe[posto + 1] == '\t\t\t\t{"value": 0.3, "id": 0}'
    nuova, mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    assert mancanti == []
    assert (nuova.colonne, nuova.righe) == (4, 2)
    vco2, vcf2 = nuova.oggetto(0, 1), nuova.oggetto(2, 0)
    assert (vco2.modello, vcf2.modello) == ("VCO", "VCF")
    assert vco2.ingressi[0]["nome"] == "V/Oct"
    # Rack non li aveva mai visti: si riaprono come oggetti appena posati, coi valori cambiati.
    assert vco2.salvato is None and vco2.valori == {0: 0.3}
    cavo, = nuova.cavi
    assert (cavo.da, cavo.uscita, cavo.a, cavo.ingresso) == (vco2, 0, vcf2, 0)
    assert cavo.colore == "#000000" and not cavo.a_mano


def test_il_colore_dei_cavi_va_e_torna():
    """Il colore del cavo si scrive nella patch e si rilegge; quello cambiato nella griglia vale
    anche sopra quello che Rack aveva. Dalla 1.23.0 resta solo se scelto a mano: gli altri, e
    quelli dei preset di prima, prendono il colore della regola."""
    griglia, _vco, _vcf = _griglia()
    griglia.cavi[0].colore, griglia.cavi[0].a_mano = "#8b5a2b", True
    patch, _numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "1.7.0")
    assert patch["cables"][0]["color"] == "#8b5a2b"
    assert patch["soundclay"]["cavi_a_mano"] == [patch["cables"][0]["id"]]
    nuova, _mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    assert (nuova.cavi[0].colore, nuova.cavi[0].a_mano) == ("#8b5a2b", True)
    # Un colore scritto in maiuscolo, o con la trasparenza, si legge lo stesso; uno guasto no.
    patch["cables"][0]["color"] = "#3695EFFF"
    assert preset.griglia_da_patch(patch, CACHE)[0].cavi[0].colore == "#3695ef"
    patch["cables"][0]["color"] = "verde"
    rotto = preset.griglia_da_patch(patch, CACHE)[0].cavi[0]
    assert (rotto.colore, rotto.a_mano) == ("#000000", False)
    # Un preset di prima, senza i cavi scelti a mano, si ricolora con la regola.
    del patch["soundclay"]["cavi_a_mano"]
    patch["cables"][0]["color"] = "#3695ef"
    vecchio = preset.griglia_da_patch(patch, CACHE)[0].cavi[0]
    assert (vecchio.colore, vecchio.a_mano) == ("#000000", False)
    # Senza colori scelti a mano, la chiave non si scrive.
    griglia.cavi[0].a_mano = False
    patch, _numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "1.7.0")
    assert "cavi_a_mano" not in patch["soundclay"]


def test_id_presi_con_l_esportazione():
    """Rilievo A3: la patch di Rack si compone con gli id presi dal filo insieme all'esportazione,
    non con quelli che gli oggetti hanno quando la finestra scrive il file: nel frattempo il filo
    può aver svuotato Rack per caricare un altro preset."""
    griglia, vco, vcf = _griglia()
    vco.id, vcf.id = 11, 12
    cavo, = griglia.cavi
    cavo.id = 21
    cavo.colore = "#ffffff"
    patch_rack = {"version": "2.6.6", "modules": [
        {"id": 11, "plugin": "Fundamental", "model": "VCO", "data": {"dentro": 1}, "pos": [0, 0]},
        {"id": 12, "plugin": "Fundamental", "model": "VCF", "data": {"dentro": 2}, "pos": [9, 0]}],
        "cables": [{"id": 21, "outputModuleId": 11, "outputId": 0, "inputModuleId": 12, "inputId": 0, "color": "#ffffff"}]}
    foto = dal_vivo.fotografia(griglia)
    foto["id"], foto["id_cavi"] = {vco: 11, vcf: 12}, {cavo: 21}
    vco.id, vcf.id, cavo.id = None, None, None
    vivi = {}
    patch, numeri, numeri_cavi = preset.componi(foto, patch_rack, "", "1.0.5", vivi)
    assert [m["data"] for m in patch["modules"]] == [{"dentro": 1}, {"dentro": 2}]
    assert (numeri[vco], numeri[vcf], numeri_cavi[cavo]) == (11, 12, 21)
    assert patch["cables"][0]["color"] == "#ffffff"
    assert vivi[vco]["data"] == {"dentro": 1} and not any("nuovo" in casa for casa in patch["soundclay"]["case"])


def test_senza_rack_non_si_perde_lo_stato():
    """Rilievo A4: senza Rack le voci di menu scelte nel Fronte vanno nei dati del modulo, sopra
    quelli dell'ultimo stato conosciuto, e un oggetto mai visto da Rack si riapre come nuovo."""
    griglia = g.Griglia(2, 1)
    tastiera = g.Oggetto("Core", "MIDIToCVInterface", "MIDI to CV", opzioni={"channels": 8, "pwRange": 2.0})
    tastiera.valori = {0: 0.5}
    registratore = g.Oggetto("VCV-Recorder", "Recorder", "Recorder", opzioni={"format": "flac"},
                             salvato={"id": 7, "plugin": "VCV-Recorder", "model": "Recorder", "params": [], "data": {"path": "x.wav", "format": "wav"}})
    griglia.metti(0, 0, tastiera)
    griglia.metti(1, 0, registratore)
    patch, _numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "1.0.5")
    primo, secondo = patch["modules"]
    assert primo["data"] == {"channels": 8, "pwRange": 2.0}
    assert secondo["data"] == {"path": "x.wav", "format": "flac"}
    assert [casa.get("nuovo", False) for casa in patch["soundclay"]["case"]] == [True, False]
    nuova, _mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    tastiera2, registratore2 = nuova.oggetto(0, 0), nuova.oggetto(1, 0)
    assert tastiera2.salvato is None and tastiera2.valori == {0: 0.5} and tastiera2.opzioni == {"channels": 8, "pwRange": 2.0}
    assert registratore2.salvato["data"] == {"path": "x.wav", "format": "flac"} and registratore2.opzioni == {}


def test_griglia_dalle_posizioni_di_rack():
    patch = {"version": "2.6.6", "modules": [
        {"id": 1, "plugin": "SoundClay", "model": "Bridge", "pos": [0, -1]},
        {"id": 11, "plugin": "Fundamental", "model": "VCF", "pos": [40, 0]},
        {"id": 12, "plugin": "Fundamental", "model": "VCO", "pos": [3, 0]},
        {"id": 13, "plugin": "Altro", "model": "Strano", "pos": [0, 2]},
    ], "cables": [{"id": 20, "outputModuleId": 12, "outputId": 0, "inputModuleId": 11, "inputId": 0},
                  {"id": 21, "outputModuleId": 99, "outputId": 0, "inputModuleId": 11, "inputId": 0}]}
    nuova, mancanti = preset.griglia_da_patch(patch, CACHE)
    assert mancanti == ["Altro Strano"]
    # La fila più alta di Rack è la riga più alta; da sinistra, le colonne.
    assert nuova.oggetto(0, 1).modello == "VCO" and nuova.oggetto(1, 1).modello == "VCF"
    assert nuova.oggetto(0, 0).nome == "Strano"
    assert (nuova.colonne, nuova.righe) == (3, 2)
    assert len(nuova.cavi) == 1


def test_esempi():
    """Gli esempi della cartella examples: dalla 2.2.0 solo il .vcv, soli moduli di Fundamental e Core,
    la griglia intera, i MIDI-CV sulla tastiera di SoundClay e nessuna scheda audio scelta. Dalla
    2.14.0 c'è anche la regia di un podcast, e dal riordino di Gabriele, nella 2.15.0, le cinque melodie
    casuali: vogliono altri plugin; dalla 2.21.0 il podcast col Player, e dalla 3.1.0 i tre
    strumenti con le manopole della tastiera virtuale, e dalla 3.3.4 l'accordatore. Il manuale ha un paragrafo per ognuno."""
    import glob
    import os
    import re
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cartella = os.path.join(radice, "examples")
    with open(os.path.join(cartella, "Guida alle melodie casuali.txt"), encoding="utf-8") as f:
        guida = f.read()
    with open(os.path.join(radice, "manuale.html"), encoding="utf-8") as f:
        manuale = f.read()
    vcv = sorted(glob.glob(os.path.join(cartella, "*.vcv")))
    assert len(vcv) == 21
    for numero, percorso in enumerate(vcv, 1):
        nome = os.path.basename(percorso)[:-4]
        assert nome.startswith(f"{numero:02d} ") and f'<h3 id="esempio-{numero}">{nome}</h3>' in manuale
        patch = preset.leggi(percorso)
        # Gabriele ha tolto i .json degli esempi il 21 dicembre 2026.
        assert not os.path.exists(percorso[:-4] + ".json")
        melodia = numero in (8, 10, 12, 14, 16)
        altri = {"SoundClay", "Bogaudio", "VCV-Recorder"} if numero in (15, 17) else {"NYSTHI"} if numero == 21 else set()
        assert melodia or {m["plugin"] for m in patch["modules"]} <= {"Fundamental", "Core"} | altri
        cache = {"plugin": {}}
        for m in patch["modules"]:
            cache["plugin"].setdefault(m["plugin"], {"modelli": {}})["modelli"][m["model"]] = {"nome": m["model"]}
        griglia, mancanti = preset.griglia_da_patch(patch, cache)
        assert not mancanti
        assert griglia.quanti() == len(patch["modules"]) and len(griglia.cavi) == len(patch["cables"])
        for m in patch["modules"]:
            dati = m.get("data") or {}
            if m["model"] == "MIDIToCVInterface":
                assert dati["midi"]["driver"] == 5371
            if m["model"] == "AudioInterface2":
                assert "deviceName" not in dati["audio"]
        # Le melodie: nella loro guida, coi nomi dati agli oggetti e un foglietto Notes.
        assert (f"{nome}.vcv" in guida.split("\n")) == melodia
        if melodia:
            assert all(o.proprio for o in griglia.case.values())
            fogli = [g.testo_del_foglietto(o) for o in griglia.case.values() if (o.plugin, o.modello) == g.NOTES]
            assert len(fogli) == 1 and all(fogli)
    # Le regole di Gabriele per i testi: niente righe vuote e niente righe di segni.
    assert all(riga.strip() and not re.search(r"[=_*-]{3,}", riga) for riga in guida.rstrip("\n").split("\n"))


def test_negli_esempi_nessun_percorso_di_un_computer():
    """Gli esempi vanno a tutti: niente cartelle di chi li ha fatti, come quella delle registrazioni."""
    import glob
    import os
    cartella = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")
    trovati = glob.glob(os.path.join(cartella, "**", "*.vcv"), recursive=True)
    assert len(trovati) > 30
    for percorso in trovati:
        testo = json.dumps(preset.leggi(percorso))
        assert "Users" not in testo and ":\\\\" not in testo, percorso


@pytest.mark.parametrize(("nome", "dati"), [
    ("spazzatura.vcv", b"\x00\x01\x02 non zstd " * 20),
    ("tronco.vcv", zstd.compress(b"x" * 100000)[:40]),
    ("zstd_non_tar.vcv", zstd.compress(b"ciao, non sono un tar " * 50)),
    ("vuoto.vcv", b""),
    ("lista.json", b"[]"),
    ("rotto.json", b'{"modules": ['),
    ("pos_corta.json", json.dumps({"modules": [{"id": 1, "plugin": "A", "model": "B", "pos": [0]}], "cables": []}).encode()),
    ("cavo_non_dizionario.json", json.dumps({"modules": [], "cables": [5]}).encode()),
    ("moduli_non_lista.json", json.dumps({"modules": 7, "cables": []}).encode()),
    ("id_lista.json", json.dumps({"modules": [{"id": [1], "plugin": "A", "model": "B", "pos": [0, 0]}], "cables": []}).encode()),
    ("id_doppi.json", json.dumps({"modules": [{"id": 1, "plugin": "A", "model": "B"}, {"id": 1, "plugin": "A", "model": "B"}]}).encode()),
])
def test_file_guasto_e_sempre_preset_illeggibile(tmp_path, nome, dati):
    """Un file qualunque, guasto in qualunque modo, dà una sola eccezione: chi apre prende quella."""
    percorso = tmp_path / nome
    percorso.write_bytes(dati)
    with pytest.raises(preset.PresetIllegibile):
        preset.apri(str(percorso), CACHE)


def test_file_che_manca_resta_errore_del_disco(tmp_path):
    with pytest.raises(OSError, match="manca"):
        preset.apri(str(tmp_path / "manca.vcv"), CACHE)


def test_modulo_spento_va_e_torna():
    griglia, vco, vcf = _griglia()
    vco.spento = True
    vcf.salvato = {"id": 9, "plugin": "Fundamental", "model": "VCF", "bypass": True}
    patch, _numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "1.11.0")
    moduli = {m["model"]: m for m in patch["modules"]}
    # Come Rack: bypass c'è solo per un modulo spento.
    assert moduli["VCO"]["bypass"] is True and "bypass" not in moduli["VCF"]
    nuova, _mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    assert nuova.oggetto(0, 1).spento and not nuova.oggetto(2, 0).spento


def test_nome_dato_con_f2_va_e_torna():
    """Dalla 1.19.0 il nome dato con F2 viaggia nella patch, con la casa: Rack non lo conosce."""
    griglia, vco, _vcf = _griglia()
    vco.proprio = "Basso"
    patch, numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "1.19.0")
    case = {voce["id"]: voce for voce in patch["soundclay"]["case"]}
    assert case[numeri[vco]]["nome"] == "Basso" and sum("nome" in voce for voce in case.values()) == 1
    assert all("nome" not in modulo for modulo in patch["modules"])
    nuova, _mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    assert nuova.oggetto(0, 1).detto == "Basso, VCO" and nuova.oggetto(2, 0).proprio == ""
    # Gli spazi in più se ne vanno, e un nome che non è testo non vale.
    case[numeri[vco]]["nome"] = "  Basso   acido "
    nuova, _mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    assert nuova.oggetto(0, 1).proprio == "Basso acido"
    case[numeri[vco]]["nome"] = 3
    nuova, _mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    assert nuova.oggetto(0, 1).proprio == ""


def test_stato_del_modulo_per_incollare():
    vco = g.Oggetto("Fundamental", "VCO", "VCO", valori={2: 0.25}, opzioni={"modo": 2}, spento=True,
                    salvato={"id": 7, "plugin": "Fundamental", "model": "VCO", "pos": [3, 0], "params": [{"id": 0, "value": 0.5}],
                             "data": {"modo": 1, "audio": {"driver": 6}, "midi": {"driver": 1}}})
    modulo = preset.stato_del_modulo(vco)
    # Niente id, posizione, bypass e porte: restano quelli dell'oggetto d'arrivo.
    assert modulo == {"plugin": "Fundamental", "model": "VCO", "params": [{"id": 0, "value": 0.5}, {"value": 0.25, "id": 2}],
                      "data": {"modo": 2}}


def test_esempi_di_cosimi():
    """Dalla 1.28.0, issue 8: la cartella del capitolo 4 di Cosimi. Dodici patch, le due copie
    uguali, i moduli del libro, la griglia intera, i MIDI-CV sulla tastiera di SoundClay e
    nessuna scheda audio scelta; il manuale ha un paragrafo per ognuna."""
    import glob
    import os
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cartella = os.path.join(radice, "examples", "Enrico Cosimi, capitolo 4")
    vcv = sorted(glob.glob(os.path.join(cartella, "*.vcv")))
    assert len(vcv) == 12
    with open(os.path.join(radice, "manuale.html"), encoding="utf-8") as f:
        manuale = f.read()
    for percorso in vcv:
        nome = os.path.basename(percorso)[:-4]
        assert nome.startswith("4.1.")
        assert f">{nome.replace('&', '&amp;')}</h3>" in manuale
        patch = preset.leggi(percorso)
        assert not os.path.exists(percorso[:-4] + ".json")
        assert {m["plugin"] for m in patch["modules"]} <= {"Fundamental", "Core", "Befaco", "AudibleInstruments"}
        cache = {"plugin": {}}
        for m in patch["modules"]:
            cache["plugin"].setdefault(m["plugin"], {"modelli": {}})["modelli"][m["model"]] = {"nome": m["model"]}
        griglia, mancanti = preset.griglia_da_patch(patch, cache)
        assert not mancanti
        assert griglia.quanti() == len(patch["modules"]) and len(griglia.cavi) == len(patch["cables"])
        for m in patch["modules"]:
            dati = m.get("data") or {}
            if m["model"] == "MIDIToCVInterface":
                assert dati["midi"]["driver"] == 5371
            if m["model"] == "AudioInterface2":
                assert "deviceName" not in dati["audio"]


def test_la_regia_di_un_podcast():
    """Dalla 2.14.0, issue 15: l'esempio della regia nasce su NVDA e su un'app da scegliere, e il suo Recorder è
    come appena posato, così prende la cartella di chi lo apre e non quella di chi l'ha fatto. Dalla 3.1.2 le app sono
    due, e il sottofondo si abbassa con ognuna delle altre sorgenti; nel monitor c'è solo lui. Dalla 3.3.0 ad abbassarlo
    è il Player stesso."""
    import os
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    patch = preset.leggi(os.path.join(radice, "examples", "15 Regia di un podcast.vcv"))
    griglia, _mancanti = preset.griglia_da_patch(patch, CACHE)
    casa = {o.proprio: o for o in griglia.case.values()}
    assert len(casa) == griglia.quanti() == 12
    assert [casa[nome].salvato["data"]["app"] for nome in ("NVDA", "App 1", "App 2")] == ["nvda.exe", "", ""]
    assert casa["Sottofondo"].salvato["data"]["playlist"] == []
    registratore = griglia.oggetto(4, 1)
    assert registratore.modello == "Recorder" and registratore.salvato is None
    assert registratore.opzioni == {"format": "mp3", "bitRate": 192000, "incrementPath": True}
    assert casa["Microfono"].modello == casa["Monitor"].modello == "AudioInterface2" and not griglia.cavi_in(casa["Microfono"])

    def arrivi(nome):
        return sorted((c.da.proprio, c.uscita, c.ingresso) for c in griglia.cavi_in(casa[nome]))
    # Nel monitor le uscite senza ritardo, dove c'è solo il sottofondo già abbassato: NVDA e le app farebbero eco.
    assert arrivi("Monitor") == [("Sottofondo", 0, 0), ("Sottofondo", 1, 1)]
    # Negli ingressi Voce del Player tutto il banco: lì ci sono le altre quattro sorgenti.
    assert arrivi("Sottofondo") == [("Banco", 0, 7), ("Banco", 1, 8)]
    assert arrivi("Banco") == [("App 1", 0, 8), ("App 1", 1, 11), ("App 2", 0, 17), ("App 2", 1, 20), ("Compressore della voce", 1, 14),
                               ("Toni di NVDA", 0, 2), ("Toni di NVDA", 1, 5)]
    assert arrivi("Toni di NVDA") == [("NVDA", 0, 0), ("NVDA", 1, 1)] and arrivi("Compressore della voce") == [("Microfono", 0, 0)]
    # Nel file tutto: le uscite Ducking hanno le voci e la musica, ritardate insieme.
    assert arrivi("Limitatore") == [("Sottofondo", uscita, uscita - 2) for uscita in playlist.USCITE_DUCKING]
    assert arrivi("File MP3") == [("Limitatore", 0, 2), ("Limitatore", 1, 3)]

    def valori(nome):
        return {p["id"]: p["value"] for p in casa[nome].salvato["params"]}
    # Nel banco, canale per canale: livello, muto e panorama. NVDA e le app sono stereo, il microfono sta al centro.
    banco = valori("Banco")
    assert [banco[3 * n + 2] for n in range(7)] == [-1.0, 1.0, -1.0, 1.0, 0.0, -1.0, 1.0]
    assert all(banco[3 * n] > 0.5 and banco[3 * n + 1] == 0.0 for n in range(7)) and banco[24] > 0.5 and banco[25] == banco[26] == 0.0
    _controlla_il_ducking(valori("Sottofondo"))
    assert valori("Monitor")[0] == 1.0


def _controlla_il_ducking(player):
    """La musica scende davvero, ed è già giù quando la voce comincia: l'attacco sta dentro l'anticipo."""
    acceso, abbassa, soglia, anticipo, attacco, tenuta, rilascio, voci = (player[n] for n in range(10, 18))
    assert acceso == voci == 1.0 and abbassa >= 15 and -60 <= soglia <= -40 and 0 < attacco < anticipo == player[playlist.ANTICIPO] <= 0.5 and tenuta > 0.2 and rilascio >= 1


def test_l_accordatore():
    """Dalla 3.3.4, chiesto da Gabriele: l'esempio 21 è la ricetta del capitolo Costruire un accordatore, nelle stesse case,
    e il suo foglietto dice le stesse frequenze della tabella delle corde."""
    import html
    import os
    import re
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    griglia, _mancanti = preset.griglia_da_patch(preset.leggi(os.path.join(radice, "examples", "21 Accordatore.vcv")), CACHE)
    case = {g.coordinata(*casa): o for casa, o in griglia.case.items()}
    assert {casa: (o.modello, o.proprio) for casa, o in case.items()} == {
        "A1": ("AudioInterface2", "Microfono"), "B1": ("HotTuna", "Riconosce la nota"), "C1": ("VCO", "Nota suonata"), "D1": ("Mixer", "Accordatore"),
        "E1": ("AudioInterface2", "Cuffia"), "B2": ("Quantizer", "Semitono più vicino"), "C2": ("VCO", "Nota giusta"), "E2": ("Notes", "Istruzioni")}
    dove = {id(o): casa for casa, o in case.items()}
    assert {(dove[id(c.da)], c.uscita, dove[id(c.a)], c.ingresso) for c in griglia.cavi} == {
        ("A1", 0, "B1", 0), ("B1", 3, "C1", 0), ("B1", 3, "B2", 0), ("B2", 0, "C2", 0), ("C1", 0, "D1", 0), ("C2", 0, "D1", 1), ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)}

    def valori(casa):
        return {p["id"]: p["value"] for p in case[casa].salvato["params"]}
    # I due VCO sul Do centrale, o le frequenze non sarebbero quelle vere; Level del Mix al 30%, e nessuna trasposizione.
    assert valori("C1")[2] == valori("C2")[2] == valori("B2")[0] == valori("B1")[3] == 0.0 and valori("D1")[0] == pytest.approx(0.3)
    with open(os.path.join(radice, "manuale.html"), encoding="utf-8") as f:
        manuale = f.read()
    ricetta = html.unescape(re.sub("<.*?>", "", manuale[manuale.index('id="accordatore-ricetta"'):manuale.index('id="accordatore-usare"')]))
    for frase in ("portalo in E1", "Audio 2 in A1, per il microfono, un HotTuna TUNER in B1, un VCO in C1 e un Mix in D1", "un Quantizer in B2 e un altro VCO in C2", "Level al 30%", "Uscita 4 dell'HotTuna"):
        assert frase in ricetta, frase
    corde = re.findall(r"Chitarra, .*?</th><td>([\d.]+) Hz", manuale)
    foglietto = g.testo_del_foglietto(case["E2"])
    assert len(corde) == 6 and f"{', '.join(corde[:5])} e {corde[5]} Hz" in foglietto


def test_il_podcast_con_la_musica():
    """Dalla 3.3.0 nel 17 non ci sono più né il compressore della musica né il banco: fa tutto il Player."""
    import os
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    patch = preset.leggi(os.path.join(radice, "examples", "17 Podcast con la musica che si abbassa.vcv"))
    griglia, _mancanti = preset.griglia_da_patch(patch, CACHE)
    casa = {o.proprio: o for o in griglia.case.values()}
    assert set(casa) == {"Sottofondo", "Microfono", "Cuffia", "Compressore della voce", "Limitatore", "File MP3", "Istruzioni"}
    cavi = {(c.da.proprio, c.uscita, c.a.proprio, c.ingresso) for c in griglia.cavi}
    assert cavi == {("Microfono", 0, "Compressore della voce", 0), ("Compressore della voce", 1, "Sottofondo", 7), ("Sottofondo", 0, "Cuffia", 0), ("Sottofondo", 1, "Cuffia", 1),
                    ("Sottofondo", 2, "Limitatore", 0), ("Sottofondo", 3, "Limitatore", 1), ("Limitatore", 0, "File MP3", 2), ("Limitatore", 1, "File MP3", 3)}
    _controlla_il_ducking({p["id"]: p["value"] for p in casa["Sottofondo"].salvato["params"]})


def test_esempi_di_stella():
    """Dalla 2.11.0: la cartella di Stella, con le sue sette patch. La guida e il manuale le nominano tutte,
    la griglia è intera e nessuna scheda audio è scelta."""
    import glob
    import os
    import re
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cartella = os.path.join(radice, "examples", "Esempi Stella")
    vcv = sorted(glob.glob(os.path.join(cartella, "*.vcv")))
    assert len(vcv) == 7 and not glob.glob(os.path.join(cartella, "*.json"))
    with open(os.path.join(cartella, "Guida agli esempi.txt"), encoding="utf-8") as f:
        guida = f.read()
    with open(os.path.join(radice, "manuale.html"), encoding="utf-8") as f:
        manuale = f.read()
    for numero, percorso in enumerate(vcv, 1):
        nome = os.path.basename(percorso)[:-4]
        assert nome.startswith(f"{numero:02d} ") and f"{nome}.vcv" in guida and f"<li>{nome}: " in manuale
        patch = preset.leggi(percorso)
        cache = {"plugin": {}}
        for m in patch["modules"]:
            cache["plugin"].setdefault(m["plugin"], {"modelli": {}})["modelli"][m["model"]] = {"nome": m["model"]}
        griglia, mancanti = preset.griglia_da_patch(patch, cache)
        assert not mancanti and griglia.quanti() == len(patch["modules"]) and len(griglia.cavi) == len(patch["cables"])
        assert all(o.proprio for o in griglia.case.values())
        for m in patch["modules"]:
            dati = m.get("data") or {}
            if m["model"] == "MIDIToCVInterface":
                assert dati["midi"]["driver"] == 5371
            if m["model"] == "AudioInterface2":
                assert "deviceName" not in dati["audio"]
    # Le regole di Gabriele per i testi: niente righe di segni.
    assert not re.search(r"(?m)^[=_*-]{3,}$", guida)


def test_piu_cavi_su_un_ingresso_vanno_e_tornano():
    """Dalla 2.5.0: una patch con più cavi su un ingresso non ne perde nessuno, aperta e risalvata.
    Fino alla 2.4.0 restava solo l'ultimo. Un cavo scritto due volte uguale vale uno."""
    moduli = [{"id": n, "plugin": "Fundamental", "model": modello, "pos": [n * 10, 0], "params": []}
              for n, modello in enumerate(("VCO", "VCO", "VCO", "VCF"), 1)]
    capi = [(1, 0), (2, 0), (3, 0), (3, 1)]
    cavi = [{"id": 10 + n, "outputModuleId": da, "outputId": uscita, "inputModuleId": 4, "inputId": 0, "color": "#f3374b"}
            for n, (da, uscita) in enumerate(capi)]
    patch = {"version": "2.6.6", "modules": moduli, "cables": [*cavi, {**cavi[0], "id": 99}]}
    griglia, mancanti = preset.griglia_da_patch(patch, CACHE)
    vcf = next(o for o in griglia.case.values() if o.modello == "VCF")
    assert not mancanti and len(griglia.cavi) == len(griglia.cavi_nell_ingresso(vcf, 0)) == 4
    # La regola dei colori, dalla 2.10.1, conta anche i cavi dell'ingresso: quattro, verdi.
    assert {c.colore for c in griglia.cavi} == {"#00b56e"}
    salvata, numeri, _numeri_cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "2.5.0")
    assert len(salvata["cables"]) == 4 and {c["inputModuleId"] for c in salvata["cables"]} == {numeri[vcf]}
    riaperta, _mancanti = preset.griglia_da_patch(salvata, CACHE)
    assert riaperta.impronta() == griglia.impronta()


def test_gli_id_dei_moduli_vanno_e_tornano():
    """Dalla 2.5.1: ogni oggetto tiene l'id della patch, e anche senza Rack si salva con quello:
    un modulo come PatchMaster nomina gli altri per id."""
    patch = {"version": "2.6.6", "modules": [
        {"id": 77, "plugin": "MindMeldModular", "model": "PatchMaster", "pos": [0, 0], "params": [], "data": {"maps": [{"moduleId": 8000, "paramId": 0}]}},
        {"id": 8000, "plugin": "Fundamental", "model": "VCO", "pos": [20, 0], "params": []}], "cables": []}
    griglia, _mancanti = preset.griglia_da_patch(patch, CACHE)
    assert sorted(o.numero for o in griglia.case.values()) == [77, 8000]
    # Un oggetto posato dopo, che Rack non ha visto, prende un numero libero.
    griglia.allarga(g.SU)
    nuovo = g.Oggetto("Fundamental", "VCF", "VCF")
    griglia.metti(0, griglia.righe - 1, nuovo)
    salvata, numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "2.5.1")
    assert sorted(m["id"] for m in salvata["modules"]) == [77, 8000, 8001] and numeri[nuovo] == 8001
    master = next(m for m in salvata["modules"] if m["id"] == 77)
    assert master["data"]["maps"][0]["moduleId"] == 8000
    # Con Rack, un modulo che lì non c'è, di un plugin mancante, tiene il suo; se è preso, ne ha uno nuovo.
    vco = next(o for o in griglia.case.values() if o.modello == "VCO")
    vco.id = 77
    patch_rack = {"version": "2.6.6", "modules": [{"id": 77, "plugin": "Fundamental", "model": "VCO", "pos": [0, 0], "params": []}], "cables": []}
    salvata, numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), patch_rack, "2.6.6", "2.5.1")
    assert numeri[vco] == 77 and len({m["id"] for m in salvata["modules"]}) == 3


def test_i_file_dei_moduli_nel_preset(tmp_path):
    """Dalla 2.6.0: i file della patch arrivano agli oggetti e si risalvano, quelli di Rack se ci sono,
    altrimenti quelli dell'apertura; un .json li prende dal .vcv che gli sta accanto."""
    patch = {"version": "2.6.6", "modules": [
        {"id": 7, "plugin": "Fundamental", "model": "VCO", "pos": [0, 0], "params": []},
        {"id": 8, "plugin": "Assente", "model": "Campionatore", "pos": [20, 0], "params": []}], "cables": []}
    percorso = str(tmp_path / "Prova.vcv")
    patch_vcv.scrivi(percorso, patch, {7: {"wavetable.wav": b"onda"}, 8: {"a.wav": b"colpo"}, 99: {"orfano.wav": b"x"}})
    griglia, _mancanti = preset.apri(percorso, CACHE)
    vco, campionatore = (next(o for o in griglia.case.values() if o.modello == m) for m in ("VCO", "Campionatore"))
    assert vco.file == {"wavetable.wav": b"onda"} and campionatore.file == {"a.wav": b"colpo"}
    assert vco.gemello().file == vco.file and vco.gemello().file is not vco.file
    # Con Rack, il VCO ha caricato un'altra onda; il campionatore, di un plugin mancante, lì non c'è.
    foto = dal_vivo.fotografia(griglia)
    foto["file"] = {vco: {"wavetable.wav": b"altra"}}
    import nomi_personali
    preset.salva(str(tmp_path), "Salvato", foto, None, CACHE, nomi_personali.vuoti(), "2.6.0", con_json=True)
    vcv, chiaro = preset.file_del_preset(str(tmp_path), "Salvato")
    assert patch_vcv.leggi_tutto(vcv)[1] == {7: {"wavetable.wav": b"altra"}, 8: {"a.wav": b"colpo"}}
    dal_json, _mancanti = preset.apri(chiaro, CACHE)
    assert {o.modello: o.file for o in dal_json.case.values()} == {"VCO": {"wavetable.wav": b"altra"}, "Campionatore": {"a.wav": b"colpo"}}
    # Senza il .vcv accanto, il .json si apre lo stesso.
    import os
    os.remove(vcv)
    assert all(o.file == {} for o in preset.apri(chiaro, CACHE)[0].case.values())


def test_un_modulo_mancante_tiene_la_sua_misura():
    """Dalla 2.6.1: Rack non crea il modulo di un plugin mancante, e non dice quanto è largo; vale la
    distanza da quello alla sua destra, così risalvando i due non si sovrappongono."""
    patch = {"version": "2.6.6", "modules": [
        {"id": 7, "plugin": "Assente", "model": "Largo", "pos": [10, 0], "params": []},
        {"id": 8, "plugin": "Fundamental", "model": "VCO", "pos": [38, 0], "params": []},
        {"id": 9, "plugin": "Assente", "model": "Lontano", "pos": [0, 1], "params": []},
        {"id": 10, "plugin": "Assente", "model": "Ultimo", "pos": [500, 1], "params": []}], "cables": []}
    griglia, _mancanti = preset.griglia_da_patch(patch, CACHE)
    assert {o.modello: o.larghezza for o in griglia.case.values()} == {"Largo": 28, "VCO": 0, "Lontano": preset.MASSIMA_LARGHEZZA_IGNOTA, "Ultimo": 0}
    salvata, _numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "2.6.1")
    posti = {m["model"]: m["pos"][0] for m in salvata["modules"]}
    assert posti["VCO"] - posti["Largo"] == 28


def test_la_scheda_delle_patch_fatte_altrove():
    """Dalla 2.6.2: una patch di Rack perde la scheda del suo autore, coi canali spostati, e tiene il
    resto dei dati; un preset di SoundClay tiene la sua."""
    porta = {"driver": 7, "deviceName": "ReaRoute ASIO (x64)", "sampleRate": 48000.0, "blockSize": 256, "inputOffset": 125, "outputOffset": -1419380544}
    patch = {"version": "2.6.6", "modules": [
        {"id": 1, "plugin": "Core", "model": "AudioInterface2", "pos": [0, 0], "params": [], "data": {"audio": dict(porta), "dcFilter": True}},
        {"id": 2, "plugin": "Core", "model": "AudioInterface", "pos": [10, 0], "params": [], "data": {"audio": dict(porta)}},
        {"id": 3, "plugin": "Altro", "model": "AudioInterface2", "pos": [20, 0], "params": [], "data": {"audio": dict(porta)}},
        {"id": 4, "plugin": "Core", "model": "AudioInterface16", "pos": [30, 0], "params": []}], "cables": []}
    originale = json.loads(json.dumps(patch))
    griglia, _mancanti = preset.griglia_da_patch(patch, CACHE)
    dati = {o.numero: (o.salvato or {}).get("data") for o in griglia.case.values()}
    assert dati == {1: {"dcFilter": True}, 2: {}, 3: {"audio": porta}, 4: None}
    # La patch letta non si tocca.
    assert patch == originale
    # Salvata da SoundClay, con la scheda che le ha dato Rack, la tiene.
    salvata, _numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "2.6.2")
    mia = {**porta, "driver": 6, "deviceName": "Cuffie", "inputOffset": 0, "outputOffset": 0}
    next(m for m in salvata["modules"] if m["id"] == 1)["data"]["audio"] = mia
    riaperta, _mancanti = preset.griglia_da_patch(salvata, CACHE)
    assert next(o for o in riaperta.case.values() if o.numero == 1).salvato["data"]["audio"] == mia
