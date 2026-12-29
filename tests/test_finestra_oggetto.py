"""Prove della finestra dell'oggetto, sul desktop nascosto, con i tasti mandati ai gestori.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import math

import pytest
import wx

import finestra_oggetto as fo
import griglia as g
import menu_modulo
import nomi_personali
import storia

FREQ = {"indice": 2, "nome": "Frequency", "min": -54.0, "max": 54.0, "predefinito": 0.0, "testo": "261.63", "unita": " Hz",
        "scatti": False, "base": 1.0594631433486938, "moltiplicatore": 261.6256103515625, "scarto": 0.0, "precisione": 5, "sul_pannello": True, "pulsante": False}
MODO = {"indice": 1, "nome": "Sync mode", "min": 0.0, "max": 1.0, "predefinito": 1.0, "testo": "Hard", "unita": "",
        "scatti": True, "posizioni": ["Soft", "Hard"], "base": 0.0, "moltiplicatore": 1.0, "scarto": 0.0, "precisione": 5,
        "sul_pannello": True, "pulsante": False}
VECCHIO = {"indice": 0, "nome": "#1", "min": 0.0, "max": 1.0, "predefinito": 0.0, "testo": "0", "unita": "",
           "scatti": False, "base": 0.0, "moltiplicatore": 1.0, "scarto": 0.0, "precisione": 5, "sul_pannello": False, "pulsante": False}
RESET = {"indice": 3, "nome": "Reset", "min": 0.0, "max": 1.0, "predefinito": 0.0, "testo": "0", "unita": "",
         "scatti": False, "base": 0.0, "moltiplicatore": 1.0, "scarto": 0.0, "precisione": 5, "sul_pannello": True, "pulsante": True}
DESCRIZIONE = {"parametri": [VECCHIO, MODO, FREQ, RESET],
               "ingressi": [{"indice": 0, "nome": "V/Oct"}, {"indice": 1, "nome": "#2"}], "uscite": [{"indice": 0, "nome": "Sine"}]}


def _tasto(codice, ctrl=False, alt=False, shift=False):
    evento = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
    evento.SetKeyCode(codice)
    evento.SetControlDown(ctrl)
    evento.SetAltDown(alt)
    evento.SetShiftDown(shift)
    return evento


@pytest.fixture
def apri(app_wx, senza_avvisi, monkeypatch):
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    aperte = []

    def crea(vivo=None, oggetto=None, griglia=None, scollega=None, descrizione=DESCRIZIONE, colora=None, **altro):
        oggetto = oggetto or g.Oggetto("Fundamental", "VCO", "VCO", id=7)
        nomi = nomi_personali.vuoti()
        salvati = []
        finestra = fo.FinestraOggetto(None, oggetto, "B2", descrizione, nomi, vivo=vivo, salva_nomi=lambda: salvati.append(1),
                                      griglia=griglia, scollega=scollega, colora=colora, **altro)
        finestra.guardia.grazia = 0
        finestra.salvati = salvati
        aperte.append(finestra)
        return finestra
    yield crea
    # Dall'ultima alla prima: distruggendole dalla prima, wx può cadere con una violazione d'accesso.
    for finestra in reversed(aperte):
        finestra.Destroy()
    # I dialoghi si cancellano davvero al primo momento d'ozio: senza, wx si lamenta all'uscita.
    wx.SafeYield(None, True)


def _premi(finestra, codice, **modificatori):
    finestra.tasto_lista(_tasto(codice, **modificatori))
    return finestra.ultimo_annuncio


def _retro(finestra):
    finestra.schede.SetSelection(1)
    assert finestra.albero.GetRootItem().IsOk()


def _scegli(finestra, nome):
    posizione = next(i for i, p in enumerate(finestra.visibili) if p["nome"] == nome)
    finestra.lista.SetSelection(posizione)


def test_testo_del_valore():
    assert fo.testo_del_valore(FREQ, 0.0) == "261.63"
    assert fo.testo_del_valore(FREQ, 1.0) == "277.18"
    assert fo.testo_del_valore(MODO, 0.0) == "Soft"
    assert fo.testo_del_valore(VECCHIO, -0.0) == "0"


def test_nuovo_valore():
    p = dict(FREQ, valore=0.0)
    assert fo.nuovo_valore(p, wx.WXK_RIGHT) == pytest.approx(1.08)
    assert fo.nuovo_valore(p, wx.WXK_RIGHT, shift=True) == pytest.approx(10.8)
    assert fo.nuovo_valore(p, wx.WXK_LEFT, ctrl=True) == pytest.approx(-0.108)
    # Dalla 1.18.0 Ctrl+Shift va di un decimillesimo dell'intervallo: prima faceva come Shift.
    assert fo.nuovo_valore(p, wx.WXK_RIGHT, shift=True, ctrl=True) == pytest.approx(0.0108)
    assert fo.nuovo_valore(p, wx.WXK_LEFT, shift=True, ctrl=True) == pytest.approx(-0.0108)
    assert fo.nuovo_valore(p, wx.WXK_PAGEDOWN) == pytest.approx(-10.8)
    # Issue 7: i tasti in alto alzano, Home al massimo come Pagina su; Fine al minimo.
    assert fo.nuovo_valore(p, wx.WXK_HOME) == 54.0
    assert fo.nuovo_valore(p, wx.WXK_END) == -54.0
    assert fo.nuovo_valore(dict(p, valore=53.5), wx.WXK_PAGEUP) == 54.0
    interruttore = dict(MODO, valore=0.0)
    assert fo.nuovo_valore(interruttore, wx.WXK_RIGHT, shift=True) == 1
    ottave = {"min": -4.0, "max": 4.0, "valore": 0.0, "scatti": True}
    assert fo.nuovo_valore(ottave, wx.WXK_RIGHT) == 1
    assert fo.nuovo_valore(ottave, wx.WXK_LEFT, shift=True) == -4.0
    # A scatti, con Ctrl, sempre di uno.
    assert fo.nuovo_valore(ottave, wx.WXK_LEFT, shift=True, ctrl=True) == -1
    assert fo.nuovo_valore(interruttore, wx.WXK_RIGHT, shift=True, ctrl=True) == 1
    assert fo.nuovo_valore(p, ord("A")) is None


def test_controlli_senza_rack(apri, monkeypatch, suonati):
    finestra = apri()
    assert [finestra.schede.GetPageText(i) for i in range(2)] == ["Fronte: pannello", "Retro: cavi"]
    assert finestra.schede.GetSelection() == 0
    # Il parametro senza controllo sul pannello non si vede.
    assert [p["nome"] for p in finestra.visibili] == ["Sync mode", "Frequency", "Reset"]
    assert finestra.lista.GetString(1) == "Frequency: 261.63 Hz"
    _scegli(finestra, "Frequency")
    assert _premi(finestra, wx.WXK_PAGEUP) == "488.21 Hz"
    assert finestra.oggetto.valori[2] == pytest.approx(10.8)
    assert finestra.lista.GetString(1) == "Frequency: 488.21 Hz"
    assert _premi(finestra, wx.WXK_HOME) == "5919.9 Hz"
    assert _premi(finestra, wx.WXK_RIGHT).startswith("Massimo")
    # Alt+Invio toglie anche dalla coda il carattere di sistema, quello dell'avviso di Windows.
    tolti = []
    monkeypatch.setattr(fo, "togli_carattere_di_sistema", tolti.append)
    assert _premi(finestra, wx.WXK_RETURN, alt=True) == "261.63 Hz"
    assert tolti == [finestra.lista]
    _scegli(finestra, "Sync mode")
    assert _premi(finestra, wx.WXK_LEFT) == "Soft"
    assert _premi(finestra, wx.WXK_SPACE) == "Hard"
    _scegli(finestra, "Reset")
    assert finestra.lista.GetString(2) == "Reset, pulsante"
    assert _premi(finestra, wx.WXK_SPACE) == "Il pulsante si preme solo con Rack in funzione"
    assert suonati == ["limite_parametro", "valore_iniziale", "pulsante_premuto", "azione_impossibile"]


def test_nascosti_e_nomi(apri, monkeypatch):
    finestra = apri()

    class Scelta:
        def __init__(self, genitore, titolo, voci, scelti):
            assert voci == [(0, "#1: 0")]

        def ShowModal(self):
            return wx.ID_OK

        def scelti(self):
            return {0}

        def Destroy(self):
            pass
    monkeypatch.setattr(fo, "DialogoNascosti", Scelta)
    finestra.scegli_nascosti()
    assert [p["nome"] for p in finestra.visibili] == ["#1", "Sync mode", "Frequency", "Reset"]
    assert finestra.lista.GetString(0) == "#1: 0, nascosto"
    assert nomi_personali.mostrati(finestra.nomi, "Fundamental", "VCO") == {0}

    class Nome:
        def __init__(self, *argomenti, **opzioni):
            pass

        def ShowModal(self):
            return wx.ID_OK

        def GetValue(self):
            return "Modo vecchio"

        def Destroy(self):
            pass
    monkeypatch.setattr(fo.wx, "TextEntryDialog", Nome)
    finestra.lista.SetSelection(0)
    _premi(finestra, wx.WXK_F2)
    assert finestra.lista.GetString(0) == "Modo vecchio: 0, nascosto"
    assert len(finestra.salvati) == 2
    # Le prese senza nome diventano Ingresso 2; nell'albero, sotto Ingressi e Uscite.
    _retro(finestra)
    radice = finestra.albero.GetRootItem()
    ingressi, _cookie = finestra.albero.GetFirstChild(radice)
    assert finestra.albero.GetItemText(ingressi) == "Ingressi, 2"
    _prima, cookie = finestra.albero.GetFirstChild(ingressi)
    seconda, _cookie = finestra.albero.GetNextChild(ingressi, cookie)
    assert finestra.albero.GetItemText(seconda) == "Ingresso 2, nessun cavo"


class VivoFinto:
    stato_rack = "in funzione"

    def __init__(self):
        self.chiamate = []
        self.porte = []

    def menu(self, oggetto, richiamo):
        richiamo([], None)

    def menu_dei_controlli(self, oggetto, richiamo):
        richiamo(set(), None)

    def info(self, oggetto, richiamo):
        parametri = [dict(p, valore=p["predefinito"]) for p in DESCRIZIONE["parametri"]]
        parametri[2]["testo"] = "261.63"
        ingressi = [{"indice": 0, "nome": "V/Oct", "collegato": True}, {"indice": 1, "nome": "#2", "collegato": False}]
        richiamo({"parametri": parametri, "ingressi": ingressi, "uscite": DESCRIZIONE["uscite"]}, None)

    def param(self, oggetto, indice, richiamo, valore=None, testo=None, cerca=None):
        self.chiamate.append(("param", indice, valore, testo))
        self.cerca = cerca
        if testo == "boh":
            richiamo({"valore": 12.0, "testo": "440", "unita": " Hz"}, None)
            return
        richiamo({"valore": 12.0 if testo else valore, "testo": "440" if testo else "R", "unita": " Hz"}, None)

    def premi(self, oggetto, indice, minimo, massimo, richiamo):
        self.chiamate.append(("premi", indice, minimo, massimo))
        richiamo({"valore": minimo}, None)

    def letture(self, oggetto, richiamo):
        self.chiamate.append(("letture",))
        self.richiamo_letture = richiamo

    def smetti_di_osservare(self):
        self.chiamate.append(("smetti",))

    def periferiche(self, oggetto, richiamo):
        richiamo([dict(p) for p in self.porte], None)

    def campi(self, oggetto, richiamo):
        richiamo([], None)

    def periferica(self, oggetto, indice, richiamo, **scelte):
        self.chiamate.append(("periferica", indice, scelte))
        porta = dict(self.porte[indice], **scelte)
        if "driver" in scelte:
            porta["dispositivo"] = -1
        self.porte[indice] = porta
        richiamo(dict(porta), None)


def test_controlli_con_rack(apri, monkeypatch, suonati):
    vivo = VivoFinto()
    finestra = apri(vivo=vivo)
    # Sul Fronte l'albero resta vuoto anche quando Rack risponde: riempirlo manderebbe a NVDA
    # il fuoco dell'albero nascosto.
    assert not finestra.albero.GetRootItem().IsOk()
    _retro(finestra)
    assert finestra.albero.GetItemText(finestra.albero.GetFirstChild(finestra.albero.GetFirstChild(finestra.albero.GetRootItem())[0])[0]) == "V/Oct, collegata"
    _scegli(finestra, "Frequency")
    assert _premi(finestra, wx.WXK_RIGHT) == "R Hz"
    assert vivo.chiamate[-1] == ("param", 2, pytest.approx(1.08), None)
    # Destra e Sinistra chiedono a Rack di proseguire finché il testo cambia; con Ctrl no.
    assert vivo.cerca == pytest.approx(1.08)
    _premi(finestra, wx.WXK_LEFT, ctrl=True)
    assert vivo.cerca is None
    # Ctrl+Shift, un decimillesimo dell'intervallo, nemmeno.
    _premi(finestra, wx.WXK_RIGHT, ctrl=True, shift=True)
    assert vivo.chiamate[-1] == ("param", 2, pytest.approx(0.9828), None) and vivo.cerca is None

    scritti = ["440", "boh"]

    class Valore:
        def __init__(self, *argomenti, **opzioni):
            pass

        def ShowModal(self):
            return wx.ID_OK

        def GetValue(self):
            return scritti.pop(0)

        def Destroy(self):
            pass
    monkeypatch.setattr(fo.wx, "TextEntryDialog", Valore)
    assert _premi(finestra, wx.WXK_RETURN) == "440 Hz"
    assert vivo.chiamate[-1] == ("param", 2, None, "440")
    assert _premi(finestra, wx.WXK_RETURN) == "boh non accettato, resta 440 Hz"
    _scegli(finestra, "Reset")
    assert _premi(finestra, wx.WXK_SPACE) == "Reset premuto"
    assert vivo.chiamate[-1] == ("premi", 3, 0.0, 1.0)
    assert suonati == ["valore_scritto", "valore_scritto", "azione_impossibile", "pulsante_premuto"]


def _figli(albero, voce):
    figli, (figlio, cookie) = [], albero.GetFirstChild(voce)
    while figlio.IsOk():
        figli.append(figlio)
        figlio, cookie = albero.GetNextChild(voce, cookie)
    return figli


def test_cavi_nel_retro(apri):
    griglia = g.Griglia()
    vco = g.Oggetto("Fundamental", "VCO", "VCO", ingressi=DESCRIZIONE["ingressi"], uscite=DESCRIZIONE["uscite"])
    lfo = g.Oggetto("Fundamental", "LFO", "LFO", uscite=[{"indice": 0, "nome": "Tri"}])
    griglia.metti(1, 1, vco)
    griglia.metti(0, 0, lfo)
    griglia.collega(lfo, 0, vco, 0)
    griglia.collega(vco, 0, vco, 1)
    tolti = []

    def scollega(cavo):
        tolti.append(cavo)
        griglia.scollega(cavo)
        return "tolto"
    finestra = apri(oggetto=vco, griglia=griglia, scollega=scollega)
    _retro(finestra)
    albero = finestra.albero
    ingressi, uscite = _figli(albero, albero.GetRootItem())
    v_oct, fm = _figli(albero, ingressi)
    assert albero.GetItemText(v_oct) == "V/Oct, collegata"
    assert [albero.GetItemText(c) for c in _figli(albero, v_oct)] == ["V/Oct da A1 LFO, Out Tri, cavo nero"]
    assert [albero.GetItemText(c) for c in _figli(albero, fm)] == ["Ingresso 2 da B2 VCO, Out Sine, cavo nero"]
    (sine,) = _figli(albero, uscite)
    assert [albero.GetItemText(c) for c in _figli(albero, sine)] == ["Sine verso B2 VCO, In Ingresso 2, cavo nero"]
    # Canc su una presa lo spiega; sul cavo lo toglie, e il fuoco torna sulla presa.
    albero.SelectItem(v_oct)
    finestra.tasto_albero(_tasto(wx.WXK_DELETE))
    assert finestra.ultimo_annuncio.startswith("Canc toglie un cavo")
    albero.SelectItem(_figli(albero, v_oct)[0])
    finestra.tasto_albero(_tasto(wx.WXK_DELETE))
    assert finestra.ultimo_annuncio == "tolto" and len(tolti) == 1 and tolti[0].da is lfo
    assert albero.GetItemText(albero.GetSelection()) == "V/Oct, nessun cavo"


def test_un_cavo_su_se_stesso_tiene_il_fuoco_dalla_sua_parte(apri):
    """Dalla revisione della 2.15.0: il cavo sta sotto due prese, e rileggendo l'albero il fuoco saltava
    dall'ingresso all'uscita; ora da lì dipende quale capo si taglia."""
    griglia = g.Griglia()
    vco = g.Oggetto("Fundamental", "VCO", "VCO", ingressi=DESCRIZIONE["ingressi"], uscite=DESCRIZIONE["uscite"])
    griglia.metti(1, 1, vco)
    griglia.collega(vco, 0, vco, 1)
    finestra = apri(oggetto=vco, griglia=griglia)
    _retro(finestra)
    albero = finestra.albero
    for ramo, posto in ((0, 1), (1, 0)):
        presa = _figli(albero, _figli(albero, albero.GetRootItem())[ramo])[posto]
        albero.SelectItem(_figli(albero, presa)[0])
        prima = albero.GetItemText(albero.GetSelection())
        finestra.mostra_prese()
        assert albero.GetItemText(albero.GetSelection()) == prima
    assert prima.startswith("Sine verso B2 VCO")


def test_menu_del_cavo_nel_retro(apri, monkeypatch):
    """Il tasto Applicazioni sul Retro: il menu del cavo, o di tutti i cavi della presa."""
    griglia = g.Griglia()
    vco = g.Oggetto("Fundamental", "VCO", "VCO", ingressi=DESCRIZIONE["ingressi"], uscite=DESCRIZIONE["uscite"])
    lfo = g.Oggetto("Fundamental", "LFO", "LFO", uscite=[{"indice": 0, "nome": "Tri"}])
    griglia.metti(1, 1, vco)
    griglia.metti(0, 0, lfo)
    primo, _ = griglia.collega(vco, 0, vco, 0)
    secondo, _ = griglia.collega(vco, 0, vco, 1)
    colorati, tolti, menu = [], [], []

    def colora(cavi, colore):
        colorati.append((list(cavi), colore))
        for cavo in cavi:
            cavo.colore = colore
        return f"colorati {len(cavi)}"

    def scollega(cavo):
        tolti.append(cavo)
        griglia.scollega(cavo)
        return "tolto"
    finestra = apri(oggetto=vco, griglia=griglia, scollega=scollega, colora=colora)
    _retro(finestra)
    albero = finestra.albero
    ingressi, uscite = _figli(albero, albero.GetRootItem())
    (sine,) = _figli(albero, uscite)

    def finto_menu(_finestra, _controllo, cavi, togli=True, sue=()):
        assert not sue
        menu.append((list(cavi), togli))
        return risposta[0]
    monkeypatch.setattr(fo.testi_cavi, "menu_del_cavo", finto_menu)
    # Sulla presa con due cavi: il colore va a tutti e due.
    risposta = [("colore", "#8b4ade")]
    albero.SelectItem(sine)
    finestra.menu_albero(None)
    assert menu[-1] == ([primo, secondo], True)
    assert colorati[-1] == ([primo, secondo], "#8b4ade") and finestra.ultimo_annuncio == "colorati 2"
    # L'albero si rifà coi colori nuovi, e il fuoco resta sulla presa.
    assert albero.GetItemText(albero.GetSelection()) == "Sine, 2 cavi"
    assert [albero.GetItemText(c) for c in _figli(albero, albero.GetSelection())] == [
        "Sine verso B2 VCO, In V/Oct, cavo viola", "Sine verso B2 VCO, In Ingresso 2, cavo viola"]
    # Su un cavo solo: Togli lo toglie.
    risposta = [("togli", None)]
    ingressi, _uscite = _figli(albero, albero.GetRootItem())
    v_oct, _fm = _figli(albero, ingressi)
    albero.SelectItem(_figli(albero, v_oct)[0])
    finestra.menu_albero(None)
    assert menu[-1] == ([primo], True) and tolti == [primo] and finestra.ultimo_annuncio == "tolto"
    # Una presa senza cavi lo dice, senza menu.
    albero.SelectItem(albero.GetSelection())
    ingressi, _uscite = _figli(albero, albero.GetRootItem())
    v_oct, _fm = _figli(albero, ingressi)
    albero.SelectItem(v_oct)
    quanti = len(menu)
    finestra.menu_albero(None)
    assert len(menu) == quanti and finestra.ultimo_annuncio == "Nessun cavo su questa presa"


def test_ctrl_f1_apre_il_manuale(apri, monkeypatch):
    finestra = apri()
    chiesti = []
    assert not _rapido(finestra, monkeypatch, wx.WXK_F1, finestra.lista, ctrl=True)
    assert finestra.ultimo_annuncio == "Questo comando si usa dalla griglia"
    # Dalla 3.3.2 lo cerca e lo dice la finestra principale, come nella griglia; un oggetto col suo nome si dice con quello.
    finestra.principale = type("Principale", (), {"dici_manuale": lambda _io, *che: chiesti.append(che)})()
    assert not _rapido(finestra, monkeypatch, wx.WXK_F1, finestra.lista, ctrl=True)
    finestra.oggetto.proprio = "Basso"
    assert not _rapido(finestra, monkeypatch, wx.WXK_F1, finestra.lista, ctrl=True)
    assert chiesti == [("Fundamental", "VCO", "VCO"), ("Fundamental", "VCO", "Basso")]
    # F1 senza Ctrl prosegue.
    assert _rapido(finestra, monkeypatch, wx.WXK_F1, finestra.lista)


def _misura(minimo, massimo, adesso=None, **altro):
    return {"adesso": massimo if adesso is None else adesso, "min": minimo, "max": massimo, "media": (minimo + massimo) / 2, "salite": 0, "frequenza": None,
            "due_livelli": False, **altro}


def _led(nome, valore=1.0):
    """Un LED bianco, fermo, come lo descrive il ponte."""
    return {"nome": nome, "basi": ["#ffffff"], "adesso": valore, "min": valore, "max": valore, "frequenza": None, "cambiato_da": None,
            "colori": ["#ffffff"] if valore else [], "colore": "#ffffff" if valore else None, "controllo": None, "vicino": None, "x": 10.0, "y": 10.0}


def _presa(tipo, indice, nome, *misure, collegato=True):
    return {"tipo": tipo, "indice": indice, "nome": nome, "collegato": collegato, "attaccato": False, "canali": len(misure), "misure": list(misure)}


def test_righe_display():
    dati = {"testi": ["Windows MIDI", "", "riga uno\nriga due"],
            "led": [_led("Phase", 0.4), _led("Gate", 0.0), _led("Reset", 0.0)],
            "prese": [_presa("ingresso", 0, "Gate", _misura(10.0, 10.0)), _presa("ingresso", 1, "FM"),
                      _presa("uscita", 0, "Sine", _misura(-5.0, 5.0, frequenza=261.63)), _presa("uscita", 1, "", *[_misura(0.1, 2.3)] * 4)]}
    # Prima le uscite, poi gli ingressi; una presa non ancora misurata aspetta la lettura dopo.
    def nome(_tipo, indice, nome_rack):
        return nome_rack or f"Uscita {indice + 1}"
    testi, prese = ["Windows MIDI", "riga uno", "riga due"], ["Out Sine: da -5 a 5 V, 261.6 Hz", "Out Uscita 2: 4 canali, il primo: ora 2.3 V, fra 0.1 e 2.3 V", "In Gate: acceso, 10 V"]
    assert fo.righe_display(dati, nome) == [*testi, "Phase: LED bianco, fisso al 40%", "Gate: LED bianco, spento", "Reset: LED bianco, spento", *prese]
    # La voce degli spenti dice soltanto quanti sono.
    assert fo.righe_display(dati, nome, alla_voce=True) == [*testi, "Phase: LED bianco, fisso al 40%", "Altri 2 LED spenti", *prese]
    assert fo.righe_display({"testi": [], "led": [], "prese": []}, None) == ["Nessun display e nessun LED da leggere"]


def test_display_dal_vivo(apri, monkeypatch):
    vivo = VivoFinto()
    braille = []
    finestra = apri(vivo=vivo)
    finestra.braille = braille.append
    assert finestra.display.GetValue() == "Leggo i display..."
    assert vivo.chiamate.count(("letture",)) == 1
    # Finché Rack non risponde non si chiede di nuovo.
    finestra.chiedi_letture()
    assert vivo.chiamate.count(("letture",)) == 1
    # Alla prima risposta le prese collegate non sono ancora misurate: un modulo che non mostra altro aspetta la seconda.
    vivo.richiamo_letture({"testi": [], "led": [], "prese": [_presa("uscita", 0, "Sine")], "completa": False}, None)
    assert finestra.display.GetValue() == "Leggo i display..."
    finestra.chiedi_letture()
    righe = {"testi": ["No device"], "led": [_led("Phase", 0.5)],
             "prese": [_presa("uscita", 0, "Sine", _misura(-5.0, 5.0, frequenza=261.63))], "completa": True}
    vivo.richiamo_letture(righe, None)
    assert finestra.display.GetValue() == "No device\nPhase: LED bianco, fisso al 50%\nOut Sine: da -5 a 5 V, 261.6 Hz\n[B]5"
    # Il cursore sulla terza riga, colonna 4: cambia la seconda e la terza, e resta lì.
    finestra.display.SetInsertionPoint(finestra.display.XYToPosition(4, 2))
    monkeypatch.setattr(fo.wx.Window, "FindFocus", staticmethod(lambda: finestra.display))
    finestra._annota_riga()
    finestra.chiedi_letture()
    righe["led"][0] = _led("Phase")
    righe["prese"][0]["misure"][0]["frequenza"] = 440.0
    vivo.richiamo_letture(righe, None)
    assert finestra.display.GetValue() == "No device\nPhase: LED bianco, fisso\nOut Sine: da -5 a 5 V, 440 Hz\n[B]"
    assert finestra.display.PositionToXY(finestra.display.GetInsertionPoint())[1:] == (4, 2)
    # La riga sotto il cursore è cambiata dall'ultimo tasto: va al braille, a ogni giro.
    assert braille == ["Out Sine: da -5 a 5 V, 440 Hz"]
    finestra.chiedi_letture()
    vivo.richiamo_letture(righe, None)
    assert len(braille) == 2
    # Dopo un tasto NVDA mostra la riga nuova: niente più messaggi.
    finestra._annota_riga()
    finestra.chiedi_letture()
    vivo.richiamo_letture(righe, None)
    assert len(braille) == 2
    # Con una riga in più si riscrive tutto, col cursore sulla sua riga.
    righe["testi"].append("48000 Hz")
    finestra.chiedi_letture()
    vivo.richiamo_letture(righe, None)
    assert finestra.display.GetNumberOfLines() == 5
    assert finestra.display.PositionToXY(finestra.display.GetInsertionPoint())[2] == 2
    # Sul Retro non si chiede niente; chiudendo, il Bridge smette di osservare.
    finestra.schede.SetSelection(1)
    finestra.chiedi_letture()
    assert vivo.chiamate.count(("letture",)) == 6
    finestra.smetti_display()
    assert vivo.chiamate[-1] == ("smetti",)


AUDIO = {"indice": 0, "tipo": "audio", "driver": 6, "nome_driver": "WASAPI", "dispositivo": -1,
         "drivers": [{"id": 6, "nome": "WASAPI"}, {"id": 7, "nome": "ASIO"}],
         "dispositivi": [{"id": 0, "nome": "Cuffie"}, {"id": 1, "nome": "Altoparlanti"}], "frequenze": [], "blocchi": []}
MIDI = {"indice": 1, "tipo": "midi", "ingresso": True, "driver": 4, "nome_driver": "Windows MIDI", "dispositivo": -1,
        "drivers": [{"id": 4, "nome": "Windows MIDI"}], "dispositivi": [], "canale": -1,
        "canali": [{"id": -1, "nome": "All channels"}, {"id": 0, "nome": "Channel 1"}]}


def test_scelte_periferiche():
    scelte = fo.scelte_periferiche([AUDIO, dict(AUDIO, frequenze=[44100.0, 48000.0], blocchi=[256], frequenza=48000.0, blocco=256), MIDI])
    assert [(s["etichetta"], s["campo"]) for s in scelte] == [
        ("Audio 1", "driver"), ("Audio 1", "dispositivo"),
        ("Audio 2", "driver"), ("Audio 2", "dispositivo"), ("Audio 2", "frequenza"), ("Audio 2", "blocco"),
        ("MIDI in", "driver"), ("MIDI in", "dispositivo"), ("MIDI in", "canale")]
    assert fo.testo_periferica(AUDIO, "dispositivo") == "nessun dispositivo"
    assert fo.opzioni_periferica(dict(AUDIO, frequenze=[48000.0]), "frequenza") == [("48000 Hz", 48000.0)]


def test_periferiche_nel_fronte(apri, monkeypatch):
    vivo = VivoFinto()
    vivo.porte = [dict(AUDIO), dict(MIDI)]
    finestra = apri(vivo=vivo)
    righe = [finestra.lista.GetString(i) for i in range(finestra.lista.GetCount())]
    assert righe[len(finestra.visibili):] == [
        "Audio, driver: WASAPI", "Audio, dispositivo: nessun dispositivo",
        "MIDI in, driver: Windows MIDI", "MIDI in, dispositivo: nessun dispositivo", "MIDI in, canale: All channels"]
    # Destra passa alla scelta seguente, e la selezione resta sulla riga.
    finestra.lista.SetSelection(len(finestra.visibili) + 1)
    assert _premi(finestra, wx.WXK_RIGHT) == "Cuffie"
    assert vivo.chiamate[-1] == ("periferica", 0, {"dispositivo": 0})
    assert finestra.lista.GetStringSelection() == "Audio, dispositivo: Cuffie"
    assert _premi(finestra, wx.WXK_END) == "Altoparlanti"
    assert _premi(finestra, wx.WXK_RIGHT) == "Ultima scelta. Altoparlanti"
    # Invio apre il pop-up, con la scelta in uso segnata.
    visti = []

    def scegli(genitore, titolo, rami):
        visti.append((titolo, rami))
        return 0
    monkeypatch.setattr(fo.testi_cavi, "scegli", scegli)
    finestra.lista.SetSelection(len(finestra.visibili) + 4)
    _premi(finestra, wx.WXK_RETURN)
    assert visti[0][0] == "MIDI in, canale"
    assert visti[0][1][0][1] == [("All channels, in uso", -1), ("Channel 1", 0)]
    assert vivo.chiamate[-1] == ("periferica", 1, {"canale": 0})
    assert finestra.ultimo_annuncio == "Channel 1"


class VivoMidiToCV(VivoFinto):
    """Un MIDI to CV coi suoi dati, monofonico, col pitch bend spento."""

    def __init__(self):
        super().__init__()
        self.dati = {"channels": 1, "monoMode": 0, "polyMode": 0, "pwRange": 0.0, "smooth": True, "midi": {"driver": 5371}}

    def info(self, oggetto, richiamo):
        richiamo({"parametri": [], "ingressi": [], "uscite": [], "dati": dict(self.dati)}, None)

    def opzioni(self, oggetto, scelte, richiamo, ricorda=True):
        self.chiamate.append(("opzioni", scelte))
        self.dati.update(scelte)
        richiamo(dict(self.dati), None)


def test_voci_del_menu_nel_fronte(apri, monkeypatch):
    vivo = VivoMidiToCV()
    finestra = apri(vivo=vivo, oggetto=g.Oggetto("Core", "MIDIToCVInterface", "MIDI to CV", id=9))
    righe = [finestra.lista.GetString(i) for i in range(finestra.lista.GetCount())]
    assert righe[-5:] == ["Polyphony channels: Monophonic", "Monophonic priority: Last", "Polyphony allocation: Rotate",
                          "Pitch bend range: Off", "Smooth pitch/mod wheel: On"]
    finestra.lista.SetSelection(finestra.lista.GetCount() - 5)
    assert _premi(finestra, wx.WXK_RIGHT) == "2"
    assert vivo.chiamate[-1] == ("opzioni", {"channels": 2})
    assert finestra.lista.GetStringSelection() == "Polyphony channels: 2"
    assert _premi(finestra, wx.WXK_END) == "16"
    visti = []

    def scegli(genitore, titolo, rami):
        visti.append((titolo, rami))
        return 2.0
    monkeypatch.setattr(fo.testi_cavi, "scegli", scegli)
    finestra.lista.SetSelection(finestra.lista.GetCount() - 2)
    _premi(finestra, wx.WXK_RETURN)
    assert visti[0][0] == "Pitch bend range"
    assert visti[0][1][0][1][:3] == [("Off, in uso", 0.0), ("1 semitone", 1.0), ("2 semitones", 2.0)]
    assert vivo.chiamate[-1] == ("opzioni", {"pwRange": 2.0})
    assert finestra.ultimo_annuncio == "2 semitones"


def _voce(testo, posto, **altro):
    return {"tipo": "voce", "testo": testo, "posto": posto, **altro}


def _voci_di_prova(sovracampionamento="x4"):
    scelte = [_voce(t, i, **({"spuntata": True} if t == sovracampionamento else {})) for i, t in enumerate(("Off", "x2", "x4", "x8"))]
    return [
        {"tipo": "separatore", "posto": 0},
        {"tipo": "sottomenu", "testo": "Hardware compatibility", "posto": 1,
         "voci": [_voce("Remove DC from pulse", 0, spuntata=True), _voce("Limit pulsewidth (5%-95%)", 1, spuntata=True)]},
        {"tipo": "sottomenu", "testo": "Oversampling", "posto": 2, "destra": sovracampionamento, "voci": scelte},
        {"tipo": "separatore", "posto": 3},
        _voce("Reset MIDI (Panic)", 4),
        {"tipo": "cursore", "testo": "Oscillator Drift", "posto": 5, "valore": "0", "unita": "%", "completo": "Oscillator Drift: 0%"},
    ]


class VivoMenu(VivoFinto):
    """Un modulo col menu: un sottomenu di interruttori, una scelta, un'azione e un cursore."""

    def __init__(self):
        super().__init__()
        self.sovracampionamento = "x4"

    def menu(self, oggetto, richiamo):
        richiamo(_voci_di_prova(self.sovracampionamento), None)

    def scegli_menu(self, oggetto, voce, richiamo, valore=None):
        self.chiamate.append(("scegli_menu", list(voce["percorso"]), voce["testo"], valore))
        if voce["testo"] == "rotta":
            richiamo(None, "il menu è cambiato")
            return
        if voce["percorso"][0] == 2:
            self.sovracampionamento = voce["testo"]
        richiamo({"voci": _voci_di_prova(self.sovracampionamento), "modulo": {"data": {"oversampling": voce["testo"]}}}, None)


