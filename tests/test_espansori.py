"""Prove degli espansori, issue 22: chi sono, se sono attaccati, e che cosa ne dice la finestra.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
"""

import pytest
import wx

import cache_nomi
import espansori
import finestra as f
import finestra_oggetto as fo
import griglia as g
import nomi_personali
from tests.test_finestra import SintesiFinta, VivoFinto, _premi

IN, OUT = [{"indice": 0, "nome": "In"}], [{"indice": 0, "nome": "Out"}]


def _modulo(nome, descrizione="", etichette=(), nascosto=False):
    return {"nome": nome, "descrizione": descrizione, "etichette": list(etichette), "nascosto": nascosto, "parametri": [], "ingressi": IN, "uscite": OUT}


CACHE = {"versione_cache": 1, "rack": "VCV Rack 2.6.6", "scartati": [], "plugin": {
    "Bogaudio": {"versione": "2.6.47", "nome": "Bogaudio", "marca": "Bogaudio", "modelli": {
        "Bogaudio-Mix8": _modulo("MIX8", "8-channel mixer"), "Bogaudio-Mix8x": _modulo("MIX8X", "Expander for MIX8", ["Expander"]),
        "Bogaudio-AddrSeq": _modulo("ADDR-SEQ"), "Bogaudio-AddrSeqX": _modulo("ASX", "8-step expander for ADDR-SEQ", ["Expander"]),
        "Bogaudio-Matrix88": _modulo("MATRIX88"), "Bogaudio-Matrix88Cv": _modulo("MX88CV"), "Bogaudio-Matrix88M": _modulo("MX88M"),
        "Bogaudio-VCO": _modulo("VCO")}},
    "MindMeldModular": {"versione": "2.4", "nome": "MindMeld", "marca": "MindMeld", "modelli": {
        "EqMaster": _modulo("EqMaster"), "EqExpander": _modulo("EqSpander")}},
    "squinkylabs-plug1": {"versione": "2.1", "nome": "Squinky Labs", "marca": "Squinky Labs", "modelli": {
        "squinkylabs-mixm": _modulo("Form"), "squinkylabs-mixStereo": _modulo("ExTwo"), "squinkylabs-mix4": _modulo("ExFor")}},
    "Core": {"versione": "2.6.6", "nome": "Core", "marca": "VCV", "modelli": {"Notes": _modulo("Notes")}},
    "CosineKitty-Sapphire": {"versione": "2.6.8", "nome": "Sapphire", "marca": "Sapphire", "modelli": {
        "Echo": _modulo("Echo"), "EchoOut": _modulo("Echo Out", "Output expander for Echo", ["Expander"], True),
        "EchoTap": _modulo("Echo Tap", "Tap expander for Echo", ["Expander"], True), "Vecchio": _modulo("Vecchio", nascosto=True),
        "Empath": _modulo("Empath"), "EmpathFilter": _modulo("Empath Filter", "", ["Expander"], True),
        "EmpathOutput": _modulo("Empath Output", "", ["Expander"], True), "Frolic": _modulo("Frolic"), "Tin": _modulo("Tin"),
        "Tricorder": _modulo("Tricorder"), "Chaops": _modulo("Chaops")}},
    "voxglitch": {"versione": "2.0", "nome": "voxglitch", "marca": "voxglitch", "modelli": {
        "groovebox": _modulo("Groove Box"), "GrooveBoxExpander": _modulo("Groove Box Expander", "Expander module for the Groove Box")}},
    "Altro": {"versione": "1.0", "nome": "Altro", "marca": "Altro", "modelli": {
        "Madre": _modulo("Madre Grande", "A sequencer"), "Figlio": _modulo("Piccolo", "Expander for Madre Grande, adds outputs", ["Expander"]),
        "Boh": _modulo("Boh", "Mysterious", ["Expander"]), "Terzo": _modulo("Terzo", "Something else")}},
}}


def _o(plugin, modello, **altro):
    return g.Oggetto(plugin, modello, CACHE["plugin"][plugin]["modelli"][modello]["nome"], ingressi=IN, uscite=OUT, **altro)


def _stato(case, oggetto):
    legame = espansori.legami(case, CACHE)[id(oggetto)][2]
    return legame.stato, legame.altro


