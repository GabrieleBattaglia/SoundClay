"""Prove delle mappature MIDI della 1.15.0: la griglia, i testi, i dati di Rack, la cronologia,
i preset e il dialogo che impara.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import json

import pytest
import wx

import dal_vivo
import griglia as g
import mappature
import nomi_personali
import preset
import storia

CACHE = {"versione_cache": 2, "rack": "VCV Rack 2.6.6", "plugin": {
    "Core": {"versione": "2.6.6", "nome": "Core", "marca": "VCV", "modelli": {
        "MIDI-Map": {"nome": "MIDI-Map", "ingressi": [], "uscite": [], "parametri": []},
    }},
    "Fundamental": {"versione": "2.6.4", "nome": "VCV Free", "marca": "VCV", "modelli": {
        "VCO": {"nome": "VCO", "ingressi": [], "uscite": [], "parametri": [
            {"indice": 0, "nome": "#1", "sul_pannello": False},
            {"indice": 2, "nome": "Frequency", "sul_pannello": True},
            {"indice": 3, "nome": "Fine", "sul_pannello": True}]},
    }},
}}


def _griglia():
    griglia = g.Griglia(4, 2)
    mappa_a, vco, mappa_b = g.Oggetto("Core", "MIDI-Map", "MIDI-Map"), g.Oggetto("Fundamental", "VCO", "VCO"), g.Oggetto("Core", "MIDI-Map", "MIDI-Map")
    griglia.metti(0, 0, mappa_a)
    griglia.metti(1, 0, vco)
    griglia.metti(0, 1, mappa_b)
    return griglia, mappa_a, vco, mappa_b


def test_un_controllo_una_mappatura():
    griglia, mappa_a, vco, mappa_b = _griglia()
    prima, tolta = griglia.mappa(mappa_a, 74, vco, 2)
    assert tolta is None and griglia.mappe == [prima]
    seconda, _tolta = griglia.mappa(mappa_a, 21, vco, 3)
    # Lo stesso parametro nello stesso MIDI-Map: cambia il CC, lo slot resta.
    nuova, tolta = griglia.mappa(mappa_a, 75, vco, 2)
    assert tolta == prima and griglia.mappe == [nuova, seconda]
    # In un altro MIDI-Map: il parametro passa di là, e qui il suo slot se ne va.
    altra, tolta = griglia.mappa(mappa_b, 76, vco, 2)
    assert tolta == nuova and griglia.mappe == [seconda, altra]
    assert griglia.mappe_di(mappa_a) == [seconda] and griglia.mappa_del_controllo(vco, 2) == altra
    # Al posto di uno slot: il parametro prende quello slot, e lascia il suo.
    terza, tolta = griglia.mappa(mappa_a, 10, vco, 2, al_posto=seconda)
    assert tolta == altra and griglia.mappe == [terza]
    assert griglia.smappa(terza) and not griglia.smappa(terza) and griglia.mappe == []


def test_mappature_fuori_dalla_griglia_e_troppe(monkeypatch):
    griglia, mappa_a, vco, _b = _griglia()
    with pytest.raises(ValueError, match="non è nella griglia"):
        griglia.mappa(mappa_a, 1, g.Oggetto("Fundamental", "VCO", "VCO"), 2)
    monkeypatch.setattr(g, "MASSIMO_MAPPE", 2)
    griglia.mappa(mappa_a, 1, vco, 0)
    griglia.mappa(mappa_a, 2, vco, 2)
    with pytest.raises(ValueError, match="il massimo"):
        griglia.mappa(mappa_a, 3, vco, 3)
    # Cambiare il CC di un parametro già mappato non è una mappatura in più.
    griglia.mappa(mappa_a, 4, vco, 2)
    assert [m.cc for m in griglia.mappe] == [1, 4]


def test_togliere_un_oggetto_toglie_le_sue_mappature():
    griglia, mappa_a, vco, mappa_b = _griglia()
    griglia.mappa(mappa_a, 74, vco, 2)
    tenuta, _tolta = griglia.mappa(mappa_b, 21, vco, 3)
    griglia.togli(0, 0)
    assert griglia.mappe == [tenuta]
    griglia.togli(1, 0)
    assert griglia.mappe == []


def test_testi():
    griglia, mappa_a, vco, _b = _griglia()
    nomi = nomi_personali.vuoti()
    mappa, _tolta = griglia.mappa(mappa_a, 74, vco, 2)
    assert mappature.testo_mappa(griglia, CACHE, nomi, mappa) == "CC 74, B1 VCO, Frequency"
    nomi_personali.rinomina(nomi, "Fundamental", "VCO", "parametri", 2, "Altezza")
    assert mappature.testo_mappa(griglia, CACHE, nomi, mappa) == "CC 74, B1 VCO, Altezza"
    assert mappature.nome_parametro(CACHE, nomi, vco, 9) == "parametro 10"
    assert mappature.testo_sul_controllo(mappa) == "CC 74"
    assert mappature.testo_sul_controllo(mappa._replace(cc=None)) == "mappato senza CC"
    assert mappature.testo_cc(-1) == "nessun CC" and mappature.testo_nota(60) == "Do4" and mappature.testo_nota(None) == "nessuna nota"
    # Il parametro nascosto si mappa solo se Gabriele ha scelto di vederlo.
    assert mappature.parametri_del_modello(CACHE, nomi, vco) == [(2, "Altezza"), (3, "Fine")]
    assert [o.modello for o in mappature.mappatori_della_griglia(griglia)] == ["MIDI-Map", "MIDI-Map"]
    assert mappature.mappatori_della_griglia(griglia)[0] is mappa_a


def test_leggere_quello_che_si_scrive():
    assert mappature.leggi_cc("74") == 74 and mappature.leggi_cc(" cc 21 ") == 21 and mappature.leggi_cc("CC0") == 0
    assert mappature.leggi_cc("128") is None and mappature.leggi_cc("-1") is None and mappature.leggi_cc("dieci") is None
    assert mappature.leggi_nota("60") == 60 and mappature.leggi_nota("Do4") == 60 and mappature.leggi_nota("do#4") == 61
    assert mappature.leggi_nota("Mib3") == 51 and mappature.leggi_nota("Re bemolle 4") == 61 and mappature.leggi_nota("C#4") == 61
    assert mappature.leggi_nota("Bb2") == 46 and mappature.leggi_nota("La-1") == 9 and mappature.leggi_nota("Sol9") == 127
    assert mappature.leggi_nota("La9") is None and mappature.leggi_nota("H4") is None and mappature.leggi_nota("128") is None
    assert mappature.testo_da_scrivere("cc", 74) == "74" and mappature.testo_da_scrivere("nota", 61) == "Do#4"
    assert mappature.testo_da_scrivere("cc", -1) == "" and mappature.testo_da_scrivere("nota", None) == ""


def test_valori_delle_celle():
    midi_cc = g.Oggetto("Core", "MIDICCToCVInterface", "MIDI-CC")
    assert mappature.valori_celle(midi_cc) == list(range(1, 17))
    midi_cc.salvato = {"data": {"ccs": list(range(20, 36))}}
    assert mappature.valori_celle(midi_cc)[0] == 20
    midi_cc.opzioni["ccs"] = list(range(40, 56))
    assert mappature.valori_celle(midi_cc)[0] == 40
    assert mappature.valori_celle(midi_cc, {"ccs": list(range(60, 76))})[0] == 60
    # Dati rotti non valgono: si passa alla fonte dopo.
    assert mappature.valori_celle(midi_cc, {"ccs": [1, 2]})[0] == 40
    gate = g.Oggetto("Core", "MIDITriggerToCVInterface", "MIDI-Gate")
    assert mappature.valori_celle(gate)[:4] == [48, 49, 50, 51] and mappature.celle_di(gate).tipo == "nota"
    assert mappature.celle_di(g.Oggetto("Core", "CV-Gate", "CV-Gate")).prese == "ingressi"
    assert mappature.valori_celle(g.Oggetto("Fundamental", "VCO", "VCO")) == []


def test_dati_di_rack():
    griglia, mappa_a, vco, mappa_b = _griglia()
    griglia.mappa(mappa_a, 74, vco, 2)
    griglia.mappa(mappa_b, 21, vco, 3)
    griglia.mappa(mappa_a, None, vco, 0)
    numeri = {vco: 12}
    assert mappature.maps_per_rack(griglia.mappe, mappa_a, numeri.get) == [{"cc": 74, "moduleId": 12, "paramId": 2},
                                                                          {"cc": -1, "moduleId": 12, "paramId": 0}]
    assert mappature.maps_per_rack(griglia.mappe, mappa_a, lambda _o: None) == []
    dati = {"maps": [{"cc": 74, "moduleId": 12, "paramId": 2}, {"cc": -1, "moduleId": 12, "paramId": 0},
                     {"cc": 5, "moduleId": -1, "paramId": -1}, "rotto"], "smooth": True}
    assert mappature.maps_dai_dati(dati) == [(74, 12, 2), (None, 12, 0)]
    assert mappature.maps_dai_dati(None) == []
    modulo = {"id": 3, "data": dati}
    assert mappature.senza_mappe(mappa_a, modulo) == {"id": 3, "data": {"smooth": True}}
    assert modulo["data"] is dati and "maps" in dati
    assert mappature.senza_mappe(vco, modulo) is modulo


class VivoCheRiscrive:
    def __init__(self):
        self.chiamate = []

    def __getattr__(self, nome):
        return lambda *argomenti, **opzioni: self.chiamate.append(nome)


def test_annulla_e_ripeti_le_mappature():
    griglia, mappa_a, vco, _b = _griglia()
    prima = storia.istantanea(griglia)
    mappa, _tolta = griglia.mappa(mappa_a, 74, vco, 2)
    dopo = storia.istantanea(griglia)
    vivo = VivoCheRiscrive()
    assert storia.ripristina(griglia, prima, vivo) == 1
    assert griglia.mappe == [] and vivo.chiamate == ["mappe"]
    storia.ripristina(griglia, dopo, vivo)
    assert griglia.mappe == [mappa] and vivo.chiamate == ["mappe", "mappe"]
    # Rimettere un oggetto tolto rimette le sue mappature: le scrive Rack aggiungendolo.
    tolto = storia.istantanea(griglia)
    griglia.togli(1, 0)
    assert griglia.mappe == []
    vivo.chiamate.clear()
    storia.ripristina(griglia, tolto, vivo)
    assert griglia.mappe == [mappa] and "aggiungi" in vivo.chiamate and "mappe" not in vivo.chiamate


def test_preset_con_le_mappature():
    griglia, mappa_a, vco, mappa_b = _griglia()
    griglia.mappa(mappa_a, 74, vco, 2)
    griglia.mappa(mappa_b, 21, vco, 3)
    # Lo stato salvato di un MIDI-Map porta mappature con gli id di un Rack di allora: non valgono.
    mappa_a.salvato = {"id": 90, "plugin": "Core", "model": "MIDI-Map", "params": [], "data": {"maps": [{"cc": 1, "moduleId": 91, "paramId": 0}]}}
    patch, numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "1.15.0")
    moduli = {m["id"]: m for m in patch["modules"]}
    assert moduli[numeri[mappa_a]]["data"]["maps"] == [{"cc": 74, "moduleId": numeri[vco], "paramId": 2}]
    assert moduli[numeri[mappa_b]]["data"]["maps"] == [{"cc": 21, "moduleId": numeri[vco], "paramId": 3}]
    nuova, mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    assert mancanti == []
    a, v, b = (nuova.oggetto(*casa) for casa in ((0, 0), (1, 0), (0, 1)))
    assert nuova.mappe == [g.Mappa(a, 74, v, 2), g.Mappa(b, 21, v, 3)]
    # Le mappature stanno nella griglia, non nello stato del MIDI-Map.
    assert "maps" not in a.salvato["data"] and "maps" not in a.opzioni
    assert "maps" not in preset.stato_del_modulo(a).get("data", {})


def test_preset_di_rack_con_un_controllo_mappato_due_volte():
    patch = {"version": "2.6.6", "modules": [
        {"id": 1, "plugin": "Core", "model": "MIDI-Map", "pos": [0, 0], "data": {"maps": [{"cc": 7, "moduleId": 3, "paramId": 2}]}},
        {"id": 2, "plugin": "Core", "model": "MIDI-Map", "pos": [10, 0], "data": {"maps": [{"cc": 8, "moduleId": 3, "paramId": 2},
                                                                                          {"cc": 9, "moduleId": 2, "paramId": 0}]}},
        {"id": 3, "plugin": "Fundamental", "model": "VCO", "pos": [20, 0]}], "cables": []}
    nuova, _mancanti = preset.griglia_da_patch(patch, CACHE)
    # Un controllo ha una mappatura sola, la prima; un MIDI-Map non mappa sé stesso.
    assert [(m.cc, m.parametro) for m in nuova.mappe] == [(7, 2)]


class VivoCheAscolta:
    def __init__(self, sentito):
        self.sentito = sentito
        self.accesi = []

    def ascolta(self, acceso=True):
        self.accesi.append(acceso)

    def ascoltato(self, richiamo):
        richiamo(self.sentito, None)


def test_il_dialogo_che_impara(app_wx, monkeypatch):
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    avvisi = []
    dialogo = mappature.DialogoAscolto(None, "Prova", "cc", attuale=74, avvisa=lambda testo, **_o: avvisi.append(testo))
    chiusure = []
    monkeypatch.setattr(dialogo, "EndModal", chiusure.append)
    try:
        assert dialogo.campo.GetValue() == "74"
        assert dialogo.spiegazione().startswith("Rack non è in funzione")
        dialogo.campo.SetValue("200")
        dialogo.conferma()
        assert avvisi == ["Non è un CC da 0 a 127"] and chiusure == []
        dialogo.campo.SetValue("cc 21")
        dialogo.conferma()
        assert dialogo.valore == 21 and chiusure == [wx.ID_OK]
    finally:
        dialogo.Destroy()
    # Con Rack, la prima nota sentita chiude il dialogo; un CC, a chi aspetta una nota, no.
    vivo = VivoCheAscolta({"ascolto": True, "cc": 5, "nota": None})
    dialogo = mappature.DialogoAscolto(None, "Prova", "nota", vivo=vivo)
    chiusure = []
    monkeypatch.setattr(dialogo, "EndModal", chiusure.append)
    try:
        assert dialogo.spiegazione().startswith("Suona una nota")
        dialogo.chiedi()
        assert dialogo.valore is None and chiusure == []
        vivo.sentito = {"ascolto": True, "cc": 5, "nota": 61}
        dialogo.chiedi()
        assert dialogo.valore == 61 and chiusure == [wx.ID_OK]
    finally:
        dialogo.orologio.Stop()
        dialogo.Destroy()
    wx.SafeYield(None, True)


def test_impara_accende_e_spegne_l_ascolto(app_wx, monkeypatch):
    def mostra(dialogo):
        dialogo.valore = 33
        return wx.ID_OK
    monkeypatch.setattr(mappature.DialogoAscolto, "ShowModal", mostra)
    vivo = VivoCheAscolta({})
    assert mappature.impara(None, "Prova", "cc", vivo=vivo) == 33
    assert vivo.accesi == [True, False]
    monkeypatch.setattr(mappature.DialogoAscolto, "ShowModal", lambda _dialogo: wx.ID_CANCEL)
    assert mappature.impara(None, "Prova", "cc", vivo=vivo) is None
    assert vivo.accesi == [True, False, True, False]
    wx.SafeYield(None, True)
