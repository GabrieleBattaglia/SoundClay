"""Prove della finestra principale, sul desktop nascosto, con i tasti mandati ai gestori.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

from types import SimpleNamespace

import pytest
import wx

import colori
import finestra as f
import griglia as g
import menu_modulo
import nomi_personali


class SintesiFinta:
    def __init__(self):
        self.detti = []

    def dici(self, testo, *argomenti, **opzioni):
        self.detti.append(testo)


CACHE = {"versione_cache": 1, "rack": "VCV Rack 2.6.4", "plugin": {
    "Fundamental": {"versione": "2.6.4", "nome": "VCV Free", "marca": "VCV", "modelli": {
        "VCO": {"nome": "VCO", "descrizione": "Oscillatore", "etichette": ["Oscillator"], "nascosto": False, "parametri": [],
                "ingressi": [{"indice": 0, "nome": "V/Oct"}, {"indice": 1, "nome": "#2"}], "uscite": [{"indice": 0, "nome": "Sine"}]},
        "Nascosto": {"nome": "Vecchio", "descrizione": "", "etichette": [], "nascosto": True, "parametri": [], "ingressi": [], "uscite": []},
    }},
    "SoundClay": {"versione": "2.1.0", "nome": "SoundClay", "marca": "", "modelli": {
        "Bridge": {"nome": "Bridge", "descrizione": "", "etichette": [], "nascosto": False, "parametri": [], "ingressi": [], "uscite": []}}},
}, "scartati": []}


def _tasto(codice, ctrl=False, alt=False, shift=False):
    evento = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
    evento.SetKeyCode(codice)
    evento.SetControlDown(ctrl)
    evento.SetAltDown(alt)
    evento.SetShiftDown(shift)
    return evento


@pytest.fixture
def finestra(app_wx, senza_avvisi, monkeypatch):
    nomi = nomi_personali.vuoti()
    nomi_personali.rinomina(nomi, "Fundamental", "VCO", "ingressi", 1, "FM")
    sintesi = SintesiFinta()
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    finestra = f.Finestra(cache=CACHE, nomi=nomi, sintesi=sintesi)
    finestra.guardia.grazia = 0
    yield finestra
    finestra.Destroy()


def _premi(finestra, codice, **modificatori):
    finestra.tasto(_tasto(codice, **modificatori))
    return finestra.ultimo_annuncio if hasattr(finestra, "ultimo_annuncio") else None


def _cursore(finestra):
    _ok, colonna, riga = finestra.area.PositionToXY(finestra.area.GetInsertionPoint())
    linea = finestra.area.GetLineText(riga)
    return linea[colonna:colonna + 3]


def _posa_vco(finestra, monkeypatch):
    class Finto:
        def __init__(self, genitore, moduli, casa, *_altro):
            assert [m["modello"] for m in moduli] == ["VCO"]
            self.scelto = moduli[0]

        def ShowModal(self):
            return wx.ID_OK

        def Destroy(self):
            pass
    monkeypatch.setattr(f, "DialogoModuli", Finto)
    return _premi(finestra, wx.WXK_RETURN)


def test_manuale_dell_oggetto(finestra, monkeypatch, suonati):
    """Ctrl+F1 nella griglia: il manuale del modulo della casa."""
    chiesti, in_attesa = [], []
    monkeypatch.setattr("manuali.cerca", lambda plugin, modello, richiamo: chiesti.append((plugin, modello)) or in_attesa.append((richiamo, modello)))
    monkeypatch.setattr("manuali.apri_trovato", lambda modello, nome: (f"manuale di {nome}", modello == "VCO"))
    monkeypatch.setattr(f, "ATTESA_DEL_MANUALE", 60_000)

    def rispondi():
        richiamo, modello = in_attesa.pop()
        richiamo(modello)
        for _giro in range(20):
            wx.SafeYield()
    finestra.manuale_oggetto()
    assert finestra.ultimo_annuncio == "Casa vuota" and suonati[-1] == "azione_impossibile"
    _posa_vco(finestra, monkeypatch)
    finestra.manuale_oggetto()
    # Se la pagina tarda lo si dice, e ripremuto intanto non ne cerca un'altra.
    finestra._manuali_cercati["Fundamental", "VCO"].Notify()
    assert finestra.ultimo_annuncio == "Cerco il manuale di VCO"
    finestra.manuale_oggetto()
    assert chiesti == [("Fundamental", "VCO")]
    # Di un altro modulo sì, senza perdere il primo: ognuno ha la sua risposta.
    finestra.dici_manuale("Fundamental", "VCA", "VCA")
    assert chiesti == [("Fundamental", "VCO"), ("Fundamental", "VCA")]
    rispondi()
    assert finestra.ultimo_annuncio == "manuale di VCA" and list(finestra._manuali_cercati) == [("Fundamental", "VCO")]
    rispondi()
    assert not finestra._manuali_cercati
    assert finestra.ultimo_annuncio == "manuale di VCO"
    # Dalla libreria dei moduli, prima di posarlo; se non si apre niente suona l'errore.
    del suonati[:]
    finestra.dici_manuale("Fundamental", "VCF", "VCF")
    rispondi()
    assert finestra.ultimo_annuncio == "manuale di VCF" and suonati == ["azione_impossibile"]


def test_ctrl_f1_sugli_oggetti_di_soundclay(finestra, monkeypatch):
    """Dalla 3.3.2 i nostri oggetti hanno il loro capitolo. Il MIDI CC to CV con le manopole della tastiera è uno di loro, e
    uno qualunque no; nella libreria lo sono Tastiera SoundClay e Manopole della tastiera."""
    import manopole
    chiesti = []
    monkeypatch.setattr(finestra, "dici_manuale", lambda *che: chiesti.append(che))
    for oggetto in (g.Oggetto("SoundClay", "Player", "Player", proprio="Sottofondo"), g.Oggetto(*manopole.MODULO, "MIDI CC to CV", opzioni=dict(manopole.OPZIONI), proprio="Manopole"),
                    g.Oggetto(*manopole.MODULO, "MIDI CC to CV"), g.Oggetto(*f.MODULO_TASTIERA, "MIDI to CV")):
        finestra.griglia.case.clear()
        finestra.griglia.metti(0, 0, oggetto)
        finestra.colonna = finestra.riga = 0
        finestra.manuale_oggetto()
    assert chiesti == [("SoundClay", "Player", "Sottofondo"), ("SoundClay", "Manopole", "Manopole"), (*manopole.MODULO, "MIDI CC to CV"), (*f.MODULO_TASTIERA, "MIDI to CV")]
    presi = {"parametri": [], "ingressi": [], "uscite": [], "etichette": [], "descrizione": "", "nascosto": False}
    cache = {"versione_cache": 1, "plugin": {"Core": {"versione": "2", "nome": "VCV Core", "marca": "VCV", "modelli": {
        m: {**presi, "nome": m} for m in (manopole.MODULO[1], f.MODULO_TASTIERA[1])}}}, "scartati": []}
    monkeypatch.setattr(finestra, "cache", cache)
    dialogo = f.DialogoModuli(finestra, finestra.moduli_della_libreria(), "A1")
    try:
        del chiesti[:]
        for posto in range(4):
            dialogo.lista.SetSelection(posto)
            evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
            evento.SetKeyCode(wx.WXK_F1)
            evento.SetControlDown(True)
            dialogo._gancio(evento)
        assert [c[:2] for c in chiesti[:2]] == [("SoundClay", "Tastiera"), ("SoundClay", "Manopole")] and {c[0] for c in chiesti[2:]} == {"Core"}
    finally:
        dialogo.Destroy()


def test_movimento_e_testo(finestra, suonati):
    assert finestra.area.GetNumberOfLines() == 2
    assert _cursore(finestra) == "A1 "
    assert _premi(finestra, wx.WXK_RIGHT) == "B1 (vuota)"
    assert _cursore(finestra) == "B1 "
    assert _premi(finestra, wx.WXK_UP) == "B2 (vuota)"
    assert _premi(finestra, wx.WXK_UP).startswith("Bordo")
    assert _premi(finestra, wx.WXK_HOME, ctrl=True) == "A1 (vuota)"
    assert _premi(finestra, wx.WXK_END) == "C1 (vuota)"
    assert suonati == ["bordo"]


def test_posa_sposta_e_togli(finestra, monkeypatch, suonati):
    assert _posa_vco(finestra, monkeypatch) == "VCO posato in A1"
    assert finestra.area.GetLineText(1).startswith("A1 VCO In 0/2 Out 0/1")
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_LEFT)
    detto = _premi(finestra, wx.WXK_RIGHT, ctrl=True)
    assert detto == "VCO in B1. Spinto 1 oggetto"
    assert finestra.griglia.oggetto(2, 0) is not None
    detto = _premi(finestra, wx.WXK_RIGHT, ctrl=True)
    assert "Griglia allargata a 4 per 2" in detto
    assert _cursore(finestra) == "C1 "
    assert _premi(finestra, wx.WXK_DELETE) == "VCO tolto da C1"
    assert finestra.griglia.quanti() == 1
    assert _premi(finestra, wx.WXK_RIGHT) == "D1 VCO In 0/2 Out 0/1"
    assert _premi(finestra, ord("I"), ctrl=True) == "Ingressi: V/Oct, FM."
    assert _premi(finestra, ord("O"), shift=True) == "Nessun cavo in uscita"
    assert suonati == ["oggetto_posato", "oggetto_posato", "oggetto_spinto", "oggetto_spinto", "oggetto_tolto"]


def test_solleva_posa_e_annulla(finestra, monkeypatch, suonati):
    _posa_vco(finestra, monkeypatch)
    assert _premi(finestra, wx.WXK_SPACE) == "VCO sollevato da A1"
    assert _premi(finestra, wx.WXK_UP) == "A2 (vuota). In mano: VCO"
    assert _premi(finestra, wx.WXK_ESCAPE) == "VCO resta in A1"
    _premi(finestra, wx.WXK_SPACE)
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, wx.WXK_SPACE) == "VCO posato in B1"
    assert finestra.griglia.oggetto(1, 0) is not None and finestra.griglia.oggetto(0, 0) is None
    assert suonati == ["oggetto_posato", "oggetto_sollevato", "sollevamento_annullato", "oggetto_sollevato", "oggetto_posato"]
    suonati.clear()
    _premi(finestra, wx.WXK_LEFT)
    assert _premi(finestra, wx.WXK_SPACE) == "Casa vuota, niente da sollevare"
    assert suonati == ["azione_impossibile"]


def test_annulla_e_ripeti(finestra, monkeypatch, suonati):
    finestra.vivo = VivoFinto()
    assert _premi(finestra, ord("Z"), ctrl=True) == "Niente da annullare"
    assert _premi(finestra, ord("Y"), ctrl=True) == "Niente da ripetere"
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    primo, secondo = finestra.griglia.oggetto(0, 0), finestra.griglia.oggetto(1, 0)
    cavo, _altri = finestra.griglia.collega(primo, 0, secondo, 1)
    _premi(finestra, wx.WXK_HOME)
    finestra.vivo.chiamate.clear()
    assert _premi(finestra, wx.WXK_DELETE) == "VCO tolto da A1"
    # Il cursore va altrove: annullare lo riporta sulla casa dell'azione, e l'oggetto torna coi cavi.
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("Z"), ctrl=True) == "Annullato: VCO tolto da A1. A1 VCO In 0/2 Out 1/1"
    assert finestra.griglia.oggetto(0, 0) is primo and finestra.griglia.cavi == [cavo]
    assert finestra.vivo.chiamate == ["togli", "aggiungi", "collega"]
    assert _premi(finestra, ord("Y"), ctrl=True) == "Ripetuto: VCO tolto da A1. A1 (vuota)"
    assert finestra.griglia.cavi == []
    assert _premi(finestra, ord("Y"), ctrl=True) == "Niente da ripetere"
    # Ctrl+Shift+Z ripete come Ctrl+Y.
    _premi(finestra, ord("Z"), ctrl=True)
    assert _premi(finestra, ord("Z"), ctrl=True, shift=True).startswith("Ripetuto: VCO tolto da A1")
    _premi(finestra, ord("Z"), ctrl=True)
    # Spostare e annullare: gli oggetti tornano al loro posto, e il cursore con loro.
    assert _premi(finestra, wx.WXK_RIGHT, ctrl=True) == "VCO in B1. Spinto 1 oggetto"
    assert _premi(finestra, ord("Z"), ctrl=True) == "Annullato: VCO spostato in B1. A1 VCO In 0/2 Out 1/1"
    assert finestra.griglia.dove(primo) == (0, 0) and finestra.griglia.dove(secondo) == (1, 0)
    # Un'azione nuova manda via quelle da ripetere.
    _premi(finestra, wx.WXK_RIGHT, ctrl=True)
    assert _premi(finestra, ord("Y"), ctrl=True) == "Niente da ripetere"
    _premi(finestra, ord("Z"), ctrl=True)
    # Con un oggetto in mano no.
    _premi(finestra, wx.WXK_SPACE)
    assert _premi(finestra, ord("Z"), ctrl=True) == "Prima posa VCO"
    _premi(finestra, wx.WXK_ESCAPE)
    # Dalla finestra dell'oggetto, un passo che toglierebbe l'oggetto si fa dalla griglia.
    assert finestra.annulla(tieni=secondo) == ("Annullare toglierebbe VCO dalla griglia: fallo dalla griglia", "azione_impossibile")
    assert finestra.annulla(tieni=primo) == ("Annullato: VCO posato in B1", "azione_annullata")
    assert finestra.griglia.oggetto(1, 0) is None
    # annulla restituisce il suono, e lo suona chi la chiama: qui solo i cinque rifiuti dei tasti.
    assert suonati.count("azione_impossibile") == 5
    assert "Ctrl+Z: annulla l'ultima azione" in f.testo_dei_comandi()


def test_allarga(finestra, suonati):
    assert _premi(finestra, wx.WXK_RIGHT, alt=True).startswith("Non sei sul bordo")
    detto = _premi(finestra, wx.WXK_LEFT, alt=True)
    assert detto.endswith("4 per 2. Sei in B1")
    assert _cursore(finestra) == "B1 "
    assert finestra.area.GetLineText(1).startswith("A1 (vuota)")
    _premi(finestra, wx.WXK_DOWN, alt=True)
    assert finestra.griglia.righe == 3 and _cursore(finestra) == "B2 "
    assert suonati == ["azione_impossibile", "griglia_allargata", "griglia_allargata"]


def test_compatta(finestra, monkeypatch, suonati):
    assert _premi(finestra, wx.WXK_BACK) == "La griglia è vuota: niente da compattare"
    # Due VCO in B1 e D2, in una griglia 5 per 3, col cursore su D2.
    for _volta in range(2):
        _premi(finestra, wx.WXK_END)
        _premi(finestra, wx.WXK_RIGHT, alt=True)
    _premi(finestra, wx.WXK_PAGEUP)
    _premi(finestra, wx.WXK_UP, alt=True)
    _premi(finestra, wx.WXK_HOME, ctrl=True)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    for tasto in (wx.WXK_RIGHT, wx.WXK_RIGHT, wx.WXK_UP):
        _premi(finestra, tasto)
    _posa_vco(finestra, monkeypatch)
    primo, secondo = finestra.griglia.oggetto(1, 0), finestra.griglia.oggetto(3, 1)
    cavo, _altri = finestra.griglia.collega(primo, 0, secondo, 1)
    assert (finestra.griglia.colonne, finestra.griglia.righe) == (5, 3)
    suonati.clear()
    # Con qualcosa in mano non si compatta.
    _premi(finestra, wx.WXK_SPACE)
    assert _premi(finestra, wx.WXK_BACK) == "Prima posa VCO"
    _premi(finestra, wx.WXK_ESCAPE)
    # Ctrl+Backspace: solo i bordi, e la colonna vuota in mezzo resta.
    assert _premi(finestra, wx.WXK_BACK, ctrl=True) == "Bordi puliti, via 2 colonne e 1 riga: ora 3 per 2. C2 VCO In 1/2 Out 0/1"
    assert _cursore(finestra) == "C2 "
    assert finestra.griglia.dove(primo) == (0, 0) and finestra.griglia.dove(secondo) == (2, 1)
    assert _premi(finestra, wx.WXK_BACK, ctrl=True) == "Nessuna fila vuota sui bordi"
    # Backspace: via anche la colonna in mezzo; il cursore, da una casa che sparisce, va sulla seguente.
    _premi(finestra, wx.WXK_LEFT)
    assert _premi(finestra, wx.WXK_BACK) == "Griglia compattata, via 1 colonna: ora 2 per 2. B2 VCO In 1/2 Out 0/1"
    assert finestra.griglia.dove(primo) == (0, 0) and finestra.griglia.dove(secondo) == (1, 1)
    assert finestra.griglia.cavi == [cavo]
    assert finestra.area.GetNumberOfLines() == 2 and finestra.area.GetLineText(1).startswith("A1 VCO In 0/2 Out 1/1")
    assert _premi(finestra, wx.WXK_BACK) == "Nessuna colonna e nessuna riga vuota: la griglia è già compatta"
    # I bordi puliti e la compattazione intera hanno ognuno il suo suono.
    assert suonati == ["oggetto_sollevato", "azione_impossibile", "sollevamento_annullato", "bordi_puliti", "azione_impossibile", "griglia_compattata",
                       "azione_impossibile"]
    assert "Backspace: compatta la griglia" in f.testo_dei_comandi()


def test_porta_in_primo_piano(finestra):
    """Chiamata da un altro SoundClay che si apre: la finestra torna dall'icona."""
    finestra.Show()
    finestra.Iconize(True)
    assert finestra.IsIconized()
    finestra.porta_in_primo_piano()
    assert not finestra.IsIconized()
    finestra.porta_in_primo_piano()
    finestra.Hide()


def test_copia_e_incolla(finestra, monkeypatch, suonati):
    assert _premi(finestra, ord("V"), ctrl=True) == "Niente da incollare: copia un oggetto con Ctrl+C o taglialo con Ctrl+X"
    assert _premi(finestra, ord("C"), ctrl=True) == "Casa vuota, niente da copiare"
    _posa_vco(finestra, monkeypatch)
    originale = finestra.griglia.oggetto(0, 0)
    originale.valori[2] = 0.25
    originale.opzioni["canali"] = 4
    originale.periferiche[0] = {"driver": 1, "nome_driver": "WASAPI"}
    originale.salvato = {"id": 7, "plugin": "Fundamental", "model": "VCO", "data": {"modo": 1}}
    suonati.clear()
    assert _premi(finestra, ord("C"), ctrl=True) == "VCO copiato da A1"
    # Su un oggetto dello stesso tipo, anche sé stesso, Ctrl+V incolla le impostazioni.
    assert _premi(finestra, ord("V"), ctrl=True) == "Impostazioni di VCO incollate in A1"
    # Quello che cambia dopo la copia non entra nel gemello.
    originale.valori[2] = 0.75
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("V"), ctrl=True) == "VCO incollato in B1"
    gemello = finestra.griglia.oggetto(1, 0)
    assert gemello is not originale and gemello.id is None
    assert (gemello.plugin, gemello.modello, gemello.nome) == ("Fundamental", "VCO", "VCO")
    assert gemello.valori == {2: 0.25} and gemello.opzioni == {"canali": 4} and gemello.salvato == originale.salvato
    assert gemello.periferiche == originale.periferiche and gemello.periferiche[0] is not originale.periferiche[0]
    assert gemello.ingressi == originale.ingressi and gemello.salvato is not originale.salvato
    assert finestra.area.GetLineText(1).startswith("A1 VCO In 0/2 Out 0/1  B1 VCO In 0/2 Out 0/1")
    # Si incolla più volte, e ogni gemello è un oggetto suo; con qualcosa in mano no.
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, ord("V"), ctrl=True)
    assert finestra.griglia.oggetto(2, 0) is not gemello and finestra.griglia.quanti() == 3
    _premi(finestra, wx.WXK_SPACE)
    _premi(finestra, wx.WXK_UP)
    assert _premi(finestra, ord("V"), ctrl=True) == "Prima posa VCO"
    assert suonati == ["oggetto_copiato", "impostazioni_incollate", "oggetto_posato", "oggetto_posato", "oggetto_sollevato", "azione_impossibile"]
    assert "Ctrl+C: copia l'oggetto" in f.testo_dei_comandi()


def test_copia_con_rack_prende_lo_stato_vivo(finestra, monkeypatch):
    finestra.vivo = VivoFinto()
    _posa_vco(finestra, monkeypatch)
    originale = finestra.griglia.oggetto(0, 0)
    finestra.vivo.chiamate.clear()
    _premi(finestra, ord("C"), ctrl=True)
    assert finestra.vivo.chiamate == ["esporta"]
    copia = finestra.copiato
    assert copia.salvato is None
    patch = {"modules": [{"id": 5, "model": "Altro"}, {"id": 9, "model": "VCO", "data": {"marcia": True}}]}
    # Una risposta che non trova il modulo lascia la copia com'è; quella giusta le dà lo stato di Rack.
    finestra._stato_del_copiato([(copia, originale)], None)
    finestra._stato_del_copiato([(copia, originale)], (patch, {"id": {originale: 3}}))
    assert copia.salvato is None
    # Dalla 2.6.0 la copia prende anche i file che il modulo ha adesso in Rack, come i campioni.
    finestra._stato_del_copiato([(copia, originale)], (patch, {"id": {originale: 9}, "file": {originale: {"a.wav": b"1"}}}))
    assert copia.file == {"a.wav": b"1"} and originale.file == {}
    assert copia.salvato == {"id": 9, "model": "VCO", "data": {"marcia": True}} and copia.salvato is not patch["modules"][1]
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, ord("V"), ctrl=True)
    assert finestra.griglia.oggetto(1, 0).salvato == copia.salvato
    assert finestra.vivo.chiamate == ["esporta", "aggiungi"]


def test_compattare_dispone_rack(finestra, monkeypatch):
    finestra.vivo = VivoFinto()
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    finestra.vivo.chiamate.clear()
    _premi(finestra, wx.WXK_BACK, ctrl=True)
    assert finestra.vivo.chiamate == ["disponi"]
    # Niente da togliere: Rack non si disturba.
    _premi(finestra, wx.WXK_BACK)
    assert finestra.vivo.chiamate == ["disponi"]


class VivoFinto:
    def __init__(self):
        self.chiamate = []
        self.stato_rack = "in funzione"

    def __getattr__(self, nome):
        return lambda *argomenti, **opzioni: self.chiamate.append(nome)


def test_la_griglia_comanda_rack(finestra, monkeypatch):
    finestra.vivo = VivoFinto()
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT, ctrl=True)
    _premi(finestra, wx.WXK_SPACE)
    _premi(finestra, wx.WXK_UP)
    _premi(finestra, wx.WXK_SPACE)
    _premi(finestra, wx.WXK_UP, alt=True)
    _premi(finestra, wx.WXK_DELETE)
    assert finestra.vivo.chiamate == ["aggiungi", "disponi", "disponi", "disponi", "togli"]
    finestra.evento_rack("caduto", "prova")
    assert finestra.ultimo_annuncio == "Rack è caduto. Riavvialo dal menu Rack"
    assert "Rack caduto." in finestra.GetStatusBar().GetStatusText()
    finestra.evento_rack("imprevisto", "KeyError: 'modulo'")
    assert finestra.ultimo_annuncio == "Errore imprevisto: KeyError: 'modulo'. Rack è stato chiuso. Riavvialo dal menu Rack"
    finestra.evento_rack("stato", {"stato": "in funzione", "frequenza": 48000.0, "moduli": 2})
    assert finestra.ultimo_annuncio == "Rack in funzione a 48000 Hz, 2 moduli"


class VivoMotore(VivoFinto):
    def __init__(self):
        super().__init__()
        self.motore_scelto = None
        self.mandati = []

    def motore(self, richiamo):
        self.mandati.append(dict(self.motore_scelto))
        richiamo({"ok": True}, None)


def test_motore_dal_menu_rack(finestra, monkeypatch):
    """Dalla 1.21.0: Frequenza del motore e Fili di calcolo, sottomenu del menu Rack a scelta
    singola; valgono per tutto SoundClay e, con Rack in funzione, subito."""
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    monkeypatch.setattr(f, "massimo_fili", lambda: 8)
    barra = finestra.GetMenuBar()
    menu = barra.GetMenu(barra.FindMenu("Rack"))
    voci = {voce.GetItemLabelText(): voce for voce in menu.GetMenuItems()}
    frequenze = voci["Frequenza del motore"].GetSubMenu().GetMenuItems()
    assert len(frequenze) == 15 and frequenze[0].GetItemLabelText() == "Automatica, come la scheda audio" and frequenze[0].IsChecked()
    assert frequenze[8].GetItemLabelText() == "96 kHz" and frequenze[8].GetKind() == wx.ITEM_RADIO
    assert voci["Fili di calcolo"].GetSubMenu().GetMenuItems()[0].GetItemLabelText() == "1, carico più basso"
    assert "Togli tutti i cavi\tCtrl+Shift+U" in [voce.GetItemLabel().replace("&", "") for voce in menu.GetMenuItems()]
    # Senza Rack si ricorda, e vale dal prossimo avvio.
    finestra.vivo = None
    finestra.scegli_motore(frequenza=96000.0)
    assert finestra.ultimo_annuncio == "Frequenza del motore: 96 kHz, dal prossimo avvio di Rack"
    assert finestra.impostazioni["motore"] == {"frequenza": 96000.0, "fili": 1}
    finestra.vivo = VivoMotore()
    finestra.scegli_motore(fili=4)
    assert finestra.ultimo_annuncio == "Fili di calcolo: 4" and finestra.vivo.mandati == [{"frequenza": 96000.0, "fili": 4}]
    finestra.scegli_motore(frequenza=0)
    assert finestra.ultimo_annuncio == "Frequenza del motore: automatica, come la scheda audio"
    # Scelte che non valgono, o fili di una macchina più grande: Automatica, e al massimo i fili di questa.
    finestra.impostazioni["motore"] = {"frequenza": 1234, "fili": 64}
    assert finestra.motore() == {"frequenza": 0, "fili": 8}
    assert "Ctrl+Shift+U: stacca tutti i cavi della griglia" in f.testo_dei_comandi()


