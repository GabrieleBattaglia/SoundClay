"""Prove dei preset dei moduli e delle informazioni, issue 21, prima parte.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
"""

import json

import pytest
import wx

import finestra as f
import finestra_oggetto as fo
import griglia as g
import manuali
import mappature
import nomi_personali
import percorsi
import preset_moduli
from tests.test_finestra import CACHE, SintesiFinta, VivoFinto, _premi, _tasto


@pytest.fixture
def cartelle(tmp_path, monkeypatch):
    """Tre cartelle vuote al posto di quelle vere: i miei, il Rack normale, i plugin."""
    monkeypatch.setattr(percorsi, "cartella_preset", lambda: str(tmp_path / "Documenti"))
    monkeypatch.setattr(percorsi, "cartella_rack_normale", lambda: str(tmp_path / "Rack"))
    monkeypatch.setattr(percorsi, "cartella_plugin", lambda: str(tmp_path / "plugin"))
    return {"miei": tmp_path / "Documenti" / "Preset dei moduli" / "Fundamental" / "VCO", "rack": tmp_path / "Rack" / "presets" / "Fundamental" / "VCO",
            "fabbrica": tmp_path / "plugin" / "Fundamental" / "presets" / "VCO"}


def _scrivi(cartella, nome, valore=1.0, **altro):
    file = cartella / (nome + ".vcvm")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"plugin": "Fundamental", "model": "VCO", "version": "2.6.4", "params": [{"id": 2, "value": valore}], **altro}), encoding="utf-8")
    return str(file)


def _vco(**altro):
    return g.Oggetto("Fundamental", "VCO", "VCO", **altro)


def test_l_elenco_come_in_rack(cartelle):
    assert preset_moduli.elenco("Fundamental", "VCO") == []
    for nome in ("Basso 10", "basso 2", "003_Acuto", "template", "Pad/010_Lungo", "Pad/Corto", "2²3", "7_"):
        _scrivi(cartelle["fabbrica"], nome)
    (cartelle["fabbrica"] / "leggimi.txt").write_text("no", encoding="utf-8")
    _scrivi(cartelle["rack"], "Vecchio")
    for nome in ("Mio", "808_Cassa", "Template"):
        _scrivi(cartelle["miei"], nome)
    trovati = preset_moduli.elenco("Fundamental", "VCO")
    # Prima i miei, coi nomi interi, anche Template; degli altri il numero che ordina non si legge, e Basso 2 viene prima
    # di Basso 10. Un apice accanto alle cifre non è un numero, e un nome di solo numero resta.
    assert [p.nome for p in trovati] == ["808_Cassa", "Mio", "Template", "Vecchio", "2²3", "Acuto", "7_", "basso 2", "Basso 10", "Pad, Lungo", "Pad, Corto"]
    assert [p.provenienza for p in trovati[2:5]] == [preset_moduli.MIEI, preset_moduli.DI_RACK, preset_moduli.DI_FABBRICA]