def test_chi_e_un_espansore():
    assert espansori.espansore(CACHE, "Bogaudio", "Bogaudio-Mix8x") == (("Bogaudio-Mix8",), espansori.DESTRA)
    assert espansori.espansore(CACHE, "voxglitch", "GrooveBoxExpander").lato == espansori.SINISTRA
    # Fuori dalla tabella: il modulo dai testi, e il lato non si inventa.
    assert espansori.espansore(CACHE, "Altro", "Figlio") == (("Madre",), None)
    assert espansori.espansore(CACHE, "Altro", "Boh") == ((), None)
    assert espansori.espansore(CACHE, "Bogaudio", "Bogaudio-Mix8") is None and espansori.espansore(CACHE, "Manca", "Boh") is None
    assert espansori.espansore({}, "Altro", "Figlio") is None
    assert espansori.descrivi(CACHE, "Bogaudio", "Bogaudio-Mix8x") == "Espansore di MIX8, va alla sua destra."
    assert espansori.descrivi(CACHE, "Altro", "Figlio") == "Espansore di Madre Grande. Da che lato va lo dice il suo manuale, con Ctrl+F1."
    assert espansori.descrivi(CACHE, "Altro", "Boh").startswith("È un espansore: di quale modulo")
    assert espansori.descrivi(CACHE, "Altro", "Terzo") == ""
    assert espansori.descrivi(CACHE, "CosineKitty-Sapphire", "Empath") == (
        "Da solo non suona: l'audio esce passando per Empath Filter ed Empath Output, espansori che vanno alla sua destra, in quest'ordine.")


def test_i_nascosti_che_servono_stanno_nella_libreria():
    nomi = [m["nome"] for m in cache_nomi.elenco_moduli(CACHE)]
    assert {"Echo Out", "Echo Tap", "Empath Filter", "Empath Output"} <= set(nomi) and "Vecchio" not in nomi


def test_attaccato_solo_o_dal_lato_sbagliato():
    mix, mix8x, vco = _o("Bogaudio", "Bogaudio-Mix8"), _o("Bogaudio", "Bogaudio-Mix8x"), _o("Bogaudio", "Bogaudio-VCO")
    assert _stato({(0, 0): mix, (1, 0): mix8x}, mix8x) == (espansori.ATTACCATO, mix)
    assert _stato({(0, 0): mix, (2, 0): mix8x}, mix8x) == (espansori.SOLO, None)
    assert _stato({(0, 1): mix, (1, 0): mix8x}, mix8x) == (espansori.SOLO, None)
    assert _stato({(0, 0): mix, (1, 0): vco, (2, 0): mix8x}, mix8x) == (espansori.SOLO, None)
    assert _stato({(0, 0): mix8x, (1, 0): mix}, mix8x) == (espansori.LATO_SBAGLIATO, mix)
    scatola, espansione = _o("voxglitch", "groovebox"), _o("voxglitch", "GrooveBoxExpander")
    assert _stato({(0, 0): espansione, (1, 0): scatola}, espansione) == (espansori.ATTACCATO, scatola)
    # Le catene: ASX passa la parola, e tolto quello in mezzo il secondo resta solo.
    seq, primo, secondo = _o("Bogaudio", "Bogaudio-AddrSeq"), _o("Bogaudio", "Bogaudio-AddrSeqX"), _o("Bogaudio", "Bogaudio-AddrSeqX")
    assert _stato({(0, 0): seq, (1, 0): primo, (2, 0): secondo}, secondo) == (espansori.ATTACCATO, seq)
    assert _stato({(0, 0): seq, (2, 0): secondo}, secondo) == (espansori.SOLO, None)
    # Empath Output vuole il filtro in mezzo: accanto a Empath resta muto.
    empath, filtro, uscita = (_o("CosineKitty-Sapphire", m) for m in ("Empath", "EmpathFilter", "EmpathOutput"))
    assert _stato({(0, 0): empath, (1, 0): uscita}, uscita)[0] == espansori.SOLO
    assert _stato({(0, 0): empath, (1, 0): filtro, (2, 0): uscita}, uscita) == (espansori.ATTACCATO, filtro)
    # Senza sapere il lato non si promette niente; accanto a un altro dello stesso plugin, nessun giudizio.
    madre, figlio, terzo, boh = (_o("Altro", m) for m in ("Madre", "Figlio", "Terzo", "Boh"))
    assert _stato({(0, 0): figlio, (1, 0): madre}, figlio) == (espansori.ACCANTO, madre)
    assert espansori.novita({}, {(0, 0): figlio, (1, 0): madre}, CACHE) == [
        "Piccolo, in A1, è accanto a Madre Grande: se è il lato giusto lo dice il suo manuale, con Ctrl+F1."]
    assert espansori.novita({(0, 0): figlio, (1, 0): madre}, {(1, 0): madre, (2, 0): figlio}, CACHE) == []
    assert _stato({(0, 0): terzo, (1, 0): figlio}, figlio) == (espansori.INCERTO, terzo)
    assert _stato({(0, 0): boh, (1, 0): madre}, boh) == (espansori.INCERTO, madre)
    assert _stato({(0, 0): mix, (1, 0): boh}, boh) == (espansori.SOLO, None)