def test_togli_tutti_i_cavi(finestra, monkeypatch, suonati):
    """Dalla 1.21.0: Ctrl+Shift+U stacca tutti i cavi della griglia in un passo solo."""
    finestra.vivo = VivoFinto()
    finestra.togli_tutti_i_cavi()
    assert finestra.ultimo_annuncio == "La griglia non ha cavi"
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    primo, secondo = finestra.griglia.oggetto(0, 0), finestra.griglia.oggetto(1, 0)
    finestra.griglia.collega(primo, 0, secondo, 0)
    finestra.griglia.collega(secondo, 0, primo, 1)
    finestra.vivo.chiamate.clear()
    finestra.togli_tutti_i_cavi()
    assert finestra.ultimo_annuncio == "Staccati 2 cavi dalla griglia"
    assert finestra.griglia.cavi == [] and finestra.vivo.chiamate == ["scollega", "scollega"]
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: Staccati 2 cavi dalla griglia")
    assert len(finestra.griglia.cavi) == 2
    _premi(finestra, wx.WXK_SPACE)
    finestra.togli_tutti_i_cavi()
    assert finestra.ultimo_annuncio == "Prima posa VCO" and len(finestra.griglia.cavi) == 2
    assert suonati.count("azione_impossibile") == 2


def test_cartella_e_aggiornamento_di_rack(finestra, monkeypatch, tmp_path):
    """Dalla 1.21.0: la cartella utente di Rack in Esplora risorse, e la ricerca di un Rack nuovo."""
    import threading
    import webbrowser

    import libreria
    import percorsi
    import rack
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    aperte = []
    monkeypatch.setattr(f.os, "startfile", aperte.append, raising=False)
    monkeypatch.setattr(percorsi, "cartella_rack", lambda: str(tmp_path / "Rack2"))
    finestra.apri_cartella_rack()
    assert finestra.ultimo_annuncio.startswith("La cartella utente di Rack non c'è ancora") and aperte == []
    (tmp_path / "Rack2").mkdir()
    finestra.apri_cartella_rack()
    assert finestra.ultimo_annuncio == "Apro la cartella utente di Rack" and aperte == [str(tmp_path / "Rack2")]

    class FiloSubito:
        def __init__(self, target, **_opzioni):
            self.target = target

        def start(self):
            self.target()
    monkeypatch.setattr(threading, "Thread", FiloSubito)
    monkeypatch.setattr(rack, "versione_installata", lambda *_a, **_o: "2.6.6")
    risposte = [{"version": "2.6.6"}]
    chieste = []

    def richiesta(metodo, percorso, dati=None, **_opzioni):
        chieste.append((metodo, percorso, dati))
        risposta = risposte.pop(0)
        if isinstance(risposta, Exception):
            raise risposta
        return risposta
    monkeypatch.setattr(libreria, "richiesta", richiesta)
    finestra.cerca_aggiornamento_rack()
    assert finestra.ultimo_annuncio == "Hai l'ultima versione di VCV Rack, la 2.6.6"
    assert chieste == [("GET", "/version", {"edition": "free"})]
    risposte.append(libreria.ErroreLibreria("il server di VCV non risponde: prova"))
    finestra.cerca_aggiornamento_rack()
    assert finestra.ultimo_annuncio == "Non so se c'è un Rack nuovo: il server di VCV non risponde: prova"
    dialoghi, pagine = [], []

    class DialogoFinto:
        def __init__(self, genitore, testo, titolo, stile):
            dialoghi.append(testo)

        def __enter__(self):
            return self

        def __exit__(self, *argomenti):
            return False

        def SetOKCancelLabels(self, *etichette):
            pass

        def ShowModal(self):
            return wx.ID_OK
    monkeypatch.setattr(wx, "MessageDialog", DialogoFinto)
    monkeypatch.setattr(webbrowser, "open", pagine.append)
    risposte.append({"version": "2.6.10"})
    finestra.cerca_aggiornamento_rack()
    assert dialoghi == ["È uscita VCV Rack 2.6.10; tu hai la 2.6.6. Si installa dal sito di VCV, come la prima volta."]
    assert pagine == [f.PAGINA_DI_RACK]


def test_carico_dalla_griglia(finestra, monkeypatch, suonati):
    """Dalla 1.20.0: F3, dal menu Rack, dice il carico del processore; il sovraccarico arriva da solo."""
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    finestra.vivo = None
    finestra.di_il_carico()
    assert finestra.ultimo_annuncio == "Rack non è collegato"

    class VivoCarico(VivoFinto):
        def carico(self, richiamo):
            richiamo({"medio": 0.5, "picco": 1.25, "picco_massimo": 1.25, "finestre": 9, "sopra": 3}, None)
    finestra.vivo = VivoCarico()
    finestra.di_il_carico()
    assert finestra.ultimo_annuncio == "Processore 50.0% medio, 125.0% di picco. Dall'avvio: picco 125.0%, 3 secondi sopra il 100%."
    finestra.evento_rack("sovraccarico", {"sopra": 4})
    assert finestra.ultimo_annuncio == "Processore sopra il 100%" and suonati.count("processore_sovraccarico") == 1
    # Dalla 2.10.0 l'avviso si spegne nelle Impostazioni: tacciono il suono e la voce, F3 risponde.
    finestra.impostazioni["avviso_processore"] = False
    finestra.di_il_carico()
    finestra.evento_rack("sovraccarico", {"sopra": 5})
    assert finestra.ultimo_annuncio.startswith("Processore 50.0% medio") and suonati.count("processore_sovraccarico") == 1
    finestra.impostazioni["avviso_processore"] = True
    finestra.evento_rack("sovraccarico", {"sopra": 6})
    assert finestra.ultimo_annuncio == "Processore sopra il 100%" and suonati.count("processore_sovraccarico") == 2
    assert suonati.count("azione_impossibile") == 1
    barra = finestra.GetMenuBar()
    menu = barra.GetMenu(barra.FindMenu("Rack"))
    assert "&Carico del processore\tF3" in [voce.GetItemLabel() for voce in menu.GetMenuItems()]
    assert "F3: il carico del processore di Rack" in f.testo_dei_comandi()


def test_cavi_dalla_griglia(finestra, monkeypatch, suonati):
    finestra.vivo = VivoFinto()
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    vco_a, vco_b, vco_c = (finestra.griglia.oggetto(x, 0) for x in range(3))
    scelte, pop_up = [], []

    menu_dei_pop_up = []

    def scegli(_genitore, titolo, rami, menu=None, azione=None):
        pop_up.append((titolo, [(t, [voce[0] for voce in voci]) for t, voci in rami]))
        menu_dei_pop_up.append(menu)
        return scelte.pop(0)
    monkeypatch.setattr(f.testi_cavi, "scegli", scegli)
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Nessun cavo in mano: prendilo con Ctrl+Invio, o taglialo con Ctrl+Shift+X"
    # Dall'uscita Sine di A1 all'ingresso FM di C1.
    _premi(finestra, wx.WXK_HOME)
    scelte.append(("uscite", 0))
    assert _premi(finestra, wx.WXK_RETURN, ctrl=True) == "Cavo in mano. Da A1 VCO, Out Sine. Shift+Invio sull'oggetto d'arrivo."
    assert pop_up[-1] == ("Porta di partenza, A1 VCO", [("Uscite", ["Out Sine, nessun cavo"]), ("Ingressi", ["In V/Oct, libera", "In FM, libera"])])
    assert "Cavo in mano da A1 VCO, Out Sine." in finestra.GetStatusBar().GetStatusText()
    _premi(finestra, wx.WXK_END)
    scelte.append(("ingressi", 1))
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Collegato. Da A1 VCO, Out Sine. A C1 VCO, In FM. Cavo nero."
    assert pop_up[-1] == ("Collega A1 VCO, Out Sine a C1 VCO", [("Ingressi", ["In V/Oct, libera", "In FM, libera"])])
    assert finestra.cavo_in_mano is None
    assert finestra.area.GetLineText(1).endswith("C1 VCO In 1/2 Out 0/1")
    # Partendo da un ingresso: FM di C1, già occupato, preso da B1; dalla 2.5.0 il cavo di A1 resta.
    scelte.append(("ingressi", 1))
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    assert pop_up[-1][1][1] == ("Ingressi", ["In V/Oct, libera", "In FM, occupata da A1 VCO, Out Sine, cavo nero"])
    _premi(finestra, wx.WXK_LEFT)
    scelte.append(("uscite", 0))
    # Il cavo nuovo è l'unico della sua uscita, ma l'ingresso ne ha due: dalla 2.10.1 sono rossi tutti e due.
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == ("Collegato. Da B1 VCO, Out Sine. A C1 VCO, In FM. Cavo rosso. "
                                                           "Ora In FM ha 2 cavi.")
    # Partiti da un ingresso, all'arrivo si offrono le uscite: il cavo va sempre da un'uscita a un ingresso.
    assert pop_up[-1] == ("Collega C1 VCO, In FM a B1 VCO", [("Uscite", ["Out Sine, nessun cavo"])])
    assert [(c.da, c.a) for c in finestra.griglia.cavi] == [(vco_a, vco_c), (vco_b, vco_c)]
    # La porta dice prima quanti cavi ha, e Shift+I una frase per cavo.
    stato = "2 cavi: da A1 VCO, Out Sine, cavo rosso; da B1 VCO, Out Sine, cavo rosso"
    assert f.testi_cavi.stato_porta(finestra.griglia, finestra.nomi, vco_c, "ingressi", 1) == stato
    _premi(finestra, wx.WXK_END)
    assert _premi(finestra, ord("I"), shift=True) == ("In entrata. FM: da A1 VCO, Out Sine, cavo rosso. "
                                                      "FM: da B1 VCO, Out Sine, cavo rosso.")
    assert finestra.area.GetLineText(1).endswith("C1 VCO In 1/2 Out 0/1")
    # Togliere il primo cavo lascia l'altro, che torna nero.
    scelte.append(finestra.griglia.cavi[0])
    assert _premi(finestra, wx.WXK_DELETE, shift=True) == "Tolto il cavo. Da A1 VCO, Out Sine. A C1 VCO, In FM. Cavo rosso."
    _premi(finestra, wx.WXK_LEFT)
    # Esc lascia il cavo in mano.
    scelte.append(("uscite", 0))
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    assert _premi(finestra, wx.WXK_ESCAPE) == "Lasciato il cavo. Da B1 VCO, Out Sine."
    assert finestra.cavo_in_mano is None
    assert _premi(finestra, ord("O"), shift=True) == "In uscita. Sine: verso C1 VCO, In FM, cavo nero."
    _premi(finestra, wx.WXK_END)
    assert _premi(finestra, ord("I"), shift=True) == "In entrata. FM: da B1 VCO, Out Sine, cavo nero."
    # Shift+Canc, dalla 2.15.0: i cavi dell'oggetto, e quello scelto se ne va.
    cavo = finestra.griglia.cavi[0]
    scelte.append(cavo)
    assert _premi(finestra, wx.WXK_DELETE, shift=True) == "Tolto il cavo. Da B1 VCO, Out Sine. A C1 VCO, In FM. Cavo nero."
    assert pop_up[-1] == ("Togli un cavo di C1 VCO", [("In entrata", ["FM da B1 VCO, Out Sine, cavo nero"]), ("In uscita", [])])
    # Il menu del cavo, nell'elenco di Shift+Canc: Colore cambia il colore e il testo della voce,
    # Togli sceglie la voce.
    menu = menu_dei_pop_up[-1]
    dialogo = SimpleNamespace(albero=None)
    monkeypatch.setattr(f.testi_cavi, "menu_del_cavo", lambda *_a: ("colore", "#3695ef"))
    # Il colore scelto a mano si scrive TUTTO MAIUSCOLO.
    assert menu(dialogo, cavo) == "FM da B1 VCO, Out Sine, cavo BLU"
    assert cavo.colore == "#3695ef" and cavo.a_mano and finestra.ultimo_annuncio == "Cavo BLU" and finestra.vivo.chiamate[-1] == "colora"
    monkeypatch.setattr(f.testi_cavi, "menu_del_cavo", lambda *_a: ("togli", None))
    assert menu(dialogo, cavo) == "scegli"
    monkeypatch.setattr(f.testi_cavi, "menu_del_cavo", lambda *_a: None)
    assert menu(dialogo, cavo) is None
    assert finestra.griglia.cavi == []
    assert _premi(finestra, wx.WXK_DELETE, shift=True) == "VCO non ha cavi"
    assert vco_a is not vco_b
    assert finestra.vivo.chiamate.count("collega") == 2 and finestra.vivo.chiamate.count("scollega") == 2
    # Il secondo cavo fa rosso anche il primo, e togliendone uno l'altro torna nero; poi il BLU.
    assert finestra.vivo.chiamate.count("colora") == 3
    assert suonati[3:] == ["azione_impossibile", "capo_in_mano", "cavo_collegato", "capo_in_mano", "cavo_aggiunto",
                           "cavo_tolto", "capo_in_mano", "capo_lasciato", "cavo_tolto", "colore_cambiato", "azione_impossibile"]


def test_scelta_nel_pop_up(app_wx, senza_avvisi):
    import cavi
    dialogo = cavi.DialogoScelta(None, "Prova", [("Vuoto", []), ("Uscite", [("Sine", ("uscite", 0)), ("Saw", ("uscite", 1))])])
    try:
        dialogo.guardia.grazia = 0
        chiusi = []
        dialogo.EndModal = chiusi.append
        radice = dialogo.albero.GetRootItem()
        ramo, _cookie = dialogo.albero.GetFirstChild(radice)
        assert dialogo.albero.GetItemText(ramo) == "Uscite, 2"
        assert dialogo.albero.GetItemText(dialogo.albero.GetSelection()) == "Sine"
        # Invio sul ramo non sceglie niente; su una voce sì, una volta sola.
        dialogo.albero.SelectItem(ramo)
        dialogo.tasto(_tasto(wx.WXK_RETURN))
        assert chiusi == []
        dialogo.albero.SelectItem(dialogo.albero.GetLastChild(ramo))
        dialogo.tasto(_tasto(wx.WXK_RETURN))
        dialogo.conferma()
        assert chiusi == [wx.ID_OK] and dialogo.scelto == (("uscite", 1),)
    finally:
        dialogo.Destroy()
        wx.SafeYield(None, True)


def test_riepilogo_e_comandi(finestra, monkeypatch):
    _posa_vco(finestra, monkeypatch)
    finestra.riepilogo()
    assert finestra.ultimo_annuncio == "Griglia 3 per 2, 1 oggetto. A1 VCO."
    assert "Ctrl+frecce" in f.testo_dei_comandi()
    assert "D dice il Display" in f.testo_dei_comandi()
    assert g.coordinata(finestra.colonna, finestra.riga) == "A1"


def test_voce_con_alfabeto_nato(finestra):
    finestra._parla("B2 (vuota)")
    assert finestra.sintesi.detti[-1] == "Bravo 2: vuota"
    # Il Display di un modulo non parla di case: lì B2 è una nota, e va alla voce com'è scritta.
    finestra._parla("B2. Phase: LED verde, fisso.", come_scritto=True)
    assert finestra.sintesi.detti[-1] == "B2. Phase: LED verde, fisso."


def test_preset_salva_nuovo_chiusura_e_riapertura(finestra, monkeypatch, tmp_path):
    import json
    import os

    import preset
    cartella = tmp_path / "My SoundClay Presets"
    miei, lavorazione = str(cartella / "Creati da me"), str(cartella / "In lavorazione")
    finestra.cartella_preset, finestra.file_sessione = str(cartella), str(tmp_path / "sessione.json")
    _posa_vco(finestra, monkeypatch)
    dialoghi = []

    class SalvaFinto:
        """Il dialogo di Windows per salvare: si sceglie il tipo col JSON."""

        def __init__(self, genitore, titolo, defaultDir, defaultFile, wildcard, style):
            assert titolo == "Salva con nome" and style == wx.FD_SAVE
            dialoghi.append((defaultDir, defaultFile))

        def __enter__(self):
            return self

        def __exit__(self, *argomenti):
            return False

        def SetFilterIndex(self, indice):
            pass

        def ShowModal(self):
            return wx.ID_OK

        def GetPath(self):
            return os.path.join(miei, "Mio basso.json")

        def GetFilterIndex(self):
            return 1
    monkeypatch.setattr(wx, "FileDialog", SalvaFinto)
    # Salva, senza nome, passa a Salva con nome, che parte da Creati da me.
    assert finestra.salva()
    assert dialoghi == [(miei, "")]
    assert finestra.ultimo_annuncio == "Salvato Mio basso in Creati da me."
    assert finestra.GetTitle().endswith(": Mio basso")
    vcv, chiaro = preset.file_del_preset(miei, "Mio basso")
    with open(chiaro, encoding="utf-8") as file:
        commentato = file.read()
    assert "\t\t// A1: VCO, Fundamental VCO. Cavi: 0 in entrata, 0 in uscita." in commentato
    assert preset.leggi(vcv) == preset.leggi(chiaro)
    assert json.loads((tmp_path / "sessione.json").read_text(encoding="utf-8")) == {"preset": "Mio basso", "senza_nome": False, "file": vcv}
    # Il preset con nome chiede di salvarlo solo se è cambiato: un valore, una casa.
    assert not finestra.modificato()
    domande = []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **o: domande.append(testo) or wx.CANCEL)
    vco = finestra.griglia.oggetto(0, 0)
    vco.valori[0] = 0.5
    finestra.nuovo_preset()
    assert domande == ["Salvare il preset Mio basso prima di lasciarlo?"] and finestra.preset == "Mio basso"
    del vco.valori[0]
    finestra.griglia.sposta(0, 0, g.DESTRA)
    assert finestra.modificato()
    finestra.griglia.sposta(1, 0, g.SINISTRA)
    assert not finestra.modificato()
    # Nuovo preset: quello con nome, com'era al salvataggio, si lascia senza domande.
    finestra.nuovo_preset()
    assert domande == ["Salvare il preset Mio basso prima di lasciarlo?"]
    assert finestra.griglia.quanti() == 0 and finestra.preset is None
    assert finestra.GetTitle().endswith(": Senza nome")
    # Chiudendo, il lavoro senza nome si salva come Senza nome.
    _posa_vco(finestra, monkeypatch)
    finestra.salva_in_chiusura()
    senza_nome = preset.file_del_preset(lavorazione, "Senza nome")
    assert os.path.exists(senza_nome[0]) and not os.path.exists(senza_nome[1]) and not preset.esiste(miei, "Senza nome")
    assert json.loads((tmp_path / "sessione.json").read_text(encoding="utf-8")) == {
        "preset": "Senza nome", "senza_nome": True, "file": senza_nome[0]}
    # All'avvio si riapre, e resta senza nome: Salva chiederà il nome.
    altra = f.Finestra(cache=CACHE, nomi=finestra.nomi, sintesi=SintesiFinta(), cartella_preset=str(cartella),
                       file_sessione=str(tmp_path / "sessione.json"))
    try:
        altra.riprendi_sessione()
        assert altra.preset is None and altra.griglia.oggetto(0, 0).modello == "VCO"
        # Salvato senza Rack e mai visto da Rack: rinasce come un oggetto appena posato.
        assert altra.griglia.oggetto(0, 0).salvato is None
        assert altra.apri_file(vcv)
        assert altra.preset == "Mio basso" and not altra.modificato()
        assert altra.ultimo_annuncio == "Aperto Mio basso. Griglia 3 per 2, 1 oggetto, 0 cavi."
    finally:
        altra.Destroy()


def test_apri_esempio(finestra, monkeypatch, tmp_path):
    import os
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    finestra.cartella_preset, finestra.cartella_esempi = str(tmp_path), os.path.join(radice, "examples")
    cartelle = []

    class SceltaFinta:
        def __init__(self, genitore, titolo, defaultDir, **opzioni):
            assert titolo == "Apri un esempio"
            cartelle.append(defaultDir)

        def __enter__(self):
            return self

        def __exit__(self, *argomenti):
            return False

        def ShowModal(self):
            return wx.ID_OK

        def GetPath(self):
            return os.path.join(cartelle[0], "01 Primo suono.vcv")
    monkeypatch.setattr(wx, "FileDialog", SceltaFinta)
    finestra.apri_esempio()
    assert cartelle == [finestra.cartella_esempi]
    assert finestra.preset == "01 Primo suono" and finestra.griglia.quanti() == 2
    # Dalla 2.12.0, issue 14: Ctrl+Shift+E dal menu, e nella griglia Ctrl+E resta quello che spegne.
    barra = finestra.GetMenuBar()
    voci = [voce.GetItemLabel().replace("&", "") for voce in barra.GetMenu(barra.FindMenu("File")).GetMenuItems()]
    assert "Apri un esempio...\tCtrl+Shift+E" in voci
    # E le quattro voci di porte e cavi dicono il loro tasto vero.
    griglia = [voce.GetItemLabelText() for voce in barra.GetMenu(barra.FindMenu("Griglia")).GetMenuItems()]
    assert [v for v in griglia if v.startswith(("Porte d'", "Cavi in "))] == ["Porte d'ingresso (Ctrl+I)", "Porte d'uscita (Ctrl+O)",
                                                                             "Cavi in entrata (Shift+I)", "Cavi in uscita (Shift+O)"]
    comandi = []
    monkeypatch.setattr(finestra, "comando_sul_modulo", comandi.append)
    _premi(finestra, ord("E"), ctrl=True, shift=True)
    assert comandi == []
    _premi(finestra, ord("E"), ctrl=True)
    assert comandi == ["spegni"]
    assert "Ctrl+Shift+E, o Apri un esempio nel menu File" in f.testo_dei_comandi()


CACHE_CON_CORE = {**CACHE, "plugin": {**CACHE["plugin"], "Core": {"versione": "2.6.6", "nome": "VCV", "marca": "VCV", "modelli": {
    "AudioInterface2": {"nome": "Audio 2", "descrizione": "Audio", "etichette": ["External"], "nascosto": False, "parametri": [],
                        "ingressi": [{"indice": 0, "nome": "To device output 1/2"}], "uscite": []},
    "MIDIToCVInterface": {"nome": "MIDI to CV", "descrizione": "MIDI", "etichette": ["External"], "nascosto": False, "parametri": [],
                          "ingressi": [], "uscite": [{"indice": 0, "nome": "1V/octave pitch"}, {"indice": 1, "nome": "Gate"}]},
}}}}


def test_griglia_nuova_con_l_audio(app_wx, senza_avvisi, monkeypatch):
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    finestra = f.Finestra(cache=CACHE_CON_CORE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta())
    try:
        audio = finestra.griglia.oggetto(finestra.griglia.colonne - 1, 0)
        assert (audio.plugin, audio.modello, audio.nome) == ("Core", "AudioInterface2", "Audio 2")
        assert finestra.griglia.quanti() == 1
        # Una griglia nuova, col solo Audio, si lascia senza domande.
        assert finestra._griglia_intatta()
        finestra.nuovo_preset()
        assert finestra.griglia.quanti() == 1
        moduli = finestra.moduli_della_libreria()
        assert moduli[0]["nome"] == "Tastiera SoundClay" and moduli[0]["modello"] == "MIDIToCVInterface"
        assert moduli[0]["nome_oggetto"] == "MIDI to CV"
        assert [m["nome"] for m in moduli[1:]] == ["Audio 2", "MIDI to CV", "VCO"]
    finally:
        finestra.Destroy()


def test_tastiera_senza_rack(finestra):
    finestra.tastiera_virtuale()
    assert "non è in funzione" in finestra.ultimo_annuncio


def test_la_libreria_e_i_moduli_solo_visivi(app_wx, monkeypatch):
    """Cercandone uno per nome non si trova, e la lista dice perché; se si trova altro, si vede quello. Senza la spunta su
    Nascondi moduli solo visivi ci sono, segnati, e un avviso dice che cosa si rischia."""
    avvisi = []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, titolo, *_altro: avvisi.append((titolo, testo)))
    moduli = [{"plugin": "Fundamental", "nome_plugin": "VCV Free", "modello": "VCO", "nome": "VCO", "descrizione": "", "etichette": [], "ingressi": [], "uscite": []}]
    moduli.append({**moduli[0], "nome": "Plateau", "modello": "Plateau", "plugin": "Valley", "nome_plugin": "Valley", "etichette": ["Reverb"]})
    moduli.append({**moduli[0], "nome": "Spectre", "modello": "Spectre", "plugin": "NYSTHI", "nome_plugin": "NYSTHI", "etichette": ["Visual"], "visivo": True})
    dialogo = f.DialogoModuli(None, moduli, "A1")
    try:
        assert dialogo.nascondi.GetValue() and dialogo.categorie == ["Reverb"] and dialogo.nomi_plugin == ["Valley", "VCV Free"]
        # La marca, o un'altra categoria, non c'entrano col modulo che non si vede.
        for categoria, cercato in ((0, "nysthi"), (1, "spectre")):
            dialogo.categoria.SetSelection(categoria)
            dialogo.ricerca.SetValue(cercato)
            assert dialogo.lista.GetStrings() == ["Nessun modulo"], cercato
        dialogo.categoria.SetSelection(0)
        for cercato, atteso in (("", ["VCO, VCV Free", "Plateau, Valley"]), ("spectr", ["Nessun modulo: Spectre, NYSTHI è solo visivo"]), ("niente", ["Nessun modulo"]), ("vc", ["VCO, VCV Free"])):
            dialogo.ricerca.SetValue(cercato)
            assert dialogo.lista.GetStrings() == atteso and dialogo.posa.IsEnabled() == atteso[0].startswith("VCO")

        def spunta(si):
            dialogo.nascondi.SetValue(si)
            dialogo.nascondi.ProcessEvent(wx.CommandEvent(wx.EVT_CHECKBOX.typeId, dialogo.nascondi.GetId()))
        assert avvisi == []
        dialogo.ricerca.SetValue("")
        dialogo.plugin.SetStringSelection("Valley")
        spunta(False)
        # Quello che era scelto resta scelto, e nei filtri arrivano il plugin e la categoria di chi prima non c'era.
        assert [titolo for titolo, _testo in avvisi] == ["Moduli solo visivi"] and "a tuo rischio" in avvisi[0][1]
        assert dialogo.lista.GetStrings() == ["Plateau, Valley"] and dialogo.categorie == ["Reverb", "Visual"]
        dialogo.plugin.SetSelection(0)
        dialogo.ricerca.SetValue("spectr")
        assert dialogo.lista.GetStrings() == ["Spectre, NYSTHI, solo visivo"] and dialogo.posa.IsEnabled()
        dialogo.categoria.SetStringSelection("Visual")
        spunta(True)
        # Rimettendola non c'è niente da avvisare, e una categoria che non c'è più lascia il posto a tutte.
        assert len(avvisi) == 1 and dialogo.categoria.GetSelection() == 0 and dialogo.lista.GetStrings() == ["Nessun modulo: Spectre, NYSTHI è solo visivo"]
    finally:
        dialogo.Destroy()