def test_leggere_e_scrivere(cartelle, tmp_path):
    vco = _vco()
    file = _scrivi(cartelle["miei"], "Mio", 0.5, id=7, pos=[3, 0], bypass=True, leftModuleId=4, data={"modo": 1, "midi": {"driver": 4}, "audio": {"driver": 5}})
    modulo = preset_moduli.leggi(file, vco)
    assert modulo == {"plugin": "Fundamental", "model": "VCO", "version": "2.6.4", "params": [{"id": 2, "value": 0.5}], "data": {"modo": 1}}
    altro = _scrivi(cartelle["miei"], "Altro")
    for contenuto, testo in (("{", "guasto"), ("[1]", "Non è un preset"), ('{"model": "LFO", "plugin": "Fundamental", "params": []}', "È di LFO, non di VCO"),
                             ('{"model": "VCO", "plugin": "Bogaudio"}', "È del VCO di Bogaudio, non di Fundamental"), ('{"model": "VCO", "plugin": "Fundamental", "params": 3}', "Non è un preset")):
        with open(altro, "w", encoding="utf-8") as scritto:
            scritto.write(contenuto)
        with pytest.raises(preset_moduli.PresetSbagliato, match=testo):
            preset_moduli.leggi(altro, vco)
    with pytest.raises(OSError, match="manca"):
        preset_moduli.leggi(str(tmp_path / "manca.vcvm"), vco)
    # Scritto e riletto; un nome che Windows non accetta non diventa un file.
    nuovo = preset_moduli.file_mio(vco, " Basso caldo. ")
    assert nuovo == str(cartelle["miei"] / "Basso caldo.vcvm")
    preset_moduli.scrivi(nuovo, vco, {"id": 9, "pos": [0, 0], "params": [{"id": 1, "value": 2.0}], "data": {"modo": 3}})
    assert preset_moduli.leggi(nuovo, vco) == {"plugin": "Fundamental", "model": "VCO", "params": [{"id": 1, "value": 2.0}], "data": {"modo": 3}}
    assert preset_moduli.file_mio(vco, "a/b") is None and preset_moduli.file_mio(vco, "  ") is None
    # Un mappatore tiene le sue mappature.
    midi_map = g.Oggetto(*mappature.MIDI_MAP, "MIDI Map")
    assert "maps" not in preset_moduli.pulito(midi_map, {"model": "MIDI-Map", "data": {"maps": [{"cc": 1}], "smooth": True}})["data"]
    # MIDI-CAT ha le porte fra i dati, con nomi suoi.
    midi_cat = g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT")
    assert preset_moduli.pulito(midi_cat, {"data": {"midiInput": {"driver": 1}, "midiOutput": {}, "textScrolling": True}})["data"] == {"textScrolling": True}
    # Senza Rack i parametri mai toccati hanno il valore di partenza.
    toccato = _vco(valori={2: 0.4}, salvato={"params": [{"id": 1, "value": 5.0}, {"id": 2, "value": 0.1}], "data": {"modo": 2}})
    completo = preset_moduli.senza_rack(toccato, [{"indice": i, "predefinito": 0.5} for i in range(4)])
    assert completo["params"] == [{"id": 0, "value": 0.5}, {"id": 1, "value": 5.0}, {"id": 2, "value": 0.4}, {"id": 3, "value": 0.5}] and completo["data"] == {"modo": 2}
    # Elastika di Sapphire nasce accesa, ma il valore iniziale di Power per Rack è spento: conta come nasce.
    nasce = [{"indice": 0, "valore": 1.0, "predefinito": 0.0}, {"indice": 1, "min": 3.0}, {"indice": 2}]
    assert preset_moduli.senza_rack(_vco(), nasce)["params"] == [{"id": 0, "value": 1.0}, {"id": 1, "value": 3.0}]


def test_le_informazioni(tmp_path):
    file = tmp_path / "plugin.json"
    file.write_text(json.dumps({"slug": "P", "name": "Plugin", "version": "2.0", "author": "Tizio", "license": "MIT", "pluginUrl": "https://p.it", "donateUrl": "javascript:x",
                                "manualUrl": "", "modules": [{"slug": "M", "description": "Fa cose", "tags": ["VCO", 3], "manualUrl": "http://p.it/m", "modularGridUrl": 5}]}), encoding="utf-8")
    righe, pagine = manuali.informazioni("P", "M", str(file))
    assert righe == ["Che cos'è: Fa cose", "Plugin: Plugin", "Versione: 2.0", "Autore: Tizio", "Licenza: MIT", "Categorie: VCO"]
    # Solo le pagine web, e solo quelle che ci sono.
    assert pagine == [("Manuale", "http://p.it/m"), ("Sito del plugin", "https://p.it"), ("Libreria di VCV", "https://library.vcvrack.com/P/M")]
    file.write_text("[]", encoding="utf-8")
    assert manuali.informazioni("P", "M", str(file)) == ([], []) and manuali.indirizzo("P", "M", str(file)) is None


@pytest.fixture
def finestra(app_wx, senza_avvisi, monkeypatch, cartelle):
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    finestra = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta())
    finestra.guardia.grazia = 0
    yield finestra
    finestra.Destroy()