def _fila(plugin, *modelli):
    return {(colonna, 0): _o(plugin, modello) for colonna, modello in enumerate(modelli) if modello}


def test_le_file_un_anello_alla_volta():
    """Dalla revisione: chi si mette dietro chi, come nei sorgenti."""
    def stati(case):
        return [espansori.legami(case, CACHE)[id(case[casa])][2].stato for casa in sorted(case) if id(case[casa]) in espansori.legami(case, CACHE)]
    attaccato, solo = espansori.ATTACCATO, espansori.SOLO
    assert stati(_fila("Bogaudio", "Bogaudio-Matrix88", "Bogaudio-Matrix88Cv", "Bogaudio-Matrix88M")) == [attaccato, attaccato]
    assert stati(_fila("Bogaudio", "Bogaudio-Matrix88", "Bogaudio-Matrix88Cv", "Bogaudio-Matrix88Cv")) == [attaccato, solo]
    # Dietro uno che non passa la parola è solo di sicuro, e non un dubbio.
    assert stati(_fila("Bogaudio", "Bogaudio-Mix8", "Bogaudio-Mix8x", "Bogaudio-Mix8x")) == [attaccato, solo]
    assert stati(_fila("CosineKitty-Sapphire", "Echo", "EchoTap", "EchoTap", "EchoOut")) == [attaccato] * 3
    assert stati(_fila("CosineKitty-Sapphire", "Echo", "EchoOut", "EchoTap")) == [attaccato, solo]
    # Un espansore di un'altra famiglia in mezzo non passa niente.
    assert stati(_fila("CosineKitty-Sapphire", "Chaops", "EchoTap", "Frolic")) == [solo, solo]
    assert stati(_fila("squinkylabs-plug1", "squinkylabs-mix4", "squinkylabs-mixStereo", "squinkylabs-mixm")) == [attaccato, attaccato]
    # EqMaster ne legge uno solo, quello di destra.
    assert stati(_fila("MindMeldModular", "EqExpander", "EqMaster")) == [attaccato]
    assert stati(_fila("MindMeldModular", "EqExpander", "EqMaster", "EqExpander")) == [solo, attaccato]


def _posto(modello, *fila, plugin="Bogaudio"):
    griglia = g.Griglia(6, 2)
    for (colonna, riga), oggetto in _fila(plugin, *fila).items():
        griglia.metti(colonna, riga, oggetto)
    trovato = espansori.posto_accanto(griglia, CACHE, plugin, modello)
    return g.coordinata(*trovato[1]) if trovato is not None else None


def test_dove_posarlo():
    assert _posto("Bogaudio-Mix8x", "Bogaudio-Mix8") == "B1" and _posto("Bogaudio-Mix8x", "Bogaudio-Mix8", "Bogaudio-Mix8x") is None
    assert _posto("Bogaudio-AddrSeqX", "Bogaudio-AddrSeq", "Bogaudio-AddrSeqX") == "C1"
    assert _posto("Bogaudio-Matrix88M", "Bogaudio-Matrix88", "Bogaudio-Matrix88Cv") == "C1"
    assert _posto("Bogaudio-Matrix88Cv", "Bogaudio-Matrix88", "Bogaudio-Matrix88M", "Bogaudio-Matrix88Cv") is None
    sapphire = {"plugin": "CosineKitty-Sapphire"}
    assert _posto("EchoTap", "Echo", "EchoOut", **sapphire) == "B1" and _posto("EchoOut", "Echo", "EchoTap", **sapphire) == "C1"
    # Infilare Tin fra Frolic e il suo Tricorder romperebbe un legame che funziona.
    assert _posto("Tin", "Frolic", "Tricorder", **sapphire) is None and _posto("Tin", None, None, "Tricorder", **sapphire) == "B1"
    assert _posto("Chaops", "Echo", "EchoTap", "Frolic", **sapphire) == "C1"
    assert _posto("EqExpander", "EqExpander", "EqMaster", plugin="MindMeldModular") is None and _posto("EqExpander", "EqMaster", plugin="MindMeldModular") == "B1"
    assert _posto("squinkylabs-mixStereo", "squinkylabs-mix4", "squinkylabs-mixm", plugin="squinkylabs-plug1") == "A1"