def test_menu_del_modulo_nel_fronte(apri, monkeypatch, suonati):
    vivo = VivoMenu()
    finestra = apri(vivo=vivo)
    righe = [finestra.lista.GetString(i) for i in range(finestra.lista.GetCount())]
    assert righe[-5:] == ["Menu del modulo, 4 voci", "Hardware compatibility, sottomenu", "Oversampling: x4", "Reset MIDI (Panic)",
                          "Oscillator Drift: 0%"]
    fine = finestra.lista.GetCount()
    # Destra passa alla scelta seguente, e la riga resta sotto il cursore.
    finestra.lista.SetSelection(fine - 3)
    assert _premi(finestra, wx.WXK_RIGHT) == "Oversampling: x8"
    assert vivo.chiamate[-1] == ("scegli_menu", [2, 3], "x8", None)
    assert finestra.lista.GetStringSelection() == "Oversampling: x8"
    assert finestra.dati_modulo == {"oversampling": "x8"}
    assert _premi(finestra, wx.WXK_RIGHT) == "Ultima scelta. Oversampling: x8"
    assert _premi(finestra, wx.WXK_HOME) == "Oversampling: Off"
    # Invio su un'azione la esegue.
    finestra.lista.SetSelection(fine - 2)
    assert _premi(finestra, wx.WXK_RETURN) == "Reset MIDI (Panic), fatto"
    assert vivo.chiamate[-1] == ("scegli_menu", [4], "Reset MIDI (Panic)", None)
    # Invio su un cursore chiede il valore.

    class Valore:
        def __init__(self, *argomenti, **opzioni):
            pass

        def ShowModal(self):
            return wx.ID_OK

        def GetValue(self):
            return " 5 "

        def Destroy(self):
            pass
    monkeypatch.setattr(fo.wx, "TextEntryDialog", Valore)
    finestra.lista.SetSelection(fine - 1)
    _premi(finestra, wx.WXK_RETURN)
    assert vivo.chiamate[-1] == ("scegli_menu", [5], "Oscillator Drift", "5")
    # Il menu finto, come Rack con un testo che non capisce, lascia il valore dov'era.
    assert finestra.ultimo_annuncio == "5 non accettato, resta 0%" and suonati[-1] == "azione_impossibile"
    monkeypatch.setattr(Valore, "GetValue", lambda _s: "0 %")
    _premi(finestra, wx.WXK_RETURN)
    assert finestra.ultimo_annuncio == "Oscillator Drift: 0%"
    # Il titolo apre tutto il menu; il sottomenu solo le sue voci.
    visti = []

    def pop_up(_finestra, voci):
        visti.append(voci)
        return voci[-1] if voci[-1].get("tipo") == "voce" else None
    monkeypatch.setattr(fo.FinestraOggetto, "_pop_up_del_menu", pop_up)
    finestra.lista.SetSelection(fine - 5)
    _premi(finestra, wx.WXK_RETURN)
    assert [v.get("testo") for v in visti[-1]][-2:] == ["Reset MIDI (Panic)", "Oscillator Drift"]
    finestra.lista.SetSelection(fine - 4)
    _premi(finestra, wx.WXK_RETURN)
    assert [v["percorso"] for v in visti[-1]] == [[1, 0], [1, 1]]
    assert vivo.chiamate[-1] == ("scegli_menu", [1, 1], "Limit pulsewidth (5%-95%)", None)
    # Il tasto Applicazioni su una voce sola la mostra in un pop-up.
    finestra.lista.SetSelection(fine - 2)
    finestra.menu_lista(None)
    assert [v["testo"] for v in visti[-1]] == ["Reset MIDI (Panic)"]
    # Un rifiuto di Rack si dice.
    finestra.esegui_voce_menu({"tipo": "voce", "testo": "rotta", "percorso": [9]})
    assert finestra.ultimo_annuncio == "La voce non è cambiata: il menu è cambiato"
    assert suonati[-1] == "azione_impossibile"
    # La risposta chiude l'attesa; una voce che tarda fa avvisare dove cercare il dialogo, una volta.
    assert finestra._voce_in_attesa is None
    finestra._voce_in_attesa = fo.time.monotonic() - 3
    finestra._battito()
    assert "Alt+Tab" in finestra.ultimo_annuncio and finestra._voce_in_attesa is None