class VivoCheIncolla(VivoFinto):
    """Rack che incolla: dà il modulo di prima e di dopo, e ricorda che cosa ha ricevuto."""

    def __init__(self, problema=None):
        super().__init__()
        self.incollati, self.problema, self.in_coda, self.suoi_file = [], problema, None, {}
        # Il modulo vero in Rack: il parametro 2 l'ha mosso un controller, e SoundClay ricorda ancora 0.1.
        self.modulo = {"params": [{"id": 2, "value": 0.8}, {"id": 7, "value": 0.7}], "data": {"modo": 1, "midi": {"driver": 4}}}

    def incolla(self, oggetto, modulo, richiamo, ricorda=True):
        self.incollati.append(modulo)
        if self.problema:
            richiamo(None, self.problema)
            return
        prima, self.modulo = self.modulo, {**self.modulo, "params": [*modulo["params"], {"id": 7, "value": 0.7}][:2]}
        if ricorda:
            oggetto.valori[2] = modulo["params"][0]["value"]
        if self.in_coda is not None:
            self.in_coda.append(lambda: richiamo({"prima": prima, "modulo": self.modulo}, None))
        else:
            richiamo({"prima": prima, "modulo": self.modulo}, None)

    def esporta(self, griglia, richiamo):
        oggetti = list(griglia.case.values())
        moduli = [{"id": i, "plugin": o.plugin, "model": o.modello, "params": [{"id": 2, "value": 0.77}], "data": {"da": "Rack"}} for i, o in enumerate(oggetti)]
        richiamo(({"modules": moduli}, {"id": {o: i for i, o in enumerate(oggetti)}, "file": self.suoi_file}), None)


def test_dalla_griglia(finestra, cartelle, monkeypatch, suonati):
    finestra.preset_del_modulo()
    assert finestra.ultimo_annuncio == "Casa vuota"
    vco = _vco(id=5, valori={2: 0.1})
    finestra.griglia.metti(0, 0, vco)
    finestra.disegna()
    _scrivi(cartelle["fabbrica"], "Primo", 0.4)
    _scrivi(cartelle["miei"], "Mio", 0.9)
    viste, scelte = [], []

    def scegli(_genitore, titolo, rami, menu=None, azione=None, iniziale=None):
        viste.append((titolo, [(t, [v[0] for v in voci]) for t, voci in rami], iniziale))
        return scelte.pop(0)(rami)
    monkeypatch.setattr(f.testi_cavi, "scegli", scegli)
    # Senza Rack l'oggetto ricorda i valori, e Ctrl+Z li rimette.
    scelte.append(lambda rami: rami[3][1][0][1])
    finestra.preset_del_modulo()
    assert viste[0][:2] == ("Preset del modulo VCO", [("Salva", ["Salva con nome..."]), ("I miei", ["Mio"]), ("Salvati col Rack normale", []), ("Di fabbrica", ["Primo"])])
    assert viste[0][2].nome == "Mio" and finestra.ultimo_annuncio == "Preset Primo su A1 VCO" and vco.valori == {2: 0.4}
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: Preset Primo su A1 VCO") and vco.valori == {2: 0.1}
    # Con Rack lo fa Rack, e un errore si dice senza annotare niente.
    finestra.vivo = VivoCheIncolla()
    scelte.append(lambda rami: rami[1][1][0][1])
    finestra.preset_del_modulo()
    assert vco.valori == {2: 0.9} and finestra.vivo.incollati[0]["params"] == [{"id": 2, "value": 0.9}] and suonati[-1] == "impostazioni_incollate"
    # Annullando, a Rack torna tutto il modulo com'era davvero, e non come lo ricordava SoundClay; le porte no, che non
    # si toccano. L'oggetto ricorda quello che ricordava, e Ctrl+Y e Ctrl+Z vanno avanti e indietro.
    intero = {"params": [{"id": 2, "value": 0.8}, {"id": 7, "value": 0.7}], "data": {"modo": 1}}
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.vivo.incollati[1] == intero and vco.valori == {2: 0.1} and vco.opzioni == {}
    _premi(finestra, ord("Y"), ctrl=True)
    assert finestra.vivo.incollati[2]["params"][0] == {"id": 2, "value": 0.9} and vco.valori == {2: 0.9}
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.vivo.incollati[3] == intero and vco.valori == {2: 0.1}
    passi = len(finestra.cronologia.indietro)
    finestra.vivo = VivoCheIncolla(problema="no")
    scelte.append(lambda rami: rami[1][1][0][1])
    finestra.preset_del_modulo()
    assert finestra.ultimo_annuncio == "Rack non ha incollato su VCO: no" and len(finestra.cronologia.indietro) == passi
    scelte.append(lambda _rami: None)
    finestra.preset_del_modulo()
    assert len(finestra.vivo.incollati) == 1