def test_i_compagni_che_mancano():
    def mancano(*fila):
        return espansori.compagni_mancanti(_fila("CosineKitty-Sapphire", None, *fila), (0, 0), "CosineKitty-Sapphire", quale, CACHE)
    quale = "Echo"
    assert mancano() == [("EchoOut", 1)] and mancano("EchoOut") == [] and mancano("EchoTap", "EchoOut") == []
    assert mancano("EchoTap") == [("EchoOut", 2)] and mancano(None, "EchoOut") == [("EchoOut", 1)]
    quale = "Empath"
    assert mancano() == [("EmpathFilter", 1), ("EmpathOutput", 2)] and mancano("EmpathFilter", "EmpathOutput") == []
    assert mancano("EmpathOutput") == [("EmpathFilter", 1)] and mancano("EmpathFilter", "EmpathFilter") == [("EmpathOutput", 3)]


def test_le_novita():
    mix, mix8x, altro_mix = _o("Bogaudio", "Bogaudio-Mix8"), _o("Bogaudio", "Bogaudio-Mix8x"), _o("Bogaudio", "Bogaudio-Mix8", proprio="Bus")
    insieme = {(0, 0): mix, (1, 0): mix8x}
    assert espansori.novita(insieme, {(1, 1): mix, (2, 1): mix8x}, CACHE) == []
    assert espansori.novita(insieme, {(0, 0): mix, (2, 0): mix8x}, CACHE) == ["MIX8X, in C1, non è più attaccato a MIX8."]
    assert espansori.novita(insieme, {(1, 0): mix8x}, CACHE) == ["MIX8X, in B1, non è più attaccato a MIX8."]
    assert espansori.novita(insieme, {(0, 0): mix}, CACHE) == []
    assert espansori.novita({(0, 0): mix, (2, 0): mix8x}, insieme, CACHE) == ["MIX8X, in B1, è attaccato a MIX8."]
    assert espansori.novita(insieme, {(0, 0): altro_mix, (1, 0): mix8x, (2, 0): mix}, CACHE) == ["MIX8X, in B1, è attaccato a Bus, MIX8, e non più a MIX8."]
    assert espansori.novita({}, {(0, 0): mix8x}, CACHE) == ["MIX8X, in A1, è da solo. Espansore di MIX8, va alla sua destra."]
    assert espansori.novita({}, {(0, 0): mix8x, (1, 0): mix}, CACHE) == ["MIX8X, in A1, va a destra di MIX8: qui non funziona."]
    # Chi era già solo e si muove non si ripete; tanti insieme fanno una frase sola.
    assert espansori.novita({(0, 0): mix8x}, {(3, 0): mix8x}, CACHE) == []
    coppie = [(_o("Bogaudio", "Bogaudio-Mix8"), _o("Bogaudio", "Bogaudio-Mix8x")) for _ in range(4)]
    prima = {casa: o for riga, (m, x) in enumerate(coppie) for casa, o in (((0, riga), m), ((1, riga), x))}
    dopo = {(1, riga): x for riga, (_m, x) in enumerate(coppie)}
    assert espansori.novita(prima, dopo, CACHE) == ["4 espansori non sono più attaccati: MIX8X in B1, MIX8X in B2, MIX8X in B3, MIX8X in B4."]


def test_il_menu_senza_le_voci_che_posano():
    voci = [{"tipo": "voce", "testo": t} for t in ("Insert Tricorder on right", "Insert Chaops on left", "Toggle all", "Add expander (4HP right side)", "Add expander")]
    voci.append({"tipo": "sottomenu", "testo": "Insert", "voci": []})
    assert [v["testo"] for v in espansori.senza_le_voci_che_posano("CosineKitty-Sapphire", voci)] == ["Toggle all", "Insert"]
    assert espansori.senza_le_voci_che_posano("Bogaudio", voci) == voci and espansori.senza_le_voci_che_posano("Instruo", None) == []