def test_il_cursore_parte_dalla_prima_riga(apri):
    """In un modulo senza parametri la riga del preset è la prima ad arrivare, e poi finisce in fondo: il cursore non la
    segue, finché chi usa la finestra non lo sposta."""
    finestra = apri(oggetto=g.Oggetto("Core", "Notes", "Notes", id=3), principale=object())
    finestra.parametri = []
    finestra.mostra_parametri()
    finestra._cursore_lasciato = 0
    finestra.lista.SetSelection(0)
    assert finestra.lista.GetStringSelection().startswith("Preset del modulo")
    finestra.campi_testo = [{"indice": 0, "etichetta": "Testo", "testo": "Basso", "multiriga": True}]
    finestra.mostra_parametri()
    assert finestra.lista.GetSelection() == 0 and finestra.lista.GetStringSelection().endswith("Basso")
    # Spostato, resta sulla sua riga anche quando ne arrivano altre.
    finestra.lista.SetSelection(1)
    finestra.campi_testo = [*finestra.campi_testo, {"indice": 1, "etichetta": "Altro", "testo": "", "multiriga": False}]
    finestra.mostra_parametri()
    assert finestra.lista.GetSelection() == 2 and finestra.lista.GetStringSelection().startswith("Preset del modulo")


def test_con_rack_caduto_il_fronte_legge_l_oggetto(apri):
    """Rack caduto a finestra aperta: dopo un preset o Ctrl+Z i valori vengono dall'oggetto, e dalla patch da cui viene."""
    oggetto = g.Oggetto("Fundamental", "VCO", "VCO", id=7, salvato={"params": [{"id": 2, "value": 1.5}]})
    vivo = VivoFinto()
    finestra = apri(vivo=vivo, oggetto=oggetto)
    vivo.stato_rack = "caduto"
    chiamate = len(vivo.chiamate)
    finestra.ricarica()
    valore = lambda: next(p["valore"] for p in finestra.parametri if p["indice"] == 2)  # noqa: E731
    assert valore() == 1.5 and len(vivo.chiamate) == chiamate
    oggetto.valori[2] = 2.5
    finestra.ricarica()
    assert valore() == 2.5


def test_senza_rack_vale_il_valore_con_cui_il_modulo_nasce(app_wx, senza_avvisi):
    """Fronte con Rack fermo, e poi caduto: conta il valore della cache, e non quelli vivi letti intanto da Rack."""
    descrizione = {"parametri": [{"indice": 14, "nome": "Power", "min": 0.0, "max": 1.0, "valore": 1.0, "predefinito": 0.0, "posizioni": []}], "ingressi": [], "uscite": []}
    elastika = g.Oggetto("CosineKitty-Sapphire", "Elastika", "Elastika")
    finestra = fo.FinestraOggetto(None, elastika, "A1", descrizione, nomi_personali.vuoti())
    assert finestra.lista.GetString(0) == "Power: acceso"
    finestra.parametri = [{**descrizione["parametri"][0], "valore": 0.0, "testo": "spento"}]
    finestra.ricarica()
    assert finestra.lista.GetString(0) == "Power: acceso" and elastika.valori == {}
    finestra.Destroy()
    wx.SafeYield(None, True)


class VivoCoiControlli(VivoFinto):
    """Un modulo come quelli di Sapphire: una manopola e un'uscita hanno voci loro nel menu del tasto destro."""

    def __init__(self):
        super().__init__()
        self.sensibile = self.capovolta = False

    def _voci(self, controllo):
        nome, acceso = ("Low sensitivity", self.sensibile) if controllo[0] == "parametro" else ("Flip voltage polarity", self.capovolta)
        # Il ponte mette davanti un'etichetta senza testo, e non la dice: i posti cominciano da 1.
        return [{"tipo": "voce", "testo": nome, "posto": 1, **({"spuntata": True} if acceso else {})}, {"tipo": "voce", "testo": "Reset", "posto": 2}]

    def menu(self, oggetto, richiamo, controllo=None):
        self.chiamate.append(("menu", controllo))
        richiamo(self._voci(controllo) if controllo is not None else [{"tipo": "voce", "testo": "Del modulo", "posto": 0}], None)

    def menu_dei_controlli(self, oggetto, richiamo):
        richiamo({("parametro", 1), ("uscita", 0)}, None)

    def scegli_menu(self, oggetto, voce, richiamo, valore=None, controllo=None, voluta=None):
        self.chiamate.append(("scegli_menu", voce["percorso"], voce["testo"], controllo, *(() if voluta is None else (voluta,))))
        prima = {"data": {"lowSensitivity": self.sensibile}, "params": []}
        if voce["testo"] == "Low sensitivity":
            self.sensibile = oggetto.opzioni["lowSensitivity"] = not self.sensibile
        elif voce["testo"] != "Reset":
            self.capovolta = not self.capovolta
        richiamo({"voci": self._voci(controllo), "prima": prima, "modulo": {"data": {"lowSensitivity": self.sensibile}}}, None)


def test_voci_delle_manopole_e_delle_prese(apri, monkeypatch):
    vivo, aperti, scelta = VivoCoiControlli(), [], []

    def pop_up(controllo, menu):
        aperti.append([v.GetItemLabelText() for v in menu.GetMenuItems() if not v.IsSeparator()])
        voce = next((v for v in menu.GetMenuItems() if scelta and v.GetItemLabelText() == scelta[0]), None)
        if voce is not None:
            wx.GetTopLevelParent(controllo).ProcessEvent(wx.CommandEvent(wx.wxEVT_MENU, voce.GetId()))
    monkeypatch.setattr(wx.Window, "PopupMenu", pop_up)
    finestra = apri(vivo=vivo)
    # Sulla manopola che ne ha, le sue voci stanno in fondo, dopo quelle di SoundClay.
    scelta[:] = ["Low sensitivity"]
    finestra.lista.SetSelection(0)
    finestra.menu_lista(None)
    assert aperti[-1][0].startswith("Scrivi il valore") and aperti[-1][-2:] == ["Low sensitivity", "Reset"]
    assert ("scegli_menu", [1], "Low sensitivity", ("parametro", 1)) in vivo.chiamate and finestra.ultimo_annuncio == "Low sensitivity, attiva"
    # Il menu del modulo resta il suo.
    assert [v["testo"] for v in finestra.voci_menu] == ["Del modulo"]
    finestra.menu_lista(None)
    assert finestra.ultimo_annuncio == "Low sensitivity, non attiva"
    scelta[:] = ["Reset"]
    finestra.menu_lista(None)
    assert finestra.ultimo_annuncio == "Reset, fatto"
    # Una manopola che non ne ha non chiede niente a Rack.
    quante = len(vivo.chiamate)
    finestra.lista.SetSelection(1)
    finestra.menu_lista(None)
    assert "Reset" not in aperti[-1] and len(vivo.chiamate) == quante
    # Se Rack risponde quando il cursore è già su un'altra riga, il menu di prima non si apre.
    sospese, menu_vero = [], vivo.menu
    vivo.menu = lambda oggetto, richiamo, controllo=None: sospese.append(lambda: menu_vero(oggetto, richiamo, controllo))
    aperti_prima = len(aperti)
    finestra.lista.SetSelection(0)
    finestra.menu_lista(None)
    finestra.lista.SetSelection(1)
    sospese.pop()()
    assert len(aperti) == aperti_prima
    finestra.lista.SetSelection(0)
    finestra.menu_lista(None)
    sospese.pop()()
    assert len(aperti) == aperti_prima + 1
    vivo.menu = menu_vero
    # Sul Retro, un'uscita senza cavi apre lo stesso il menu, con le sue voci; un ingresso senza niente lo dice.
    _retro(finestra)
    ingressi, uscite = _figli(finestra.albero, finestra.albero.GetRootItem())
    scelta[:] = ["Flip voltage polarity"]
    finestra.albero.SelectItem(_figli(finestra.albero, uscite)[0])
    finestra.menu_albero(None)
    assert aperti[-1] == ["Flip voltage polarity", "Reset"] and finestra.ultimo_annuncio == "Flip voltage polarity, attiva"
    ingressi, _uscite = _figli(finestra.albero, finestra.albero.GetRootItem())
    finestra.albero.SelectItem(_figli(finestra.albero, ingressi)[0])
    finestra.menu_albero(None)
    assert finestra.ultimo_annuncio == "Nessun cavo su questa presa"


