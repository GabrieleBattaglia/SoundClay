"""Prove delle mappature MIDI della 1.15.0: la griglia, i testi, i dati di Rack, la cronologia,
i preset e il dialogo che impara. Dalla 1.16.0 anche i mappatori di stoermelder.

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
    "Stoermelder-P1": {"versione": "2.1.0", "nome": "PackOne", "marca": "stoermelder", "modelli": {
        "MidiCat": {"nome": "MIDI-CAT", "ingressi": [], "uscite": [], "parametri": []},
        "CVMap": {"nome": "CV-MAP", "ingressi": [], "uscite": [], "parametri": []},
        "CVPam": {"nome": "CV-PAM", "ingressi": [], "uscite": [], "parametri": []},
        "CVMapMicro": {"nome": "µMAP", "ingressi": [], "uscite": [], "parametri": []},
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
    assert mappature.maps_dai_dati(dati) == [(12, 2, {"cc": 74}), (12, 0, {"cc": None})]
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


# Dalla 1.16.0, i mappatori di stoermelder


def _stoermelder():
    griglia = g.Griglia(4, 2)
    cat = g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT")
    cv_map = g.Oggetto("Stoermelder-P1", "CVMap", "CV-MAP")
    cv_pam = g.Oggetto("Stoermelder-P1", "CVPam", "CV-PAM")
    micro = g.Oggetto("Stoermelder-P1", "CVMapMicro", "µMAP")
    vco = g.Oggetto("Fundamental", "VCO", "VCO")
    for casa, oggetto in zip(((0, 0), (1, 0), (2, 0), (3, 0), (0, 1)), (cat, cv_map, cv_pam, micro, vco), strict=True):
        griglia.metti(*casa, oggetto)
    return griglia, cat, cv_map, cv_pam, micro, vco


def test_i_tipi_dei_mappatori():
    _griglia_s, cat, cv_map, cv_pam, micro, vco = _stoermelder()
    assert [mappature.tipo_di(o).nome for o in (cat, cv_map, cv_pam, micro)] == ["MIDI-CAT", "CV-MAP", "CV-PAM", "µMAP"]
    assert [mappature.massimo(o) for o in (cat, cv_map, cv_pam, micro)] == [128, 32, 32, 1]
    assert mappature.e_mappatore(g.Oggetto("Stoermelder-P1", "MidiCatXl", "MIDI-CAT XL")) and not mappature.e_mappatore(vco)
    assert mappature.tipo_di(vco) is None and mappature.massimo(vco) == 128
    assert [mappature.tipo_di(o).intero for o in (cat, cv_map, cv_pam, micro)] == [True, True, False, False]


def test_testi_dei_mappatori_di_stoermelder():
    griglia, cat, cv_map, cv_pam, micro, vco = _stoermelder()
    nomi = nomi_personali.vuoti()
    nota, _tolta = griglia.mappa(cat, None, vco, 2, nota=60)
    assert mappature.testo_sul_controllo(nota) == "nota Do4"
    assert mappature.testo_mappa(griglia, CACHE, nomi, nota) == "nota Do4, A2 VCO, Frequency"
    assert mappature.testo_ingresso(nota._replace(cc=7)) == "CC 7 e nota Do4"
    assert mappature.testo_sul_controllo(nota._replace(nota=None)) == "mappato senza CC né nota"
    assert mappature.testo_ingresso(nota._replace(nota=None)) == "nessun CC né nota"
    etichettata = mappature.con_impostazioni(nota, label="Altezza")
    assert mappature.testo_mappa(griglia, CACHE, nomi, etichettata) == "nota Do4, A2 VCO, Frequency, etichetta Altezza"
    ingresso, _tolta = griglia.mappa(cv_map, None, vco, 3, canale=18)
    assert mappature.testo_sul_controllo(ingresso) == "CV-MAP ingresso 2 canale 3"
    assert mappature.testo_mappa(griglia, CACHE, nomi, ingresso) == "ingresso 2 canale 3, A2 VCO, Fine"
    uscita, _tolta = griglia.mappa(cv_pam, None, vco, 2, canale=0)
    assert mappature.testo_sul_controllo(uscita) == "verso CV-PAM uscita 1 canale 1"
    # Un parametro ha una mappatura sola: la nota di MIDI-CAT se n'è andata.
    assert griglia.mappa_del_controllo(vco, 2) == uscita and nota not in griglia.mappe
    solo, _tolta = griglia.mappa(micro, None, vco, 0)
    assert mappature.testo_sul_controllo(solo) == "µMAP" and mappature.testo_mappa(griglia, CACHE, nomi, solo) == "A2 VCO, #1"


def test_impostazioni_degli_slot():
    griglia, cat, cv_map, _pam, _micro, vco = _stoermelder()
    mappa, _tolta = griglia.mappa(cat, 7, vco, 2)
    assert mappature.impostazioni(mappa)["ccMode"] == 0 and mappature.impostazioni(mappa)["max"] == 1.0
    cambiata = mappature.con_impostazioni(mappa, ccMode=3, slew=0.5)
    assert cambiata.impostazioni == (("ccMode", 3), ("slew", 0.5))
    # Tornare ai valori di partenza li toglie: due mappature uguali sono uguali.
    assert mappature.con_impostazioni(cambiata, ccMode=0, slew=0.0) == mappa
    # Le chiavi che lo slot non ha, e i valori che non sono semplici, restano fuori.
    assert mappature.normali(mappature.tipo_di(cat), {"cc": 7, "label": "Su", "min": [1]}) == (("label", "Su"),)
    assert mappature.normali(None, {"min": 0.5}) == ()
    assert [c[0] for c in mappature.cursori(cat)] == ["slew", "min", "max", "curve"]
    assert [c[0] for c in mappature.cursori(cv_map)] == ["slew", "min", "max"]
    assert mappature.cursori(g.Oggetto("Core", "MIDI-Map", "MIDI-Map")) == [] and mappature.cursori(vco) == []
    assert len(mappature.intervalli(cat)) == 4 and len(mappature.intervalli(cv_map)) == 2


def test_cursori_scritti_e_letti():
    assert mappature.testo_cursore(0.5, True) == "50%" and mappature.testo_cursore(1 / 3, True) == "33.3%"
    assert mappature.testo_cursore(0.0, True) == "0%" and mappature.testo_cursore(-1.0, True) == "-100%"
    assert mappature.testo_cursore(-0.0001, True) == "0%" and mappature.testo_cursore(0.25, False) == "0.25"
    assert mappature.leggi_cursore("50", -1, 2, True) == 0.5 and mappature.leggi_cursore(" 200 % ", -1, 2, True) == 2.0
    assert mappature.leggi_cursore("0,5", 0, 5, False) == 0.5 and mappature.leggi_cursore("6", 0, 5, False) is None
    assert mappature.leggi_cursore("100/4%", -1, 2, True) == 0.25 and mappature.leggi_cursore("1/0", 0, 5, False) is None
    assert mappature.leggi_cursore("tanto", 0, 5, False) is None and mappature.leggi_cursore("-101", -1, 2, True) is None


def test_canali_liberi_e_ordine_di_cv_pam():
    griglia, _cat, cv_map, cv_pam, _micro, vco = _stoermelder()
    assert mappature.canale_libero(griglia, cv_map) == 0
    prima, _tolta = griglia.mappa(cv_map, None, vco, 2, canale=0)
    griglia.mappa(cv_map, None, vco, 3, canale=2)
    assert mappature.canale_libero(griglia, cv_map) == 1 and mappature.canale_libero(griglia, cv_map, tranne=prima) == 0
    alta, _tolta = griglia.mappa(cv_pam, None, vco, 0, canale=5)
    bassa, _tolta = griglia.mappa(cv_pam, None, vco, 1, canale=1)
    assert mappature.mappe_del_mappatore(griglia, cv_pam) == [bassa, alta]
    assert griglia.mappe_di(cv_pam) == [alta, bassa]
    assert mappature.canale_libero(griglia, g.Oggetto("Fundamental", "VCO", "VCO")) is None


def test_un_solo_slot_e_troppi():
    griglia, _cat, _map, _pam, micro, vco = _stoermelder()
    griglia.mappa(micro, None, vco, 2, massimo=1)
    with pytest.raises(ValueError, match="1 mappature, il massimo"):
        griglia.mappa(micro, None, vco, 3, massimo=1)


def test_dati_di_rack_di_stoermelder():
    griglia, cat, cv_map, cv_pam, micro, vco = _stoermelder()
    griglia.mappa(cat, None, vco, 2, nota=60, impostazioni=(("ccMode", 3), ("label", "Su")))
    griglia.mappa(cv_map, None, vco, 3, canale=17, impostazioni=(("slew", 0.5),))
    griglia.mappa(cv_pam, None, vco, 0, canale=2)
    griglia.mappa(micro, None, vco, 1)
    numeri = {vco: 12}
    maps = mappature.maps_per_rack(griglia.mappe, cat, numeri.get)
    assert maps == [{**dict(mappature.PARTENZA_MIDI_CAT), "ccMode": 3, "label": "Su", "cc": -1, "note": 60, "moduleId": 12, "paramId": 2}]
    # Dal vivo MIDI-CAT riceve anche gli slot vuoti, che svuotano quelli che non ci sono più.
    pieni = mappature.maps_per_rack(griglia.mappe, cat, numeri.get, riempi=True)
    assert len(pieni) == 128 and pieni[0] == maps[0] and pieni[1:] == [{}] * 127
    assert mappature.maps_per_rack(griglia.mappe, cv_map, numeri.get, riempi=True) == [
        {"slew": 0.5, "min": 0.0, "max": 1.0, "input": 17, "moduleId": 12, "paramId": 3}]
    assert mappature.maps_per_rack(griglia.mappe, cv_pam, numeri.get) == [{}, {}, {"moduleId": 12, "paramId": 0}]
    assert mappature.maps_per_rack(griglia.mappe, micro, numeri.get) == [{"moduleId": 12, "paramId": 1}]
    assert mappature.maps_per_rack([], cat, numeri.get, riempi=True) == [{}] * 128
    assert mappature.maps_per_rack([], cv_map, numeri.get, riempi=True) == []
    # E all'indietro, come da una patch di Rack: le impostazioni tornano, il canale di CV-PAM è il posto.
    assert mappature.maps_dai_dati({"maps": maps}, cat) == [(12, 2, {"cc": None, "nota": 60, "impostazioni": (("ccMode", 3), ("label", "Su"))})]
    assert mappature.maps_dai_dati({"maps": [{}, {"moduleId": 12, "paramId": 0}]}, cv_pam) == [(12, 0, {"cc": None, "canale": 1})]
    assert mappature.maps_dai_dati({"maps": [{"moduleId": 12, "paramId": 3, "slew": 0.5}]}, cv_map) == [
        (12, 3, {"cc": None, "canale": 0, "impostazioni": (("slew", 0.5),)})]
    assert mappature.maps_dai_dati({"maps": [{"moduleId": 12, "paramId": 3}, {"moduleId": 12, "paramId": 4}]}, micro) == [
        (12, 3, {"cc": None})]


def test_preset_coi_mappatori_di_stoermelder():
    griglia, cat, cv_map, cv_pam, micro, vco = _stoermelder()
    griglia.mappa(cat, 7, vco, 2, impostazioni=(("noteMode", 2),))
    griglia.mappa(cv_map, None, vco, 3, canale=4)
    griglia.mappa(cv_pam, None, vco, 0, canale=3)
    griglia.mappa(micro, None, vco, 1)
    patch, numeri, _cavi = preset.componi(dal_vivo.fotografia(griglia), None, "2.6.6", "1.16.0")
    moduli = {m["id"]: m for m in patch["modules"]}
    # Nel file niente slot vuoti in fondo: un modulo che nasce li ha già vuoti.
    assert len(moduli[numeri[cat]]["data"]["maps"]) == 1
    nuova, mancanti = preset.griglia_da_patch(json.loads(json.dumps(patch)), CACHE)
    assert mancanti == []
    c, m, p, u, v = (nuova.oggetto(*casa) for casa in ((0, 0), (1, 0), (2, 0), (3, 0), (0, 1)))
    assert nuova.mappe == [g.Mappa(c, 7, v, 2, impostazioni=(("noteMode", 2),)), g.Mappa(m, None, v, 3, canale=4),
                           g.Mappa(p, None, v, 0, canale=3), g.Mappa(u, None, v, 1)]


def test_leggere_il_cc_o_la_nota():
    assert mappature.leggi_valore("cc_o_nota", "74") == ("cc", 74) and mappature.leggi_valore("cc_o_nota", "cc 7") == ("cc", 7)
    assert mappature.leggi_valore("cc_o_nota", "Do4") == ("nota", 60) and mappature.leggi_valore("cc_o_nota", "C#4") == ("nota", 61)
    assert mappature.leggi_valore("cc_o_nota", "200") is None and mappature.leggi_valore("cc_o_nota", "H4") is None
    assert mappature.testo_da_scrivere("cc_o_nota", ("nota", 60)) == "Do4" and mappature.testo_da_scrivere("cc_o_nota", ("cc", 7)) == "7"
    assert mappature.testo_da_scrivere("cc_o_nota", None) == ""


def test_il_dialogo_impara_il_cc_o_la_nota(app_wx, monkeypatch):
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    avvisi = []
    dialogo = mappature.DialogoAscolto(None, "Prova", "cc_o_nota", attuale=("nota", 62), avvisa=lambda testo, **_o: avvisi.append(testo))
    chiusure = []
    monkeypatch.setattr(dialogo, "EndModal", chiusure.append)
    try:
        assert dialogo.campo.GetValue() == "Re4" and dialogo.spiegazione().startswith("Rack non è in funzione: scrivi il CC")
        dialogo.campo.SetValue("Zeta")
        dialogo.conferma()
        assert avvisi == ["Non è un CC né una nota: scrivi un CC come 74, o una nota come Do4"] and chiusure == []
        dialogo.campo.SetValue("Mi4")
        dialogo.conferma()
        assert dialogo.valore == ("nota", 64) and chiusure == [wx.ID_OK]
    finally:
        dialogo.Destroy()
    # Con Rack vale il primo che arriva, CC o nota.
    vivo = VivoCheAscolta({"ascolto": True, "cc": None, "nota": 61})
    dialogo = mappature.DialogoAscolto(None, "Prova", "cc_o_nota", vivo=vivo)
    chiusure = []
    monkeypatch.setattr(dialogo, "EndModal", chiusure.append)
    try:
        assert dialogo.spiegazione().startswith("Muovi una manopola di un apparecchio MIDI o suona una nota")
        dialogo.chiedi()
        assert dialogo.valore == ("nota", 61) and chiusure == [wx.ID_OK]
    finally:
        dialogo.orologio.Stop()
        dialogo.Destroy()
    wx.SafeYield(None, True)


def test_il_dialogo_dice_se_non_sente_nessuno(app_wx, senza_avvisi):
    """Dalla 2.17.0, issue 20: senza apparecchi collegati, o tutti occupati, lo dice subito."""
    from types import SimpleNamespace
    for apparecchi, sordo in ((None, False), ([], True), ([{"nome": "X", "stato": "occupato"}], True), ([{"nome": "X", "stato": "aperto"}], False),
                              ([{"nome": "X", "stato": "escluso"}, {"nome": "Y", "stato": "tastiera"}], False)):
        dialogo = mappature.DialogoAscolto(None, "Prova", "cc", vivo=SimpleNamespace(apparecchi=apparecchi, ascoltato=lambda _r: None))
        dialogo.orologio.Stop()
        assert dialogo.spiegazione().startswith("Non sento nessun apparecchio MIDI. Muovi" if sordo else "Muovi una manopola"), apparecchi
        dialogo.Destroy()