def test_salvare(finestra, cartelle, monkeypatch, suonati):
    vco = _vco(id=5, valori={2: 0.1})
    finestra.griglia.metti(0, 0, vco)
    finestra.disegna()
    nomi, avvisi, risposte = ["a/b", "Basso caldo", "Basso caldo", "Altro", None], [], [wx.OK, wx.NO]

    class Nome:
        def __init__(self, *_argomenti):
            self.nome = nomi.pop(0)

        def ShowModal(self):
            return wx.ID_OK if self.nome is not None else wx.ID_CANCEL

        def GetValue(self):
            return self.nome

        def Destroy(self):
            pass
    monkeypatch.setattr(wx, "TextEntryDialog", Nome)
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *_a, **_k: avvisi.append(testo) or risposte.pop(0))
    monkeypatch.setattr(f.testi_cavi, "scegli", lambda *_a, **_k: "salva")
    finestra.vivo = VivoCheIncolla()
    finestra.vivo.suoi_file = {vco: {"campione.wav": b"x"}}
    finestra.preset_del_modulo()
    # Un nome che non va si richiede; lo stato viene da Rack, e i campioni che restano fuori si dicono, anche quelli
    # caricati adesso, che sa solo Rack.
    assert avvisi[0].startswith("Il nome non va bene per un file") and suonati[-1] == "preset_salvato"
    assert finestra.ultimo_annuncio == "Preset Basso caldo salvato per VCO. I file del modulo, come i campioni, dentro non ci sono"
    scritto = json.loads((cartelle["miei"] / "Basso caldo.vcvm").read_text(encoding="utf-8"))
    assert scritto == {"plugin": "Fundamental", "model": "VCO", "params": [{"id": 2, "value": 0.77}], "data": {"da": "Rack"}}
    # Uno che c'è già non si copre senza chiedere; senza Rack vale quello che ricorda l'oggetto.
    finestra.vivo, vco.file = None, {}
    finestra.preset_del_modulo()
    assert avvisi[1] == "Basso caldo c'è già per VCO. Lo sostituisco?" and finestra.ultimo_annuncio == (
        "Preset Altro salvato per VCO. Rack non è in funzione: dentro ci sono solo i valori dei parametri")
    assert json.loads((cartelle["miei"] / "Altro.vcvm").read_text(encoding="utf-8"))["params"] == [{"id": 2, "value": 0.1}]
    quanti = len(list(cartelle["miei"].iterdir()))
    finestra.preset_del_modulo()
    assert len(list(cartelle["miei"].iterdir())) == quanti == 2