@pytest.fixture
def finestra(app_wx, senza_avvisi, monkeypatch):
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    finestra = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta())
    finestra.guardia.grazia = 0
    yield finestra
    finestra.Destroy()


def _posa(finestra, monkeypatch, modello, risposte=()):
    """Posa dalla libreria, con le risposte alle domande; restituisce le domande."""
    domande, risposte = [], list(risposte)

    class Finto:
        def __init__(self, _genitore, moduli, _casa, *_altro):
            self.scelto = next(m for m in moduli if m["modello"] == modello)

        def ShowModal(self):
            return wx.ID_OK

        def Destroy(self):
            pass
    monkeypatch.setattr(f, "DialogoModuli", Finto)
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *_a, **_k: domande.append(testo) or risposte.pop(0))
    _premi(finestra, wx.WXK_RETURN)
    assert not risposte
    return domande


def test_la_casa_e_la_voce(finestra):
    mix, mix8x = _o("Bogaudio", "Bogaudio-Mix8"), _o("Bogaudio", "Bogaudio-Mix8x")
    finestra.griglia.metti(0, 0, mix)
    finestra.griglia.metti(1, 0, mix8x)
    finestra.disegna()
    # Attaccato, la casa non si allunga; staccato lo dice in fondo, anche in braille.
    assert "da solo" not in finestra.area.GetValue()
    assert _premi(finestra, wx.WXK_UP, ctrl=True) == "MIX8 in A2. MIX8X, in B1, non è più attaccato a MIX8."
    assert "B1 MIX8X In 0/1 Out 0/1 da solo" in finestra.area.GetValue()
    finestra.riepilogo()
    assert finestra.ultimo_annuncio.endswith("1 espansore da solo: MIX8X.")
    # Una volta sola; annullando si riattacca, e lo si sente.
    assert "attaccato" not in _premi(finestra, wx.WXK_DOWN)
    assert _premi(finestra, ord("Z"), ctrl=True).endswith("MIX8X, in B1, è attaccato a MIX8.")
    assert "da solo" not in finestra.area.GetValue()
    assert _premi(finestra, ord("Y"), ctrl=True).endswith("MIX8X, in B1, non è più attaccato a MIX8.")
    _premi(finestra, ord("Z"), ctrl=True)
    # Il gruppo intero si sposta senza avvisi, e togliere il modulo lo dice.
    _premi(finestra, wx.WXK_HOME, ctrl=True)
    _premi(finestra, ord("A"), ctrl=True)
    _premi(finestra, ord("X"), ctrl=True)
    _premi(finestra, wx.WXK_UP)
    assert "attaccato" not in _premi(finestra, ord("V"), ctrl=True)
    finestra.griglia.selezionati.clear()
    assert _premi(finestra, wx.WXK_DELETE) == "MIX8 tolto da A2. MIX8X, in B2, non è più attaccato a MIX8."


def test_la_spinta_stacca(finestra):
    mix, mix8x, vco = _o("Bogaudio", "Bogaudio-Mix8"), _o("Bogaudio", "Bogaudio-Mix8x"), _o("Bogaudio", "Bogaudio-VCO")
    for casa, oggetto in (((0, 0), mix), ((1, 0), mix8x), ((1, 1), vco)):
        finestra.griglia.metti(*casa, oggetto)
    finestra.disegna()
    finestra.colonna, finestra.riga = 1, 1
    finestra.metti_cursore()
    _premi(finestra, ord("C"), ctrl=True)
    _premi(finestra, wx.WXK_DOWN)
    finestra.copiato, finestra._da_un_altro_preset = vco.gemello(), True
    assert _premi(finestra, ord("V"), ctrl=True) == "VCO incollato in B1. Spinto 1 oggetto. MIX8X, in C1, non è più attaccato a MIX8."