def test_annulla_una_voce_di_una_manopola():
    """L'interruttore si sceglie di nuovo, avanti e indietro; il resto rimette il modulo intero."""
    griglia, vivo = g.Griglia(), VivoCoiControlli()
    frolic = g.Oggetto("CosineKitty-Sapphire", "Frolic", "Frolic", id=4)
    griglia.metti(0, 0, frolic)
    cronologia = storia.Storia()
    voce, manopola = {"tipo": "voce", "testo": "Low sensitivity", "percorso": [1]}, ("parametro", 1)
    prima = storia.istantanea(griglia)
    prima.stato(frolic).interruttore = (voce, manopola, False)
    vivo.scegli_menu(frolic, voce, lambda *_argomenti: None, controllo=manopola)
    cronologia.registra("Low sensitivity", prima, (0, 0), (0, 0))
    for azione, atteso in ((cronologia.annulla, False), (cronologia.ripeti, True), (cronologia.annulla, False)):
        storia.ripristina(griglia, azione(griglia).stato, vivo)
        assert vivo.sensibile is atteso
    # Ogni volta si dice anche come deve diventare: se Rack è ripartito intanto, può essere già così.
    assert [c[4] for c in vivo.chiamate[1:]] == [False, True, False]


def test_che_cosa_si_annota_di_una_voce_di_una_manopola(apri):
    """Copy, che non cambia niente, non è un passo; gli altri dicono la manopola o la presa di cui si parla."""
    finestra, annotati = apri(vivo=VivoCoiControlli(), griglia=g.Griglia()), []
    finestra.griglia.metti(0, 0, finestra.oggetto)
    finestra.annota = lambda nome, prima, chiave=None: annotati.append((nome, prima.stato(finestra.oggetto)))
    modulo = {"params": [{"id": 1, "value": 0.2}], "data": {"passi": [1]}}
    copia = {"tipo": "voce", "testo": "Copy Step", "percorso": [1]}
    voci = [{"tipo": "voce", "testo": "Copy Step", "posto": 1}]
    finestra._sue_voci = voci
    finestra._annota_una_sua_voce(copia, ("parametro", 1), {"prima": modulo, "modulo": dict(modulo), "voci": voci}, storia.istantanea(finestra.griglia))
    assert annotati == []
    cambiato = {**modulo, "data": {"passi": [2]}}
    finestra._annota_una_sua_voce(copia, ("parametro", 1), {"prima": modulo, "modulo": cambiato, "voci": voci}, storia.istantanea(finestra.griglia))
    accesa = [dict(voci[0], spuntata=True)]
    finestra._annota_una_sua_voce(copia, ("uscita", 0), {"prima": modulo, "modulo": cambiato, "voci": accesa}, storia.istantanea(finestra.griglia))
    manopola = finestra._nome_parametro(next(p for p in finestra.parametri if p["indice"] == 1))
    assert [nome for nome, _stato in annotati] == [f"Copy Step di {manopola} di {finestra.oggetto.detto}", f"Copy Step di Sine di {finestra.oggetto.detto}"]
    assert annotati[0][1].intero == modulo and annotati[0][1].poi == cambiato and annotati[0][1].interruttore is None
    assert annotati[1][1].interruttore == (copia, ("uscita", 0), False) and annotati[1][1].intero is None


def test_testo_dopo_una_voce_di_un_controllo():
    voce = {"tipo": "voce", "testo": "Type 2", "percorso": [1, 0]}
    dentro = [{"tipo": "sottomenu", "testo": "Tipo", "posto": 1, "voci": [{"tipo": "voce", "testo": "Type 2", "posto": 0, "spuntata": True}]}]
    assert menu_modulo.testo_dopo(voce, dentro) == "Type 2, attiva"
    # Una spunta che si toglie da sola è un interruttore; una che passa da una voce all'altra no.
    def gruppo(*spunte):
        return [{"tipo": "voce", "testo": str(i), "posto": i, "spuntata": acceso} for i, acceso in enumerate(spunte)]
    assert menu_modulo.e_un_interruttore({"percorso": [1]}, gruppo(True, False), gruppo(True, True))
    assert not menu_modulo.e_un_interruttore({"percorso": [1]}, gruppo(True, False), gruppo(False, True))
    assert menu_modulo.e_un_interruttore(voce, [dict(dentro[0], voci=[dict(dentro[0]["voci"][0], spuntata=False)])], dentro)
    assert menu_modulo.testo_dopo(voce, []) == "Type 2, fatto" == menu_modulo.testo_dopo(dict(voce, spuntata=True), dentro)
    cursore = {"tipo": "cursore", "testo": "Level", "percorso": [3], "valore": "1"}
    assert menu_modulo.testo_dopo(cursore, [{"tipo": "cursore", "testo": "Level", "posto": 3, "valore": "5", "completo": "Level: 5 V"}]) == "Level: 5 V"


class Cronologia:
    """Quello che la finestra principale dà alla finestra dell'oggetto, con l'oggetto in A1."""

    def __init__(self, oggetto, vivo=None):
        self.griglia = g.Griglia()
        self.griglia.metti(0, 0, oggetto)
        self.storia = storia.Storia()
        self.vivo = vivo

    def istantanea(self):
        return storia.istantanea(self.griglia)

    def annota(self, nome, prima, casa_prima=None, chiave=None):
        self.storia.registra(nome, prima, (0, 0), (0, 0), chiave)

    def annulla(self, ripeti=False, tieni=None):
        passo = self.storia.ripeti(self.griglia) if ripeti else self.storia.annulla(self.griglia)
        if passo is None:
            return "Niente", "azione_impossibile"
        storia.ripristina(self.griglia, passo.stato, self.vivo)
        return passo.nome, None

    def per_la_finestra(self):
        return {"annota": self.annota, "istantanea": self.istantanea, "annulla": self.annulla}


def _ctrl(finestra, lettera, shift=False):
    """Ctrl e una lettera, dal gancio che vede i tasti prima del dialogo."""
    evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
    evento.SetKeyCode(ord(lettera))
    evento.SetControlDown(True)
    evento.SetShiftDown(shift)
    evento.SetEventObject(finestra.lista)
    finestra._gancio(evento)
    return finestra.ultimo_annuncio


class VivoCarico(VivoFinto):
    def carico(self, richiamo):
        richiamo({"medio": 0.05, "picco": 0.07, "picco_massimo": 0.2, "finestre": 3, "sopra": 0}, None)


def test_carico_nel_fronte(apri, suonati):
    """Dalla 1.20.0: F3 nel Fronte dice il carico del processore, come nella griglia."""
    def f3(finestra):
        evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
        evento.SetKeyCode(wx.WXK_F3)
        evento.SetEventObject(finestra.lista)
        finestra._gancio(evento)
        return finestra.ultimo_annuncio
    assert f3(apri()) == "Rack non è in funzione"
    assert f3(apri(vivo=VivoCarico())) == "Processore 5.0% medio, 7.0% di picco. Dall'avvio: picco 20.0%, 0 secondi sopra il 100%."
    assert suonati.count("azione_impossibile") == 1


def test_annulla_nel_fronte_senza_rack(apri, suonati):
    oggetto = g.Oggetto("Fundamental", "VCO", "VCO", id=7)
    cronologia = Cronologia(oggetto)
    finestra = apri(oggetto=oggetto, **cronologia.per_la_finestra())
    _scegli(finestra, "Frequency")
    _premi(finestra, wx.WXK_PAGEUP)
    _premi(finestra, wx.WXK_PAGEUP)
    # Due pressioni sullo stesso parametro: un passo solo.
    assert [p.nome for p in cronologia.storia.indietro] == ["Frequency di VCO"]
    _scegli(finestra, "Sync mode")
    _premi(finestra, wx.WXK_LEFT)
    assert oggetto.valori == {2: pytest.approx(21.6), 1: 0.0}
    assert _ctrl(finestra, "Z") == "Sync mode di VCO"
    assert oggetto.valori[1] == 1.0 and finestra.lista.GetString(0) == "Sync mode: Hard"
    assert _ctrl(finestra, "Z") == "Frequency di VCO"
    assert oggetto.valori[2] == 0.0 and finestra.lista.GetString(1) == "Frequency: 261.63 Hz"
    assert _ctrl(finestra, "Y") == "Frequency di VCO"
    assert oggetto.valori[2] == pytest.approx(21.6)
    assert _ctrl(finestra, "Z", shift=True) == "Sync mode di VCO"
    assert oggetto.valori[1] == 0.0
    assert _ctrl(finestra, "Y") == "Niente" and suonati[-1] == "azione_impossibile"


class VivoMenuCheRicorda(VivoMenu):
    """Come dal_vivo: la scelta del menu entra nelle opzioni dell'oggetto, e la risposta porta il
    modulo di prima."""

    def scegli_menu(self, oggetto, voce, richiamo, valore=None):
        vecchio = self.sovracampionamento

        def con_prima(dati, problema):
            if dati is not None:
                oggetto.opzioni["oversampling"] = self.sovracampionamento
                dati = dict(dati, prima={"data": {"oversampling": vecchio}, "params": []})
            richiamo(dati, problema)
        super().scegli_menu(oggetto, voce, con_prima, valore)

    def opzioni(self, oggetto, scelte, richiamo, ricorda=True):
        self.chiamate.append(("opzioni", dict(scelte)))
        self.sovracampionamento = scelte["oversampling"]
        oggetto.opzioni.update(scelte)
        richiamo({}, None)


def test_annulla_il_menu_del_modulo(apri):
    oggetto = g.Oggetto("Fundamental", "VCO", "VCO", id=7)
    vivo = VivoMenuCheRicorda()
    cronologia = Cronologia(oggetto, vivo)
    finestra = apri(vivo=vivo, oggetto=oggetto, **cronologia.per_la_finestra())
    finestra.lista.SetSelection(finestra.lista.GetCount() - 3)
    assert _premi(finestra, wx.WXK_RIGHT) == "Oversampling: x8"
    assert _premi(finestra, wx.WXK_HOME) == "Oversampling: Off"
    assert [p.nome for p in cronologia.storia.indietro] == ["Oversampling di VCO"]
    # Annullare rimette la voce di prima della serie, e il menu si rilegge da Rack.
    assert _ctrl(finestra, "Z") == "Oversampling di VCO"
    assert vivo.chiamate[-1] == ("opzioni", {"oversampling": "x4"}) and oggetto.opzioni == {"oversampling": "x4"}
    assert "Oversampling: x4" in [finestra.lista.GetString(i) for i in range(finestra.lista.GetCount())]


def test_menu_del_modulo_senza_voci(apri):
    finestra = apri(vivo=VivoFinto())
    assert finestra.righe_menu == [] and finestra.riga_menu_scelta() is None


def test_menu_del_modulo_senza_doppioni(apri):
    vivo = VivoMidiToCV()
    vivo.menu = lambda oggetto, richiamo: richiamo([
        {"tipo": "sottomenu", "testo": "Polyphony channels", "posto": 1, "destra": "1", "voci": [_voce("Monophonic", 0, spuntata=True), _voce("2", 1)]},
        _voce("Retrigger on legato release", 4)], None)
    finestra = apri(vivo=vivo, oggetto=g.Oggetto("Core", "MIDIToCVInterface", "MIDI to CV", id=9))
    righe = [finestra.lista.GetString(i) for i in range(finestra.lista.GetCount())]
    assert righe[-2:] == ["Menu del modulo, 1 voce", "Retrigger on legato release"]
    assert righe.count("Polyphony channels: Monophonic") == 1


def test_periferiche_senza_porte(apri):
    finestra = apri(vivo=VivoFinto())
    assert finestra.scelte == [] and finestra.lista.GetCount() == len(finestra.visibili)


def test_display_col_componente_nvda(apri, monkeypatch):
    import ctypes
    import os
    from ctypes import wintypes

    import componente_nvda
    user32 = ctypes.WinDLL("user32")
    user32.GetPropW.argtypes = (wintypes.HWND, wintypes.LPCWSTR)
    user32.GetPropW.restype = wintypes.HANDLE
    user32.SetPropW.argtypes = (wintypes.HWND, wintypes.LPCWSTR, wintypes.HANDLE)
    vivo = VivoFinto()
    braille = []
    finestra = apri(vivo=vivo)
    finestra.braille = braille.append
    finestra_display = finestra.display.GetHandle()
    assert user32.GetPropW(finestra_display, "SoundClay.area") == componente_nvda.DISPLAY
    # Il componente prende l'area: SoundClay.nvda col numero di un processo vivo, questo.
    user32.SetPropW(finestra_display, "SoundClay.nvda", os.getpid())
    assert componente_nvda.componente().attivo(finestra.display)
    vivo.richiamo_letture({"testi": [], "led": [], "prese": []}, None)
    righe = {"testi": ["No device"], "led": [], "prese": []}
    finestra.chiedi_letture()
    vivo.richiamo_letture(righe, None)
    monkeypatch.setattr(fo.wx.Window, "FindFocus", staticmethod(lambda: finestra.display))
    finestra._annota_riga()
    righe["testi"] = ["48000 Hz"]
    finestra.chiedi_letture()
    vivo.richiamo_letture(righe, None)
    # La riga sotto il cursore è cambiata, ma col componente la barra la rilegge da sé.
    assert finestra.display.GetValue() == "48000 Hz"
    assert braille == []
    componente_nvda.componente().togli_il_segno(finestra.display)
    assert not user32.GetPropW(finestra_display, "SoundClay.area")
    assert not user32.GetPropW(finestra_display, "SoundClay.nvda")


def test_invio_preso_prima_del_dialogo(apri, monkeypatch):
    finestra = apri()
    scritti, saltati = [], []
    monkeypatch.setattr(finestra, "scrivi_valore", lambda p: scritti.append(p["indice"]))
    finestra.lista.SetSelection(0)

    def gancio(codice, oggetto):
        evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
        evento.SetKeyCode(codice)
        evento.SetEventObject(oggetto)
        monkeypatch.setattr(evento, "Skip", lambda *_a: saltati.append(codice), raising=False)
        finestra._gancio(evento)
    gancio(wx.WXK_RETURN, finestra.lista)
    assert scritti == [finestra.parametro_scelto()["indice"]]
    # Gli altri tasti, e l'Invio sugli altri controlli, proseguono come prima.
    gancio(wx.WXK_RIGHT, finestra.lista)
    gancio(wx.WXK_RETURN, finestra.display)
    assert len(scritti) == 1 and saltati == [wx.WXK_RIGHT, wx.WXK_RETURN]


class VivoRecorder(VivoMidiToCV):
    """Un VCV Recorder col suo file, che accende la registrazione."""

    def __init__(self):
        super().__init__()
        self.dati = {"format": "wav", "path": "C:/R/x.wav", "incrementPath": True, "sampleRate": 44100, "depth": 16, "bitRate": 256000}

    def info(self, oggetto, richiamo):
        parametri = [{"indice": 0, "nome": "Level", "valore": 1.0, "testo": "0", "unita": " dB", "min": 0.0, "max": 2.0, "predefinito": 1.0},
                     {"indice": 1, "nome": "Record", "valore": 0.0, "testo": "0", "unita": "", "min": 0.0, "max": 1.0, "predefinito": 0.0,
                      "pulsante": True}]
        richiamo({"parametri": parametri, "ingressi": [], "uscite": [], "dati": dict(self.dati)}, None)

    def registra(self, oggetti, richiamo):
        self.chiamate.append(("registra", [o.id for o in oggetti]))
        richiamo({"accesa": True, "quanti": 1, "problemi": []}, None)


class DialogoDelFile:
    def __init__(self, genitore, titolo, defaultDir="", defaultFile="", wildcard="", style=0):
        DialogoDelFile.visto = (titolo, defaultDir, defaultFile, wildcard)

    def __enter__(self):
        return self

    def __exit__(self, *_eccezione):
        return False

    def ShowModal(self):
        return wx.ID_OK

    def GetPath(self):
        return "C:\\Nuova\\y.wav"