def test_nella_libreria_i_risultati_seguono_la_ricerca(app_wx):
    """Dalla 3.1.1, chiesto da Gabriele: dal campo Cerca un Tab porta alla lista, e Shift+Tab riporta a cercare. I filtri
    vengono dopo. L'ordine del Tab è quello in cui i controlli nascono."""
    modulo = {"plugin": "Fundamental", "nome_plugin": "VCV Free", "modello": "VCO", "nome": "VCO", "descrizione": "", "etichette": ["VCO"], "ingressi": [], "uscite": []}
    dialogo = f.DialogoModuli(None, [modulo], "A1")
    try:
        ordine = [c for c in dialogo.ricerca.GetParent().GetChildren() if not isinstance(c, wx.StaticText)]
        assert ordine[:-1] == [dialogo.ricerca, dialogo.lista, dialogo.descrizione, dialogo.plugin, dialogo.categoria, dialogo.nascondi, dialogo.posa]
        assert ordine[-1].GetId() == wx.ID_CANCEL
        # Ogni campo ha la sua etichetta subito prima: è da lì che NVDA prende il nome.
        for campo, nome in ((dialogo.ricerca, "Cerca:"), (dialogo.lista, "Moduli:"), (dialogo.descrizione, "Descrizione:"), (dialogo.plugin, "Plugin:"), (dialogo.categoria, "Categoria:")):
            assert campo.GetPrevSibling().GetLabelText() == nome
    finally:
        dialogo.Destroy()


class VivoCheRegola:
    def __init__(self):
        self.stato_rack = "in funzione"
        self.regolati = []

    def regola(self, oggetto, indice, funzione, richiamo):
        self.regolati.append((oggetto, indice, funzione(1.0)))


def test_volume_generale(finestra):
    finestra.vivo = VivoCheRegola()
    finestra.volume_generale(3.0)
    assert "non c'è un Audio 2" in finestra.ultimo_annuncio
    uscite = [g.Oggetto("Core", "AudioInterface2", "Audio 2") for _numero in range(2)]
    for colonna, uscita in enumerate(uscite):
        uscita.id = colonna + 1
        finestra.griglia.metti(colonna, 0, uscita)
    finestra.volume_generale(-3.0)
    assert [(o, i) for o, i, _v in finestra.vivo.regolati] == [(uscite[0], 0), (uscite[1], 0)]
    assert finestra.vivo.regolati[0][2] == pytest.approx(10 ** (-3 / 40))
    finestra._volume_da_rack(-3.0, {"valore": 0.84, "testo": "-3", "unita": " dB"}, None)
    assert finestra.ultimo_annuncio == "Volume -3 dB"
    finestra._volume_da_rack(3.0, {"valore": 2.0, "limite": True}, None)
    assert finestra.ultimo_annuncio == "Volume al massimo"
    finestra._volume_da_rack(-3.0, {"valore": 0.0, "testo": "-inf", "unita": " dB"}, None)
    assert finestra.ultimo_annuncio == "Volume spento"


class VivoConTastiera:
    stato_rack = "in funzione"

    def __init__(self):
        self.tastiera_vera = None
        self.chieste = []

    def tastiera(self, richiamo, driver=None, dispositivo=None):
        self.chieste.append((driver, dispositivo))
        richiamo({"driver": driver, "dispositivo": dispositivo}, None)


def test_scelta_della_tastiera_midi(app_wx, senza_avvisi, monkeypatch, tmp_path):
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    vivo = VivoConTastiera()
    file_impostazioni = str(tmp_path / "impostazioni.json")
    finestra = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta(), vivo=vivo, file_impostazioni=file_impostazioni)
    scelte = []

    class Dialogo:
        def __init__(self, genitore, messaggio, titolo, voci):
            scelte.append(voci)

        def __enter__(self):
            return self

        def __exit__(self, *errore):
            return False

        def SetSelection(self, indice):
            self.indice = indice

        def ShowModal(self):
            return wx.ID_OK

        def GetSelection(self):
            return 2
    monkeypatch.setattr(wx, "SingleChoiceDialog", Dialogo)
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    try:
        stato = {"driver": -1, "dispositivo": -1, "dispositivi": [
            {"driver": 0, "nome_driver": "Windows MIDI", "dispositivo": 0, "nome_dispositivo": "Piano"},
            {"driver": -12, "nome_driver": "Loopback", "dispositivo": 0, "nome_dispositivo": "Loopback 1"},
            {"driver": 0, "nome_driver": "Windows MIDI", "dispositivo": 1, "nome_dispositivo": "Pad"}]}
        finestra._scegli_tastiera(stato, None)
        # Il Loopback non è una tastiera.
        assert scelte[0] == ["Nessuna: solo la tastiera virtuale", "Piano, driver Windows MIDI", "Pad, driver Windows MIDI"]
        assert vivo.chieste == [(0, 1)]
        assert vivo.tastiera_vera == {"nome_driver": "Windows MIDI", "nome_dispositivo": "Pad"}
        assert "Tastiera MIDI: Pad" in finestra.ultimo_annuncio
        from file_json import leggi
        assert leggi(file_impostazioni)[0] == {"tastiera_midi": {"nome_driver": "Windows MIDI", "nome_dispositivo": "Pad"}}
        # Riaprendo SoundClay, il collegamento sa quale tastiera cercare.
        altro = VivoConTastiera()
        seconda = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta(), vivo=altro, file_impostazioni=file_impostazioni)
        seconda.Destroy()
        assert altro.tastiera_vera == {"nome_driver": "Windows MIDI", "nome_dispositivo": "Pad"}
        finestra.evento_rack("avviato", {"rack": "VCV", "moduli": 0, "tastiera": ("Pad", "occupata")})
        assert finestra.ultimo_annuncio == "Rack pronto. La tastiera MIDI Pad la usa un altro programma"
        finestra.evento_rack("avviato", {"rack": "VCV", "moduli": 0, "tastiera": ("Pad", False)})
        assert finestra.ultimo_annuncio == "Rack pronto. La tastiera MIDI Pad non è collegata"
    finally:
        finestra.Destroy()


def test_percorso_del_segnale(finestra, monkeypatch):
    aperti = []

    class Dialogo:
        def __init__(self, genitore, titolo, testo):
            aperti.append((titolo, testo))

        def ShowModal(self):
            return wx.ID_CLOSE

        def Destroy(self):
            pass
    vero = f.DialogoPercorso
    monkeypatch.setattr(f, "DialogoPercorso", Dialogo)
    finestra.percorso_del_segnale()
    assert aperti[0][0] == "Percorso del segnale"
    assert aperti[0][1](True).startswith("Nessun cavo")
    # Il dialogo vero: si apre a ritroso, e la casella lo gira.
    dialogo = vero(finestra, "Percorso del segnale", lambda a_ritroso: "indietro" if a_ritroso else "avanti")
    try:
        assert dialogo.a_ritroso.GetValue() and dialogo.area.GetValue() == "indietro"
        dialogo.a_ritroso.SetValue(False)
        dialogo.gira()
        assert dialogo.area.GetValue() == "avanti"
    finally:
        dialogo.Destroy()


def test_rack_lento_si_dice(app_wx, senza_avvisi, monkeypatch):
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    vivo = VivoConTastiera()
    vivo.stato_rack = "in avvio"
    finestra = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta(), vivo=vivo)
    try:
        finestra._sorveglia_l_avvio()
        assert finestra._attesa_rack is not None
        finestra._rack_tarda()
        assert finestra.ultimo_annuncio.startswith("Rack si sta ancora avviando")
        # Pronto prima del tempo, il timer si ferma e non dice niente.
        finestra._sorveglia_l_avvio()
        finestra.evento_rack("avviato", {"rack": "VCV", "moduli": 0, "tastiera": None})
        assert finestra._attesa_rack is None
        assert finestra.ultimo_annuncio == "Rack pronto"
    finally:
        finestra.Destroy()


def test_scheda_audio_ricordata(app_wx, senza_avvisi, monkeypatch, tmp_path):
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    file_impostazioni = str(tmp_path / "impostazioni.json")
    finestra = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta(), vivo=VivoConTastiera(), file_impostazioni=file_impostazioni)
    try:
        scheda = {"nome_driver": "WASAPI", "nome_dispositivo": "Cuffie", "frequenza": 48000.0, "blocco": 256}
        finestra.evento_rack("scheda_audio", scheda)
        from file_json import leggi
        assert leggi(file_impostazioni)[0] == {"scheda_audio": scheda}
        altro = VivoConTastiera()
        seconda = f.Finestra(cache=CACHE, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta(), vivo=altro, file_impostazioni=file_impostazioni)
        seconda.Destroy()
        assert altro.scheda_audio == scheda
        finestra.evento_rack("scheda_assente", "Cuffie")
        assert finestra.ultimo_annuncio == "La scheda audio Cuffie non c'è: scegline una nel Fronte dell'Audio"
        finestra.evento_rack("avviato", {"rack": "VCV", "moduli": 1, "tastiera": None, "scheda": "Cuffie"})
        assert finestra.ultimo_annuncio == "Rack pronto, 1 oggetto ricreato. La scheda audio Cuffie non c'è: scegline una nel Fronte dell'Audio"
        # Un microfono, ricordato da una versione di prima, si dimentica: si dice con Rack pronto, o subito.
        finestra._rack_parte = True
        finestra.evento_rack("scheda_muta", "Microfono")
        assert leggi(file_impostazioni)[0] == {"scheda_audio": None}
        frase = "La scheda ricordata, Microfono, è un microfono: scegli da dove sentire nel Fronte dell'Audio 2"
        finestra.evento_rack("avviato", {"rack": "VCV", "moduli": 1, "tastiera": None})
        assert finestra.ultimo_annuncio == "Rack pronto, 1 oggetto ricreato. " + frase
        finestra.evento_rack("avviato", {"rack": "VCV", "moduli": 1, "tastiera": None})
        assert finestra.ultimo_annuncio == "Rack pronto, 1 oggetto ricreato"
        finestra.evento_rack("scheda_muta", "Microfono")
        assert finestra.ultimo_annuncio == frase
    finally:
        finestra.Destroy()


def _proprieta(controllo, nome):
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32")
    user32.GetPropW.argtypes = (wintypes.HWND, wintypes.LPCWSTR)
    user32.GetPropW.restype = wintypes.HANDLE
    return user32.GetPropW(controllo.GetHandle(), nome) or 0


class ComponenteFinto:
    def __init__(self, attivo):
        self._attivo = attivo
        self.installati = []
        self.avvisati = []

    def attivo(self, controllo):
        return self._attivo

    def avvisa(self, controllo):
        self.avvisati.append(controllo)

    def installa(self):
        self.installati.append(1)


def test_griglia_e_componente_nvda(finestra, monkeypatch):
    import componente_nvda
    assert _proprieta(finestra.area, "SoundClay.area") == componente_nvda.GRIGLIA
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 60)
    # Senza componente la casa aspetta che NVDA abbia letto; col componente, dopo le frecce, no.
    _premi(finestra, wx.WXK_RIGHT)
    assert finestra._annuncio.GetInterval() == 60
    componente = ComponenteFinto(True)
    monkeypatch.setattr(componente_nvda, "componente", lambda: componente)
    _premi(finestra, wx.WXK_LEFT)
    assert finestra._annuncio.GetInterval() == 1
    finestra.dici("Altro")
    assert finestra._annuncio.GetInterval() == 60
    finestra._annuncio.Stop()
    # Riscritta la griglia, il componente lo sa.
    finestra.disegna()
    assert componente.avvisati == [finestra.area]
    finestra.installa_componente_nvda()
    assert componente.installati == [1]


def test_componente_nvda_che_non_si_apre(finestra, monkeypatch):
    import componente_nvda
    componente = ComponenteFinto(False)

    def installa():
        raise OSError("nessun programma associato")
    componente.installa = installa
    monkeypatch.setattr(componente_nvda, "componente", lambda: componente)
    avvisi = []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *argomenti, **opzioni: avvisi.append(testo))
    finestra.installa_componente_nvda()
    assert avvisi == ["Il componente per NVDA non si è aperto: nessun programma associato"]


def test_rack_non_installato_e_voci_del_menu(finestra, monkeypatch, suonati):
    avvisi = []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *argomenti, **opzioni: avvisi.append(testo))
    finestra.evento_rack("rack_assente", r"C:\Program Files\VCV\Rack2Free\Rack.exe")
    assert finestra.stato_rack == "Rack non installato" and suonati == ["rack_non_avviato"]
    assert avvisi[0].startswith(r"VCV Rack 2 Free non è installato: non trovo C:\Program Files\VCV\Rack2Free\Rack.exe.")
    assert "vcvrack.com" in avvisi[0]
    barra = finestra.GetMenuBar()
    aiuto = barra.GetMenu(barra.FindMenu("Aiuto"))
    voci = [voce.GetItemLabelText() for voce in aiuto.GetMenuItems() if not voce.IsSeparator()]
    assert voci[:5] == ["Comandi della griglia", "Manuale", "Manuale dell'oggetto", "Informazioni sul modulo dell'oggetto", "Novità"]
    assert voci[6:] == ["Entra al PUB, il gruppo di supporto...", "Chiedi aiuto al PUB...", "Offrimi un caffè...", "Informazioni su SoundClay"]


def test_novita_dal_menu_aiuto(finestra, monkeypatch, tmp_path, suonati):
    """Rilievo B20: il changelog che viaggia col programma si legge dalla voce Novità."""
    aperti = []

    class Finto:
        def __init__(self, _genitore, titolo, testo):
            aperti.append((titolo, testo))

        def ShowModal(self):
            return wx.ID_CLOSE

        def Destroy(self):
            pass
    monkeypatch.setattr(f, "DialogoTesto", Finto)
    monkeypatch.setattr(f.percorsi, "percorso_risorsa", lambda nome: str(tmp_path / nome))
    finestra.novita()
    assert aperti == [] and suonati[-1] == "azione_impossibile"
    assert finestra.ultimo_annuncio.startswith("Le novità non ci sono: dovrebbe esserci il file ")
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n## [1.1.0] - 2026-12-05\n- La voce Novità.\n", encoding="utf-8")
    finestra.novita()
    assert aperti == [("Novità di SoundClay", "Versione 1.1.0, sabato 5 dicembre 2026.\nLa voce Novità.")]
    (tmp_path / "CHANGELOG.md").write_bytes(b"\xff\xfe guasto")
    finestra.novita()
    assert len(aperti) == 1 and finestra.ultimo_annuncio.startswith("Non riesco a leggere le novità: ")


def test_sessione_con_preset_guasto_non_ferma_l_avvio(finestra, monkeypatch, tmp_path):
    """L'ultimo preset guasto non deve impedire a SoundClay di partire: se il .vcv non si legge
    si prova il .json, e se nessuna copia si apre la griglia resta nuova e l'avviso arriva dopo."""
    import json

    import preset
    cartella = tmp_path / "My SoundClay Presets"
    cartella.mkdir()
    finestra.cartella_preset, finestra.file_sessione = str(cartella), str(tmp_path / "sessione.json")
    (tmp_path / "sessione.json").write_text(json.dumps({"preset": "Mio basso", "senza_nome": False}), encoding="utf-8")
    vcv, chiaro = preset.file_del_preset(str(cartella), "Mio basso")
    with open(vcv, "wb") as file:
        file.write(b"\x00\x01 non zstd " * 10)
    with open(chiaro, "w", encoding="utf-8") as file:
        file.write('// un commento\n{"modules": [{"id": 5, "plugin": "Fundamental", "model": "VCO", "pos": [0, 0]}], "cables": []}')
    avvisi = []
    monkeypatch.setattr(finestra, "_avvisa_non_aperto", lambda percorso, problema: avvisi.append((percorso, problema)))
    finestra.riprendi_sessione()
    wx.SafeYield()
    assert finestra.preset == "Mio basso" and finestra.griglia.oggetto(0, 0).modello == "VCO"
    assert avvisi == []
    # Tutte e due le copie guaste: niente eccezioni, griglia com'era, un avviso solo.
    with open(chiaro, "w", encoding="utf-8") as file:
        file.write("[]")
    prima = finestra.griglia
    finestra.riprendi_sessione()
    wx.SafeYield()
    assert finestra.griglia is prima
    assert len(avvisi) == 1 and isinstance(avvisi[0][1], preset.PresetIllegibile)


class VivoCheEsporta:
    """Un collegamento che dà la patch di Rack, come il filo vero: con gli id presi in quel momento."""

    def __init__(self, patch):
        self.patch = patch
        self.stato_rack = "in funzione"

    def esporta(self, griglia, richiamo):
        from dal_vivo import fotografia
        foto = fotografia(griglia)
        foto["id"] = {oggetto: oggetto.id for oggetto, _colonna, _riga in foto["case"]}
        foto["id_cavi"] = {}
        richiamo((self.patch, foto), None)

    def esporta_e_aspetta(self, griglia):
        return None

    def __getattr__(self, nome):
        return lambda *argomenti, **opzioni: None


def test_salvare_senza_rack_non_impoverisce(finestra, tmp_path):
    """Rilievo A4: lo stato che Rack dà a un salvataggio resta negli oggetti; se poi Rack cade, il
    salvataggio parte da lì e lo dice, e la chiusura non riscrive un preset che non è cambiato."""
    import preset
    cartella = tmp_path / "My SoundClay Presets"
    finestra.cartella_preset, finestra.preset = str(cartella), "Mio"
    vco = g.Oggetto("Fundamental", "VCO", "VCO", id=5)
    finestra.griglia = g.Griglia(2, 1)
    finestra.griglia.metti(0, 0, vco)
    finestra.vivo = VivoCheEsporta({"version": "2.6.6", "cables": [], "modules": [
        {"id": 5, "plugin": "Fundamental", "model": "VCO", "params": [], "data": {"dentro": "stato di Rack"}, "pos": [0, 0]}]})
    assert finestra.salva()
    wx.SafeYield()
    assert finestra.ultimo_annuncio == "Salvato Mio in Creati da me."
    assert vco.salvato["data"] == {"dentro": "stato di Rack"}
    vcv, _chiaro = preset.file_del_preset(str(cartella / "Creati da me"), "Mio")
    finestra.vivo.stato_rack = "caduto"
    vco.id = None
    assert finestra.salva()
    assert finestra.ultimo_annuncio == "Salvato Mio. Senza lo stato di Rack: Rack non è in funzione."
    assert preset.leggi(vcv)["modules"][0]["data"] == {"dentro": "stato di Rack"}
    # In chiusura, senza lo stato di Rack e senza modifiche, il file resta com'è.
    with open(vcv, "rb") as file:
        prima = file.read()
    vco.salvato = {"id": 5, "plugin": "Fundamental", "model": "VCO", "params": []}
    finestra.salva_in_chiusura()
    with open(vcv, "rb") as file:
        assert file.read() == prima
    vco.valori[0] = 0.7
    finestra.salva_in_chiusura()
    assert preset.leggi(vcv)["modules"][0]["params"] == [{"value": 0.7, "id": 0}]


def test_esempio_col_nome_di_un_preset_non_lo_sostituisce(finestra, monkeypatch, tmp_path):
    """Rilievo A2: un file aperto da fuori da Creati da me, col nome di un preset che c'è già, non
    lo sostituisce in silenzio: Salva chiede, e dalla 2.2.0 la chiusura lo mette in In lavorazione."""
    import os

    import preset
    from dal_vivo import fotografia
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    esempio = os.path.join(radice, "examples", "01 Primo suono.vcv")
    cartella = str(tmp_path / "My SoundClay Presets")
    miei, lavorazione = os.path.join(cartella, "Creati da me"), os.path.join(cartella, "In lavorazione")
    finestra.cartella_preset, finestra.file_sessione = cartella, str(tmp_path / "sessione.json")
    mio = g.Griglia(2, 1)
    mio.metti(0, 0, g.Oggetto("Fundamental", "VCO", "VCO"))
    preset.salva(miei, "01 Primo suono", fotografia(mio), None, CACHE, finestra.nomi, "prova")
    vcv, _chiaro = preset.file_del_preset(miei, "01 Primo suono")
    with open(vcv, "rb") as file:
        prima = file.read()

    def intatto():
        with open(vcv, "rb") as file:
            return file.read() == prima
    # Solo guardato: chiudendo non si scrive niente.
    assert finestra.apri_file(esempio) and finestra.da_fuori
    finestra.salva_in_chiusura()
    assert intatto() and not preset.esiste(miei, "01 Primo suono 2") and not os.path.exists(lavorazione)
    # Salva chiede con la domanda di Salva con nome; No e poi Annulla lasciano tutto com'è.
    domande, giri = [], []

    class SalvaFinto:
        def __init__(self, genitore, titolo, defaultDir, defaultFile, **opzioni):
            # Dalla 3.2.0 il nome proposto è già libero; il primo giro lo si riscrive a mano, com'era.
            assert defaultDir == miei and defaultFile == ("01 Primo suono" if giri else "01 Primo suono 2")
            giri.append(defaultFile)

        def __enter__(self):
            return self

        def __exit__(self, *argomenti):
            return False

        def SetFilterIndex(self, indice):
            pass

        def ShowModal(self):
            return wx.ID_OK if len(giri) == 1 else wx.ID_CANCEL

        def GetPath(self):
            return os.path.join(miei, "01 Primo suono.vcv")

        def GetFilterIndex(self):
            return 0
    monkeypatch.setattr(wx, "FileDialog", SalvaFinto)
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **o: domande.append(testo) or wx.NO)
    assert not finestra.salva()
    assert domande == ["Il preset 01 Primo suono esiste già. Sostituirlo?"] and intatto()
    # Cambiato e chiuso: dalla 2.2.0 il lavoro va in In lavorazione, col suo nome, e resta da
    # salvare.
    next(iter(finestra.griglia.case.values())).valori[0] = 0.25
    finestra.salva_in_chiusura()
    assert intatto() and preset.esiste(lavorazione, "01 Primo suono") and not preset.esiste(miei, "01 Primo suono 2")
    assert finestra.preset == "01 Primo suono" and finestra.da_fuori
    # Un preset aperto dalla sua cartella si salva senza domande, come sempre.
    assert finestra.apri_file(vcv) and not finestra.da_fuori


def test_un_esempio_passa_sempre_da_salva_con_nome(finestra, monkeypatch, tmp_path):
    """Dalla 3.2.0, chiesto da Gabriele: Ctrl+S su un esempio propone un nome libero in Creati da me e dice dov'è andato;
    l'esempio resta com'è, e dopo il preset è suo e si salva senza chiedere. Anche dalla finestra dell'oggetto."""
    import os
    import shutil

    import preset
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    esempi, cartella = tmp_path / "examples", str(tmp_path / "My SoundClay Presets")
    esempi.mkdir()
    esempio = str(esempi / "01 Primo suono.vcv")
    shutil.copy(os.path.join(radice, "examples", "01 Primo suono.vcv"), esempio)
    with open(esempio, "rb") as file:
        prima = file.read()
    miei = os.path.join(cartella, "Creati da me")
    finestra.cartella_preset, finestra.cartella_esempi = cartella, str(esempi)
    proposti, genitori = [], []

    class SalvaFinto:
        def __init__(self, genitore, titolo, defaultDir, defaultFile, **opzioni):
            self.percorso = os.path.join(defaultDir, defaultFile + ".vcv")
            proposti.append((defaultDir, defaultFile))
            genitori.append(genitore)

        def __enter__(self):
            return self

        def __exit__(self, *argomenti):
            return False

        def SetFilterIndex(self, indice):
            pass

        def ShowModal(self):
            return wx.ID_OK

        def GetPath(self):
            return self.percorso

        def GetFilterIndex(self):
            return 0
    monkeypatch.setattr(wx, "FileDialog", SalvaFinto)
    for atteso in ("01 Primo suono", "01 Primo suono 2"):
        assert finestra.apri_file(esempio) and finestra._e_un_esempio()
        assert finestra.salva()
        assert proposti[-1] == (miei, atteso) and genitori[-1] is finestra
        assert finestra.ultimo_annuncio == f"Salvato {atteso} in Creati da me."
        assert preset.esiste(miei, atteso) and finestra.preset == atteso and not finestra.da_fuori
        assert finestra.salva() and finestra.ultimo_annuncio == f"Salvato {atteso}."
    assert len(proposti) == 2
    with open(esempio, "rb") as file:
        assert file.read() == prima
    # Da un'altra finestra il dialogo sta davanti a lei, e non dietro.
    assert finestra.apri_file(esempio)
    altra = wx.Dialog(finestra)
    try:
        assert finestra.salva(altra) and genitori[-1] is altra and proposti[-1] == (miei, "01 Primo suono 3")
    finally:
        altra.Destroy()