def test_posare_un_espansore(finestra, monkeypatch):
    finestra.vivo = VivoFinto()
    mix = _o("Bogaudio", "Bogaudio-Mix8")
    finestra.griglia.metti(0, 0, mix)
    finestra.griglia.metti(1, 0, _o("Bogaudio", "Bogaudio-VCO"))
    finestra.disegna()
    finestra.colonna, finestra.riga = 2, 1
    finestra.metti_cursore()
    domande = _posa(finestra, monkeypatch, "Bogaudio-Mix8x", [wx.YES])
    assert domande == ["MIX8X è un espansore di MIX8, che sta in A1, e va alla sua destra. Lo poso in B1? Con No resta in C2, e lì non funziona."]
    assert finestra.ultimo_annuncio == "MIX8X posato in B1. Spinto 1 oggetto. MIX8X, in B1, è attaccato a MIX8."
    assert (finestra.colonna, finestra.riga) == (1, 0) and finestra.vivo.chiamate == ["aggiungi"]
    _premi(finestra, ord("Z"), ctrl=True)
    assert (finestra.colonna, finestra.riga) == (2, 1) and finestra.griglia.quanti() == 2
    # Con No resta dov'era il cursore, e lo dice; il secondo non chiede più, perché MIX8 ne ha già uno.
    _posa(finestra, monkeypatch, "Bogaudio-Mix8x", [wx.NO])
    assert finestra.ultimo_annuncio == "MIX8X posato in C2. MIX8X, in C2, è da solo. Espansore di MIX8, va alla sua destra."
    _premi(finestra, ord("Z"), ctrl=True)
    _posa(finestra, monkeypatch, "Bogaudio-Mix8x", [wx.YES])
    _premi(finestra, wx.WXK_UP)
    assert _posa(finestra, monkeypatch, "Bogaudio-Mix8x") == []


def test_posare_a_sinistra_e_dove_va_gia_bene(finestra, monkeypatch):
    scatola = _o("voxglitch", "groovebox")
    finestra.griglia.metti(0, 0, scatola)
    finestra.disegna()
    finestra.colonna, finestra.riga = 2, 1
    domande = _posa(finestra, monkeypatch, "GrooveBoxExpander", [wx.YES])
    assert "e va alla sua sinistra. Lo poso in A1, spostando Groove Box a destra?" in domande[0]
    assert finestra.ultimo_annuncio == "Groove Box Expander posato in A1. Spinto 1 oggetto. Groove Box Expander, in A1, è attaccato a Groove Box."
    assert finestra.griglia.dove(scatola) == (1, 0)
    # Accanto a un suo modulo, dalla parte giusta, non c'è niente da chiedere.
    secondo = _o("voxglitch", "groovebox")
    finestra.griglia.metti(2, 1, secondo)
    finestra.disegna()
    finestra.colonna, finestra.riga = 1, 1
    assert _posa(finestra, monkeypatch, "GrooveBoxExpander") == [] and finestra.griglia.oggetto(1, 1).modello == "GrooveBoxExpander"


def test_echo_con_la_sua_uscita(finestra, monkeypatch):
    finestra.vivo = VivoFinto()
    domande = _posa(finestra, monkeypatch, "Echo", [wx.YES])
    assert domande == ["Echo non suona senza Echo Out, un espansore che va alla sua destra. Poso anche lui?"]
    assert finestra.ultimo_annuncio == "Echo posato in A1. Echo Out, in B1, è attaccato a Echo."
    assert finestra.vivo.chiamate == ["aggiungi", "aggiungi"] and (finestra.colonna, finestra.riga) == (0, 0)
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.griglia.quanti() == 0
    _posa(finestra, monkeypatch, "Echo", [wx.NO])
    assert finestra.griglia.quanti() == 1
    # Empath in C1: i suoi due moduli allargano la griglia, in ordine.
    _premi(finestra, wx.WXK_END)
    domande = _posa(finestra, monkeypatch, "Empath", [wx.YES])
    assert domande == ["Empath non suona senza Empath Filter ed Empath Output, due espansori che vanno alla sua destra, in quest'ordine. Poso anche loro?"]
    assert [finestra.griglia.oggetto(c, 0).modello for c in (2, 3, 4)] == ["Empath", "EmpathFilter", "EmpathOutput"] and finestra.griglia.soli == set()
    assert "Griglia allargata a 5 per 2" in finestra.ultimo_annuncio
    # Tolto e rimesso al suo posto, ritrova i suoi e non chiede.
    _premi(finestra, wx.WXK_DELETE)
    assert _posa(finestra, monkeypatch, "Empath") == [] and finestra.griglia.soli == set()