def test_recorder_nel_fronte(apri, monkeypatch):
    vivo = VivoRecorder()
    finestra = apri(vivo=vivo, oggetto=g.Oggetto("VCV-Recorder", "Recorder", "Recorder", id=11))
    righe = [finestra.lista.GetString(i) for i in range(finestra.lista.GetCount())]
    assert righe[-5:] == ["Output file: C:\\R\\x.wav", "Audio format: WAV (.wav)", "Bit depth: 16 bit", "Bit rate, per MP3 e Opus: 256 kbps",
                          "Append -001, -002, etc.: On"]
    # Spazio su Record accende la registrazione col comando registra, non col parametro.
    _scegli(finestra, "Record")
    assert _premi(finestra, wx.WXK_SPACE) == "Registrazione avviata"
    assert vivo.chiamate[-1] == ("registra", [11])
    # Il file si sceglie col dialogo di Windows; le frecce lo dicono soltanto.
    finestra.lista.SetSelection(finestra.lista.GetCount() - 5)
    assert _premi(finestra, wx.WXK_RIGHT) == "Invio sceglie il file"
    monkeypatch.setattr(fo.wx, "FileDialog", DialogoDelFile)
    _premi(finestra, wx.WXK_RETURN)
    assert DialogoDelFile.visto[1:3] == ("C:\\R", "x.wav") and "*.wav" in DialogoDelFile.visto[3]
    assert vivo.chiamate[-1] == ("opzioni", {"path": "C:\\Nuova\\y.wav"})
    assert finestra.ultimo_annuncio == "C:\\Nuova\\y.wav"


class VivoConSchedaOccupata(VivoFinto):
    """La scheda non si apre: il problema arriva con la porta com'è rimasta."""

    def periferica(self, oggetto, indice, richiamo, **scelte):
        self.chiamate.append(("periferica", indice, scelte))
        richiamo(dict(self.porte[indice]), "la scheda audio non si apre: forse è occupata o scollegata")


def test_periferica_che_non_si_apre(apri, suonati):
    vivo = VivoConSchedaOccupata()
    vivo.porte = [dict(AUDIO)]
    finestra = apri(vivo=vivo)
    finestra.lista.SetSelection(len(finestra.visibili) + 1)
    assert _premi(finestra, wx.WXK_RIGHT) == "La periferica non è cambiata: la scheda audio non si apre: forse è occupata o scollegata"
    assert finestra.lista.GetStringSelection() == "Audio, dispositivo: nessun dispositivo"
    assert suonati[-1] == "azione_impossibile"


# Una manopola senza fine corsa, come Sequence di Phrase-Seq-16 di Impromptu: il ponte manda min e
# max a null, e una cache dei nomi scritta prima della 1.0.17 non ha proprio le due chiavi.
SENZA_FINE = {"indice": 4, "nome": "Sequence", "min": None, "max": None, "valore": 0.0, "predefinito": 0.0, "testo": "0", "unita": "",
              "scatti": False, "base": 0.0, "moltiplicatore": 1.0, "scarto": 0.0, "precisione": 5, "sul_pannello": True, "pulsante": False}


@pytest.mark.parametrize("parametro", [SENZA_FINE, {k: v for k, v in SENZA_FINE.items() if k not in ("min", "max")}])
def test_nuovo_valore_senza_limiti(parametro):
    assert fo.limiti(parametro) == (-math.inf, math.inf)
    assert fo.nuovo_valore(parametro, wx.WXK_RIGHT) == pytest.approx(0.1)
    assert fo.nuovo_valore(parametro, wx.WXK_LEFT, shift=True) == pytest.approx(-1.0)
    assert fo.nuovo_valore(parametro, wx.WXK_RIGHT, ctrl=True) == pytest.approx(0.01)
    assert fo.nuovo_valore(parametro, wx.WXK_RIGHT, ctrl=True, shift=True) == pytest.approx(0.001)
    assert fo.nuovo_valore(parametro, wx.WXK_PAGEUP) == pytest.approx(1.0)
    # Home e Fine non hanno dove andare: il valore resta.
    assert fo.nuovo_valore(parametro, wx.WXK_HOME) == 0.0
    assert fo.nuovo_valore(dict(parametro, valore=2.5), wx.WXK_END) == 2.5
    # Un limite solo si rispetta.
    assert fo.nuovo_valore(dict(parametro, min=0.0), wx.WXK_LEFT) == 0.0


def test_manopola_senza_fine_corsa_nel_fronte(apri, suonati):
    senza_chiavi = {k: v for k, v in SENZA_FINE.items() if k not in ("min", "max", "valore")}
    finestra = apri(descrizione={"parametri": [senza_chiavi], "ingressi": [], "uscite": []})
    finestra.lista.SetSelection(0)
    assert _premi(finestra, wx.WXK_RIGHT) == "0.1"
    assert _premi(finestra, wx.WXK_RIGHT, shift=True) == "1.1"
    # Home non ha un minimo da dire: il valore, col suono del limite.
    assert _premi(finestra, wx.WXK_HOME) == "1.1"
    assert suonati[-1] == "limite_parametro"
    # Spazio non lo prende per un pulsante.
    assert _premi(finestra, wx.WXK_SPACE) == "Non è un pulsante: usa le frecce"


class VivoLento(VivoFinto):
    """Rack che risponde quando glielo si dice: le risposte si tengono, in ordine di richiesta."""

    def __init__(self):
        super().__init__()
        self.in_attesa = []

    def param(self, oggetto, indice, richiamo, valore=None, testo=None, cerca=None):
        self.chiamate.append(("param", indice, valore, testo))
        self.in_attesa.append((richiamo, valore))

    def rispondi(self, quale=0, problema=None):
        richiamo, valore = self.in_attesa.pop(quale)
        if problema:
            richiamo(None, problema)
        else:
            richiamo({"valore": valore, "testo": f"{valore:.2f}", "unita": " Hz"}, None)


def _frequenza(finestra):
    return next(p for p in finestra.parametri if p["indice"] == FREQ["indice"])


def test_valore_rifiutato_da_rack_torna_com_era(apri, suonati):
    """Rilievo B4: il valore si scrive prima della risposta; se Rack rifiuta, torna quello di prima."""
    vivo = VivoLento()
    finestra = apri(vivo=vivo)
    p = _frequenza(finestra)
    finestra.lista.SetSelection(finestra.visibili.index(p))
    _premi(finestra, wx.WXK_RIGHT)
    assert p["valore"] == pytest.approx(1.08)
    vivo.rispondi(problema="parametro bloccato")
    assert p["valore"] == 0.0
    assert finestra.ultimo_annuncio == "Rack non ha cambiato il valore: parametro bloccato"
    assert suonati[-1] == "azione_impossibile"


def test_risposta_superata_non_riporta_indietro_il_valore(apri):
    """Rilievo B4: con le ripetizioni veloci la risposta al primo passo arriva dopo il secondo."""
    vivo = VivoLento()
    finestra = apri(vivo=vivo)
    p = _frequenza(finestra)
    finestra.lista.SetSelection(finestra.visibili.index(p))
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, wx.WXK_RIGHT)
    assert p["valore"] == pytest.approx(2.16)
    finestra.ultimo_annuncio = None
    vivo.rispondi()
    # La risposta al primo passo non conta più: né il valore né la voce.
    assert p["valore"] == pytest.approx(2.16) and finestra.ultimo_annuncio is None
    vivo.rispondi()
    assert p["valore"] == pytest.approx(2.16) and finestra.ultimo_annuncio == "2.16 Hz"


def test_rack_caduto_con_la_finestra_aperta(apri):
    """Rilievo B4: Rack cade mentre il Fronte è aperto. Il valore si ricorda nell'oggetto, e il
    modulo lo riprenderà quando rinasce."""
    vivo = VivoFinto()
    finestra = apri(vivo=vivo)
    p = _frequenza(finestra)
    finestra.lista.SetSelection(finestra.visibili.index(p))
    vivo.stato_rack = "caduto"
    quante = len(vivo.chiamate)
    _premi(finestra, wx.WXK_RIGHT)
    assert len(vivo.chiamate) == quante
    assert finestra.oggetto.valori[FREQ["indice"]] == pytest.approx(1.08)
    assert finestra.ultimo_annuncio.endswith(" Hz")


def _rapido(finestra, monkeypatch, codice, controllo, ripetuto=False, **modificatori):
    """Un tasto al gancio della finestra, come arriva dal controllo col fuoco: vero se il tasto
    prosegue verso il controllo."""
    evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
    evento.SetKeyCode(codice)
    evento.SetControlDown(modificatori.get("ctrl", False))
    evento.SetAltDown(modificatori.get("alt", False))
    evento.SetShiftDown(modificatori.get("shift", False))
    evento.SetEventObject(controllo)
    saltati = []
    monkeypatch.setattr(evento, "Skip", lambda *_a: saltati.append(codice), raising=False)
    monkeypatch.setattr(evento, "IsAutoRepeat", lambda: ripetuto, raising=False)
    finestra._gancio(evento)
    return bool(saltati)


def test_valori_alla_voce_come_sono_scritti(apri):
    """Issue 3: un valore scritto come una casa, la nota C4, non va detto con l'alfabeto NATO."""
    descrizione = {**DESCRIZIONE, "parametri": [{"indice": 0, "nome": "Note", "valore": 0.0, "min": -1.0, "max": 1.0, "testo": "C4", "unita": ""}]}
    finestra = apri(descrizione=descrizione)
    detti = []
    finestra.dici = lambda testo, **opzioni: detti.append((testo, opzioni))
    _scegli(finestra, "Note")
    p = finestra.visibili[0]
    # Senza Rack: il passo, il limite e il valore iniziale.
    _premi(finestra, wx.WXK_HOME)
    _premi(finestra, wx.WXK_RIGHT)
    assert len(detti) == 2 and all(opzioni == {"come_scritto": True} for _testo, opzioni in detti)
    assert detti[1][0].startswith("Massimo")
    # Da Rack: il valore nuovo, e il testo che Rack non ha capito.
    finestra._param_da_rack(p, {"valore": 0.5, "testo": "C4"}, None)
    finestra._param_da_rack(p, {"valore": 0.5, "testo": "C4"}, None, scritto="zzz", prima=0.5)
    assert detti[2:] == [("C4", {"come_scritto": True}), ("zzz non accettato, resta C4", {"come_scritto": True})]
    # Un problema di Rack non è un valore: resta com'era.
    finestra._param_da_rack(p, None, "guasto")
    assert detti[-1] == ("Rack non ha cambiato il valore: guasto", {})


INVERT = {"indice": 0, "nome": "Invert", "min": 0.0, "max": 1.0, "predefinito": 0.0, "valore": 0.0, "testo": "", "unita": "",
          "scatti": True, "posizioni": [], "base": 0.0, "moltiplicatore": 1.0, "scarto": 0.0, "precisione": 5,
          "sul_pannello": True, "pulsante": False}


def test_interruttori_senza_etichette(apri):
    """Invert dell'LFO: Rack non ne scrive il valore, e SoundClay dice acceso e spento."""
    assert fo.testo_del_valore(INVERT, 1.0) == "acceso" and fo.testo_del_valore(INVERT, 0.0) == "spento"
    # Con più posizioni senza etichette resta il numero.
    assert fo.testo_del_valore(dict(INVERT, max=4.0), 3.0) == "3"
    assert not fo.senza_etichette(MODO) and not fo.senza_etichette(FREQ)
    finestra = apri(descrizione={**DESCRIZIONE, "parametri": [dict(INVERT)]})
    detti = []
    finestra.dici = lambda testo, **opzioni: detti.append(testo)
    _scegli(finestra, "Invert")
    p = finestra.visibili[0]
    assert finestra.testo_riga(p) == "Invert: spento"
    # Senza Rack la freccia accende, e la riga e la voce lo dicono.
    _premi(finestra, wx.WXK_RIGHT)
    assert p["valore"] == 1.0 and detti[-1] == "acceso" and finestra.testo_riga(p) == "Invert: acceso"
    # Da Rack arriva il testo vuoto: SoundClay lo completa.
    finestra._param_da_rack(p, {"valore": 0.0, "testo": ""}, None)
    assert detti[-1] == "spento" and finestra.testo_riga(p) == "Invert: spento"
    # Scritto con Invio, acceso diventa il valore 1.
    finestra.cambia(p, testo="Acceso")
    assert p["valore"] == 1.0 and detti[-1] == "acceso"


def test_un_conto_nel_fronte(apri):
    """Senza Rack lo fa SoundClay, nell'unità che si legge; a Rack arriva il testo sistemato, e la voce dice quello scritto."""
    finestra = apri()
    detti = []
    finestra.dici = lambda testo, **opzioni: detti.append(testo)
    _scegli(finestra, "Frequency")
    p = finestra.visibili[finestra.lista.GetSelection()]
    p.update(FORMULA_DI_FREQUENCY)
    finestra.cambia(p, testo="440,0 Hz")
    assert detti[-1] == "440 Hz" and abs(p["valore"] - 9) < 1e-3
    finestra.cambia(p, testo="c4*2")
    assert detti[-1] == "523.25 Hz"
    prima = p["valore"]
    finestra.cambia(p, testo="50+")
    assert detti[-1] == "50+ non accettato, resta 523.25 Hz" and p["valore"] == prima
    finestra.vivo = vivo = VivoFinto()
    vivo.param = lambda oggetto, indice, richiamo, valore=None, testo=None, cerca=None: vivo.chiamate.append(testo)
    finestra.cambia(p, testo="440*1,5 Hz")
    finestra.cambia(p, testo="tanto")
    assert vivo.chiamate == ["660", "tanto"]
    # Lo stesso valore scritto come conto non è un rifiuto.
    finestra._param_da_rack(p, {"valore": prima, "testo": "523.25", "unita": " Hz"}, None, scritto="c4*2", prima=prima)
    assert detti[-1] == "523.25 Hz"


def test_senza_rack_non_si_scrive_dove_la_formula_e_del_modulo(apri, suonati):
    """Bogaudio-VCO: 440 finirebbe a fondo corsa. Confermare il valore proposto invece lo lascia com'è."""
    descrizione = dict(DESCRIZIONE, parametri=[{"indice": 0, "nome": "Frequency", "valore": 0.0, "predefinito": 0.0, "min": -3.0, "max": 6.0, "testo": "261.63", "unita": " Hz"}])
    finestra = apri(oggetto=g.Oggetto("Bogaudio", "Bogaudio-VCO", "VCO", id=5), descrizione=descrizione)
    detti = []
    finestra.dici = lambda testo, **opzioni: detti.append(testo)
    p = finestra.parametri[0]
    finestra.cambia(p, testo="440")
    assert detti == ["Questo valore si scrive solo con Rack in funzione, resta 261.63 Hz"] and p["valore"] == 0.0 and suonati[-1] == "azione_impossibile"
    finestra.cambia(p, testo="261.63")
    assert detti[-1] == "261.63 Hz" and p["valore"] == 0.0


def test_confermare_e_ritoccare_un_valore(apri):
    """Invio sul testo proposto non cambia niente: a Rack va il valore, perché il C di noteDetector lo leggerebbe 261.63.
    Senza Rack un ritocco fine passa, e una nota dove il modulo dice solo parole no."""
    nota = {"indice": 0, "nome": "Note", "valore": 0.0, "predefinito": 0.0, "min": 0.0, "max": 11.0, "testo": "C", "unita": ""}
    frequenza = dict(FORMULA_DI_FREQUENCY, indice=1, nome="Frequency", valore=0.0, predefinito=0.0, testo="261.63")
    finestra = apri(oggetto=g.Oggetto("voxglitch", "noteDetector", "NOTE", id=5), descrizione=dict(DESCRIZIONE, parametri=[nota, frequenza]))
    detti = []
    finestra.dici = lambda testo, **opzioni: detti.append(testo)
    nota, frequenza = finestra.parametri
    finestra.cambia(nota, testo="D")
    assert nota["valore"] == 0.0 and detti[-1] == "Questo valore si scrive solo con Rack in funzione, resta C"
    finestra.cambia(nota, testo="2")
    assert nota["valore"] == 2.0
    finestra.cambia(frequenza, testo="261.65")
    assert 0 < frequenza["valore"] < 0.01 and detti[-1] == "261.65 Hz"
    nota.update(valore=4.0, testo="E")
    finestra.vivo = vivo = VivoFinto()
    vivo.param = lambda oggetto, indice, richiamo, valore=None, testo=None, cerca=None: vivo.chiamate.append((valore, testo))
    finestra.cambia(nota, testo="E")
    assert vivo.chiamate == [(4.0, None)]