def test_una_griglia_nuova_non_prende_il_nome_di_quella_salvata(finestra, monkeypatch, tmp_path):
    """Dalla 3.2.0: Ctrl+N, Sì al salvataggio, e Rack che risponde quando la griglia nuova c'è già. Prima chiudendo la si
    scriveva sopra al preset appena salvato."""
    import os

    import preset
    from dal_vivo import fotografia
    cartella = str(tmp_path / "My SoundClay Presets")
    miei = os.path.join(cartella, "Creati da me")
    finestra.cartella_preset, finestra.file_sessione = cartella, str(tmp_path / "sessione.json")
    finestra.griglia.metti(0, 0, g.Oggetto("Fundamental", "VCO", "VCO"))
    risposte = []

    class VivoLento:
        stato_rack = f.IN_FUNZIONE

        def esporta(self, griglia, richiamo):
            risposte.append((richiamo, fotografia(griglia)))
    finestra.vivo = VivoLento()
    _nomi_scritti(monkeypatch, ["Mio"])
    assert finestra.salva_con_nome() and len(risposte) == 1
    finestra.vivo = None
    nuova = g.Griglia(3, 2)
    finestra._metti_griglia(nuova, None, False, None)
    richiamo, foto = risposte[0]
    richiamo((None, foto), None)
    for _volta in range(20):
        wx.SafeYield()
    assert finestra.ultimo_annuncio == "Salvato Mio in Creati da me."
    assert finestra.griglia is nuova and finestra.preset is None and finestra.file_preset is None
    finestra.salva_in_chiusura()
    assert len(preset.leggi(preset.file_del_preset(miei, "Mio")[0])["modules"]) == 1


def test_le_schede_accordate_si_dicono(finestra):
    """Dalla 3.2.0: che cosa si è cambiato perché due dispositivi insieme non gracchino; mentre Rack parte aspetta Rack pronto."""
    microfono, senza_nome = g.Oggetto("Core", "AudioInterface2", "Audio 2", proprio="Microfono"), g.Oggetto("Core", "AudioInterface2", "Audio 2")
    finestra.griglia.metti(0, 0, microfono)
    dati = {"schede": 2, "frequenza": 44100.0, "blocco": 1024, "chi": [microfono], "discordi": False}
    finestra.evento_rack("schede_accordate", dati)
    assert finestra.ultimo_annuncio == "2 dispositivi audio insieme: tutti a 44100 Hz, blocco 1024 per A1 Microfono, perché il suono non gracchi"
    finestra.evento_rack("schede_accordate", {**dati, "frequenza": None})
    assert finestra.ultimo_annuncio == "2 dispositivi audio insieme: blocco 1024 per A1 Microfono, perché il suono non gracchi"
    # Due Audio 2 senza un nome si distinguono dalla casa; uno tolto intanto si dice col solo nome.
    finestra.griglia.metti(1, 0, senza_nome)
    finestra.evento_rack("schede_accordate", {**dati, "frequenza": None, "chi": [senza_nome, g.Oggetto("Core", "AudioInterface2", "Audio 2")]})
    assert "per B1 Audio 2 e Audio 2, perché" in finestra.ultimo_annuncio
    finestra.evento_rack("schede_accordate", {**dati, "frequenza": None, "blocco": None, "discordi": True})
    assert finestra.ultimo_annuncio == "2 dispositivi audio senza una frequenza in comune: il suono può gracchiare"
    finestra._rack_parte = True
    finestra.evento_rack("schede_accordate", dati)
    assert "in comune" in finestra.ultimo_annuncio
    finestra.evento_rack("avviato", {"moduli": 0, "tastiera": None, "scheda": None, "passati": [], "ponte": None})
    assert "Rack pronto. 2 dispositivi audio insieme: tutti a 44100 Hz" in " ".join([*finestra.sintesi.detti, finestra.ultimo_annuncio])
    assert finestra._schede_da_dire == ""


def test_nome_libero(tmp_path):
    import preset
    (tmp_path / "Basso.vcv").write_bytes(b"")
    (tmp_path / "Basso 2.json").write_bytes(b"")
    assert preset.nome_libero(str(tmp_path), "Basso") == "Basso 3"
    assert preset.nome_libero(str(tmp_path), "Acuto") == "Acuto"


def test_le_tre_cartelle_dei_preset(finestra, monkeypatch, tmp_path):
    """Dalla 2.2.0, voluto da Gabriele il 21 dicembre 2026: i suoi preset in Creati da me, le patch
    prese da internet in Patches scaricate, il lavoro non ancora salvato in In lavorazione; il
    .json solo a richiesta, e poi tenuto allineato al .vcv."""
    import json
    import os

    import preset
    from dal_vivo import fotografia
    radice = str(tmp_path / "My SoundClay Presets")
    miei, scaricate, lavorazione = (os.path.join(radice, nome) for nome in preset.SOTTOCARTELLE)
    sessione = tmp_path / "sessione.json"
    finestra.cartella_preset, finestra.file_sessione = radice, str(sessione)
    risposte, dialoghi = [], []

    class DialogoFinto:
        """I dialoghi di Windows per aprire e per salvare: danno i percorsi di risposte."""

        def __init__(self, genitore, titolo, defaultDir, **opzioni):
            dialoghi.append((titolo, defaultDir))

        def __enter__(self):
            return self

        def __exit__(self, *argomenti):
            return False

        def SetFilterIndex(self, indice):
            pass

        def ShowModal(self):
            return wx.ID_OK

        def GetPath(self):
            self.percorso, self.indice = risposte.pop(0)
            return self.percorso

        def GetFilterIndex(self):
            return self.indice
    monkeypatch.setattr(wx, "FileDialog", DialogoFinto)
    monkeypatch.setattr(finestra, "_lascia_il_corrente", lambda titolo: True)
    griglia = g.Griglia(2, 1)
    griglia.metti(0, 0, g.Oggetto("Fundamental", "VCO", "VCO"))
    preset.salva(scaricate, "Scaricata", fotografia(griglia), None, CACHE, finestra.nomi, "prova")
    originale = preset.file_del_preset(scaricate, "Scaricata")[0]
    assert os.listdir(scaricate) == ["Scaricata.vcv"]
    with open(originale, "rb") as file:
        prima = file.read()
    # Apri preset parte da My SoundClay Presets, che ha le sue tre cartelle.
    risposte.append((originale, 0))
    finestra.apri_preset()
    assert dialoghi == [("Apri preset", radice)]
    assert sorted(os.listdir(radice)) == sorted(preset.SOTTOCARTELLE)
    assert finestra.preset == "Scaricata" and finestra.da_fuori
    # Solo guardata: chiudendo non si copia, e all'avvio si riapre da Patches scaricate.
    finestra.salva_in_chiusura()
    assert os.listdir(miei) == [] and os.listdir(lavorazione) == []
    assert json.loads(sessione.read_text(encoding="utf-8"))["file"] == originale
    # Cambiata e chiusa: va in In lavorazione, col suo nome, e soltanto il .vcv.
    next(iter(finestra.griglia.case.values())).valori[0] = 0.25
    finestra.salva_in_chiusura()
    temporaneo = preset.file_del_preset(lavorazione, "Scaricata")[0]
    assert os.listdir(lavorazione) == ["Scaricata.vcv"] and os.listdir(miei) == []
    with open(originale, "rb") as file:
        assert file.read() == prima
    assert json.loads(sessione.read_text(encoding="utf-8")) == {"preset": "Scaricata", "senza_nome": False, "file": temporaneo}
    # All'avvio si riapre da In lavorazione, e resta da salvare: Ctrl+S la porta in Creati da me,
    # e la copia di In lavorazione si toglie.
    altra = f.Finestra(cache=CACHE, nomi=finestra.nomi, sintesi=SintesiFinta(), cartella_preset=radice,
                       file_sessione=str(sessione))
    try:
        altra.riprendi_sessione()
        assert altra.preset == "Scaricata" and altra.da_fuori and altra.griglia.quanti() == 1
        assert altra.salva()
        assert altra.ultimo_annuncio == "Salvato Scaricata in Creati da me."
        assert os.listdir(miei) == ["Scaricata.vcv"] and os.listdir(lavorazione) == []
        vcv, chiaro = preset.file_del_preset(miei, "Scaricata")
        assert not altra.da_fuori and json.loads(sessione.read_text(encoding="utf-8"))["file"] == vcv
        # Salva con nome col tipo JSON scrive anche il .json commentato, e Ctrl+S lo tiene allineato.
        monkeypatch.setattr(altra, "_lascia_il_corrente", lambda titolo: True)
        risposte.append((chiaro, 1))
        assert altra.salva_con_nome()
        assert dialoghi[-1] == ("Salva con nome", miei)
        assert sorted(os.listdir(miei)) == ["Scaricata.json", "Scaricata.vcv"]
        assert altra.ultimo_annuncio == "Salvato Scaricata."
        next(iter(altra.griglia.case.values())).valori[0] = 0.5
        assert altra.salva()
        assert preset.leggi(chiaro) == preset.leggi(vcv)
        assert {"value": 0.5, "id": 0} in preset.leggi(vcv)["modules"][0]["params"]
    finally:
        altra.Destroy()


def test_libreria_con_rack_che_non_si_ferma(finestra):
    """Rilievo M4: con Rack ancora in avvio la libreria dei plugin lo ferma prima di aprirsi; se
    non si ferma in tempo non si apre, e Rack riparte dopo la fermata rimasta in coda."""
    finestra.vivo = VivoFinto()
    finestra.vivo.stato_rack = "in avvio"
    finestra.libreria_plugin()
    assert finestra.vivo.chiamate == ["ferma", "avvia"]
    assert finestra.ultimo_annuncio == "Rack non si è ancora fermato. Riprova fra qualche secondo"
    if finestra._attesa_rack is not None:
        finestra._attesa_rack.Stop()
        finestra._attesa_rack = None


def test_la_finestra_si_chiude_anche_se_il_salvataggio_inciampa(finestra, monkeypatch):
    """Rilievo M2: un errore imprevisto salvando in chiusura si racconta, ma Rack si chiude e la
    finestra esce lo stesso."""
    avvisi, saltati = [], []

    class EventoFinto:
        def Skip(self):
            saltati.append(True)

    def inciampa():
        raise KeyError("modulo")
    finestra.vivo = VivoFinto()
    monkeypatch.setattr(finestra, "salva_in_chiusura", inciampa)
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **o: avvisi.append(testo))
    finestra.alla_chiusura(EventoFinto())
    assert avvisi == ["Il lavoro in corso non si è salvato: KeyError: 'modulo'"]
    assert finestra.vivo.chiamate == ["chiudi"] and saltati == [True]


def _nomi_scritti(monkeypatch, nomi):
    """Salva con nome, il dialogo di Windows, risponde coi nomi dati, uno per volta, nella
    cartella da cui parte; finiti quelli, Annulla."""
    import os
    da_dare = list(nomi)

    class SalvaFinto:
        def __init__(self, genitore, titolo, defaultDir, **opzioni):
            self.cartella = defaultDir

        def __enter__(self):
            return self

        def __exit__(self, *argomenti):
            return False

        def SetFilterIndex(self, indice):
            pass

        def ShowModal(self):
            return wx.ID_OK if da_dare else wx.ID_CANCEL

        def GetPath(self):
            return os.path.join(self.cartella, da_dare.pop(0) + ".vcv")

        def GetFilterIndex(self):
            return 0
    monkeypatch.setattr(wx, "FileDialog", SalvaFinto)


def test_senza_nome_non_e_un_nome_di_preset(finestra, monkeypatch, tmp_path):
    """Rilievo B5: con quel nome SoundClay salva da sé il lavoro senza nome, chiudendo."""
    import preset
    finestra.cartella_preset = str(tmp_path)
    avvisi = []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **o: avvisi.append(testo) or wx.OK)
    _nomi_scritti(monkeypatch, ["senza nome", "Un nome vero"])
    assert finestra.salva_con_nome()
    assert avvisi == ["Senza nome è il nome che SoundClay dà al lavoro non ancora salvato: scegline un altro."]
    assert finestra.preset == "Un nome vero"
    miei = str(tmp_path / "Creati da me")
    assert not preset.esiste(miei, "senza nome") and preset.esiste(miei, "Un nome vero")


def test_il_nome_nuovo_vale_solo_a_file_scritto(finestra, monkeypatch, tmp_path):
    """Rilievo B5: se il salvataggio non riesce, il lavoro resta col nome di prima."""
    finestra.cartella_preset = str(tmp_path)
    _nomi_scritti(monkeypatch, ["Primo"])
    assert finestra.salva_con_nome() and finestra.preset == "Primo"
    avvisi = []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **o: avvisi.append(testo) or wx.OK)

    def disco_pieno(nome, patch_rack, foto, **opzioni):
        raise OSError("disco pieno")
    monkeypatch.setattr(finestra, "scrivi_preset", disco_pieno)
    _nomi_scritti(monkeypatch, ["Secondo"])
    finestra.salva_con_nome()
    assert avvisi == ["Il preset Secondo non si è salvato: disco pieno"]
    assert finestra.preset == "Primo" and finestra.GetTitle().endswith(": Primo")


def test_la_proposta_d_aggiornamento_scade(finestra, monkeypatch):
    """Rilievo B9: la proposta ha il tempo che GBUtils le dà. Allo scadere si chiude come Non adesso,
    lo dice, e il testo avvisa prima di quanto tempo c'è."""
    assert f.durata_dell_attesa(120) == "2 minuti" and f.durata_dell_attesa(60) == "1 minuto" and f.durata_dell_attesa(90) == "90 secondi"
    dialogo = f.DialogoAggiornamento(finestra, "testo", attesa=3600)
    chiusure = []
    monkeypatch.setattr(dialogo, "IsModal", lambda: True)
    monkeypatch.setattr(dialogo, "EndModal", chiusure.append)
    assert dialogo._scadenza.IsRunning() and not dialogo.scaduta
    dialogo._scaduta()
    assert dialogo.scaduta and chiusure == [wx.ID_CANCEL]
    dialogo.ferma()
    assert dialogo._scadenza is None
    dialogo.Destroy()
    senza_tempo = f.DialogoAggiornamento(finestra, "testo")
    assert senza_tempo._scadenza is None
    senza_tempo.ferma()
    senza_tempo.Destroy()
    visti = []

    class Finto:
        esito, scaduta = wx.ID_CANCEL, True

        def __init__(self, genitore, testo, attesa=None):
            visti.append((testo, attesa))

        def ShowModal(self):
            return self.esito

        def ferma(self):
            visti.append("ferma")

        def Destroy(self):
            visti.append("distrutto")
    monkeypatch.setattr(f, "DialogoAggiornamento", Finto)
    assert finestra.proponi_l_aggiornamento("1.0.0", "9.9.9", "Una novità", attesa=120) is False
    testo, attesa = visti[0]
    assert attesa == 120 and "entro 2 minuti" in testo and testo.endswith("Novità:\nUna novità")
    assert visti[1:] == ["ferma", "distrutto"]
    assert finestra.ultimo_annuncio == "La proposta di SoundClay 9.9.9 è scaduta: te la ripropongo al prossimo avvio."
    Finto.esito, Finto.scaduta = wx.ID_OK, False
    assert finestra.proponi_l_aggiornamento("1.0.0", "9.9.9", "", attesa=None) is True
    assert "entro" not in visti[3][0]
    assert finestra.GetStatusBar().GetStatusText() == "Scarico SoundClay 9.9.9..."


class VivoCheInizializza(VivoFinto):
    """Come dal_vivo: Initialize e Randomize cambiano il parametro 0, che l'oggetto ricorda."""

    def inizializza(self, oggetto, richiamo, casuali=False):
        self.chiamate.append("casuali" if casuali else "inizializza")
        prima = {"params": [{"id": 0, "value": oggetto.valori.get(0, 0.25)}], "data": {}}
        dopo = {"params": [{"id": 0, "value": 0.9 if casuali else 0.0}], "data": {}}
        menu_modulo.ricorda(oggetto, prima, dopo)
        richiamo({"prima": prima, "modulo": dopo}, None)


def test_duplica(finestra, monkeypatch, suonati):
    finestra.vivo = VivoFinto()
    assert _premi(finestra, ord("D"), ctrl=True) == "Casa vuota, niente da duplicare"
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    primo, secondo = finestra.griglia.oggetto(0, 0), finestra.griglia.oggetto(1, 0)
    primo.valori[2] = 0.25
    entrante, _altri = finestra.griglia.collega(secondo, 0, primo, 0, colore="#ff0000", a_mano=True)
    a_se_stesso, _altri = finestra.griglia.collega(primo, 0, primo, 1)
    _premi(finestra, wx.WXK_HOME)
    finestra.vivo.chiamate.clear()
    # Il gemello va a destra, spinge chi c'è, e il cursore lo segue; senza Shift, niente cavi.
    assert _premi(finestra, ord("D"), ctrl=True) == "VCO duplicato in B1. Spinto 1 oggetto"
    gemello = finestra.griglia.oggetto(1, 0)
    assert gemello is not primo and gemello.valori == {2: 0.25} and finestra.griglia.oggetto(2, 0) is secondo
    assert _cursore(finestra) == "B1 " and finestra.griglia.cavi_in(gemello) == []
    assert finestra.vivo.chiamate == ["gemello"]
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: VCO duplicato in B1")
    assert finestra.griglia.oggetto(1, 0) is secondo and _cursore(finestra) == "A1 "
    # Con Shift, i cavi che entrano: quello che l'oggetto manda a sé stesso va al gemello.
    finestra.vivo.chiamate.clear()
    assert _premi(finestra, ord("D"), ctrl=True, shift=True) == "VCO duplicato in B1, con 2 cavi. Spinto 1 oggetto"
    gemello = finestra.griglia.oggetto(1, 0)
    assert [(c.da, c.uscita, c.ingresso, c.colore) for c in finestra.griglia.cavi_in(gemello)] == [
        (secondo, 0, 0, "#ff0000"), (gemello, 0, 1, a_se_stesso.colore)]
    assert finestra.griglia.cavi_in(primo) == [entrante, a_se_stesso]
    assert finestra.vivo.chiamate == ["gemello", "collega", "collega"]
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.griglia.cavi == [entrante, a_se_stesso]
    # Un oggetto senza cavi in entrata lo dice; con qualcosa in mano no.
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("D"), ctrl=True, shift=True) == "VCO duplicato in C1, senza cavi in entrata"
    _premi(finestra, wx.WXK_SPACE)
    assert _premi(finestra, ord("D"), ctrl=True) == "Prima posa VCO"
    assert suonati.count("azione_impossibile") == 2
    assert "Ctrl+D: duplica l'oggetto" in f.testo_dei_comandi()


def test_comandi_sul_modulo(finestra, monkeypatch, suonati):
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    assert _premi(finestra, ord("E"), ctrl=True) == "Casa vuota"
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_HOME)
    primo, secondo = finestra.griglia.oggetto(0, 0), finestra.griglia.oggetto(1, 0)
    # Senza Rack si spegne, ma non si inizializza.
    assert _premi(finestra, ord("E"), ctrl=True) == "VCO spento"
    assert primo.spento and finestra.area.GetLineText(1).startswith("A1 VCO In 0/2 Out 0/1 spento")
    assert _premi(finestra, ord("T"), ctrl=True, shift=True) == "Si inizializza solo con Rack in funzione"
    assert _premi(finestra, ord("T"), ctrl=True, alt=True) == "I valori casuali si danno solo con Rack in funzione"
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: VCO spento")
    assert not primo.spento
    # Ctrl+U stacca tutti i cavi dell'oggetto, in un passo solo.
    assert _premi(finestra, ord("U"), ctrl=True) == "VCO non ha cavi"
    finestra.griglia.collega(primo, 0, secondo, 0)
    finestra.griglia.collega(secondo, 0, primo, 1)
    finestra.vivo = VivoCheInizializza()
    assert _premi(finestra, ord("U"), ctrl=True) == "Staccati 2 cavi da VCO"
    assert finestra.griglia.cavi == [] and finestra.vivo.chiamate == ["scollega", "scollega"]
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: Staccati 2 cavi da VCO")
    assert len(finestra.griglia.cavi) == 2
    # Con Rack: inizializzare cambia i valori, e annullare rimette quelli di prima.
    primo.id = 5
    primo.valori[0] = 0.5
    assert _premi(finestra, ord("T"), ctrl=True, shift=True) == "VCO inizializzato"
    assert primo.valori == {0: 0.0}
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: VCO inizializzato")
    assert primo.valori == {0: 0.5}
    assert _premi(finestra, ord("T"), ctrl=True, alt=True) == "VCO, valori casuali"
    assert primo.valori == {0: 0.9}
    finestra.vivo.chiamate.clear()
    assert _premi(finestra, ord("E"), ctrl=True) == "VCO spento"
    assert _premi(finestra, ord("E"), ctrl=True) == "VCO riacceso"
    assert finestra.vivo.chiamate == ["spegni", "spegni"]
    # Ctrl+T da solo resta Stato di Rack.
    assert _premi(finestra, ord("T"), ctrl=True) != "VCO inizializzato"
    assert suonati.count("azione_impossibile") == 4
    assert "Ctrl+Shift+T: inizializza l'oggetto" in f.testo_dei_comandi()


def test_nome_dato_con_f2(finestra, monkeypatch, suonati):
    """Dalla 1.19.0: F2 dà un nome all'oggetto della casa, detto prima del nome del modulo."""
    risposte = []

    class NomeFinto:
        def __init__(self, genitore, messaggio, titolo, valore):
            self.messaggio, self.titolo, self.valore = messaggio, titolo, valore
            NomeFinto.ultimo = self

        def ShowModal(self):
            self.risposta = risposte.pop(0)
            return wx.ID_CANCEL if self.risposta is None else wx.ID_OK

        def GetValue(self):
            return self.risposta

        def Destroy(self):
            pass
    monkeypatch.setattr(wx, "TextEntryDialog", NomeFinto)
    assert _premi(finestra, wx.WXK_F2) == "Casa vuota, niente da rinominare"
    _posa_vco(finestra, monkeypatch)
    vco = finestra.griglia.oggetto(0, 0)
    risposte.append("  Basso   acido ")
    assert _premi(finestra, wx.WXK_F2) == "VCO ora si chiama Basso acido"
    assert NomeFinto.ultimo.titolo == "Rinomina VCO" and NomeFinto.ultimo.valore == ""
    assert NomeFinto.ultimo.messaggio == "Nome per questo VCO; vuoto lo chiama di nuovo VCO:"
    assert vco.detto == "Basso acido, VCO" and finestra.area.GetLineText(1).startswith("A1 Basso acido, VCO In 0/2 Out 0/1")
    # Esc lascia il nome com'è; lo stesso nome non fa un passo nella cronologia.
    risposte.append(None)
    _premi(finestra, wx.WXK_F2)
    assert NomeFinto.ultimo.titolo == "Rinomina Basso acido, VCO" and NomeFinto.ultimo.valore == "Basso acido"
    risposte.append("Basso acido")
    assert _premi(finestra, wx.WXK_F2) == "Il nome resta Basso acido, VCO"
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: VCO ora si chiama Basso acido")
    assert vco.proprio == ""
    assert _premi(finestra, ord("Y"), ctrl=True).startswith("Ripetuto: VCO ora si chiama Basso acido")
    assert vco.proprio == "Basso acido"
    # Il duplicato tiene il nome; il nome del modulo, anche in minuscolo, lo toglie.
    assert _premi(finestra, ord("D"), ctrl=True).startswith("Basso acido, VCO duplicato in B1")
    copia = finestra.griglia.oggetto(1, 0)
    assert copia.detto == "Basso acido, VCO"
    risposte.append("vco")
    assert _premi(finestra, wx.WXK_F2) == "Basso acido, VCO si chiama di nuovo VCO"
    assert copia.proprio == "" and vco.proprio == "Basso acido"
    risposte.append("")
    assert _premi(finestra, wx.WXK_F2) == "Il nome resta VCO"
    _premi(finestra, wx.WXK_SPACE)
    assert _premi(finestra, wx.WXK_F2) == "Prima posa VCO"
    assert suonati.count("azione_impossibile") == 2
    assert "F2: un nome tuo per l'oggetto della casa" in f.testo_dei_comandi()


class VivoCheIncolla(VivoFinto):
    """Come dal_vivo: Rack incolla lo stato sul modulo, e l'oggetto ricorda quello che cambia."""

    def incolla(self, oggetto, modulo, richiamo, ricorda=True):
        self.chiamate.append("incolla")
        self.incollato = modulo
        prima = {"params": [{"id": 2, "value": oggetto.valori.get(2, 0.0)}], "data": {}}
        dopo = {"params": [{"id": 2, "value": next(p["value"] for p in modulo["params"] if p["id"] == 2)}], "data": {}}
        if ricorda:
            menu_modulo.ricorda(oggetto, prima, dopo)
        richiamo({"prima": prima, "modulo": dopo}, None)