def test_gli_espansori_nel_retro(finestra):
    mix, mix8x, vco = _o("Bogaudio", "Bogaudio-Mix8"), _o("Bogaudio", "Bogaudio-Mix8x"), _o("Bogaudio", "Bogaudio-VCO")
    for colonna, oggetto in enumerate((mix, mix8x, vco)):
        finestra.griglia.metti(colonna, 0, oggetto)

    def rami(oggetto):
        nuova = fo.FinestraOggetto(None, oggetto, "A1", None, finestra.nomi, griglia=finestra.griglia, cache=CACHE, principale=finestra)
        nuova.schede.SetSelection(1)
        albero = nuova.albero
        trovati, (ramo, cookie) = [], albero.GetFirstChild(albero.GetRootItem())
        while ramo.IsOk():
            figlio, _altro = albero.GetFirstChild(ramo)
            trovati.append((albero.GetItemText(ramo), albero.GetItemText(figlio) if figlio.IsOk() else None))
            ultimo = ramo
            ramo, cookie = albero.GetNextChild(albero.GetRootItem(), cookie)
        # Sulle voci degli espansori i tasti dei cavi e delle prese non fanno danni.
        albero.SelectItem(albero.GetFirstChild(ultimo)[0] if albero.GetFirstChild(ultimo)[0].IsOk() else ultimo)
        assert nuova._presa_del_retro() is None or len(trovati) == 2
        nuova.menu_albero(None)
        # Rileggendo l'albero, come fa Ctrl+Z, il cursore resta dov'era.
        scelta = albero.GetItemText(albero.GetSelection())
        nuova.mostra_prese()
        assert albero.GetItemText(albero.GetSelection()) == scelta
        nuova.Destroy()
        return trovati
    assert rami(mix8x)[-1] == ("Espansori, 1", "Attaccato a MIX8 in A1")
    assert rami(mix)[-1] == ("Espansori, 1", "B1 MIX8X, un suo espansore")
    assert len(rami(vco)) == 2
    finestra.griglia.togli(0, 0)
    assert rami(mix8x)[-1] == ("Espansori, 1", "Da solo. Espansore di MIX8, va alla sua destra.")
    wx.SafeYield(None, True)


def test_le_risposte_in_ritardo_non_ripetono(finestra):
    """Dalla revisione: annota di un'azione cominciata prima non ridice quello che si è già sentito, e la
    frase non resta in attesa di un'altra azione."""
    mix, mix8x, vco = _o("Bogaudio", "Bogaudio-Mix8"), _o("Bogaudio", "Bogaudio-Mix8x"), _o("Bogaudio", "Bogaudio-VCO")
    for colonna, oggetto in enumerate((mix, mix8x, vco)):
        finestra.griglia.metti(colonna, 0, oggetto)
    finestra.disegna()
    prima = finestra.istantanea()
    assert _premi(finestra, wx.WXK_UP, ctrl=True).endswith("non è più attaccato a MIX8.")
    finestra.annota("VCO inizializzato", prima)
    finestra.dici("VCO inizializzato")
    assert finestra.ultimo_annuncio == "VCO inizializzato"


def test_dopo_il_testo_di_un_foglietto(finestra):
    mix, mix8x = _o("Bogaudio", "Bogaudio-Mix8"), _o("Bogaudio", "Bogaudio-Mix8x")
    nota = g.Oggetto("Core", "Notes", "Notes", salvato={"data": {"text": "Basso acido"}})
    for casa, oggetto in (((0, 0), mix), ((1, 0), mix8x), ((1, 1), nota)):
        finestra.griglia.metti(*casa, oggetto)
    finestra.disegna()
    finestra.colonna, finestra.riga = 1, 1
    finestra.metti_cursore()
    _premi(finestra, wx.WXK_DOWN, ctrl=True)
    assert _premi(finestra, ord("Z"), ctrl=True).endswith("nota: Basso acido MIX8X, in B1, è attaccato a MIX8.")


def test_coi_nomi_nuovi_la_casa_cambia(finestra, monkeypatch):
    import copy
    finestra.griglia.metti(0, 0, _o("Altro", "Boh"))
    finestra.disegna()
    assert "da solo" in finestra.area.GetValue()
    nuova = copy.deepcopy(CACHE)
    nuova["plugin"]["Altro"]["modelli"]["Boh"]["etichette"] = []
    monkeypatch.setattr(wx, "MessageBox", lambda *_a, **_k: wx.OK)
    finestra._nomi_aggiornati((nuova, {"descritti": [], "tolti": []}), None)
    assert "da solo" not in finestra.area.GetValue() and finestra.griglia.soli == set()