def test_minimo_e_massimo_scambiati(apri):
    """PWM di Octaves va da 0.5, il minimo, a 0, il massimo."""
    finestra = apri()
    detti = []
    finestra.dici = lambda testo, **opzioni: detti.append(testo)
    for valore, tasto, detto in ((0.5, wx.WXK_END, "Minimo, 0.5"), (0.0, wx.WXK_HOME, "Massimo, 0")):
        finestra.passo({"indice": 0, "nome": "PWM", "valore": valore, "min": 0.5, "max": 0.0, "testo": f"{valore:g}"}, tasto)
        assert detti[-1] == detto


def test_un_cursore_arrotondato(apri, suonati):
    """A 80 Hz si scrive 80.4: Rack lo prende, e il testo resta 80. Non è un rifiuto, e Ctrl+Z lo annulla."""
    finestra = apri(vivo=VivoFinto())
    voce = {"tipo": "cursore", "testo": "Cutoff", "percorso": [0], "valore": "80", "unita": " Hz", "completo": "Cutoff: 80 Hz"}
    moduli = [{"params": [], "data": {"taglio": taglio}} for taglio in (80.0, 80.4)]
    finestra._voce_menu_da_rack(voce, {"voci": [dict(voce, posto=0)], "prima": moduli[0], "modulo": moduli[1]}, None, scritto="80.4")
    assert finestra.ultimo_annuncio == "Cutoff: 80 Hz" and suonati[-1] == "voce_cambiata"
    finestra._voce_menu_da_rack(voce, {"voci": [dict(voce, posto=0)], "prima": moduli[0], "modulo": moduli[0]}, None, scritto="80+")
    assert finestra.ultimo_annuncio == "80+ non accettato, resta 80 Hz" and suonati[-1] == "azione_impossibile"


FORMULA_DI_FREQUENCY = {"min": -54.0, "max": 54.0, "base": 2 ** (1 / 12), "moltiplicatore": 261.6256, "unita": " Hz"}


def test_tasti_rapidi_dei_cavi(apri, monkeypatch):
    """I e O dicono i cavi in entrata e in uscita, solo le porte collegate, sul Fronte e sul Retro."""
    griglia = g.Griglia()
    vco = g.Oggetto("Fundamental", "VCO", "VCO", ingressi=DESCRIZIONE["ingressi"], uscite=DESCRIZIONE["uscite"])
    lfo = g.Oggetto("Fundamental", "LFO", "LFO", uscite=[{"indice": 0, "nome": "Tri"}, {"indice": 1, "nome": "Saw"}])
    griglia.metti(1, 1, vco)
    griglia.metti(0, 0, lfo)
    finestra = apri(oggetto=vco, griglia=griglia)
    detti = []
    finestra.dici = lambda testo, **opzioni: detti.append((testo, opzioni))
    assert not _rapido(finestra, monkeypatch, ord("I"), finestra.lista)
    assert not _rapido(finestra, monkeypatch, ord("O"), finestra.lista)
    assert detti == [("Nessun cavo in entrata", {}), ("Nessun cavo in uscita", {})]
    griglia.collega(lfo, 0, vco, 0)
    griglia.collega(vco, 0, vco, 1)
    # Dal Fronte, col fuoco sull'elenco, sul Display o su un pulsante.
    _rapido(finestra, monkeypatch, ord("I"), finestra.lista)
    assert finestra.ultimo_annuncio == "In entrata. V/Oct: da A1 LFO, Out Tri, cavo nero. Ingresso 2: da B2 VCO, Out Sine, cavo nero."
    _rapido(finestra, monkeypatch, ord("O"), finestra.display)
    assert finestra.ultimo_annuncio == "In uscita. Sine: verso B2 VCO, In Ingresso 2, cavo nero."
    # Dal Retro, col fuoco sull'albero: lo stesso, e il fuoco non si sposta.
    _retro(finestra)
    scelta = finestra.albero.GetSelection()
    assert not _rapido(finestra, monkeypatch, ord("I"), finestra.albero)
    assert finestra.ultimo_annuncio.startswith("In entrata. V/Oct: da A1 LFO")
    assert finestra.albero.GetSelection() == scelta and finestra.schede.GetSelection() == 1
    # Con un modificatore, o da un controllo che non è di questa finestra, la lettera prosegue.
    quanti = len(detti)
    assert _rapido(finestra, monkeypatch, ord("I"), finestra.lista, shift=True)
    assert _rapido(finestra, monkeypatch, ord("O"), finestra.lista, ctrl=True)
    assert _rapido(finestra, monkeypatch, ord("D"), finestra.lista, alt=True)
    assert _rapido(finestra, monkeypatch, ord("I"), None)
    altra = apri()
    assert _rapido(finestra, monkeypatch, ord("I"), altra.lista)
    # Le altre lettere cercano ancora nell'elenco.
    assert _rapido(finestra, monkeypatch, ord("F"), finestra.lista)
    # Il tasto tenuto giù non ripete e non arriva all'elenco.
    assert not _rapido(finestra, monkeypatch, ord("I"), finestra.lista, ripetuto=True)
    assert len(detti) == quanti


def test_frasi_del_display():
    assert fo.frasi_del_display(["No device", "Phase: accesa", "Sine: da -5 a 5 V, 261.6 Hz"]) == "No device. Phase: accesa. Sine: da -5 a 5 V, 261.6 Hz."
    assert fo.frasi_del_display(["Leggo i display...", "Canale:"]) == "Leggo i display... Canale:"


def test_tasto_rapido_del_display(apri, monkeypatch, suonati):
    """D dice il Display: dal Fronte quello appena letto, dal Retro dopo una lettura chiesta apposta."""
    senza_rack = apri()
    _rapido(senza_rack, monkeypatch, ord("D"), senza_rack.lista)
    assert senza_rack.ultimo_annuncio == "Rack non è in funzione: i display si leggono dal vivo."
    vivo = VivoFinto()
    finestra = apri(vivo=vivo)
    detti = []
    finestra.dici = lambda testo, **opzioni: detti.append((testo, opzioni))
    righe = {"testi": ["C4"], "led": [_led("Phase"), _led("Gate", 0.0), _led("Reset", 0.0)],
             "prese": [_presa("uscita", 0, "Sine", _misura(-5.0, 5.0, frequenza=261.63))], "completa": True}
    vivo.richiamo_letture(righe, None)
    # Dal Fronte non si chiede niente a Rack: si dice quello che c'è, senza l'alfabeto NATO.
    assert not _rapido(finestra, monkeypatch, ord("D"), finestra.lista)
    assert detti == [("C4. Phase: LED bianco, fisso. Altri 2 LED spenti. Out Sine: da -5 a 5 V, 261.6 Hz.", {"come_scritto": True})]
    assert vivo.chiamate.count(("letture",)) == 1 and suonati == []
    # Dal Retro le letture sono ferme: D ne chiede una, e parla quando arriva.
    _retro(finestra)
    assert not _rapido(finestra, monkeypatch, ord("D"), finestra.albero)
    assert vivo.chiamate.count(("letture",)) == 2 and len(detti) == 1
    # Un secondo D prima della risposta non chiede di nuovo, e non risuona.
    _rapido(finestra, monkeypatch, ord("D"), finestra.albero)
    assert vivo.chiamate.count(("letture",)) == 2 and suonati == ["casa_in_scrittura"]
    righe["prese"][0]["misure"][0]["frequenza"] = 440.0
    vivo.richiamo_letture(righe, None)
    assert detti[-1] == ("C4. Phase: LED bianco, fisso. Altri 2 LED spenti. Out Sine: da -5 a 5 V, 440 Hz.", {"come_scritto": True}) and len(detti) == 2
    # Issue 24: chi aspetta sente l'inizio e la fine. Issue 25: la riga braille è l'ultima, e la voce non la dice.
    assert suonati == ["casa_in_scrittura", "casa_raggiunta"] and finestra.display.GetValue().endswith("440 Hz\n[B]bb")
    # Detto una volta: le letture seguenti non parlano più.
    finestra.chiedi_letture(anche_dal_retro=True)
    vivo.richiamo_letture(righe, None)
    assert len(detti) == 2 and len(suonati) == 2
    # Se Rack non risponde, si dice il problema.
    _rapido(finestra, monkeypatch, ord("D"), finestra.albero)
    vivo.richiamo_letture(None, "Rack è caduto")
    assert detti[-1][0] == "Display non letti: Rack è caduto." and suonati[2:] == ["casa_in_scrittura", "azione_impossibile"]


def test_tasto_rapido_del_display_alla_prima_lettura(apri, monkeypatch):
    """D dal Retro quando il ponte ha appena cominciato a misurare, aprendo la finestra o dopo F8 su un altro oggetto:
    si aspetta la lettura buona, ma non per sempre. Senza prese collegate non c'è niente da aspettare."""
    monkeypatch.setattr(fo.wx, "CallLater", lambda _millisecondi, funzione, *argomenti: funzione(*argomenti))
    vivo = VivoFinto()
    finestra = apri(vivo=vivo)
    _retro(finestra)
    _rapido(finestra, monkeypatch, ord("D"), finestra.albero)
    assert vivo.chiamate.count(("letture",)) == 1
    da_misurare = {"testi": ["C4"], "led": [], "prese": [_presa("uscita", 0, "Sine")], "completa": False}
    for quante in (2, 3, 4):
        vivo.richiamo_letture(da_misurare, None)
        assert vivo.chiamate.count(("letture",)) == quante and finestra.ultimo_annuncio is None
    vivo.richiamo_letture(da_misurare, None)
    assert finestra.ultimo_annuncio == "C4." and vivo.chiamate.count(("letture",)) == 4
    _rapido(finestra, monkeypatch, ord("D"), finestra.albero)
    vivo.richiamo_letture({"testi": [], "led": [], "prese": [], "completa": False}, None)
    assert finestra.ultimo_annuncio == "Nessun display e nessun LED da leggere."


def test_il_display_alla_voce_aspetta_i_led(apri, monkeypatch):
    """Sul Fronte appena aperto i LED non sono ancora stati guardati abbastanza: F9 aspetta di sapere se lampeggiano, ma
    non per sempre."""
    monkeypatch.setattr(fo.wx, "CallLater", lambda _millisecondi, funzione, *argomenti: funzione(*argomenti))
    vivo = VivoFinto()
    finestra = apri(vivo=vivo)
    presto = {"testi": [], "led": [_led("Run")], "led_completi": False, "prese": [], "completa": False}
    vivo.richiamo_letture(presto, None)
    assert finestra.display.GetValue() == "Run: LED bianco, acceso\n[B]"
    _rapido(finestra, monkeypatch, ord("D"), finestra.lista)
    vivo.richiamo_letture(presto, None)
    assert finestra.ultimo_annuncio is None
    vivo.richiamo_letture({**presto, "led_completi": True}, None)
    assert finestra.ultimo_annuncio == "Run: LED bianco, fisso." and finestra.display.GetValue() == "Run: LED bianco, fisso\n[B]"
    # Da qui la risposta è quella che c'è già.
    quante = vivo.chiamate.count(("letture",))
    _rapido(finestra, monkeypatch, ord("D"), finestra.lista)
    assert vivo.chiamate.count(("letture",)) == quante
    # Rack che non finisce mai di misurare: dopo un po' si dice quello che si sa.
    finestra.ultimo_annuncio = None
    finestra._led_completi = False
    _rapido(finestra, monkeypatch, ord("D"), finestra.lista)
    for _volta in range(fo.ATTESE_DEI_LED + 1):
        vivo.richiamo_letture(presto, None)
    assert finestra.ultimo_annuncio == "Run: LED bianco, acceso."


def test_comandi_sul_modulo_dal_fronte(apri, suonati):
    oggetto = g.Oggetto("Fundamental", "VCO", "VCO", id=7)
    finestra = apri(oggetto=oggetto)
    assert _ctrl(finestra, "E") == "Questo comando si usa dalla griglia" and suonati[-1] == "azione_impossibile"
    chiesti = []

    def comando(nome, chi, poi):
        chiesti.append(nome)
        chi.spento = nome == "spegni"
        poi(f"fatto {nome}", None)
    finestra.comando = comando
    # Li fa la finestra principale; il Fronte dice l'esito e si rilegge, titolo compreso.
    assert _ctrl(finestra, "E") == "fatto spegni"
    assert finestra.GetTitle() == "VCO in B2, spento"
    _ctrl(finestra, "T", shift=True)
    _ctrl(finestra, "U")
    evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
    evento.SetKeyCode(ord("T"))
    evento.SetControlDown(True)
    evento.SetAltDown(True)
    evento.SetEventObject(finestra.lista)
    finestra._gancio(evento)
    assert chiesti == ["spegni", "inizializza", "stacca", "casuali"]
    assert finestra.GetTitle() == "VCO in B2"

# Mappature, dalla 1.15.0

CACHE_MAPPE = {"plugin": {"Fundamental": {"modelli": {"VCO": {"nome": "VCO", "parametri": [MODO, FREQ, VECCHIO]}}}}}
SENZA_PRESE = {"parametri": [], "ingressi": [], "uscite": []}


class Mappatrice:
    """Quello che la finestra principale dà al Fronte per le mappature: qui tocca solo la griglia."""

    def __init__(self, griglia):
        self.griglia = griglia
        self.interi = []

    def mappa(self, mappatore, cc, bersaglio, parametro, al_posto=None, **altro):
        nuova, _tolta = self.griglia.mappa(mappatore, cc, bersaglio, parametro, al_posto, massimo=fo.mappature.massimo(mappatore), **altro)
        return ("Mappato " + fo.mappature.testo_ingresso(nuova)).strip(), None

    def smappa(self, mappa):
        self.griglia.smappa(mappa)
        return "Tolta", None

    def imposta(self, vecchia, nuova, descrizione):
        self.griglia.mappa(nuova.mappatore, nuova.cc, nuova.bersaglio, nuova.parametro, vecchia, nota=nuova.nota, canale=nuova.canale,
                           impostazioni=nuova.impostazioni)
        return descrizione, None

    def intero(self, mappatore, bersaglio):
        self.interi.append((mappatore, bersaglio))
        return "Intero", None

    def per_il_fronte(self):
        return {"mappa": self.mappa, "smappa": self.smappa, "imposta": self.imposta, "intero": self.intero}


def _impara(monkeypatch, *risposte):
    """Il dialogo che impara, finto: dà le risposte in fila e annota cosa gli si chiede."""
    chieste, risposte = [], list(risposte)

    def impara(_genitore, titolo, tipo, attuale=None, vivo=None, avvisa=None, ascolta=True):
        chieste.append((titolo, tipo, attuale))
        return risposte.pop(0)
    monkeypatch.setattr(fo.mappature, "impara", impara)
    return chieste


def _righe(finestra):
    return [finestra.lista.GetString(i) for i in range(finestra.lista.GetCount())]