def test_incolla_le_impostazioni(finestra, monkeypatch, suonati):
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    finestra.griglia.metti(2, 0, g.Oggetto("Fundamental", "VCF", "VCF"))
    originale, altro = finestra.griglia.oggetto(0, 0), finestra.griglia.oggetto(1, 0)
    originale.valori[2] = 0.25
    originale.opzioni["canali"] = 4
    originale.salvato = {"id": 7, "plugin": "Fundamental", "model": "VCO", "params": [{"id": 0, "value": 0.5}],
                         "data": {"modo": 1, "midi": {"driver": 1}}, "bypass": True}
    _premi(finestra, wx.WXK_HOME)
    _premi(finestra, ord("C"), ctrl=True)
    suonati.clear()
    # Senza Rack: l'oggetto prende valori e voci di menu della copia, ma non le porte.
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("V"), ctrl=True) == "Impostazioni di VCO incollate in B1"
    assert altro.valori == {0: 0.5, 2: 0.25} and altro.opzioni == {"modo": 1, "canali": 4} and not altro.spento
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: Impostazioni di VCO incollate in B1")
    assert altro.valori == {} and altro.opzioni == {}
    # Su un oggetto di un altro tipo avvisa e non fa niente.
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("V"), ctrl=True) == "In C1 c'è VCF: le impostazioni di VCO si incollano solo su un oggetto VCO"
    assert finestra.griglia.oggetto(2, 0).valori == {}
    # Con Rack lo fa Rack, e annullare rimette il valore di prima.
    finestra.vivo = VivoCheIncolla()
    altro.id = 5
    altro.valori[2] = 0.75
    _premi(finestra, wx.WXK_LEFT)
    assert _premi(finestra, ord("V"), ctrl=True) == "Impostazioni di VCO incollate in B1"
    assert finestra.vivo.chiamate == ["incolla"] and altro.valori == {2: 0.25}
    assert "id" not in finestra.vivo.incollato and "midi" not in finestra.vivo.incollato["data"]
    _premi(finestra, ord("Z"), ctrl=True)
    assert altro.valori == {2: 0.75} and finestra.vivo.chiamate == ["incolla", "incolla"]
    assert finestra.vivo.incollato == {"params": [{"id": 2, "value": 0.75}], "data": {}}
    assert suonati == ["impostazioni_incollate", "azione_annullata", "azione_impossibile", "impostazioni_incollate", "azione_annullata"]
    assert "Ctrl+V su un oggetto dello stesso tipo" in f.testo_dei_comandi()


def test_selezione_e_comandi_sul_gruppo(finestra, monkeypatch, suonati):
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    griglia = finestra.griglia
    vco, vcf, vca = (g.Oggetto("Fundamental", m, m, ingressi=[{"indice": 0}, {"indice": 1}], uscite=[{"indice": 0}]) for m in ("VCO", "VCF", "VCA"))
    for colonna, oggetto in enumerate((vco, vcf, vca)):
        griglia.metti(colonna, 0, oggetto)
    griglia.collega(vco, 0, vcf, 0)
    finestra.disegna()
    finestra.di_la_selezione()
    assert finestra.ultimo_annuncio == "Nessun oggetto selezionato"
    assert _premi(finestra, wx.WXK_SPACE, ctrl=True) == "VCO selezionato. 1 oggetto selezionato"
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, wx.WXK_SPACE, ctrl=True) == "VCF selezionato. 2 oggetti selezionati"
    assert _cursore(finestra) == "B1 " and finestra.area.GetLineText(1).split("  ")[1].endswith("selezionato")
    finestra.di_la_selezione()
    assert finestra.ultimo_annuncio == "2 oggetti selezionati: VCO in A1, VCF in B1"
    assert "2 selezionati." in finestra.GetStatusBar().GetStatusText()
    # Col cursore su un oggetto non selezionato, il comando vale solo per lui.
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("E"), ctrl=True) == "VCA spento"
    _premi(finestra, wx.WXK_LEFT)
    assert _premi(finestra, ord("E"), ctrl=True) == "Spenti 2 oggetti" and vco.spento and vcf.spento
    assert _premi(finestra, ord("E"), ctrl=True) == "Riaccesi 2 oggetti" and not vco.spento and vca.spento
    assert _premi(finestra, ord("U"), ctrl=True) == "Staccato 1 cavo da 2 oggetti" and griglia.cavi == []
    assert _premi(finestra, ord("U"), ctrl=True) == "I 2 oggetti selezionati non hanno cavi"
    _premi(finestra, ord("Z"), ctrl=True)
    assert len(griglia.cavi) == 1
    # Copiare e incollare il gruppo: la disposizione, il cavo interno, e le copie sono la selezione.
    assert _premi(finestra, ord("C"), ctrl=True) == "Copiati 2 oggetti selezionati"
    _premi(finestra, wx.WXK_UP)
    _premi(finestra, wx.WXK_HOME)
    assert _premi(finestra, ord("V"), ctrl=True) == "Incollati 2 oggetti a partire da A2, con 1 cavo"
    copie = [griglia.oggetto(0, 1), griglia.oggetto(1, 1)]
    assert [o.modello for o in copie] == ["VCO", "VCF"] and griglia.selezione() == copie
    assert [(c.da, c.a) for c in griglia.cavi if c.a is copie[1]] == [(copie[0], copie[1])]
    # Ctrl+D posa le copie a destra del gruppo, e il cursore va sulla copia del suo oggetto;
    # Ctrl+Shift+D porta anche i cavi che entrano da fuori.
    assert _premi(finestra, ord("D"), ctrl=True) == "Duplicati 2 oggetti a partire da C2, con 1 cavo. Griglia allargata a 4 per 2"
    assert (finestra.colonna, finestra.riga) == (2, 1) and griglia.oggetto(3, 1).modello == "VCF"
    griglia.collega(vca, 0, griglia.oggetto(2, 1), 1)
    assert _premi(finestra, ord("D"), ctrl=True, shift=True) == "Duplicati 2 oggetti a partire da E2, con 2 cavi. Griglia allargata a 6 per 2"
    assert [c.da for c in griglia.cavi_nell_ingresso(griglia.oggetto(4, 1), 1)] == [vca]
    assert _premi(finestra, ord("D"), ctrl=True, shift=True).startswith("Duplicati 2 oggetti a partire da G2, con 2 cavi")
    _premi(finestra, wx.WXK_HOME)
    _premi(finestra, ord("A"), ctrl=True, shift=True)
    _premi(finestra, wx.WXK_SPACE, ctrl=True)
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, wx.WXK_SPACE, ctrl=True)
    assert "a partire da C2, con 1 cavo, nessun cavo in entrata. Spinti 6 oggetti" in _premi(finestra, ord("D"), ctrl=True, shift=True)
    # Canc toglie tutta la selezione, in un passo solo di Ctrl+Z.
    quanti = griglia.quanti()
    assert _premi(finestra, wx.WXK_DELETE) == "Tolti 2 oggetti selezionati" and griglia.quanti() == quanti - 2
    _premi(finestra, ord("Z"), ctrl=True)
    assert griglia.quanti() == quanti
    # Inizializzare e dare valori casuali vogliono Rack, e Ctrl+Z li toglie tutti insieme.
    _premi(finestra, wx.WXK_DOWN)
    _premi(finestra, wx.WXK_HOME)
    _premi(finestra, ord("A"), ctrl=True, shift=True)
    _premi(finestra, wx.WXK_SPACE, ctrl=True)
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, wx.WXK_SPACE, ctrl=True)
    assert _premi(finestra, ord("T"), ctrl=True, shift=True) == "Si inizializza solo con Rack in funzione"
    finestra.vivo = VivoCheInizializza()
    vco.id, vcf.id = 1, 2
    vco.valori[0] = 0.5
    assert _premi(finestra, ord("T"), ctrl=True, shift=True) == "Inizializzati 2 oggetti"
    assert finestra.vivo.chiamate == ["inizializza", "inizializza"] and vco.valori[0] == 0.0 and vcf.valori[0] == 0.0
    assert _premi(finestra, ord("T"), ctrl=True, alt=True) == "Valori casuali a 2 oggetti"
    _premi(finestra, ord("Z"), ctrl=True)
    _premi(finestra, ord("Z"), ctrl=True)
    # Il finto Rack dice che prima il parametro del VCF valeva 0.25: Ctrl+Z lo rimette.
    assert vco.valori == {0: 0.5} and vcf.valori == {0: 0.25}
    # Ctrl+A e Ctrl+Shift+A.
    quanti = griglia.quanti()
    assert _premi(finestra, ord("A"), ctrl=True) == f"Selezionati {quanti} oggetti, tutti quelli della griglia"
    assert _premi(finestra, ord("A"), ctrl=True, shift=True) == f"Deselezionati {quanti} oggetti"
    assert _premi(finestra, ord("A"), ctrl=True, shift=True) == "Nessun oggetto era selezionato"
    assert "selezionat" not in finestra.GetStatusBar().GetStatusText()
    assert "Ctrl+Spazio: seleziona l'oggetto" in f.testo_dei_comandi()


def test_cavi_che_ci_sono(finestra, monkeypatch, suonati):
    finestra.vivo = VivoFinto()
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    griglia = finestra.griglia
    vco_a, vco_b, vco_c = (griglia.oggetto(x, 0) for x in range(3))
    rosso, _altri = griglia.collega(vco_a, 0, vco_c, 1)
    scelte, pop_up = [], []

    def scegli(_genitore, titolo, rami, menu=None, azione=None):
        pop_up.append((titolo, rami))
        return scelte.pop(0)
    monkeypatch.setattr(f.testi_cavi, "scegli", scegli)
    # Sotto la porta, i suoi cavi con le scelte, poi Cavo nuovo in un colore.
    voci = finestra._voci_di_partenza(vco_a, "uscite")
    assert [(testo, dato) for testo, dato, _figli in voci] == [("Out Sine, 1 cavo", ("uscite", 0))]
    figli = voci[0][2]
    assert [v[0] for v in figli] == ["Verso C1 VCO, In FM, cavo nero", "Cavo nuovo in un colore..."]
    assert [v[0] for v in figli[0][2]] == ["Sposta questo capo", "Copia il cavo", "Colore...", "Vai all'altro capo", "Togli il cavo"]
    assert finestra._voci_di_partenza(vco_c, "ingressi")[1][2][0][0] == "Da A1 VCO, Out Sine, cavo nero"
    # Le voci dei colori chiedono il colore sopra l'albero; Esc torna all'albero.
    colori_scelti = ["#3695ef", None]
    monkeypatch.setattr(f.testi_cavi, "scegli_colore", lambda *_a: colori_scelti.pop(0))
    dialogo = SimpleNamespace(albero=None)
    assert finestra._azione_di_partenza(dialogo, ("colore_nuovo", "uscite", 0)) == ("nuovo", "uscite", 0, "#3695ef")
    assert finestra._azione_di_partenza(dialogo, ("colore", [rosso])) is None
    assert finestra._azione_di_partenza(dialogo, ("sposta", rosso, "uscite", 0)) == ("sposta", rosso, "uscite", 0)
    # Il capo dell'uscita di A1 va sull'uscita di B1; l'ingresso FM di C1 resta.
    _premi(finestra, wx.WXK_HOME)
    scelte.append(("sposta", rosso, "uscite", 0))
    assert _premi(finestra, wx.WXK_RETURN, ctrl=True) == ("Capo in mano: A1 VCO, Out Sine. L'altro capo resta in C1 VCO, In FM. "
                                                          "Ctrl+Shift+V o Shift+Invio sull'oggetto d'arrivo.")
    assert "Capo in mano: A1 VCO, Out Sine." in finestra.GetStatusBar().GetStatusText()
    _premi(finestra, wx.WXK_RIGHT)
    scelte.append(("uscite", 0))
    finestra.vivo.chiamate.clear()
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Spostato. Da B1 VCO, Out Sine. A C1 VCO, In FM. Cavo nero."
    assert pop_up[-1][0] == "Sposta A1 VCO, Out Sine a B1 VCO" and [t for t, _v in pop_up[-1][1]] == ["Uscite"]
    assert finestra.vivo.chiamate == ["scollega", "collega"] and finestra.cavo_in_mano is None
    spostato = griglia.cavi[0]
    assert len(griglia.cavi) == 1 and (spostato.da, spostato.a, spostato.colore) == (vco_b, vco_c, rosso.colore)
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: capo spostato")
    assert griglia.cavi == [rosso]
    # Il capo dell'ingresso: da FM a V/Oct dello stesso C1; sulla stessa porta non cambia niente.
    _premi(finestra, wx.WXK_END)
    scelte.extend([("sposta", rosso, "ingressi", 1), ("ingressi", 1)])
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Il capo è già lì. Da A1 VCO, Out Sine. A C1 VCO, In FM. Cavo nero."
    scelte.extend([("sposta", rosso, "ingressi", 1), ("ingressi", 0)])
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Spostato. Da A1 VCO, Out Sine. A C1 VCO, In V/Oct. Cavo nero."
    # Su un ingresso occupato, dalla 2.5.0, il capo si aggiunge al cavo che c'è, e SoundClay lo dice.
    giallo, _altri = griglia.collega(vco_b, 0, vco_c, 1)
    spostato, = griglia.cavi_nell_ingresso(vco_c, 0)
    scelte.extend([("sposta", spostato, "ingressi", 0), ("ingressi", 1)])
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == ("Spostato. Da A1 VCO, Out Sine. A C1 VCO, In FM. Cavo rosso. "
                                                           "Ora In FM ha 2 cavi.")
    assert len(griglia.cavi) == 2 and any(c is giallo for c in griglia.cavi)
    # Sotto l'ingresso ci sono tutti e due i cavi, e il colore di tutti.
    figli = finestra._voci_di_partenza(vco_c, "ingressi")[1][2]
    assert [v[0] for v in figli] == ["Da A1 VCO, Out Sine, cavo rosso", "Da B1 VCO, Out Sine, cavo rosso", "Cavo nuovo in un colore...",
                                     "Colore di tutti i 2 cavi..."]
    # Il capo dell'uscita, spostato sull'uscita dell'altro cavo, li farebbe uguali: già collegati.
    scelte.extend([("sposta", griglia.cavi[0], "uscite", 0), ("uscite", 0)])
    _premi(finestra, wx.WXK_HOME)
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Già collegati. Da B1 VCO, Out Sine. A C1 VCO, In FM. Cavo rosso."
    # Su un'uscita diversa l'ingresso resta lo stesso: è un capo spostato, e non si è aggiunto niente.
    scelte.extend([("sposta", griglia.cavi[0], "uscite", 0), ("uscite", 0)])
    _premi(finestra, wx.WXK_HOME)
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    # Il capo di un cavo che c'era si stacca, e suona così: la folata è dei cavi nuovi.
    assert suonati[-1] == "cavo_tolto"
    _premi(finestra, wx.WXK_END)
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Spostato. Da C1 VCO, Out Sine. A C1 VCO, In FM. Cavo rosso."
    assert suonati[-1] == "capo_spostato"
    _premi(finestra, ord("Z"), ctrl=True)
    griglia.scollega(giallo)
    griglia.ricolora()
    _premi(finestra, wx.WXK_END)
    # Copiare il cavo: dalla stessa uscita, all'ingresso scelto. Ora l'uscita manda due cavi:
    # tutti e due rossi.
    cavo = griglia.cavi[0]
    scelte.extend([("copia", cavo), ("ingressi", 0)])
    assert _premi(finestra, wx.WXK_RETURN, ctrl=True) == "Copia del cavo nero in mano. Da A1 VCO, Out Sine. Shift+Invio sull'oggetto d'arrivo."
    _premi(finestra, wx.WXK_LEFT)
    finestra.vivo.chiamate.clear()
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Copiato. Da A1 VCO, Out Sine. A B1 VCO, In V/Oct. Cavo rosso."
    assert [c.colore for c in griglia.cavi] == ["#f3374b", "#f3374b"] and finestra.vivo.chiamate == ["collega", "colora"]
    # Un cavo nuovo in un colore scelto.
    scelte.extend([("nuovo", "uscite", 0, "#3695ef"), ("ingressi", 0)])
    assert _premi(finestra, wx.WXK_RETURN, ctrl=True) == "Cavo BLU in mano. Da B1 VCO, Out Sine. Shift+Invio sull'oggetto d'arrivo."
    _premi(finestra, wx.WXK_HOME)
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Collegato. Da B1 VCO, Out Sine. A A1 VCO, In V/Oct. Cavo BLU."
    # Il colore di tutti i cavi di una porta, in un passo solo.
    cavi_di_a = [c for c in griglia.cavi if c.da is vco_a]
    scelte.append(("colora", cavi_di_a, "#3695ef"))
    assert _premi(finestra, wx.WXK_RETURN, ctrl=True) == "2 cavi, colore BLU"
    assert all(c.colore == "#3695ef" for c in cavi_di_a)
    # Andare all'altro capo, e togliere il cavo.
    verso_c = next(c for c in cavi_di_a if c.a is vco_c)
    scelte.append(("vai", verso_c, "uscite"))
    assert _premi(finestra, wx.WXK_RETURN, ctrl=True).endswith(". Altro capo: In FM")
    assert (finestra.colonna, finestra.riga) == (2, 0)
    scelte.append(("togli", verso_c))
    assert _premi(finestra, wx.WXK_RETURN, ctrl=True) == "Tolto il cavo. Da A1 VCO, Out Sine. A C1 VCO, In FM. Cavo BLU."
    # Esc lascia il capo dov'era; un cavo sparito non si sposta più.
    _premi(finestra, wx.WXK_HOME)
    cavo, = griglia.cavi_nell_ingresso(vco_a, 0)
    scelte.append(("sposta", cavo, "ingressi", 0))
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    assert _premi(finestra, wx.WXK_ESCAPE) == "Il capo resta dov'era: A1 VCO, In V/Oct."
    scelte.append(("sposta", cavo, "ingressi", 0))
    _premi(finestra, wx.WXK_RETURN, ctrl=True)
    griglia.scollega(cavo)
    assert _premi(finestra, wx.WXK_RETURN, shift=True) == "Il cavo non c'è più" and finestra.cavo_in_mano is None
    assert "Sotto una porta, in Ctrl+Invio" in f.testo_dei_comandi()
    assert "cavo_gia_presente" in suonati and "cavo_aggiunto" in suonati


def test_scelta_annidata_nel_pop_up(app_wx, senza_avvisi):
    import cavi
    risposte = [None, ("colorato", 1)]
    rami = [("Uscite", [("Saw", ("uscite", 1), [("Colore...", ("colore", 1))])])]
    dialogo = cavi.DialogoScelta(None, "Prova", rami, azione=lambda _d, dato: risposte.pop(0) if dato[0] == "colore" else dato)
    try:
        dialogo.guardia.grazia = 0
        chiusi = []
        dialogo.EndModal = chiusi.append
        porta = dialogo.albero.GetSelection()
        assert dialogo.albero.GetItemText(porta) == "Saw" and not dialogo.albero.IsExpanded(porta)
        figlio, _cookie = dialogo.albero.GetFirstChild(porta)
        assert dialogo.albero.GetItemText(figlio) == "Colore..."
        # L'azione che rinuncia lascia il dialogo aperto, e un secondo Invio subito dopo non la ripete.
        dialogo.albero.SelectItem(figlio)
        dialogo.conferma()
        dialogo.conferma()
        assert chiusi == [] and risposte == [("colorato", 1)]
        dialogo._riprendi()
        dialogo.conferma()
        assert chiusi == [wx.ID_OK] and dialogo.scelto == (("colorato", 1),)
    finally:
        dialogo.Destroy()
        wx.SafeYield(None, True)


def test_mappature_dalla_finestra(finestra, suonati):
    finestra.vivo = VivoFinto()
    vco, midi_map, secondo = g.Oggetto("Fundamental", "VCO", "VCO"), g.Oggetto("Core", "MIDI-Map", "MIDI-Map"), g.Oggetto("Core", "MIDI-Map", "MIDI-Map")
    finestra.griglia.metti(0, 0, vco)
    finestra.griglia.metti(1, 0, midi_map)
    assert finestra.mappa_controllo(midi_map, 74, vco, 2) == ("Mappato. CC 74, A1 VCO, parametro 3.", "controllo_mappato")
    assert finestra.mappa_controllo(midi_map, 21, vco, 2) == ("Mappato. CC 21, A1 VCO, parametro 3. Prima: CC 74.", "controllo_mappato")
    finestra.griglia.metti(2, 0, secondo)
    assert finestra.mappa_controllo(secondo, 5, vco, 2) == (
        "Mappato. CC 5, A1 VCO, parametro 3. Con C1 MIDI-Map. Prima: CC 21, A1 VCO, parametro 3, con B1 MIDI-Map.", "controllo_mappato")
    assert finestra.vivo.chiamate == ["mappe", "mappe", "mappe"]
    # Annullare rimette la mappatura di prima, anche in Rack.
    assert finestra.annulla() == ("Annullato: mappatura. CC 5, A1 VCO, parametro 3", "azione_annullata")
    assert finestra.griglia.mappe == [g.Mappa(midi_map, 21, vco, 2)] and finestra.vivo.chiamate[-1] == "mappe"
    mappa = finestra.griglia.mappe[0]
    assert finestra.smappa(mappa) == ("Mappatura tolta. CC 21, A1 VCO, parametro 3.", "mappatura_tolta")
    assert finestra.smappa(mappa) == ("La mappatura non c'è più", "azione_impossibile")
    fuori = g.Oggetto("Fundamental", "VCO", "VCO")
    assert finestra.mappa_controllo(midi_map, 1, fuori, 0) == ("VCO non è nella griglia", "azione_impossibile")


def test_pop_up_parte_dalla_voce_iniziale(app_wx, senza_avvisi):
    import cavi
    rami = [("Oggetti", [("A1 VCO", ("oggetto", 1), [("Frequency", ("parametro", 1, 2)), ("Fine", ("parametro", 1, 3))]),
                         ("B1 VCF", ("oggetto", 2), [("Cutoff", ("parametro", 2, 0))])])]
    dialogo = cavi.DialogoScelta(None, "Prova", rami, iniziale=("parametro", 1, 3))
    try:
        voce = dialogo.albero.GetSelection()
        assert dialogo.albero.GetItemText(voce) == "Fine"
        assert dialogo.albero.IsExpanded(dialogo.albero.GetItemParent(voce))
    finally:
        dialogo.Destroy()
        wx.SafeYield(None, True)


def test_mappature_di_stoermelder_dalla_finestra(finestra):
    """Dalla 1.16.0: µMAP si nomina sempre, le impostazioni si annotano, un modulo intero si mappa."""
    finestra.vivo = VivoFinto()
    parametri = [{"indice": i, "nome": nome} for i, nome in enumerate(("Mode", "Sync", "Frequency", "Fine"))]
    finestra.cache = {"plugin": {"Fundamental": {"modelli": {"VCO": {"nome": "VCO", "parametri": parametri}}}}}
    vco = g.Oggetto("Fundamental", "VCO", "VCO")
    cat, cv_map = g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT"), g.Oggetto("Stoermelder-P1", "CVMap", "CV-MAP")
    micro = g.Oggetto("Stoermelder-P1", "CVMapMicro", "µMAP")
    finestra.griglia.metti(0, 0, vco)
    finestra.griglia.metti(1, 0, micro)
    assert finestra.mappa_controllo(micro, None, vco, 2) == ("Mappato. A1 VCO, Frequency. Con B1 µMAP.", "controllo_mappato")
    finestra.griglia.metti(2, 0, cat)
    finestra.griglia.metti(0, 1, cv_map)
    assert finestra.mappa_modulo(cat, vco) == (
        "Mappati 3 parametri di A1 VCO. 1 era già mappato, e resta com'era. Impara il CC o la nota di ogni slot con Ctrl+M.",
        "modulo_mappato")
    assert [m.parametro for m in finestra.griglia.mappe_di(cat)] == [0, 1, 3]
    assert finestra.mappa_modulo(cat, vco) == ("I parametri di A1 VCO sono già tutti mappati", "azione_impossibile")
    mappa = finestra.griglia.mappe_di(cat)[0]
    nuova = f.mappature.con_impostazioni(mappa, ccMode=3)
    assert finestra.imposta_mappa(mappa, nuova, "Modo del CC: Toggle") == ("Modo del CC: Toggle", "voce_cambiata")
    assert finestra.griglia.mappe_di(cat)[0] == nuova
    assert finestra.imposta_mappa(mappa, nuova, "Modo del CC: Toggle") == ("La mappatura non c'è più", "azione_impossibile")
    assert finestra.annulla() == ("Annullato: Modo del CC: Toggle. nessun CC né nota, A1 VCO, Mode", "azione_annullata")
    assert finestra.griglia.mappe_di(cat)[0] == mappa
    # Su CV-MAP i parametri prendono i primi canali liberi; quelli che non ci stanno restano fuori.
    for indice in range(3):
        finestra.griglia.smappa(finestra.griglia.mappa_del_controllo(vco, indice))
    finestra.griglia.mappa(cv_map, None, vco, 3, canale=0)
    assert finestra.mappa_modulo(cv_map, vco) == (
        "Mappati 3 parametri di A1 VCO. 1 era già mappato, e resta com'era.", "modulo_mappato")
    assert [m.canale for m in finestra.griglia.mappe_di(cv_map)] == [0, 1, 2, 3]
    assert finestra.vivo.chiamate.count("mappe") == 5