def test_nel_fronte_uno_dopo_l_altro(finestra, cartelle, monkeypatch, suonati):
    vco = _vco(id=5, valori={2: 0.1})
    finestra.griglia.metti(0, 0, vco)
    descrizione = {"parametri": [{"indice": 2, "nome": "Freq", "min": 0.0, "max": 1.0, "predefinito": 0.5}], "ingressi": [], "uscite": []}

    def apri():
        nuova = fo.FinestraOggetto(None, vco, "A1", descrizione, finestra.nomi, griglia=finestra.griglia, annota=finestra.annota,
                                   istantanea=finestra.istantanea, annulla=finestra.annulla, principale=finestra)
        nuova.guardia.grazia = 0
        nuova.lista.SetSelection(nuova.lista.GetCount() - 1)
        return nuova

    def premi(quale, codice, **modificatori):
        quale.tasto_lista(_tasto(codice, **modificatori))
        return quale.ultimo_annuncio
    vuota = apri()
    assert vuota.lista.GetStringSelection() == "Preset del modulo: nessuno"
    assert premi(vuota, wx.WXK_RIGHT) == "VCO non ha preset. Invio, Salva con nome, ne fa uno"
    vuota.Destroy()
    for numero in range(1, 4):
        _scrivi(cartelle["fabbrica"], f"Suono {numero}", numero / 10 + 0.1)
    fronte = apri()
    assert fronte.lista.GetStringSelection() == "Preset del modulo: 3 da provare"
    assert premi(fronte, wx.WXK_RIGHT) == "Suono 1, 1 di 3" and vco.valori == {2: 0.2}
    assert fronte.lista.GetStringSelection() == "Preset del modulo: Suono 1, 1 di 3"
    assert premi(fronte, wx.WXK_LEFT) == "Primo preset. Suono 1" and suonati[-1] == "limite_parametro"
    assert premi(fronte, wx.WXK_RIGHT) == "Suono 2, 2 di 3" and premi(fronte, wx.WXK_END) == "Suono 3, 3 di 3"
    assert premi(fronte, wx.WXK_RIGHT) == "Ultimo preset. Suono 3" and vco.valori == {2: 0.4}
    # Un solo Ctrl+Z riporta al suono di partenza, e la riga non dice più un preset.
    assert len(finestra.cronologia.indietro) == 1
    assert fronte.lista.GetString(0) == "Freq: 0.4"
    fronte.annulla_o_ripeti()
    assert vco.valori == {2: 0.1} and fronte.lista.GetStringSelection() == "Preset del modulo: 3 da provare" and fronte.lista.GetString(0) == "Freq: 0.1"
    # L'elenco parte dal preset in uso; uno guasto si dice, e non cambia niente.
    premi(fronte, wx.WXK_HOME)
    viste = []
    monkeypatch.setattr(f.testi_cavi, "scegli", lambda _g, _t, rami, iniziale=None, **_k: viste.append(iniziale) or rami[3][1][1][1])
    (cartelle["fabbrica"] / "Suono 2.vcvm").write_text("{", encoding="utf-8")
    guasto = "Il preset Suono 2 non va bene. Il file è guasto, e non si legge"
    assert premi(fronte, wx.WXK_RETURN) == guasto and viste[0].nome == "Suono 1" and vco.valori == {2: 0.2}
    # Uno guasto non ferma il giro, da nessuna delle due parti.
    premi(fronte, wx.WXK_HOME)
    assert premi(fronte, wx.WXK_RIGHT) == guasto and premi(fronte, wx.WXK_RIGHT) == "Suono 3, 3 di 3"
    assert premi(fronte, wx.WXK_LEFT) == guasto and premi(fronte, wx.WXK_LEFT) == "Suono 1, 1 di 3"
    # Uno aggiunto a finestra aperta, scelto dall'elenco, ha il suo numero.
    _scrivi(cartelle["fabbrica"], "Arrivato", 0.9)
    monkeypatch.setattr(f.testi_cavi, "scegli", lambda _g, _t, rami, **_k: rami[3][1][0][1])
    assert premi(fronte, wx.WXK_RETURN) == "Arrivato, 1 di 4" and vco.valori == {2: 0.9}
    # Ctrl+Z mentre Rack ne sta mettendo uno aspetta che ci sia, e poi torna al suono di partenza.
    fronte.annulla_o_ripeti()
    vivo = finestra.vivo = VivoCheIncolla()
    premi(fronte, wx.WXK_HOME)
    vivo.in_coda = []
    premi(fronte, wx.WXK_RIGHT)
    fronte.annulla_o_ripeti()
    assert len(vivo.incollati) == 2
    vivo.in_coda.pop()()
    assert len(vivo.incollati) == 3 and vivo.incollati[2]["params"][0] == {"id": 2, "value": 0.8} and fronte.ultimo_annuncio.startswith("Annullato: Preset Suono 1")
    # Se il preset non riesce, Ctrl+Z chiesto intanto non annulla l'azione di prima, e l'errore si sente.
    passi, vivo.in_coda = len(finestra.cronologia.indietro), []
    premi(fronte, wx.WXK_HOME)
    fronte.annulla_o_ripeti()
    vivo.in_coda.clear()
    fronte._preset_messo(viste[0], "Rack non ha incollato", "azione_impossibile", False)
    assert fronte.ultimo_annuncio == "Rack non ha incollato" and len(finestra.cronologia.indietro) == passi and fronte._annulla_dopo is None
    # Dopo Inizializza e Valori casuali il suono non è più quello del preset; dopo gli altri comandi sì.
    for comando, resta in (("spegni", True), ("inizializza", False), ("casuali", False)):
        fronte.preset_attuale = fronte.preset_provato = viste[0].percorso
        fronte._dopo_il_comando(comando, "fatto", None)
        assert (fronte.preset_attuale is not None) is (fronte.preset_provato is not None) is resta
    # Rack che cade, o la finestra chiusa prima della risposta: la riga non resta muta, e l'esito si sente.
    vivo.in_coda, vivo.problema = None, "caduto"
    assert premi(fronte, wx.WXK_HOME) == "Rack non ha incollato su VCO: caduto" == premi(fronte, wx.WXK_END)
    fronte.Destroy()
    wx.SafeYield(None, True)
    fronte._preset_messo(viste[0], "Rack non ha incollato", "azione_impossibile", False)
    assert finestra.ultimo_annuncio == "Rack non ha incollato"
    fronte._preset_salvato("Preset non salvato: disco pieno", "azione_impossibile", None)
    assert finestra.ultimo_annuncio == "Preset non salvato: disco pieno"
    wx.SafeYield(None, True)