def test_ctrl_m_sul_parametro(apri, monkeypatch, suonati):
    griglia = g.Griglia(3, 2)
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=7)
    griglia.metti(0, 0, vco)
    mappatrice = Mappatrice(griglia)
    finestra = apri(oggetto=vco, griglia=griglia, mappa=mappatrice.mappa, smappa=mappatrice.smappa)
    _scegli(finestra, "Frequency")
    assert _ctrl(finestra, "M") == "Nella griglia non c'è un mappatore, come MIDI Map. Posalo dalla libreria, poi torna qui con Ctrl+M."
    assert suonati[-1] == "azione_impossibile"
    midi_map = g.Oggetto("Core", "MIDI-Map", "MIDI-Map")
    griglia.metti(1, 0, midi_map)
    chieste = _impara(monkeypatch, 74, None, 21, 5)
    assert _ctrl(finestra, "M") == "Mappato CC 74"
    assert chieste == [("Mappa Frequency di VCO", "cc", None)]
    # La riga del parametro mappato dice il CC, sempre, e la selezione resta lì.
    assert finestra.lista.GetString(1) == "Frequency: 261.63 Hz, CC 74"
    assert finestra.parametro_scelto()["nome"] == "Frequency"
    assert _ctrl(finestra, "M") == "Mappatura annullata"
    assert _ctrl(finestra, "M") == "Mappato CC 21"
    assert chieste[-1] == ("Mappa Frequency di VCO", "cc", 74)
    assert griglia.mappe == [g.Mappa(midi_map, 21, vco, 2)]
    # Con due MIDI-Map si sceglie quale; quello che lo mappa già lo dice.
    secondo = g.Oggetto("Core", "MIDI-Map", "MIDI-Map")
    griglia.metti(2, 0, secondo)
    pop_up = []

    def scegli(_genitore, titolo, rami, menu=None, azione=None, iniziale=None):
        pop_up.append((titolo, [voce[0] for voce in rami[0][1]]))
        return secondo
    monkeypatch.setattr(fo.testi_cavi, "scegli", scegli)
    assert _ctrl(finestra, "M") == "Mappato CC 5"
    assert pop_up == [("Con quale mappatore", ["B1 MIDI-Map, in uso", "C1 MIDI-Map"])]
    assert griglia.mappe == [g.Mappa(secondo, 5, vco, 2)]
    assert _ctrl(finestra, "M", shift=True) == "Tolta"
    assert griglia.mappe == [] and finestra.lista.GetString(1) == "Frequency: 261.63 Hz"
    assert _ctrl(finestra, "M", shift=True) == "Frequency non è mappato"
    # Senza la finestra principale, per esempio dalla libreria, le mappature non si fanno.
    sola = apri()
    _scegli(sola, "Frequency")
    assert _ctrl(sola, "M") == "Le mappature si fanno dalla finestra di un oggetto della griglia"


def test_slot_di_midi_map(apri, monkeypatch, suonati):
    griglia = g.Griglia(3, 2)
    midi_map = g.Oggetto("Core", "MIDI-Map", "MIDI-Map", id=8)
    vco = g.Oggetto("Fundamental", "VCO", "VCO")
    griglia.metti(0, 0, midi_map)
    griglia.metti(1, 0, vco)
    mappatrice = Mappatrice(griglia)
    finestra = apri(oggetto=midi_map, griglia=griglia, descrizione=SENZA_PRESE, mappa=mappatrice.mappa, smappa=mappatrice.smappa,
                    cache=CACHE_MAPPE)
    assert _righe(finestra) == ["Mappa nuova"]
    alberi, scelti = [], [("parametro", vco, 2), ("parametro", vco, 1)]

    def scegli(_genitore, titolo, rami, menu=None, azione=None, iniziale=None):
        alberi.append((titolo, [(voce[0], [figlio[0] for figlio in voce[2]]) for voce in rami[0][1]], iniziale))
        return scelti.pop(0)
    monkeypatch.setattr(fo.testi_cavi, "scegli", scegli)
    chieste = _impara(monkeypatch, 21, 30)
    finestra.lista.SetSelection(0)
    assert _premi(finestra, wx.WXK_RETURN) == "Mappato CC 21"
    # Il MIDI-Map non si mappa da sé: l'albero ha il VCO, coi parametri che si vedono.
    assert alberi == [("Il parametro da mappare", [("B1 VCO", ["Sync mode", "Frequency"])], None)]
    assert chieste == [("Mappa Frequency di B1 VCO", "cc", None)]
    assert _righe(finestra) == ["Mappa 1: CC 21, B1 VCO, Frequency", "Mappa nuova"] and finestra.lista.GetSelection() == 0
    # Invio sullo slot pieno parte dal suo parametro, e il nuovo ne prende il posto.
    assert _premi(finestra, wx.WXK_RETURN) == "Mappato CC 30"
    assert alberi[-1] == ("Il parametro da mappare", [("B1 VCO", ["Sync mode", "Frequency, CC 21"])], ("parametro", vco, 2))
    assert chieste[-1] == ("Mappa Sync mode di B1 VCO", "cc", 21)
    assert griglia.mappe == [g.Mappa(midi_map, 30, vco, 1)]
    assert _righe(finestra) == ["Mappa 1: CC 30, B1 VCO, Sync mode", "Mappa nuova"]
    assert _premi(finestra, wx.WXK_DELETE) == "Tolta"
    assert griglia.mappe == [] and _righe(finestra) == ["Mappa nuova"]
    assert _premi(finestra, wx.WXK_DELETE) == "Lo slot è vuoto" and suonati[-1] == "azione_impossibile"


def test_celle_di_midi_cc_e_midi_gate(apri, monkeypatch):
    midi_cc = g.Oggetto("Core", "MIDICCToCVInterface", "MIDI-CC", id=9)
    descrizione = dict(SENZA_PRESE, uscite=[{"indice": i, "nome": f"Cell {i + 1}"} for i in range(16)])
    cronologia = Cronologia(midi_cc)
    finestra = apri(oggetto=midi_cc, descrizione=descrizione, griglia=cronologia.griglia, **cronologia.per_la_finestra())
    righe = _righe(finestra)
    assert righe[:2] == ["Cell 1: CC 1", "Cell 2: CC 2"] and len(righe) == 16
    finestra.lista.SetSelection(2)
    chieste = _impara(monkeypatch, 74, None)
    assert _premi(finestra, wx.WXK_RETURN) == "Cell 3: CC 74"
    assert chieste == [("Cell 3 di MIDI-CC", "cc", 3)]
    assert midi_cc.opzioni["ccs"][:4] == [1, 2, 74, 4]
    assert finestra.lista.GetSelection() == 2
    assert _premi(finestra, wx.WXK_RETURN) == "Annullato. Cell 3: CC 74"
    # Come in Rack, un CC sta in una cella sola: chi l'aveva resta senza. Ctrl+Z rimette tutto.
    finestra.lista.SetSelection(3)
    _impara(monkeypatch, 74)
    assert _premi(finestra, wx.WXK_RETURN) == "Cell 4: CC 74" and midi_cc.opzioni["ccs"][:4] == [1, 2, -1, 74]
    assert finestra.lista.GetString(2) == "Cell 3: nessun CC" and _ctrl(finestra, "Z") == "Cell 4 di MIDI-CC"
    assert midi_cc.opzioni["ccs"][:4] == [1, 2, 74, 4]
    # Ctrl+Z rimette la cella com'era.
    finestra.lista.SetSelection(2)
    assert _ctrl(finestra, "Z") == "Cell 3 di MIDI-CC"
    assert midi_cc.opzioni["ccs"][2] == 3 and finestra.lista.GetString(2) == "Cell 3: CC 3"
    gate = g.Oggetto("Core", "MIDITriggerToCVInterface", "MIDI-Gate", id=10)
    finestra = apri(oggetto=gate, descrizione=dict(SENZA_PRESE, uscite=[{"indice": i, "nome": f"Gate {i + 1}"} for i in range(16)]))
    assert _righe(finestra)[:2] == ["Gate 1: Do3", "Gate 2: Do#3"]
    finestra.lista.SetSelection(0)
    chieste = _impara(monkeypatch, 60)
    assert _premi(finestra, wx.WXK_RETURN) == "Gate 1: Do4"
    assert chieste == [("Gate 1 di MIDI-Gate", "nota", 48)]


# Dalla 1.16.0, i mappatori di stoermelder


def _scegli_in_fila(monkeypatch, *scelti):
    """testi_cavi.scegli, finto: dà le scelte in fila e annota titolo, voci e voce iniziale."""
    chiesti, scelti = [], list(scelti)

    def scegli(_genitore, titolo, rami, menu=None, azione=None, iniziale=None):
        chiesti.append((titolo, [voce[0] for voce in rami[0][1]], iniziale))
        return scelti.pop(0)
    monkeypatch.setattr(fo.testi_cavi, "scegli", scegli)
    return chiesti


def test_ctrl_m_coi_mappatori_di_stoermelder(apri, monkeypatch):
    griglia = g.Griglia(4, 2)
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=7)
    cat, cv_map = g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT"), g.Oggetto("Stoermelder-P1", "CVMap", "CV-MAP")
    micro = g.Oggetto("Stoermelder-P1", "CVMapMicro", "µMAP")
    for colonna, oggetto in enumerate((vco, cat, cv_map, micro)):
        griglia.metti(colonna, 0, oggetto)
    mappatrice = Mappatrice(griglia)
    finestra = apri(oggetto=vco, griglia=griglia, **mappatrice.per_il_fronte())
    chiesti = _scegli_in_fila(monkeypatch, cat, cv_map, micro, micro)
    chieste = _impara(monkeypatch, ("nota", 60))
    _scegli(finestra, "Frequency")
    # MIDI-CAT impara il CC o la nota.
    assert _ctrl(finestra, "M") == "Mappato nota Do4"
    assert chiesti[0] == ("Con quale mappatore", ["B1 MIDI-CAT", "C1 CV-MAP", "D1 µMAP"], None)
    assert chieste == [("Mappa Frequency di VCO", "cc_o_nota", None)]
    assert finestra.lista.GetString(1) == "Frequency: 261.63 Hz, nota Do4"
    # CV-MAP non impara niente: prende il primo canale libero.
    assert _ctrl(finestra, "M") == "Mappato ingresso 1 canale 1"
    assert chiesti[1] == ("Con quale mappatore", ["B1 MIDI-CAT, in uso", "C1 CV-MAP", "D1 µMAP"], cat)
    assert finestra.lista.GetString(1) == "Frequency: 261.63 Hz, CV-MAP ingresso 1 canale 1"
    # µMAP ha uno slot solo: la mappatura nuova prende il posto di quella di prima.
    assert _ctrl(finestra, "M") == "Mappato" and finestra.lista.GetString(1) == "Frequency: 261.63 Hz, µMAP"
    _scegli(finestra, "Sync mode")
    _ctrl(finestra, "M")
    assert griglia.mappe == [g.Mappa(micro, None, vco, 1)] and finestra.lista.GetString(1) == "Frequency: 261.63 Hz"


def _valori_scritti(monkeypatch, *valori):
    """wx.TextEntryDialog, finto: dà i valori in fila."""
    valori = list(valori)

    class Valore:
        def __init__(self, *argomenti, **opzioni):
            self.valore = valori.pop(0)

        def ShowModal(self):
            return wx.ID_OK

        def GetValue(self):
            return self.valore

        def Destroy(self):
            pass
    monkeypatch.setattr(fo.wx, "TextEntryDialog", Valore)


def _etichette(menu):
    return [voce.GetItemLabelText() for voce in menu.GetMenuItems()]


def test_slot_di_midi_cat(apri, monkeypatch, suonati):
    griglia = g.Griglia(3, 2)
    cat = g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT", id=8)
    vco = g.Oggetto("Fundamental", "VCO", "VCO")
    griglia.metti(0, 0, cat)
    griglia.metti(1, 0, vco)
    mappatrice = Mappatrice(griglia)
    finestra = apri(oggetto=cat, griglia=griglia, descrizione=SENZA_PRESE, cache=CACHE_MAPPE, **mappatrice.per_il_fronte())
    assert _righe(finestra) == ["Mappa nuova", "Mappa un modulo intero"]
    _scegli_in_fila(monkeypatch, ("parametro", vco, 2), vco)
    chieste = _impara(monkeypatch, ("cc", 7), ("nota", 62), ("cc", 9))
    finestra.lista.SetSelection(0)
    assert _premi(finestra, wx.WXK_RETURN) == "Mappato CC 7"
    assert chieste == [("Mappa Frequency di B1 VCO", "cc_o_nota", None)]
    assert _righe(finestra) == ["Mappa 1: CC 7, B1 VCO, Frequency", "Mappa nuova", "Mappa un modulo intero"]
    # Ctrl+M sullo slot impara di nuovo, e il parametro resta.
    assert _ctrl(finestra, "M") == "Mappato nota Re4"
    assert chieste[-1] == ("Mappa Frequency di B1 VCO", "cc_o_nota", ("cc", 7))
    mappa = griglia.mappe[0]
    assert mappa == g.Mappa(cat, None, vco, 2, nota=62)
    # Il menu dello slot ha le sue impostazioni: con una nota, il modo della nota.
    menu = wx.Menu()
    finestra._impostazioni_nel_menu(menu, mappa)
    assert _etichette(menu) == ["Modo della nota: Momentary", "Manda note on con velocità 0", "Slew: 0.00...", "Minimo: 0%...",
                                "Massimo: 100%...", "Curva: 0.00...", "Intervallo", "Etichetta: nessuna..."]
    menu.Destroy()
    finestra.imposta_slot(mappa, "Modo della nota: Toggle", noteMode=2)
    assert finestra.ultimo_annuncio == "Modo della nota: Toggle"
    assert griglia.mappe == [mappa._replace(impostazioni=(("noteMode", 2),))] and finestra.lista.GetSelection() == 0
    # Imparando di nuovo, lo slot tiene le sue impostazioni.
    _ctrl(finestra, "M")
    assert griglia.mappe[0].cc == 9 and griglia.mappe[0].nota is None and griglia.mappe[0].impostazioni == (("noteMode", 2),)
    menu = wx.Menu()
    finestra._impostazioni_nel_menu(menu, griglia.mappe[0])
    assert _etichette(menu)[:2] == ["Modo del CC: Direct", "14-bit"]
    menu.Destroy()
    # I cursori si scrivono nei limiti di Rack; fuori, no.
    _valori_scritti(monkeypatch, "7", "0,5", "-50%", "Filtro")
    finestra.scrivi_cursore(griglia.mappe[0], "slew", "Slew", 0.0, 5.0, False)
    assert finestra.ultimo_annuncio == "Scrivi un numero da 0.00 a 5.00" and suonati[-1] == "azione_impossibile"
    finestra.scrivi_cursore(griglia.mappe[0], "slew", "Slew", 0.0, 5.0, False)
    assert finestra.ultimo_annuncio == "Slew: 0.50"
    finestra.scrivi_cursore(griglia.mappe[0], "min", "Minimo", -1.0, 2.0, True)
    assert finestra.ultimo_annuncio == "Minimo: -50%"
    finestra.scrivi_etichetta(griglia.mappe[0])
    assert finestra.ultimo_annuncio == "Etichetta: Filtro"
    assert griglia.mappe[0].impostazioni == (("label", "Filtro"), ("min", -0.5), ("noteMode", 2), ("slew", 0.5))
    assert _righe(finestra)[0] == "Mappa 1: CC 9, B1 VCO, Frequency, etichetta Filtro"
    # Uguale a prima: si dice, e basta.
    finestra.imposta_slot(griglia.mappe[0], "Slew: 0.50", slew=0.5)
    assert finestra.ultimo_annuncio == "Slew: 0.50"
    # Mappa un modulo intero chiede l'oggetto, e lo passa alla finestra principale.
    finestra.lista.SetSelection(2)
    assert _premi(finestra, wx.WXK_RETURN) == "Intero" and mappatrice.interi == [(cat, vco)]