def test_la_regola_dei_colori_e_ctrl_j(finestra, monkeypatch):
    """Dalla 1.23.0: ogni azione annotata ricolora i cavi con la regola, anche in Rack; Ctrl+J
    elenca tutti i cavi, e sotto ognuno Secondo la regola e i colori."""
    finestra.vivo = VivoFinto()
    assert _premi(finestra, ord("J"), ctrl=True) == "Nessun cavo nella griglia"
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    _premi(finestra, wx.WXK_RIGHT)
    _posa_vco(finestra, monkeypatch)
    griglia = finestra.griglia
    vco_a, vco_b, vco_c = (griglia.oggetto(x, 0) for x in range(3))
    unico, _s = griglia.collega(vco_b, 0, vco_c, 0)
    primo, _s = griglia.collega(vco_a, 0, vco_c, 1)
    prima = finestra.istantanea()
    secondo, _s = griglia.collega(vco_a, 0, vco_b, 0)
    finestra.vivo.chiamate.clear()
    finestra.annota("cavo", prima)
    assert (primo.colore, secondo.colore, unico.colore) == ("#f3374b", "#f3374b", "#000000")
    assert finestra.vivo.chiamate == ["colora"]
    # Annullare rimette il nero al primo, anche in Rack.
    finestra.vivo.chiamate.clear()
    finestra.annulla()
    assert primo.colore == "#000000" and "colora" in finestra.vivo.chiamate
    finestra.annulla(ripeti=True)
    aperti = []
    monkeypatch.setattr(f.testi_cavi, "scegli", lambda _g, titolo, rami, azione=None, **_o: aperti.append((titolo, rami, azione)))
    _premi(finestra, ord("J"), ctrl=True)
    titolo, rami, azione = aperti[-1]
    assert titolo == "Cavi della griglia" and rami[0][0] == "Cavi"
    assert [voce[0] for voce in rami[0][1]] == ["A1 VCO/Sine, rosso B1 VCO/V/Oct", "A1 VCO/Sine, rosso C1 VCO/FM",
                                                "B1 VCO/Sine, nero C1 VCO/V/Oct"]
    figli = rami[0][1][0][2]
    assert [voce[0] for voce in figli[:4]] == ["Secondo la regola: rosso, attiva", "nero", "rosso, in uso", "giallo"]
    assert len(figli) == 13
    # Nell'albero vero: Invio su BLU lo dà al cavo, che si scrive TUTTO MAIUSCOLO; l'elenco resta aperto.
    dialogo = f.testi_cavi.DialogoScelta(finestra, titolo, rami, azione=azione)
    try:
        albero = dialogo.albero
        ramo, _b = albero.GetFirstChild(albero.GetRootItem())
        cavo_voce, _b = albero.GetFirstChild(ramo)

        def figlio(numero):
            voce, biscotto = albero.GetFirstChild(cavo_voce)
            for _i in range(numero):
                voce, biscotto = albero.GetNextChild(cavo_voce, biscotto)
            return voce
        albero.SelectItem(cavo_voce)
        dialogo.conferma()
        assert albero.IsExpanded(cavo_voce) and dialogo.scelto is None
        dialogo._appena_rinunciato = False
        finestra.vivo.chiamate.clear()
        albero.SelectItem(figlio(5))
        dialogo.conferma()
        assert (secondo.colore, secondo.a_mano) == ("#3695ef", True) and finestra.ultimo_annuncio == "Cavo BLU"
        assert finestra.vivo.chiamate == ["colora"] and dialogo.scelto is None
        assert albero.GetItemText(cavo_voce) == "A1 VCO/Sine, BLU B1 VCO/V/Oct"
        assert [albero.GetItemText(figlio(n)) for n in (0, 2, 5)] == ["Secondo la regola: rosso", "rosso", "BLU, in uso"]
        assert griglia.cavi_out(vco_a)[0].colore == "#f3374b"
        # Secondo la regola lo riporta al rosso, in minuscolo.
        dialogo._appena_rinunciato = False
        albero.SelectItem(figlio(0))
        dialogo.conferma()
        assert (secondo.colore, secondo.a_mano) == ("#f3374b", False) and finestra.ultimo_annuncio == "Cavo rosso, secondo la regola"
        assert albero.GetItemText(figlio(0)) == "Secondo la regola: rosso, attiva"
    finally:
        dialogo.Destroy()
    assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato: colore secondo la regola")
    assert (secondo.colore, secondo.a_mano) == ("#3695ef", True)


def test_la_casa_scritta(finestra, monkeypatch, suonati):
    """Dalla 1.24.0: una lettera comincia una casa scritta, le lettere e le cifre che seguono si
    aggiungono, e allo scadere dell'attesa il cursore va nella casa, o suona l'errore."""
    _posa_vco(finestra, monkeypatch)
    colonne, righe = finestra.griglia.colonne, finestra.griglia.righe
    suonati.clear()
    # Una cifra da sola, o una lettera con un modificatore, non comincia niente.
    _premi(finestra, ord("3"))
    _premi(finestra, ord("B"), ctrl=True)
    assert finestra._attesa_casa is None and suonati == []

    def scrivi(testo):
        for carattere in testo:
            _premi(finestra, ord(carattere))
        assert finestra._casa_scritta == testo and finestra._attesa_casa is not None
        finestra._attesa_casa.Stop()
        finestra._cerca_la_casa_scritta()
        assert finestra._attesa_casa is None and finestra._casa_scritta == ""
    scrivi("B1")
    assert (finestra.colonna, finestra.riga) == (1, 0) and finestra.ultimo_annuncio.startswith("B1")
    assert suonati == ["casa_in_scrittura", "casa_raggiunta"]
    # Fuori dalla griglia, o un testo che non è una casa: il segnale d'errore, e il cursore resta.
    suonati.clear()
    scrivi(f"A{righe + 1}")
    scrivi("AB")
    scrivi(chr(ord("A") + colonne) + "1")
    assert (finestra.colonna, finestra.riga) == (1, 0)
    assert suonati == ["casa_in_scrittura", "casa_sbagliata"] * 3
    # Un altro tasto annulla senza suoni, e fa il suo lavoro: la freccia muove il cursore.
    suonati.clear()
    _premi(finestra, ord("A"))
    _premi(finestra, wx.WXK_LEFT)
    assert finestra._attesa_casa is None and finestra._casa_scritta == "" and (finestra.colonna, finestra.riga) == (0, 0)
    assert suonati == ["casa_in_scrittura"]
    # Anche Shift+I annulla, e dice i cavi.
    _premi(finestra, ord("C"))
    assert _premi(finestra, ord("I"), shift=True) == "Nessun cavo in entrata" and finestra._attesa_casa is None
    # Chiudendo la finestra l'attesa si ferma.
    _premi(finestra, ord("D"))
    attesa = finestra._attesa_casa
    finestra._annulla_casa_scritta()
    assert not attesa.IsRunning() and finestra._attesa_casa is None


def test_la_ricerca(finestra, monkeypatch, suonati):
    """Dalla 1.26.0, issue 11: la barra rovesciata cerca una casa, o un testo negli oggetti."""
    import ricerca
    _posa_vco(finestra, monkeypatch)
    griglia = finestra.griglia
    vco = next(o for o in griglia.case.values() if o.modello == "VCO")
    casa_vco = griglia.dove(vco)
    # I livelli, senza badare a maiuscole e accenti, con i nomi dati con F2.
    assert ricerca.cerca(griglia, finestra.cache, finestra.nomi, "OSCILL") == [(ricerca.DESCRIZIONE, casa_vco, ["nella descrizione", "etichetta Oscillator"])]
    assert ricerca.cerca(griglia, finestra.cache, finestra.nomi, "vcv") == [(ricerca.DESCRIZIONE, casa_vco, ["plugin VCV Free", "marca VCV"])]
    assert ricerca.cerca(griglia, finestra.cache, finestra.nomi, "fm") == [(ricerca.PARAMETRI, casa_vco, ["presa In FM"])]
    assert ricerca.cerca(griglia, finestra.cache, finestra.nomi, "  ") == []
    # Un secondo VCO, e il primo si chiama Sìne lead: ogni oggetto una volta, al primo livello.
    libera = next((c, r) for r in range(griglia.righe) for c in range(griglia.colonne) if griglia.oggetto(c, r) is None)
    secondo = vco.gemello()
    griglia.metti(*libera, secondo)
    vco.proprio = "Sìne lead"
    trovati = ricerca.cerca(griglia, finestra.cache, finestra.nomi, "sine")
    assert trovati == [(ricerca.NOME, casa_vco, ["nel nome dato con F2"]), (ricerca.PARAMETRI, libera, ["presa Out Sine"])]
    assert ricerca.testo_del_risultato(griglia, casa_vco, trovati[0][2]) == f"{g.coordinata(*casa_vco)} Sìne lead, VCO: nel nome dato con F2."
    scritti = []

    class Campo:
        def __init__(self, *argomenti):
            pass

        def ShowModal(self):
            return wx.ID_OK if scritti[0] is not None else wx.ID_CANCEL

        def GetValue(self):
            return scritti.pop(0)

        def Destroy(self):
            pass
    monkeypatch.setattr(wx, "TextEntryDialog", Campo)
    scelte = []
    monkeypatch.setattr(f.testi_cavi, "scegli", lambda genitore, titolo, rami: scelte.append((titolo, rami)) or rami[2][1][0][1])

    def cerca(testo):
        scritti[:] = [testo]
        finestra.colonna, finestra.riga = 0, 0
        _premi(finestra, ord("\\"))
    # Una casa: il cursore ci va.
    cerca(g.coordinata(*libera).lower())
    assert (finestra.colonna, finestra.riga) == libera and finestra.ultimo_annuncio.startswith(g.coordinata(*libera))
    # Fuori dalla griglia, o un testo che non c'è: il suono d'errore, e il cursore resta.
    suonati.clear()
    cerca("ZZ99")
    assert (finestra.colonna, finestra.riga) == (0, 0) and finestra.ultimo_annuncio == "ZZ99 è fuori dalla griglia"
    cerca("niente di simile")
    assert finestra.ultimo_annuncio == "Nessun oggetto con niente di simile" and suonati == ["azione_impossibile", "azione_impossibile"]
    # Un risultato solo: il cursore ci va, senza elenco.
    cerca("LEAD")
    assert (finestra.colonna, finestra.riga) == casa_vco and scelte == []
    # Più risultati: un ramo per livello, e la scelta porta il cursore.
    cerca("sine")
    titolo, rami = scelte[0]
    assert titolo == "Risultati per sine" and [r[0] for r in rami] == [t for _l, t in ricerca.livelli()]
    assert [len(r[1]) for r in rami] == [1, 0, 1]
    assert (finestra.colonna, finestra.riga) == libera
    # Esc nel campo non fa niente.
    scritti[:] = [None]
    finestra.colonna, finestra.riga = 0, 0
    _premi(finestra, ord("\\"))
    assert (finestra.colonna, finestra.riga) == (0, 0)
    # La barra rovesciata con Shift non cerca.
    _premi(finestra, ord("\\"), shift=True)
    assert scritti == [None]


def test_i_plugin_mancanti(finestra, monkeypatch):
    """Dalla 1.27.0, issue 9: i plugin mancanti di una patch si propongono da installare, e coi
    nomi nuovi gli oggetti mancanti prendono nome e prese."""
    import copy
    import time

    import libreria
    import rack
    catalogo = {"Libero": {"name": "Libero", "version": "2.0.0", "arches": ["win-x64"]},
                "Caro": {"name": "Caro", "version": "2.0.0", "arches": ["win-x64"], "premium": True}}
    monkeypatch.setattr(libreria, "manifesti", lambda *a, **o: catalogo)
    monkeypatch.setattr(libreria, "carica_token", lambda percorso: None)
    monkeypatch.setattr(libreria, "installati", lambda cartella: {})
    monkeypatch.setattr(rack, "versione_installata", lambda *a, **o: "2.6.6")
    domande, librerie = [], []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **o: domande.append(testo) or wx.YES)
    monkeypatch.setattr(finestra, "libreria_plugin", lambda installa=None: librerie.append(installa))
    # Senza il permesso del programma non si va in rete.
    finestra._controlla_i_mancanti(["Libero Osc"])
    assert domande == []
    finestra.controlla_i_mancanti = True
    finestra._controlla_i_mancanti(["Libero Osc", "Caro Eco"])
    fine = time.monotonic() + 5
    while not domande and time.monotonic() < fine:
        wx.SafeYield()
        time.sleep(0.01)
    assert domande[0].split("\n") == ["La patch usa moduli di plugin che non sono installati.", "Da installare: Libero.",
                                      "Non si installano da soli: Caro, a pagamento.", "Lo installo adesso?"]
    assert librerie == [["Libero"]]
    # Con un'altra griglia aperta nel frattempo la proposta non arriva.
    finestra._proponi_i_mancanti(object(), None)
    assert len(domande) == 1
    # Coi nomi nuovi, l'oggetto mancante prende nome e prese; gli altri restano com'erano.
    griglia = finestra.griglia
    libera = next((c, r) for r in range(griglia.righe) for c in range(griglia.colonne) if griglia.oggetto(c, r) is None)
    oggetto = g.Oggetto("Libero", "Osc", "Osc")
    griglia.metti(*libera, oggetto)
    nuova = copy.deepcopy(finestra.cache)
    nuova["plugin"]["Libero"] = {"versione": "2.0.0", "nome": "Libero", "marca": "", "modelli": {"Osc": {
        "nome": "Oscillatore", "descrizione": "", "etichette": [], "nascosto": False, "parametri": [],
        "ingressi": [{"indice": 0, "nome": "Pitch"}], "uscite": [{"indice": 0, "nome": "Out"}]}}}
    finestra._nomi_aggiornati((nuova, {"descritti": [], "tolti": []}), None)
    assert (oggetto.nome, oggetto.ingressi, oggetto.uscite) == ("Oscillatore", [{"indice": 0, "nome": "Pitch"}], [{"indice": 0, "nome": "Out"}])
    assert domande[-1].endswith(" 1 oggetto della griglia ora ha le sue prese.")
    finestra._nomi_aggiornati((nuova, {"descritti": [], "tolti": []}), None)
    assert domande[-1].endswith("tolti 0.")

def test_i_moduli_passati_a_soundclay_keyboard_si_dicono(finestra):
    """Dalla 2.4.0: aprendo un preset si dicono dopo il preset aperto, all'avvio con Rack pronto."""
    passati = [((0, 0), "MIDI to CV"), ((1, 1), "Tasti, MIDI-CAT")]
    detto = "Passati a SoundClay, perché il loro apparecchio MIDI qui non c'è: A1 MIDI to CV, B2 Tasti, MIDI-CAT"
    finestra.evento_rack("tastiere_passate", passati)
    assert finestra.ultimo_annuncio == detto
    finestra.evento_rack("avviato", {"rack": "VCV", "moduli": 2, "tastiera": None, "scheda": None, "passati": passati})
    assert finestra.ultimo_annuncio == "Rack pronto, 2 oggetti ricreati. " + detto


def test_salvando_l_oggetto_tiene_i_file_di_rack(finestra, monkeypatch, tmp_path):
    """Dalla 2.6.0: i file del modulo com'erano al salvataggio restano nell'oggetto, col suo stato, per
    quando Rack riparte o si salva senza di lui."""
    _posa_vco(finestra, monkeypatch)
    oggetto = finestra.griglia.oggetto(0, 0)
    monkeypatch.setattr(finestra, "scrivi_preset", lambda *_a, **_k: {oggetto: {"id": 9}})
    finestra._esportata("Prova", ({}, {"file": {oggetto: {"a.wav": b"1"}}}), None, cartella=str(tmp_path))
    assert oggetto.file == {"a.wav": b"1"} and oggetto.salvato == {"id": 9}


class SintesiCheSegna(SintesiFinta):
    def dici(self, testo, *_argomenti, dove="entrambi", interrompi=False, **_opzioni):
        self.detti.append((testo, dove, interrompi))


def _detto(finestra):
    """Quello che la voce dice davvero, col ritardo fatto scadere subito."""
    finestra.sintesi.detti.clear()
    finestra._annuncio.Stop()
    finestra._annuncio.Notify()
    return finestra.sintesi.detti


def test_notes_si_legge_passandoci_sopra(finestra, monkeypatch):
    """Dalla 2.13.0, issue 16: arrivando su un Notes la voce dice nota e l'inizio del testo, com'è
    scritto; spostandosi prima, il testo non parte."""
    finestra.sintesi = SintesiCheSegna()
    nota = g.Oggetto("Core", "Notes", "Notes", salvato={"id": 5, "plugin": "Core", "model": "Notes", "data": {"text": "La nota C4\nsuona da sola"}})
    finestra.griglia.metti(1, 0, nota)
    finestra.disegna()
    riga = finestra.area.GetLineText(1)
    _premi(finestra, wx.WXK_RIGHT)
    assert finestra.ultimo_annuncio == "B1, nota: La nota C4 suona da sola"
    # Due pezzi, solo alla voce: il primo interrompe NVDA, il secondo segue; C4 qui non è una casa.
    assert _detto(finestra) == [("Bravo 1, nota:", "sintesi", True), ("La nota C4 suona da sola", "sintesi", False)]
    assert finestra.area.GetLineText(1) == riga and "B1 Notes In 0/0 Out 0/0" in riga
    # Con un altro movimento prima che la voce parta, si dice solo la casa nuova.
    _premi(finestra, wx.WXK_LEFT)
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, wx.WXK_RIGHT)
    assert [testo for testo, _dove, _interrompi in _detto(finestra)] == ["Charlie 1: vuota"]
    # Gli altri modi di arrivarci, e il bordo.
    finestra._vai_e_di(1, 0)
    assert finestra.ultimo_annuncio == "B1, nota: La nota C4 suona da sola"
    _premi(finestra, wx.WXK_DOWN)
    assert finestra.ultimo_annuncio == "Bordo. B1, nota: La nota C4 suona da sola"
    # Quello che si ha in mano si dice in fondo.
    finestra.sollevato = g.Oggetto("Fundamental", "VCO", "VCO")
    finestra._vai_e_di(1, 0)
    assert finestra.ultimo_annuncio == "B1, nota: La nota C4 suona da sola In mano: VCO"
    nota.opzioni["text"] = ""
    finestra._vai_e_di(1, 0)
    assert finestra.ultimo_annuncio == "B1, nota vuota. In mano: VCO"
    finestra.sollevato = None


def test_notes_dopo_il_fronte_e_dopo_ctrl_z(finestra):
    """Il testo cambiato nel Fronte si sente subito sulla casa, e Ctrl+Z rimette quello di prima."""
    import menu_modulo
    import storia
    nota = g.Oggetto("Core", "Notes", "Notes", salvato={"id": 5, "plugin": "Core", "model": "Notes", "data": {"text": "Prima"}})
    finestra.griglia.metti(0, 0, nota)
    finestra.disegna()
    prima = finestra.istantanea()
    # Come dal_vivo e il Fronte dopo Ctrl+Invio: l'oggetto ricorda la chiave cambiata, poi si annota.
    moduli = {"data": {"text": "Prima"}, "params": []}, {"data": {"text": "Dopo"}, "params": []}
    menu_modulo.ricorda(nota, *moduli)
    storia.completa_dal_modulo(prima.stato(nota), nota, moduli[0])
    finestra.annota("Testo di Notes", prima)
    finestra._vai_e_di(0, 0)
    assert finestra.ultimo_annuncio == "A1, nota: Dopo"
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.ultimo_annuncio == "Annullato: Testo di Notes. A1, nota: Prima"
    _premi(finestra, ord("Y"), ctrl=True)
    assert finestra.ultimo_annuncio == "Ripetuto: Testo di Notes. A1, nota: Dopo"


AVVIATO = {"rack": "VCV", "moduli": 0, "tastiera": None, "scheda": None, "passati": []}


@pytest.fixture
def finestra_al_primo_avvio(app_wx, senza_avvisi, monkeypatch):
    """SoundClay appena installato: la cache dei nomi è vuota."""
    import cache_nomi
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    finestra = f.Finestra(cache=cache_nomi.vuota(), nomi=nomi_personali.vuoti(), sintesi=SintesiFinta(), vivo=VivoFinto())
    finestra.guardia.grazia = 0
    yield finestra
    finestra.Destroy()


def test_al_primo_avvio_i_nomi_si_leggono_da_soli(finestra_al_primo_avvio, suonati):
    """Dalla 2.11.1, issue 13: con la cache vuota, appena Rack è pronto i nomi si leggono da soli, una
    volta, e lo dice la voce: senza_avvisi fa fallire la prova se si apre una finestra."""
    finestra = finestra_al_primo_avvio
    assert finestra.griglia.quanti() == 0
    finestra.evento_rack("avviato", AVVIATO)
    assert finestra.ultimo_annuncio == "Primo avvio: leggo i nomi dei moduli installati, attendi qualche secondo"
    assert finestra.vivo.chiamate == ["pausa"] and suonati == ["nomi_in_aggiornamento"]
    # Intanto la libreria dei moduli lo dice, invece di mandare al menu Plugin.
    _premi(finestra, wx.WXK_RETURN)
    assert finestra.ultimo_annuncio == "Sto leggendo i nomi dei moduli: riprova fra qualche secondo"
    finestra.evento_rack("lavoro", ((CACHE_CON_CORE, {"descritti": ["Core", "Fundamental"], "tolti": []}), None))
    moduli = sum(len(p["modelli"]) for p in CACHE_CON_CORE["plugin"].values())
    assert finestra.ultimo_annuncio == f"Nomi letti: {len(CACHE_CON_CORE['plugin'])} plugin, {moduli} moduli."
    # La griglia nuova riceve l'Audio 2 che senza i nomi non aveva potuto prendere, anche in Rack.
    assert finestra.griglia.oggetto(2, 0).modello == "AudioInterface2" and finestra.vivo.chiamate == ["pausa", "aggiungi"]
    assert finestra._griglia_intatta() and "C1 Audio 2" in finestra.area.GetValue()
    # Rack riparte: si dice dopo i nomi, senza rileggerli.
    finestra.evento_rack("avviato", AVVIATO)
    assert finestra.ultimo_annuncio == "Rack pronto" and finestra.vivo.chiamate == ["pausa", "aggiungi"]


def test_nomi_non_letti_al_primo_avvio(finestra_al_primo_avvio, monkeypatch):
    """Se la lettura non riesce lo si dice con la strada per riprovare, e non si riprova da soli a ogni
    ripartenza di Rack."""
    finestra, avvisi = finestra_al_primo_avvio, []
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **o: avvisi.append(testo) or wx.OK)
    finestra.evento_rack("avviato", AVVIATO)
    finestra.evento_rack("lavoro", (None, RuntimeError("prova")))
    assert avvisi == ["Nomi non aggiornati: prova\nPuoi riprovare con Aggiorna i nomi dei moduli, nel menu Plugin."]
    finestra.evento_rack("avviato", AVVIATO)
    assert finestra.ultimo_annuncio == "Rack pronto" and finestra.vivo.chiamate == ["pausa"]


def test_una_patch_aperta_senza_i_nomi(finestra_al_primo_avvio, monkeypatch):
    """Dalla 2.11.1, issue 13: senza i nomi non si dice che mancano i moduli e non si propongono plugin.
    Quelli che mancano davvero si cercano dopo aver letto i nomi, e solo quelli."""
    import os
    finestra, cercati = finestra_al_primo_avvio, []
    monkeypatch.setattr(finestra, "_controlla_i_mancanti", lambda mancanti: cercati.append(list(mancanti)))
    esempi = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")
    assert finestra.apri_file(os.path.join(esempi, "02 Sequenza che suona da sola.vcv"))
    assert finestra.ultimo_annuncio.endswith("I nomi dei moduli non sono ancora stati letti.") and "non installati" not in finestra.ultimo_annuncio
    assert cercati == []
    finestra.evento_rack("avviato", AVVIATO)
    finestra.evento_rack("lavoro", ((CACHE_CON_CORE, {"descritti": ["Core", "Fundamental"], "tolti": []}), None))
    # La cache della prova conosce VCO e Audio 2: gli altri quattro mancano davvero.
    assert cercati == [["Fundamental SEQ3", "Fundamental VCF", "Fundamental ADSR", "Fundamental VCA-1"]]
    assert "Moduli non installati: Fundamental SEQ3, " in finestra.ultimo_annuncio
    assert finestra.griglia.quanti() == 6
    # Aprendo a nomi letti, tutto come prima.
    assert finestra.apri_file(os.path.join(esempi, "01 Primo suono.vcv"))
    assert finestra.ultimo_annuncio == "Aperto 01 Primo suono. Griglia 3 per 2, 2 oggetti, 2 cavi." and len(cercati) == 1


def test_la_sorgente_app_nella_libreria(app_wx, senza_avvisi, monkeypatch):
    """Dalla 2.14.0, issue 15: in cima alla libreria, dopo Tastiera SoundClay, c'è la Sorgente app; se la
    cache viene da una versione di prima, i moduli di SoundClay si rileggono da soli."""
    import copy
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    finestra = f.Finestra(cache=copy.deepcopy(CACHE_CON_CORE), nomi=nomi_personali.vuoti(), sintesi=SintesiFinta(), vivo=VivoFinto())
    try:
        prima = [m["nome"] for m in finestra.moduli_della_libreria()]
        assert prima[0] == "Tastiera SoundClay" and "Sorgente app" not in prima and "Bridge" not in prima
        # Una cache di prima della 2.23.0 si rilegge tutta, e ci vuole di più; poi solo i moduli di SoundClay.
        for completa, atteso in ((False, "SoundClay è aggiornato: rileggo i nomi dei moduli, può volerci mezzo minuto"),
                                 (True, "SoundClay è aggiornato: leggo i nomi dei suoi moduli, attendi qualche secondo")):
            for plugin in finestra.cache["plugin"].values() if completa else ():
                for modello in plugin["modelli"].values():
                    modello["da_guardare"] = False
            finestra._nomi_in_lettura, finestra._nomi_da_soli = None, False
            finestra.vivo.chiamate.clear()
            finestra.evento_rack("avviato", {**AVVIATO, "ponte": "2.22.0"})
            assert finestra.ultimo_annuncio == atteso and finestra.vivo.chiamate == ["pausa"]
        nuova = copy.deepcopy(CACHE_CON_CORE)
        nuova["plugin"]["SoundClay"] = {"versione": "2.22.0", "nome": "SoundClay", "marca": "SoundClay", "modelli": {"SorgenteApp": {
            "nome": "Sorgente app", "descrizione": "", "etichette": ["External"], "nascosto": False, "parametri": [], "ingressi": [],
            "uscite": [{"indice": 0, "nome": "Sinistra"}, {"indice": 1, "nome": "Destra"}]}}}
        oggetti = finestra.griglia.quanti()
        finestra.evento_rack("lavoro", ((nuova, {"descritti": ["SoundClay"], "tolti": []}), None))
        assert finestra.griglia.quanti() == oggetti
        assert [m["nome"] for m in finestra.moduli_della_libreria()] == ["Tastiera SoundClay", "Sorgente app", *prima[1:]]
        finestra.evento_rack("avviato", {**AVVIATO, "ponte": "2.22.0"})
        assert finestra.ultimo_annuncio == "Rack pronto" and finestra.vivo.chiamate == ["pausa"]
    finally:
        finestra.Destroy()