def test_informazioni_dalla_griglia(finestra, monkeypatch, suonati):
    aperte = []
    monkeypatch.setattr(manuali, "informazioni", lambda plugin, modello: (["Versione: 2"], [("Manuale", "https://a.it")]) if modello == "VCO" else ([], []))
    monkeypatch.setattr(manuali, "apri", lambda url: aperte.append(url) or True)

    def scegli(_genitore, titolo, rami, azione=None, **_altro):
        assert titolo == "Informazioni su VCO" and [t for t, _v in rami] == ["Informazioni", "Pagine da aprire"]
        # Restano nell'elenco: azione non restituisce niente.
        assert azione(None, rami[0][1][0][1]) is None and finestra.ultimo_annuncio == "Versione: 2"
        assert azione(None, rami[1][1][0][1]) is None
    monkeypatch.setattr(f.testi_cavi, "scegli", scegli)
    finestra.informazioni_della_casa()
    assert finestra.ultimo_annuncio == "Casa vuota"
    finestra.griglia.metti(0, 0, _vco())
    finestra.informazioni_della_casa()
    assert aperte == ["https://a.it"] and finestra.ultimo_annuncio == "Apro Manuale nel browser" and suonati[-1] == "manuale_aperto"
    finestra.informazioni_sul_modulo(finestra, "Boh", "Boh", "Boh")
    assert finestra.ultimo_annuncio == "Non trovo le informazioni su Boh"
    # Dalla 3.3.2 il manuale dei nostri oggetti è sul disco: se il browser non si trova si apre dall'inizio, o non si apre.
    monkeypatch.setattr(manuali, "informazioni", lambda plugin, modello: (["Versione: 2"], [("Manuale", "file:///m.html#player")]))
    monkeypatch.setattr(f.testi_cavi, "scegli", lambda _genitore, _titolo, rami, azione=None, **_altro: azione(None, rami[1][1][0][1]))
    for esito, detto, suono in ((lambda _url: True, "Apro il capitolo su Player nel manuale di SoundClay", "manuale_aperto"),
                                (lambda _url: manuali.DALL_INIZIO, "Apro il manuale di SoundClay dall'inizio: cerca il capitolo su Player", "manuale_aperto"),
                                (lambda _url: (_ for _ in ()).throw(OSError(1155)), "Non riesco ad aprire il manuale di Player: file:///m.html#player", "azione_impossibile")):
        monkeypatch.setattr(manuali, "apri", esito)
        finestra.informazioni_sul_modulo(finestra, "SoundClay", "Player", "Player")
        assert finestra.ultimo_annuncio == detto and suonati[-1] == suono