def test_slot_di_cv_pam_e_canali(apri, monkeypatch, suonati):
    griglia = g.Griglia(3, 2)
    cv_pam = g.Oggetto("Stoermelder-P1", "CVPam", "CV-PAM", id=8)
    vco = g.Oggetto("Fundamental", "VCO", "VCO")
    griglia.metti(0, 0, cv_pam)
    griglia.metti(1, 0, vco)
    mappatrice = Mappatrice(griglia)
    finestra = apri(oggetto=cv_pam, griglia=griglia, descrizione=SENZA_PRESE, cache=CACHE_MAPPE, **mappatrice.per_il_fronte())
    assert _righe(finestra) == ["Mappa nuova"]
    chieste = _impara(monkeypatch)
    _scegli_in_fila(monkeypatch, ("parametro", vco, 2), ("parametro", vco, 1))
    finestra.lista.SetSelection(0)
    assert _premi(finestra, wx.WXK_RETURN) == "Mappato uscita 1 canale 1"
    finestra.lista.SetSelection(1)
    assert _premi(finestra, wx.WXK_RETURN) == "Mappato uscita 1 canale 2"
    # CV-PAM non impara niente, e Ctrl+M sullo slot lo dice.
    assert chieste == []
    finestra.lista.SetSelection(0)
    assert _ctrl(finestra, "M") == "CV-PAM non impara dal controller: Invio sceglie il parametro" and suonati[-1] == "azione_impossibile"
    prima = fo.mappature.mappe_del_mappatore(griglia, cv_pam)[0]
    menu = wx.Menu()
    finestra._impostazioni_nel_menu(menu, prima)
    assert _etichette(menu) == ["Canale d'uscita: uscita 1 canale 1"]
    uscita_1 = menu.GetMenuItems()[0].GetSubMenu().GetMenuItems()[0].GetSubMenu()
    voci = uscita_1.GetMenuItems()
    # Il canale preso da un'altra mappatura dice quale, e non si sceglie.
    assert voci[0].IsChecked() and voci[1].GetItemLabelText() == "Canale 2, B1 VCO Sync mode" and not voci[1].IsEnabled()
    menu.Destroy()
    finestra.cambia_canale(prima, 20)
    assert finestra.ultimo_annuncio == "Canale d'uscita: uscita 2 canale 5"
    # Le righe vanno per canale: lo slot spostato ora è il secondo, e la selezione lo segue.
    assert _righe(finestra) == ["Mappa 1: uscita 1 canale 2, B1 VCO, Sync mode", "Mappa 2: uscita 2 canale 5, B1 VCO, Frequency", "Mappa nuova"]
    assert finestra.lista.GetSelection() == 1


def test_il_fronte_del_mappatore_non_mostra_le_voci_che_mappano(apri):
    griglia = g.Griglia(2, 1)
    cv_map = g.Oggetto("Stoermelder-P1", "CVMap", "CV-MAP", id=8)
    griglia.metti(0, 0, cv_map)
    finestra = apri(oggetto=cv_map, griglia=griglia, descrizione=SENZA_PRESE, cache=CACHE_MAPPE, **Mappatrice(griglia).per_il_fronte())
    finestra._menu_da_rack([{"tipo": "voce", "testo": "Audio rate processing"}, {"tipo": "voce", "testo": "Clear all mappings"},
                            {"tipo": "voce", "testo": "Map module (left)"}], None)
    assert _righe(finestra) == ["Mappa nuova", "Mappa un modulo intero", "Menu del modulo, 1 voce", "Audio rate processing"]
    assert fo.mappature.voci_escluse(g.Oggetto("Fundamental", "VCO", "VCO")) == set()


def test_la_finestra_distrutta_ferma_l_orologio(app_wx, senza_avvisi, monkeypatch):
    """Distrutta senza smetti_display, la finestra ferma l'orologio del Display da sé. Prima della
    1.16.0 restava acceso col padrone liberato, e il primo battito faceva cadere Python."""
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    finestra = fo.FinestraOggetto(None, g.Oggetto("Fundamental", "VCO", "VCO", id=7), "B2", DESCRIZIONE, nomi_personali.vuoti(), vivo=VivoFinto())
    orologio = finestra.orologio
    assert orologio.IsRunning()
    # Un controllo figlio distrutto non lo ferma.
    wx.TextCtrl(finestra).Destroy()
    assert orologio.IsRunning()
    finestra.Destroy()
    wx.SafeYield(None, True)
    assert not orologio.IsRunning()


class VivoNote(VivoFinto):
    """Il modulo Notes, col suo campo a più righe. Come dal_vivo, scrivere lo cambia e lo fa
    ricordare all'oggetto, e la risposta porta il modulo di prima."""

    def __init__(self, testo="Basso acido\nseconda\nterza"):
        super().__init__()
        self.testo = testo

    def info(self, oggetto, richiamo):
        richiamo({"parametri": [], "ingressi": [], "uscite": []}, None)

    def campi(self, oggetto, richiamo):
        self.chiamate.append(("campi",))
        richiamo([{"indice": 0, "etichetta": "", "multiriga": True, "password": False, "testo": self.testo}], None)

    def scrivi_campo(self, oggetto, campo, testo, richiamo):
        self.chiamate.append(("scrivi_campo", campo["indice"], campo["etichetta"], testo))
        if testo == "rifiutato":
            richiamo(None, "il pannello è cambiato: il campo non c'è più")
            return
        vecchio, self.testo = self.testo, testo
        oggetto.opzioni["text"] = testo
        richiamo({"campo": dict(campo, testo=testo), "prima": {"data": {"text": vecchio}, "params": []},
                  "modulo": {"data": {"text": testo}, "params": []}}, None)

    def opzioni(self, oggetto, scelte, richiamo, ricorda=True):
        self.chiamate.append(("opzioni", dict(scelte)))
        self.testo = scelte.get("text", self.testo)
        oggetto.opzioni.update(scelte)
        richiamo({}, None)


def test_campo_di_testo_nel_fronte(apri, monkeypatch, suonati):
    oggetto = g.Oggetto("Core", "Notes", "Notes", id=9)
    vivo = VivoNote()
    cronologia = Cronologia(oggetto, vivo)
    finestra = apri(vivo=vivo, oggetto=oggetto, descrizione={"parametri": [], "ingressi": [], "uscite": []},
                    **cronologia.per_la_finestra())
    assert finestra.lista.GetString(0) == "Testo: Basso acido, 3 righe"
    finestra.lista.SetSelection(0)
    risposte, aperti = [], []

    class Dialogo:
        def __init__(self, genitore, titolo, campo):
            aperti.append((titolo, campo["testo"]))

        def ShowModal(self):
            return wx.ID_OK if risposte[0] is not None else wx.ID_CANCEL

        def testo(self):
            return risposte[0]

        def Destroy(self):
            risposte.pop(0)
    monkeypatch.setattr(fo.campi_testo, "DialogoCampo", Dialogo)
    risposte.append("Nuove note\ncon due righe")
    assert _premi(finestra, wx.WXK_RETURN) == "Testo: Nuove note, 2 righe"
    # Il dialogo parte dal testo intero, e il titolo dice di quale oggetto.
    assert aperti == [("Testo di Notes", "Basso acido\nseconda\nterza")]
    assert vivo.chiamate[-1] == ("scrivi_campo", 0, "", "Nuove note\ncon due righe")
    assert oggetto.opzioni == {"text": "Nuove note\ncon due righe"}
    assert [p.nome for p in cronologia.storia.indietro] == ["Testo di Notes"]
    # Dalla 1.22.0 il testo confermato ha il suo suono.
    assert suonati == ["testo_confermato"]
    # Lo stesso testo non va a Rack, e Annulla nemmeno.
    scritti = len([c for c in vivo.chiamate if c[0] == "scrivi_campo"])
    risposte.append("Nuove note\ncon due righe")
    assert _premi(finestra, wx.WXK_RETURN) == "Testo: invariato"
    risposte.append(None)
    _premi(finestra, wx.WXK_RETURN)
    assert len([c for c in vivo.chiamate if c[0] == "scrivi_campo"]) == scritti
    # Ogni testo confermato è un passo suo, anche sullo stesso campo.
    risposte.append("Terzo")
    assert _premi(finestra, wx.WXK_RETURN) == "Testo: Terzo"
    assert [p.nome for p in cronologia.storia.indietro] == ["Testo di Notes", "Testo di Notes"]
    assert _ctrl(finestra, "Z") == "Testo di Notes"
    assert ("opzioni", {"text": "Nuove note\ncon due righe"}) in vivo.chiamate
    assert finestra.lista.GetString(0) == "Testo: Nuove note, 2 righe"
    assert _ctrl(finestra, "Z") == "Testo di Notes"
    assert oggetto.opzioni == {"text": "Basso acido\nseconda\nterza"}
    assert finestra.lista.GetString(0) == "Testo: Basso acido, 3 righe"
    # Un campo che Rack rifiuta lo dice, e i campi si rileggono.
    finestra.lista.SetSelection(0)
    risposte.append("rifiutato")
    letture = len([c for c in vivo.chiamate if c[0] == "campi"])
    assert _premi(finestra, wx.WXK_RETURN) == "Il testo non è cambiato: il pannello è cambiato: il campo non c'è più"
    assert suonati[-1] == "azione_impossibile"
    assert len([c for c in vivo.chiamate if c[0] == "campi"]) == letture + 1


def test_campo_di_testo_dopo_le_porte(apri):
    vivo = VivoNote()
    vivo.porte = [{"tipo": "midi", "ingresso": True, "driver": 1, "dispositivo": -1, "canale": -1,
                   "drivers": [], "dispositivi": [], "canali": []}]
    finestra = apri(vivo=vivo, oggetto=g.Oggetto("Core", "Notes", "Notes", id=9), descrizione={"parametri": [], "ingressi": [], "uscite": []})
    righe = [finestra.lista.GetString(i) for i in range(finestra.lista.GetCount())]
    assert righe[-1] == "Testo: Basso acido, 3 righe" and righe[0].startswith("MIDI in, driver")


def test_la_riga_app_si_rilegge_prima_di_aprirsi(apri, monkeypatch, suonati):
    """Dalla 2.14.0, issue 15: i programmi che suonano cambiano da soli, e Invio sulla riga App li chiede
    a Rack prima di mostrarli."""
    def menu(*nomi):
        return [{"tipo": "separatore", "posto": 0}, {"tipo": "sottomenu", "testo": "App", "posto": 1, "destra": "nessuna", "voci": [
            {"tipo": "voce", "testo": nome, "posto": posto, "spuntata": nome == "nessuna"} for posto, nome in enumerate(("nessuna", *nomi))]}]

    risposte = menu("NVDA"), menu("Firefox", "NVDA"), None

    class VivoSorgente(VivoMenu):
        letti = 0

        def menu(self, _oggetto, richiamo):
            risposta = risposte[min(self.letti, 2)]
            self.letti += 1
            richiamo(risposta, None if risposta is not None else "Rack non è in funzione")
    vivo = VivoSorgente()
    finestra = apri(vivo=vivo, oggetto=g.Oggetto("SoundClay", "SorgenteApp", "Sorgente app", id=7))
    visti = []
    monkeypatch.setattr(fo.FinestraOggetto, "_pop_up_del_menu", lambda _finestra, voci: visti.append([v["testo"] for v in voci]))
    finestra.lista.SetSelection(finestra.lista.GetCount() - 1)
    assert finestra.lista.GetStringSelection() == "App: nessuna" and vivo.letti == 1
    _premi(finestra, wx.WXK_RETURN)
    assert vivo.letti == 2 and visti == [["nessuna", "Firefox", "NVDA"]]
    assert finestra.lista.GetStringSelection() == "App: nessuna"
    # Anche le frecce lavorano sull'elenco di adesso: Firefox è arrivato dopo l'apertura.
    vivo.letti = 1
    finestra._menu_da_rack(menu("NVDA"), None)
    _premi(finestra, wx.WXK_RIGHT)
    assert vivo.letti == 2 and vivo.chiamate[-1] == ("scegli_menu", [1, 1], "Firefox", None)
    # Se Rack non risponde lo si dice, e non si apre niente.
    finestra._menu_da_rack(menu("NVDA"), None)
    _premi(finestra, wx.WXK_RETURN)
    assert finestra.ultimo_annuncio == "Rack non è in funzione" and suonati[-1] == "azione_impossibile" and len(visti) == 1


def test_la_finestra_riprende_quando_rack_torna(apri):
    """Dalla 2.11.1: aperta mentre Rack è fermo, la finestra lavora sull'oggetto; quando Rack torna gli manda
    i valori cambiati intanto, si rilegge e da lì i cambi gli arrivano."""
    vivo = VivoFinto()
    vivo.stato_rack = "in avvio"
    oggetto = g.Oggetto("Fundamental", "VCO", "VCO", id=7, valori={2: 5.0})
    finestra = apri(vivo=vivo, oggetto=oggetto)
    assert finestra.vivo is None
    finestra.rack_e_tornato()
    assert finestra.vivo is None and vivo.chiamate == []
    vivo.stato_rack = "in funzione"
    finestra.rack_e_tornato()
    assert finestra.vivo is vivo and ("param", 2, 5.0, None) in vivo.chiamate and finestra.orologio.IsRunning()
    quante = len(vivo.chiamate)
    finestra.rack_e_tornato()
    assert len(vivo.chiamate) == quante


def test_aperta_prima_che_il_modulo_nasca(apri, monkeypatch):
    """Dalla 2.16.0: Invio subito dopo aver posato un modulo lento a nascere. La finestra riparte dal vivo da
    sola, senza doverla riaprire; se la si chiude prima, o il modulo non nasce mai, si smette."""
    attese = []
    monkeypatch.setattr(wx, "CallLater", lambda _millisecondi, funzione, *argomenti: attese.append((funzione, argomenti)))
    chiesti = []

    class Vivo:
        stato_rack = fo.IN_FUNZIONE

        def __getattr__(self, nome):
            return lambda *_a, **_k: chiesti.append(nome)
    oggetto = g.Oggetto("Fundamental", "VCO", "VCO")
    finestra = apri(vivo=Vivo(), oggetto=oggetto)
    assert finestra.vivo is None and chiesti == [] and len(attese) == 1
    funzione, argomenti = attese.pop()
    funzione(*argomenti)
    assert finestra.vivo is None and len(attese) == 1
    oggetto.id = 9
    funzione, argomenti = attese.pop()
    funzione(*argomenti)
    assert finestra.vivo is not None and {"info", "menu", "letture"} <= set(chiesti) and attese == []
    # Con Rack fermo non si aspetta: quando torna avvisa lui.
    apri(oggetto=g.Oggetto("Fundamental", "VCO", "VCO"))
    assert attese == []
    altra = apri(vivo=Vivo(), oggetto=g.Oggetto("Fundamental", "VCO", "VCO"))
    altra._aspetta_che_nasca(0)
    assert len(attese) == 1


def test_ctrl_m_posa_il_mappatore(apri, monkeypatch):
    """Dalla 2.17.0, issue 20: senza un mappatore SoundClay chiede, impara e solo dopo posa. Con No, o annullando
    l'ascolto, la griglia resta com'era."""
    from types import SimpleNamespace
    griglia = g.Griglia(3, 2)
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=7)
    griglia.metti(0, 0, vco)
    mappatrice, midi_map = Mappatrice(griglia), g.Oggetto("Core", "MIDI-Map", "MIDI Map")
    chiamate, domande, risposte = [], [], [wx.NO, wx.YES, wx.YES]

    def mappa(mappatore, cc, bersaglio, parametro, al_posto=None, **altro):
        chiamate.append((mappatore, cc, bersaglio, parametro))
        griglia.metti(1, 0, mappatore)
        return mappatrice.mappa(mappatore, cc, bersaglio, parametro, al_posto, **altro)
    finestra = apri(oggetto=vco, griglia=griglia, mappa=mappa, smappa=mappatrice.smappa, principale=SimpleNamespace(mappatore_da_posare=lambda: midi_map))
    _scegli(finestra, "Frequency")
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *_a, **_k: domande.append(testo) or risposte.pop(0))
    _impara(monkeypatch, None, 74)
    _ctrl(finestra, "M")
    assert domande == ["Nella griglia non c'è un mappatore. Poso un MIDI Map e mappo Frequency?"] and chiamate == []
    assert _ctrl(finestra, "M") == "Mappatura annullata" and chiamate == [] and griglia.quanti() == 1
    assert _ctrl(finestra, "M") == "Mappato CC 74" and chiamate == [(midi_map, 74, vco, 2)]
    # Dall'elenco delle mappature il Fronte parte dal parametro; un numero che non c'è non fa danni.
    finestra.lista.SetSelection(0)
    finestra.parti_dal_parametro(2)
    assert finestra.parametro_scelto()["nome"] == "Frequency"
    finestra.parti_dal_parametro(99)
    assert finestra.parametro_scelto()["nome"] == "Frequency"
    # Uno fra i Parametri nascosti, in questa finestra, si vede: il cursore è davvero su di lui.
    assert all(p["indice"] != 0 for p in finestra.visibili)
    finestra.parti_dal_parametro(0)
    assert finestra.parametro_scelto()["indice"] == 0