def test_la_lettura_dei_nomi_non_si_sovrappone(finestra_al_primo_avvio, monkeypatch, suonati):
    """Dalla 2.11.1: niente avvisi che mandano al menu mentre Rack parte, niente letture doppie, e niente
    lettura se intanto la libreria dei plugin ha fermato Rack."""
    finestra = finestra_al_primo_avvio
    finestra.vivo.stato_rack = "in avvio"
    _premi(finestra, wx.WXK_RETURN)
    assert finestra.ultimo_annuncio == "I nomi dei moduli si leggono appena Rack è pronto: riprova fra qualche secondo"
    # La notizia arriva quando la libreria ha già fermato Rack: la lettura aspetta la prossima.
    finestra.vivo.stato_rack = "fermo"
    finestra.evento_rack("avviato", {**AVVIATO, "passati": [((0, 0), "MIDI to CV")]})
    assert finestra.vivo.chiamate == [] and "A1 MIDI to CV" in finestra.ultimo_annuncio
    finestra.vivo.stato_rack = "in funzione"
    # I moduli passati alla tastiera si dicono una volta sola: se parte la lettura, alla fine.
    finestra.evento_rack("avviato", {**AVVIATO, "passati": [((1, 0), "MIDI-CAT")]})
    assert finestra.vivo.chiamate == ["pausa"] and "MIDI-CAT" not in finestra.ultimo_annuncio
    finestra.aggiorna_nomi_dal_menu()
    assert finestra.ultimo_annuncio == "Sto già leggendo i nomi dei moduli" and finestra.vivo.chiamate == ["pausa"]
    finestra.evento_rack("lavoro", ((CACHE_CON_CORE, {"descritti": [], "tolti": []}), None))
    finestra.evento_rack("avviato", AVVIATO)
    assert finestra.ultimo_annuncio == "Rack pronto. Passati a SoundClay, perché il loro apparecchio MIDI qui non c'è: B1 MIDI-CAT"
    finestra.evento_rack("avviato", AVVIATO)
    assert finestra.ultimo_annuncio == "Rack pronto"
    finestra.aggiorna_nomi_dal_menu()
    assert finestra.vivo.chiamate == ["pausa", "aggiungi", "pausa"]


def test_dopo_i_nomi_la_cronologia_resta_giusta(finestra_al_primo_avvio):
    """Dalla 2.11.1: l'Audio 2 arrivato coi nomi è un passo suo, e gli oggetti tolti o copiati prima
    ricevono anche loro le prese."""
    finestra = finestra_al_primo_avvio
    vco = g.Oggetto("Fundamental", "VCO", "VCO")
    finestra.griglia.metti(0, 0, vco)
    finestra.disegna()
    _premi(finestra, ord("C"), ctrl=True)
    _premi(finestra, wx.WXK_DELETE)
    finestra.evento_rack("avviato", AVVIATO)
    finestra.evento_rack("lavoro", ((CACHE_CON_CORE, {"descritti": [], "tolti": []}), None))
    assert finestra.griglia.oggetto(2, 0).modello == "AudioInterface2" and "ora ha le sue prese" not in finestra.ultimo_annuncio
    assert len(vco.ingressi) == 2 and len(finestra.copiato.ingressi) == 2
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.ultimo_annuncio.startswith("Annullato: Audio 2 posato in C1") and finestra.griglia.quanti() == 0
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.griglia.oggetto(0, 0) is vco and "A1 VCO In 0/2 Out 0/1" in finestra.area.GetValue()


def test_la_sessione_vuota_riceve_l_audio(finestra, monkeypatch, tmp_path):
    """Dalla 2.11.1: chiudendo il primo avvio prima dei nomi si salvava una griglia vuota, che al secondo
    avvio prendeva il posto di quella nuova con l'Audio 2."""
    import json

    import preset
    lavorazione = tmp_path / preset.IN_LAVORAZIONE
    lavorazione.mkdir()
    (lavorazione / "Senza nome.json").write_text('{"modules": [], "cables": []}', encoding="utf-8")
    finestra.cartella_preset, finestra.file_sessione = str(tmp_path), str(tmp_path / "sessione.json")
    (tmp_path / "sessione.json").write_text(json.dumps({"preset": "Senza nome", "senza_nome": True}), encoding="utf-8")
    monkeypatch.setattr(finestra, "cache", CACHE_CON_CORE)
    finestra.riprendi_sessione()
    assert finestra.preset is None and [o.modello for o in finestra.griglia.case.values()] == ["AudioInterface2"]


def test_la_sorgente_app_prima_dei_nomi_di_soundclay(finestra, monkeypatch):
    """Dalla 2.14.0: appena aggiornato, la cache è piena ma senza i moduli di SoundClay. La Sorgente app non
    è un modulo mancante; il Recorder, che manca davvero, si propone."""
    import copy
    import os
    cercati = []
    monkeypatch.setattr(finestra, "cache", copy.deepcopy(CACHE_CON_CORE))
    del finestra.cache["plugin"]["SoundClay"]
    monkeypatch.setattr(finestra, "_controlla_i_mancanti", cercati.append)
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assert finestra.apri_file(os.path.join(radice, "examples", "15 Regia di un podcast.vcv"))
    assert "I nomi dei moduli di SoundClay non sono ancora stati letti." in finestra.ultimo_annuncio
    assert "SorgenteApp" not in finestra.ultimo_annuncio and "VCV-Recorder Recorder" in cercati[0]
    assert "SoundClay SorgenteApp" not in cercati[0]


def test_la_finestra_dell_oggetto_ritrova_rack(finestra_al_primo_avvio):
    """Dalla 2.11.1: a Rack pronto la finestra principale avvisa quella dell'oggetto, ma non se Rack sta
    per fermarsi di nuovo a leggere i nomi."""
    finestra, tornato = finestra_al_primo_avvio, []
    figlia = wx.Dialog(finestra)
    figlia.rack_e_tornato = lambda: tornato.append(1)
    finestra.evento_rack("avviato", AVVIATO)
    assert tornato == []
    finestra.evento_rack("lavoro", ((CACHE_CON_CORE, {"descritti": [], "tolti": []}), None))
    finestra.evento_rack("avviato", AVVIATO)
    assert tornato == [1]


def _tre_in_fila(finestra):
    """LFO, VCO e VCF nelle case A1, B1 e C1, col LFO nel FM del VCO e il VCO nel VCF: (lfo, vco, vcf)."""
    porte = {"ingressi": [{"indice": 0, "nome": "V/Oct"}, {"indice": 1, "nome": "#2"}], "uscite": [{"indice": 0, "nome": "Sine"}]}
    tre = [g.Oggetto("Fundamental", m, m, **porte) for m in ("LFO", "VCO", "VCF")]
    for colonna, oggetto in enumerate(tre):
        finestra.griglia.metti(colonna, 0, oggetto)
    finestra.griglia.collega(tre[0], 0, tre[1], 1)
    finestra.griglia.collega(tre[1], 0, tre[2], 0)
    finestra.griglia.ricolora()
    finestra.disegna()
    return tre


def test_copia_coi_cavi(finestra, suonati):
    """Dalla 2.15.0, issue 18: Ctrl+Shift+C ricorda i cavi in entrata, e Ctrl+V li ricollega."""
    lfo, vco, _vcf = _tre_in_fila(finestra)
    finestra.vivo = VivoFinto()
    griglia = finestra.griglia
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("C"), ctrl=True, shift=True) == "VCO copiato da B1, con 1 cavo in entrata"
    assert _premi(finestra, wx.WXK_F4) is not None
    finestra.di_che_cosa_ho_in_mano()
    assert finestra.ultimo_annuncio == "Copiato: VCO, con 1 cavo in entrata."
    _premi(finestra, wx.WXK_UP)
    finestra.vivo.chiamate.clear()
    # L'uscita del LFO manda ora due cavi: rossi tutti e due, e il vecchio si ricolora anche in Rack.
    assert _premi(finestra, ord("V"), ctrl=True) == "VCO incollato in B2, con 1 cavo"
    copia = griglia.oggetto(1, 1)
    assert [(c.da, c.uscita, c.ingresso, c.colore) for c in griglia.cavi_in(copia)] == [(lfo, 0, 1, "#f3374b")] and not griglia.cavi_out(copia)
    assert griglia.cavi_in(vco)[0].colore == "#f3374b" and finestra.vivo.chiamate == ["aggiungi", "collega", "colora"]
    # Un passo solo, e si incolla ancora; senza il LFO il cavo si salta, e la voce lo dice.
    _premi(finestra, ord("Z"), ctrl=True)
    assert griglia.oggetto(1, 1) is None and len(griglia.cavi) == 2 and griglia.cavi_in(vco)[0].colore == colori.per_numero(1)
    _premi(finestra, wx.WXK_HOME, ctrl=True)
    _premi(finestra, wx.WXK_DELETE)
    assert _premi(finestra, ord("V"), ctrl=True) == "VCO incollato in A1. 1 cavo saltato: qui manca l'oggetto da cui partiva"
    # La copia semplice, dopo, è senza cavi.
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, ord("C"), ctrl=True)
    assert finestra.testo_in_mano() == "Copiato: VCO, senza cavi."


def test_copia_coi_cavi_di_un_gruppo_e_di_un_cavo_su_se_stesso(finestra):
    lfo, vco, vcf = _tre_in_fila(finestra)
    griglia = finestra.griglia
    griglia.collega(vco, 0, vco, 0, colore="#3695ef", a_mano=True)
    for oggetto in (vco, vcf):
        griglia.seleziona(oggetto)
    _premi(finestra, wx.WXK_RIGHT)
    # Fra i due oggetti i cavi li tiene il gruppo; da fuori entra solo quello del LFO.
    assert _premi(finestra, ord("C"), ctrl=True, shift=True) == "Copiati 2 oggetti selezionati, con 1 cavo in entrata"
    _premi(finestra, wx.WXK_UP)
    assert _premi(finestra, ord("V"), ctrl=True) == "Incollati 2 oggetti a partire da B2, con 3 cavi"
    copia = griglia.oggetto(1, 1)
    assert {(c.da is lfo, c.da is copia, c.ingresso) for c in griglia.cavi_in(copia)} == {(True, False, 1), (False, True, 0)}
    # Da solo, il cavo su sé stesso parte dalla copia, col suo colore scelto a mano.
    griglia.selezionati.clear()
    _premi(finestra, wx.WXK_DOWN)
    assert _premi(finestra, ord("C"), ctrl=True, shift=True) == "VCO copiato da B1, con 2 cavi in entrata"
    _premi(finestra, wx.WXK_UP)
    _premi(finestra, wx.WXK_LEFT)
    assert _premi(finestra, ord("V"), ctrl=True) == "VCO incollato in A2, con 2 cavi"
    copia = griglia.oggetto(0, 1)
    suo = next(c for c in griglia.cavi_in(copia) if c.da is copia)
    assert (suo.ingresso, suo.colore, suo.a_mano) == (0, "#3695ef", True)


def test_taglia_e_incolla_un_oggetto(finestra, suonati):
    """Dalla 2.15.0, issue 18: Ctrl+X non cambia niente fino a Ctrl+V, che sposta lo stesso oggetto."""
    lfo, vco, vcf = _tre_in_fila(finestra)
    finestra.vivo = VivoFinto()
    griglia = finestra.griglia
    cavi = list(griglia.cavi)
    _premi(finestra, wx.WXK_UP)
    assert _premi(finestra, ord("X"), ctrl=True) == "Casa vuota, niente da tagliare"
    _premi(finestra, wx.WXK_DOWN)
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("X"), ctrl=True) == "Tagliato: VCO, che resta in B1. Ctrl+V sulla casa d'arrivo."
    assert griglia.oggetto(1, 0) is vco and griglia.cavi == cavi and finestra.cronologia.indietro == []
    assert "Tagliato: VCO, che resta in B1." in finestra.GetStatusBar().GetStatusText()
    assert finestra.testo_in_mano() == "Tagliato: VCO, che resta in B1."
    # Sulla sua casa, o con Esc, ci si ripensa.
    assert _premi(finestra, ord("V"), ctrl=True) == "VCO resta in B1" and finestra.tagliati is None
    assert _premi(finestra, ord("V"), ctrl=True).startswith("Niente da incollare")
    _premi(finestra, ord("X"), ctrl=True)
    assert _premi(finestra, wx.WXK_ESCAPE) == "VCO resta in B1" and finestra.testo_in_mano() == "Niente in mano"
    # Su una casa vuota: lo stesso oggetto, coi suoi cavi; in Rack si sposta e basta.
    _premi(finestra, ord("X"), ctrl=True)
    _premi(finestra, wx.WXK_UP)
    finestra.vivo.chiamate.clear()
    assert _premi(finestra, ord("V"), ctrl=True) == "VCO spostato in B2, con 2 cavi"
    assert griglia.oggetto(1, 1) is vco and griglia.oggetto(1, 0) is None and griglia.cavi == cavi
    assert finestra.vivo.chiamate == ["disponi"] and finestra.tagliati is None and finestra.copiato is None
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.griglia.oggetto(1, 0) is vco and finestra.griglia.oggetto(1, 1) is None
    # Su una casa occupata spinge nella direzione dell'ultima freccia, come Spazio.
    _premi(finestra, wx.WXK_HOME, ctrl=True)
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, ord("X"), ctrl=True)
    _premi(finestra, wx.WXK_LEFT)
    assert _premi(finestra, ord("V"), ctrl=True).startswith("VCO spostato in ")
    assert finestra.griglia.quanti() == 3 and {finestra.griglia.dove(o)[1] for o in (lfo, vco, vcf)} == {0}
    assert suonati[-1] == "oggetto_posato"


def test_taglia_un_oggetto_che_sparisce_e_in_mano(finestra):
    lfo, vco, vcf = _tre_in_fila(finestra)
    _premi(finestra, wx.WXK_SPACE)
    assert _premi(finestra, ord("X"), ctrl=True) == "Prima posa LFO"
    _premi(finestra, wx.WXK_ESCAPE)
    _premi(finestra, ord("X"), ctrl=True)
    _premi(finestra, wx.WXK_DELETE)
    assert finestra.testo_in_mano() == "Tagliato 1 oggetto che non c'è più."
    # Annullata la cancellazione, il taglio vale ancora.
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.testo_in_mano() == "Tagliato: LFO, che resta in A1."
    _premi(finestra, wx.WXK_DELETE)
    _premi(finestra, wx.WXK_UP)
    assert _premi(finestra, ord("V"), ctrl=True) == "L'oggetto tagliato non c'è più" and finestra.griglia.dove(lfo) is None
    assert finestra.tagliati is None
    # Più d'uno, e poi tolti tutti: la voce parla al plurale.
    for tasto, atteso in ((wx.WXK_ESCAPE, "Gli oggetti tagliati non ci sono più"), (None, "Gli oggetti tagliati non ci sono più")):
        finestra.griglia.selezionati.clear()
        for oggetto in (vco, vcf):
            finestra.griglia.seleziona(oggetto)
        finestra.colonna, finestra.riga = finestra.griglia.dove(vco)
        _premi(finestra, ord("X"), ctrl=True)
        _premi(finestra, wx.WXK_DELETE)
        assert finestra.testo_in_mano() == "Tagliati 2 oggetti che non ci sono più."
        assert (_premi(finestra, tasto) if tasto else _premi(finestra, ord("V"), ctrl=True)) == atteso
        _premi(finestra, ord("Z"), ctrl=True)


def test_taglia_e_incolla_un_gruppo(finestra):
    lfo, vco, vcf = _tre_in_fila(finestra)
    griglia = finestra.griglia
    cavi = list(griglia.cavi)
    griglia.seleziona(vco)
    griglia.seleziona(vcf)
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("X"), ctrl=True) == "Tagliati 2 oggetti, che restano al loro posto. Ctrl+V sulla casa d'arrivo."
    _premi(finestra, wx.WXK_HOME)
    # Sopra il LFO, che va a destra; i cavi, anche quello da fuori, restano.
    assert _premi(finestra, ord("V"), ctrl=True).startswith("Spostati 2 oggetti a partire da A1, con 2 cavi")
    assert (griglia.dove(vco), griglia.dove(vcf), griglia.dove(lfo)) == ((0, 0), (1, 0), (2, 0)) and griglia.cavi == cavi
    assert griglia.selezione() == [vco, vcf]
    _premi(finestra, ord("Z"), ctrl=True)
    assert [finestra.griglia.dove(o) for o in (lfo, vco, vcf)] == [(0, 0), (1, 0), (2, 0)]


def test_taglia_in_un_preset_e_incolla_in_un_altro(finestra):
    _lfo, vco, _vcf = _tre_in_fila(finestra)
    vco.valori[2] = 0.25
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, ord("X"), ctrl=True)
    # Resta al suo posto, e quindi si può ancora cambiare: di là arriva com'è adesso.
    vco.valori[2], vco.proprio = 0.75, "Basso"
    nuova = g.Griglia(3, 2)
    occupante = g.Oggetto("Fundamental", "VCO", "VCO", valori={2: 0.9})
    nuova.metti(0, 0, occupante)
    finestra._metti_griglia(nuova, "Nuovo preset", None)
    assert finestra.tagliati is None and "Tagliato" not in finestra.GetStatusBar().GetStatusText()
    assert finestra.testo_in_mano() == "Tagliato in un altro preset: Basso, VCO, senza cavi."
    # Su una casa occupata, anche da un oggetto uguale, spinge: è un taglio, e non le impostazioni.
    assert _premi(finestra, ord("V"), ctrl=True) == "Basso, VCO incollato in A1. Spinto 1 oggetto. 2 cavi sono rimasti nell'altro preset"
    arrivato = nuova.oggetto(0, 0)
    assert arrivato is not vco and arrivato.valori == {2: 0.75} and nuova.cavi == [] and nuova.dove(occupante) == (1, 0)
    assert occupante.valori == {2: 0.9}
    # Una volta sola: poi è una copia come le altre.
    assert finestra.testo_in_mano() == "Copiato: Basso, VCO, senza cavi."
    _premi(finestra, wx.WXK_RIGHT)
    assert _premi(finestra, ord("V"), ctrl=True) == "Impostazioni di Basso, VCO incollate in B1"


def test_taglia_e_incolla_un_cavo(finestra, monkeypatch, suonati):
    """Dalla 2.15.0, issue 18: Ctrl+Shift+X elenca i cavi del solo oggetto, Ctrl+Shift+V posa il capo."""
    lfo, vco, vcf = _tre_in_fila(finestra)
    griglia = finestra.griglia
    dal_lfo, dal_vco = griglia.cavi
    scelte, pop_up = [], []

    def scegli(_genitore, titolo, rami, menu=None, azione=None):
        pop_up.append((titolo, rami))
        return scelte.pop(0)
    monkeypatch.setattr(f.testi_cavi, "scegli", scegli)
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, wx.WXK_UP)
    assert _premi(finestra, ord("X"), ctrl=True, shift=True) == "Casa vuota"
    _premi(finestra, wx.WXK_DOWN)
    scelte.append((dal_lfo, "ingressi", 1))
    assert _premi(finestra, ord("X"), ctrl=True, shift=True) == ("Capo in mano: B1 VCO, In FM. L'altro capo resta in A1 LFO, Out Sine. "
                                                                 "Ctrl+Shift+V o Shift+Invio sull'oggetto d'arrivo.")
    titolo, rami = pop_up[-1]
    assert titolo == "Taglia un cavo di B1 VCO" and [(t, [v[1] for v in voci]) for t, voci in rami] == [
        ("In entrata", [(dal_lfo, "ingressi", 1)]), ("In uscita", [(dal_vco, "uscite", 0)])]
    # Il cavo resta collegato; Esc nell'elenco, dopo, lascia in mano quello che c'era.
    assert griglia.cavi == [dal_lfo, dal_vco]
    scelte.append(None)
    _premi(finestra, ord("X"), ctrl=True, shift=True)
    assert finestra.testo_in_mano() == "Capo in mano: B1 VCO, In FM. L'altro capo resta in A1 LFO, Out Sine."
    # Sul VCF tutte le entrate, anche quella occupata: il cavo si aggiunge, e i colori si rifanno.
    _premi(finestra, wx.WXK_RIGHT)
    scelte.append(("ingressi", 0))
    assert _premi(finestra, ord("V"), ctrl=True, shift=True) == ("Spostato. Da A1 LFO, Out Sine. A C1 VCF, In V/Oct. Cavo rosso. "
                                                                 "Ora In V/Oct ha 2 cavi.")
    assert pop_up[-1][1][0][0] == "Ingressi" and len(pop_up[-1][1][0][1]) == 2
    assert {(c.da, c.a, c.colore) for c in griglia.cavi} == {(lfo, vcf, "#f3374b"), (vco, vcf, "#f3374b")}
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.griglia.cavi_in(vco) and len(finestra.griglia.cavi) == 2
    assert _premi(finestra, ord("V"), ctrl=True, shift=True) == "Nessun cavo in mano: prendilo con Ctrl+Invio, o taglialo con Ctrl+Shift+X"
    # Un cavo nuovo si incolla lo stesso, e Ctrl+Canc non toglie più niente.
    quanti = len(finestra.griglia.cavi)
    _premi(finestra, wx.WXK_DELETE, ctrl=True)
    assert len(finestra.griglia.cavi) == quanti and finestra.griglia.quanti() == 3
    _premi(finestra, ord("U"), ctrl=True)
    assert _premi(finestra, ord("X"), ctrl=True, shift=True) == "VCF non ha cavi"


def test_che_cosa_ho_in_mano_e_la_fila_dei_monitor(finestra):
    _lfo, vco, _vcf = _tre_in_fila(finestra)
    assert finestra.testo_in_mano() == "Niente in mano"
    _premi(finestra, ord("C"), ctrl=True)
    finestra.cavo_in_mano = f.Mano(vco, "uscite", 0)
    _premi(finestra, wx.WXK_SPACE)
    assert finestra.testo_in_mano() == "In mano: LFO, sollevato da A1. Cavo in mano. Da B1 VCO, Out Sine. Copiato: LFO, senza cavi."
    _premi(finestra, wx.WXK_ESCAPE)
    voci = [voce.GetItemLabel() for menu, _titolo in finestra.GetMenuBar().GetMenus() for voce in menu.GetMenuItems()]
    tasti = [voce.split("\t")[1] for voce in voci if "\t" in voce]
    assert [tasto for tasto in ("F3", "F4", "F5", "F6", "F7") if tasti.count(tasto) == 1] == ["F3", "F4", "F5", "F6", "F7"]
    assert "Ctrl+R" not in tasti and "Ctrl+T" not in tasti and len(tasti) == len(set(tasti))
    comandi = f.testo_dei_comandi()
    for vecchio in ("Ctrl+R:", "Ctrl+T:", "Ctrl+Canc", "Ctrl+Shift+Spazio"):
        assert vecchio not in comandi
    for nuovo in ("Ctrl+Shift+C", "Ctrl+X", "Ctrl+Shift+X", "Ctrl+Shift+V", "Shift+Canc", "F4", "F5", "F6", "F7"):
        assert nuovo in comandi


def test_taglia_e_incolla_un_cavo_nella_finestra_dell_oggetto(finestra, monkeypatch, suonati):
    """Dalla 2.15.0, issue 18: nel Retro il capo si prende e si posa sotto il cursore, sul Fronte da un
    elenco; la mano è una sola, quella della griglia."""
    import finestra_oggetto as fo
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    lfo, vco, vcf = _tre_in_fila(finestra)
    griglia = finestra.griglia
    scelte, pop_up = [], []

    def scegli(_genitore, titolo, rami, menu=None, azione=None):
        pop_up.append((titolo, rami))
        return scelte.pop(0)
    monkeypatch.setattr(f.testi_cavi, "scegli", scegli)
    aperte = []

    def apri(oggetto, casa):
        nuova = fo.FinestraOggetto(None, oggetto, casa, {"parametri": [], "ingressi": oggetto.ingressi, "uscite": oggetto.uscite}, finestra.nomi,
                                   griglia=griglia, scollega=finestra.scollega, istantanea=finestra.istantanea, annota=finestra.annota,
                                   principale=finestra)
        nuova.guardia.grazia = 0
        aperte.append(nuova)
        return nuova

    def premi(quale, codice, **modificatori):
        evento = _tasto(codice, **modificatori)
        evento.SetEventObject(quale.albero if quale.schede.GetSelection() == 1 else quale.lista)
        quale._gancio(evento)
        return quale.ultimo_annuncio

    def presa(quale, ramo, posto, cavo=None):
        albero = quale.albero

        def figli(voce):
            trovati, (figlio, cookie) = [], albero.GetFirstChild(voce)
            while figlio.IsOk():
                trovati.append(figlio)
                figlio, cookie = albero.GetNextChild(voce, cookie)
            return trovati
        voce = figli(figli(albero.GetRootItem())[ramo])[posto]
        albero.SelectItem(voce if cavo is None else figli(voce)[cavo])

    retro = apri(vcf, "C1")
    retro.schede.SetSelection(1)
    # Una presa senza cavi, poi quella col cavo del VCO: niente elenco.
    presa(retro, 0, 1)
    assert premi(retro, ord("X"), ctrl=True, shift=True) == "Nessun cavo su questa presa"
    assert premi(retro, ord("V"), ctrl=True, shift=True).startswith("Nessun cavo in mano")
    presa(retro, 0, 0)
    assert premi(retro, ord("X"), ctrl=True, shift=True) == ("Capo in mano: C1 VCF, In V/Oct. L'altro capo resta in B1 VCO, Out Sine. "
                                                             "Ctrl+Shift+V sulla presa d'arrivo, qui o in un altro oggetto.")
    assert pop_up == [] and len(griglia.cavi) == 2
    # Su un'uscita no; sulla presa FM sì, e il fuoco ci resta.
    presa(retro, 1, 0)
    assert premi(retro, ord("V"), ctrl=True, shift=True) == "Il cavo in mano va su un ingresso, e questa è un'uscita"
    presa(retro, 0, 1)
    assert premi(retro, ord("V"), ctrl=True, shift=True) == "Spostato. Da B1 VCO, Out Sine. A C1 VCF, In Ingresso 2. Cavo nero."
    assert retro.albero.GetItemText(retro.albero.GetSelection()) == "Ingresso 2, collegata"
    # Dal cavo sotto il cursore, chiudendo, al Retro di un altro oggetto, su una presa che ha già un cavo.
    presa(retro, 0, 1, cavo=0)
    premi(retro, ord("X"), ctrl=True, shift=True)
    altro = apri(vco, "B1")
    altro.schede.SetSelection(1)
    presa(altro, 0, 1, cavo=0)
    assert premi(altro, ord("V"), ctrl=True, shift=True) == ("Spostato. Da B1 VCO, Out Sine. A B1 VCO, In FM. Cavo rosso. "
                                                             "Ora In FM ha 2 cavi.")
    assert len(griglia.cavi_in(vco)) == 2 and not griglia.cavi_in(vcf) and pop_up == []
    # Con due cavi sulla presa si sceglie, e solo fra quelli.
    presa(altro, 0, 1)
    scelte.append(None)
    premi(altro, ord("X"), ctrl=True, shift=True)
    assert [len(voci) for _t, voci in pop_up[-1][1]] == [2, 0] and finestra.cavo_in_mano is None
    # Sul Fronte dall'elenco, per tagliare e per incollare.
    fronte = apri(lfo, "A1")
    scelte.extend([(griglia.cavi_out(lfo)[0], "uscite", 0), ("uscite", 0)])
    assert premi(fronte, ord("X"), ctrl=True, shift=True).startswith("Capo in mano: A1 LFO, Out Sine.")
    fronte = apri(vcf, "C1")
    assert premi(fronte, ord("V"), ctrl=True, shift=True).startswith("Spostato. Da C1 VCF, Out Sine. A B1 VCO, In FM.")
    assert pop_up[-1][0] == "Sposta A1 LFO, Out Sine a C1 VCF"
    # I monitor: F4 dice la mano, F5 la griglia, F7 il Display; Esc non lascia il capo.
    detti = []
    monkeypatch.setattr(finestra, "di_che_cosa_ho_in_mano", lambda: detti.append("F4"))
    monkeypatch.setattr(finestra, "riepilogo", lambda: detti.append("F5"))
    monkeypatch.setattr(finestra, "chiedi_stato_rack", lambda: detti.append("F6"))
    monkeypatch.setattr(fronte, "di_il_carico", lambda: detti.append("F3"))
    monkeypatch.setattr(fronte, "di_il_display", lambda: detti.append("F7"))
    monkeypatch.setattr(fronte, "di_i_segnali", lambda canali=False: detti.append("Shift+F8" if canali else "F8"))
    monkeypatch.setattr(finestra, "valori_dell_oggetto", lambda oggetto, _parla: detti.append("F10" if oggetto is vcf else "?"))
    monkeypatch.setattr(finestra, "di_gli_apparecchi_in_uso", lambda: detti.append("F11"))
    monkeypatch.setattr(finestra, "ripeti_l_annuncio", lambda: detti.append("F12"))
    for tasto in fo.MONITOR:
        premi(fronte, tasto)
    premi(fronte, wx.WXK_F8, shift=True)
    # F9 qui dice il Display come F7.
    assert detti == ["F3", "F4", "F5", "F6", "F7", "F8", "F7", "F10", "F11", "F12", "Shift+F8"]
    for nuova in reversed(aperte):
        nuova.Destroy()
    wx.SafeYield(None, True)


def test_i_suoni_di_f9(finestra, monkeypatch, suonati):
    """Issue 24: F9 comincia col bip della casa scritta, e finisce con le due note, insieme alla voce."""
    _posa_vco(finestra, monkeypatch)
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    vivo, arrivi = VivoFinto(), []
    vivo.letture = lambda _oggetto, richiamo, osserva=True: arrivi.append(richiamo)
    # Senza Rack non c'è niente da aspettare.
    suonati.clear()
    finestra.di_il_display()
    assert suonati == ["azione_impossibile"] and arrivi == []
    finestra.vivo = vivo
    finestra.griglia.oggetto(finestra.colonna, finestra.riga).id = 7
    suonati.clear()
    finestra.di_il_display()
    assert suonati == ["casa_in_scrittura"]
    arrivi.pop()({"testi": ["120"], "led": []}, None)
    assert suonati == ["casa_in_scrittura", "casa_raggiunta"] and finestra.ultimo_annuncio.endswith("120.")
    # Se non si legge, l'errore di sempre.
    suonati.clear()
    finestra.di_il_display()
    arrivi.pop()(None, "Rack è caduto")
    assert suonati == ["casa_in_scrittura", "azione_impossibile"]
    # Il cursore se n'è andato: si tace.
    suonati.clear()
    finestra.di_il_display()
    _premi(finestra, wx.WXK_RIGHT)
    arrivi.pop()({"testi": ["120"], "led": []}, None)
    assert suonati == ["casa_in_scrittura"]


def test_un_gruppo_tagliato_in_un_altro_preset(finestra):
    """Di là arrivano gli oggetti tagliati che ci sono ancora, coi cavi fra loro."""
    lfo, vco, vcf = _tre_in_fila(finestra)
    for oggetto in (vco, vcf):
        finestra.griglia.seleziona(oggetto)
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, ord("C"), ctrl=True)
    assert finestra.testo_in_mano() == "Copiati 2 oggetti, con 1 cavo fra loro."
    _premi(finestra, ord("C"), ctrl=True, shift=True)
    assert finestra.testo_in_mano() == "Copiati 2 oggetti, con 1 cavo fra loro, con 1 cavo in entrata."
    di_prima = finestra.griglia
    _premi(finestra, ord("X"), ctrl=True)
    finestra._metti_griglia(g.Griglia(3, 2), "Nuovo preset", None)
    assert finestra.testo_in_mano() == "Tagliati in un altro preset 2 oggetti, con 1 cavo fra loro."
    assert _premi(finestra, ord("V"), ctrl=True) == "Incollati 2 oggetti a partire da A1, con 1 cavo. 1 cavo è rimasto nell'altro preset"
    # Tolto uno dei due prima di cambiare, ne passa uno solo; tolti tutti e due, niente.
    for tolti, atteso in (((vco,), "Tagliato in un altro preset: VCF, senza cavi."), ((vcf, lfo), "Niente in mano")):
        finestra._metti_griglia(di_prima, "Di prima", None)
        finestra.griglia.selezionati.clear()
        restano = [o for o in (vco, vcf) if finestra.griglia.dove(o) is not None]
        for oggetto in restano:
            finestra.griglia.seleziona(oggetto)
        finestra.colonna, finestra.riga = finestra.griglia.dove(restano[0])
        _premi(finestra, ord("X"), ctrl=True)
        for oggetto in tolti:
            finestra.griglia.togli(*finestra.griglia.dove(oggetto))
        finestra._metti_griglia(g.Griglia(3, 2), "Nuovo preset", None)
        assert finestra.testo_in_mano() == atteso


def test_incollare_un_taglio_che_allarga_la_griglia(finestra):
    """Una fila attaccata al bordo: spingendo a sinistra, o in giù, la griglia si allarga, e le case degli
    oggetti sembrano le stesse. Un passo c'è stato, e si annulla: lo ha trovato la revisione della 2.15.0."""
    lfo, vco = (g.Oggetto("Fundamental", m, m) for m in ("LFO", "VCO"))
    finestra.vivo = VivoFinto()
    for colonna, riga, torna, misura in ((1, 0, wx.WXK_LEFT, (4, 2)), (0, 1, wx.WXK_DOWN, (3, 3))):
        griglia = g.Griglia(3, 2)
        griglia.metti(0, 0, lfo)
        griglia.metti(colonna, riga, vco)
        finestra._metti_griglia(griglia, "Prova", None)
        finestra.colonna, finestra.riga = colonna, riga
        finestra.metti_cursore()
        _premi(finestra, ord("X"), ctrl=True)
        _premi(finestra, torna)
        finestra.vivo.chiamate.clear()
        detto = _premi(finestra, ord("V"), ctrl=True)
        assert detto.startswith("VCO spostato in ") and "Griglia allargata" in detto
        assert (griglia.colonne, griglia.righe) == misura and finestra.vivo.chiamate == ["disponi"]
        assert finestra.area.GetNumberOfLines() == misura[1] and griglia.dove(vco) == (finestra.colonna, finestra.riga)
        for tasto in (wx.WXK_END, wx.WXK_PAGEUP, wx.WXK_HOME):
            _premi(finestra, tasto)
        assert _premi(finestra, ord("Z"), ctrl=True).startswith("Annullato")
        assert (finestra.griglia.colonne, finestra.griglia.righe) == (3, 2)


def test_la_barra_e_la_mano_restano_vere(finestra, monkeypatch):
    """Dalla revisione della 2.15.0: una copia dopo un taglio aggiorna la barra di stato, e un cavo tolto
    lascia la mano, da qualunque comando."""
    _lfo, vco, vcf = _tre_in_fila(finestra)
    barra = finestra.GetStatusBar()
    _premi(finestra, wx.WXK_RIGHT)
    _premi(finestra, ord("X"), ctrl=True)
    _premi(finestra, wx.WXK_LEFT)
    _premi(finestra, ord("C"), ctrl=True)
    assert "Tagliato" not in barra.GetStatusText()
    scelte = []
    monkeypatch.setattr(f.testi_cavi, "scegli", lambda *_a, **_k: scelte.pop(0))
    _premi(finestra, wx.WXK_RIGHT)

    def via_con_canc():
        scelte.append(finestra.griglia.cavi_in(vco)[0])
        _premi(finestra, wx.WXK_DELETE, shift=True)

    def via_dal_gruppo():
        finestra.griglia.seleziona(vco)
        finestra.griglia.seleziona(vcf)
        _premi(finestra, ord("U"), ctrl=True)
    for togli in (via_con_canc, lambda: _premi(finestra, ord("U"), ctrl=True), via_dal_gruppo):
        scelte.append((finestra.griglia.cavi_in(vco)[0], "ingressi", 1))
        _premi(finestra, ord("X"), ctrl=True, shift=True)
        assert "Capo in mano" in barra.GetStatusText()
        togli()
        assert finestra.cavo_in_mano is None and "Capo in mano" not in barra.GetStatusText()
        _premi(finestra, ord("Z"), ctrl=True)
    # Anche Ctrl+Invio lascia il capo che c'era, qualunque scelta si faccia.
    cavo = finestra.griglia.cavi_in(vco)[0]
    for scelta in (("colora", [cavo], "#3695ef"), ("vai", cavo, "ingressi")):
        scelte.extend([(cavo, "ingressi", 1), scelta])
        _premi(finestra, ord("X"), ctrl=True, shift=True)
        _premi(finestra, wx.WXK_RETURN, ctrl=True)
        assert finestra.cavo_in_mano is None and "Capo in mano" not in barra.GetStatusText()


def _con_midi_map():
    """La cache di prova, col MIDI Map e il MIDI CC to CV di Core."""
    import copy
    cache = copy.deepcopy(CACHE)
    vuoto = {"descrizione": "", "etichette": [], "nascosto": False, "parametri": [], "ingressi": []}
    cache["plugin"]["Core"] = {"versione": "2.6.6", "nome": "Core", "marca": "VCV", "modelli": {
        "MIDI-Map": {**vuoto, "nome": "MIDI Map", "uscite": []},
        "MIDICCToCVInterface": {**vuoto, "nome": "MIDI CC to CV", "uscite": [{"indice": i, "nome": f"Cell {i + 1}"} for i in range(16)]}}}
    return cache


def test_il_mappatore_si_posa_mappando(finestra, monkeypatch):
    """Dalla 2.17.0, issue 20: mappatore e mappatura in un passo solo; con la griglia piena, una colonna in più."""
    assert finestra.mappatore_da_posare() is None
    _posa_vco(finestra, monkeypatch)
    finestra.cache = _con_midi_map()
    finestra.vivo = VivoFinto()
    vco = finestra.griglia.oggetto(0, 0)
    finestra.vivo.chiamate.clear()
    nuovo = finestra.mappatore_da_posare()
    testo, suono = finestra.mappa_controllo(nuovo, 74, vco, 2)
    assert (testo, suono) == ("Mappato. CC 74, A1 VCO, parametro 3. MIDI Map posato in B1.", "controllo_mappato")
    assert finestra.griglia.mappe == [g.Mappa(nuovo, 74, vco, 2)] and finestra.vivo.chiamate == ["aggiungi", "mappe"]
    assert (finestra.colonna, finestra.riga) == (0, 0)
    _premi(finestra, ord("Z"), ctrl=True)
    assert finestra.griglia.dove(nuovo) is None and finestra.griglia.mappe == [] and finestra.griglia.quanti() == 1
    piena = g.Griglia(1, 1)
    piena.metti(0, 0, vco)
    finestra._metti_griglia(piena, "Piena", None)
    testo, _suono = finestra.mappa_controllo(finestra.mappatore_da_posare(), 74, vco, 2)
    assert testo.endswith("MIDI Map posato in B1. Griglia allargata a 2 per 1.") and finestra.area.GetNumberOfLines() == 1


def test_elenco_delle_mappature(finestra, monkeypatch, suonati):
    """Dalla 2.17.0, issue 20: Ctrl+M nella griglia."""
    assert _premi(finestra, ord("M"), ctrl=True).startswith("Nessuna mappatura nella griglia.") and suonati[-1] == "azione_impossibile"
    finestra.cache = _con_midi_map()
    griglia = finestra.griglia
    vco = g.Oggetto("Fundamental", "VCO", "VCO", ingressi=[{"indice": 0, "nome": "V/Oct"}, {"indice": 1, "nome": "#2"}], uscite=[{"indice": 0}])
    primo, secondo, vuoto = (g.Oggetto("Core", "MIDI-Map", "MIDI Map") for _ in range(3))
    celle = g.Oggetto("Core", "MIDICCToCVInterface", "MIDI CC to CV", uscite=[{"indice": i} for i in range(16)])
    for casa, oggetto in (((0, 0), vco), ((1, 0), primo), ((2, 0), secondo), ((0, 1), vuoto), ((1, 1), celle)):
        griglia.metti(*casa, oggetto)
    griglia.mappa(primo, 74, vco, 2)
    griglia.mappa(primo, 21, vco, 3)
    griglia.mappa(secondo, 74, vco, 4)
    griglia.collega(celle, 2, vco, 1)
    finestra.disegna()
    aperti, viste, scelte = [], [], []
    monkeypatch.setattr(finestra, "informazioni_oggetto", lambda oggetto, parametro=None: aperti.append((oggetto, parametro)))

    def scegli(_genitore, titolo, rami, menu=None, azione=None):
        viste.append((titolo, rami))
        dato = scelte.pop(0)
        return azione(None, dato) if dato is not None else None
    monkeypatch.setattr(f.testi_cavi, "scegli", scegli)
    scelte.append(("mappa", griglia.mappe[1]))
    _premi(finestra, wx.WXK_END)
    _premi(finestra, ord("M"), ctrl=True)
    titolo, rami = viste[-1]
    assert titolo == "Mappature della griglia" and [(t, [v[0] for v in voci]) for t, voci in rami] == [
        ("B1 MIDI Map", ["CC 74, A1 VCO, parametro 3, muove 2 controlli", "CC 21, A1 VCO, parametro 4"]),
        ("C1 MIDI Map", ["CC 74, A1 VCO, parametro 5, muove 2 controlli"]),
        ("B2 MIDI CC to CV", ["CC 3, verso A1 VCO, In FM"])]
    # Invio porta al parametro, col cursore sull'oggetto.
    assert aperti == [(vco, 3)] and (finestra.colonna, finestra.riga) == (0, 0)
    scelte.append(("cella", celle))
    _premi(finestra, ord("M"), ctrl=True)
    assert aperti[-1] == (celle, None) and (finestra.colonna, finestra.riga) == (1, 1)
    scelte.append(None)
    _premi(finestra, ord("M"), ctrl=True)
    assert len(aperti) == 2
    # Dal menu: togliere, e la voce lo dice; una tolta non porta più da nessuna parte.
    from types import SimpleNamespace
    mappa = griglia.mappe[0]
    voce = {}
    albero = SimpleNamespace(GetSelection=lambda: 1, GetItemText=lambda _v: "CC 74, A1 VCO, parametro 3")
    albero.GetPopupMenuSelectionFromUser = lambda menu: next(v.GetId() for v in menu.GetMenuItems() if v.GetItemLabelText().startswith(voce["quale"]))
    dialogo = SimpleNamespace(albero=albero, EndModal=lambda _esito: None, scelto=None)
    voce["quale"] = "Vai a B1"
    assert finestra._menu_nelle_mappature(dialogo, ("mappa", mappa)) is None and dialogo.scelto == ((primo, None),)
    voce["quale"] = "Vai al parametro"
    assert finestra._menu_nelle_mappature(dialogo, ("mappa", mappa)) == "scegli"
    voce["quale"] = "Togli"
    monkeypatch.setattr(finestra, "_riscrivi_le_mappature", lambda _albero: None)
    assert finestra._menu_nelle_mappature(dialogo, ("mappa", mappa)) == "Tolta: CC 74, A1 VCO, parametro 3" and mappa not in griglia.mappe
    assert finestra._azione_nelle_mappature(None, ("mappa", mappa)) is None and finestra._menu_nelle_mappature(dialogo, ("mappa", mappa)) is None


def test_gli_apparecchi_per_le_mappature(finestra, monkeypatch, suonati):
    """Dalla 2.17.0, issue 20: chi arriva e chi se ne va si dice in coda, e uno si può lasciare agli altri programmi."""
    import finestra_oggetto as fo
    finestra.evento_rack("apparecchi", {"tastiere": ["microKEY"], "nuovi": ["nanoKONTROL2"], "persi": [], "occupati": []})
    assert finestra.ultimo_annuncio == "Tastiera MIDI: microKEY. Apparecchio MIDI collegato: nanoKONTROL2" and suonati[-1] == "tastiera_midi_scelta"
    finestra.evento_rack("apparecchi", {"tastiere": [], "nuovi": [], "persi": ["A", "B"], "occupati": ["C"]})
    assert finestra.ultimo_annuncio == "Apparecchi MIDI scollegati: A, B. Non sento C: forse lo usa un altro programma"
    assert suonati[-1] == "tastiera_midi_assente"
    finestra.evento_rack("apparecchi", {"persi": [], "occupati": ["C", "D"], "liberi": ["E"]})
    assert finestra.ultimo_annuncio == "Non sento C, D: forse li usa un altro programma. Adesso sento E" and suonati[-1] == "tastiera_midi_scelta"
    monkeypatch.setattr(wx, "CallAfter", lambda funzione, *argomenti: funzione(*argomenti))
    finestra.apparecchi_per_le_mappature()
    assert finestra.ultimo_annuncio.startswith("Rack non è in funzione")
    elenco, chieste, viste = [], [], []

    class Vivo(VivoFinto):
        stato_rack = "in funzione"

        def controller(self, richiamo):
            esclusi = self.__dict__.get("controller_esclusi", [])
            chieste.append(list(esclusi))
            richiamo([{**a, "stato": "escluso"} if a["stato"] != "tastiera" and a["nome"][:-2] in esclusi else dict(a) for a in elenco], None)
    finestra.vivo = Vivo()
    finestra.apparecchi_per_le_mappature()
    assert finestra.ultimo_annuncio.startswith("Nessun apparecchio MIDI collegato.")
    # La tastiera con cui si suona non si esclude da qui.
    elenco.append({"nome": "microKEY 2", "stato": "tastiera"})
    finestra.apparecchi_per_le_mappature()
    assert finestra.ultimo_annuncio == "Nessun altro apparecchio MIDI collegato, oltre alla tastiera"
    elenco.extend([{"nome": "Oxygen 49 0", "stato": "aperto"}, {"nome": "Synth 1", "stato": "occupato"}, {"nome": "nanoKONTROL2 3", "stato": "aperto"}])
    finestra.impostazioni["controller_esclusi"] = ["Lontano"]

    class Caselle:
        def __init__(self, _genitore, _titolo, voci, segnati, spiegazione=None):
            viste.append(([v[1] for v in voci], segnati, spiegazione))

        def __enter__(self):
            return self

        def __exit__(self, *_errore):
            return False

        def ShowModal(self):
            return wx.ID_OK

        def scelti(self):
            return scelti.pop(0)
    scelti = [{"nanoKONTROL2", "Synth"}, {"nanoKONTROL2", "Oxygen 49", "Synth"}]
    monkeypatch.setattr(fo, "DialogoNascosti", Caselle)
    finestra.apparecchi_per_le_mappature()
    assert viste[0][0] == ["Oxygen 49", "Synth, occupato da un altro programma", "nanoKONTROL2"]
    assert viste[0][1] == {"Oxygen 49", "Synth", "nanoKONTROL2"} and viste[0][2].startswith("Segna gli apparecchi")
    # Un nome che finisce con un numero perde solo quello della porta; l'esito dice come stanno davvero.
    assert finestra.impostazioni["controller_esclusi"] == ["Lontano", "Oxygen 49"] and chieste[-1] == ["Lontano", "Oxygen 49"]
    assert finestra.ultimo_annuncio == "Non ascolto Oxygen 49. Occupato da un altro programma: Synth"
    elenco[2]["stato"] = "aperto"
    finestra.apparecchi_per_le_mappature()
    assert finestra.impostazioni["controller_esclusi"] == ["Lontano"] and finestra.ultimo_annuncio == "Ascolto tutti gli apparecchi MIDI"
    # Un file delle impostazioni rovinato non impedisce di aprire il programma.
    for rovinato in (5, True, "abc", [{}], None):
        finestra.impostazioni["controller_esclusi"] = rovinato
        assert finestra._controller_esclusi() == []


def test_accodare_a_un_annuncio_che_aspetta(finestra, monkeypatch):
    """Dalla revisione della 2.17.0: un testo accodato mentre un altro sta per partire non viene interrotto da
    lui, ma lo segue."""
    detti = []
    monkeypatch.setattr(finestra, "_parla", lambda testo, come_scritto=False, interrompi=True: detti.append((testo, interrompi)))
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 5000)
    finestra.dici("Rack pronto")
    finestra.accoda("Non sento X")
    assert detti == [] and finestra.ultimo_annuncio == "Non sento X"
    finestra._annuncio.Stop()
    finestra._parla_di_seguito(finestra._pezzi)
    assert detti == [("Rack pronto", True), ("Non sento X", False)]
    finestra.accoda("Da solo")
    assert detti[-1] == ("Da solo", False)


def test_i_conti_dell_elenco_delle_mappature(finestra, app_wx):
    """Dalla revisione della 2.17.0: si contano i CC e le note, non gli slot vuoti, e dopo averne tolta una le
    altre righe dicono il numero giusto."""
    griglia = finestra.griglia
    vco, midi_map = g.Oggetto("Fundamental", "VCO", "VCO"), g.Oggetto("Core", "MIDI-Map", "MIDI Map")
    cat = g.Oggetto("Stoermelder-P1", "MidiCat", "MIDI-CAT")
    for colonna, oggetto in enumerate((vco, midi_map, cat)):
        griglia.metti(colonna, 0, oggetto)
    griglia.mappa(midi_map, 74, vco, 0)
    griglia.mappa(cat, 74, vco, 1, nota=60)
    griglia.mappa(cat, None, vco, 2)
    griglia.mappa(cat, None, vco, 3)
    rami = f.mappature.elenco(griglia, finestra.cache, finestra.nomi)
    assert [v[0] for _t, voci in rami for v in voci] == ["CC 74, A1 VCO, parametro 1, muove 2 controlli", "CC 74 e nota Do4, A1 VCO, parametro 2, CC 74 muove 2 controlli",
                                                         "nessun CC né nota, A1 VCO, parametro 3", "nessun CC né nota, A1 VCO, parametro 4"]
    dialogo = f.testi_cavi.DialogoScelta(finestra, "Prova", rami)
    griglia.smappa(griglia.mappe[0])
    finestra._riscrivi_le_mappature(dialogo.albero)
    ramo, _giro = dialogo.albero.GetFirstChild(dialogo.albero.GetRootItem())
    ramo = dialogo.albero.GetNextSibling(ramo)
    assert dialogo.albero.GetItemText(dialogo.albero.GetFirstChild(ramo)[0]) == "CC 74 e nota Do4, A1 VCO, parametro 2"
    dialogo.Destroy()
