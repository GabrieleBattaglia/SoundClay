"""Prove della finestra Impostazioni: le due velocità, i numeri sbagliati, e quello che si salva.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
"""

import pytest
import wx

import finestra as f
import finestre_impostazioni as fi
import nomi_personali
import tastiera
from file_json import leggi


@pytest.fixture
def dialogo(app_wx, monkeypatch):
    dialogo = fi.DialogoImpostazioni(None, 100, 250)
    dialogo.esiti, dialogo.avvisi = [], []
    monkeypatch.setattr(dialogo, "EndModal", dialogo.esiti.append)
    monkeypatch.setattr(wx, "MessageBox", lambda testo, *a, **k: dialogo.avvisi.append(testo))
    yield dialogo
    dialogo.Destroy()


def test_salva_i_due_valori(dialogo):
    assert (dialogo.campo_bend.scritta(), dialogo.campo_modulazione.scritta()) == (100, 250)
    dialogo.campo_bend.SetValue(200)
    dialogo.campo_modulazione.SetValue("10")
    dialogo.conferma()
    assert dialogo.esiti == [wx.ID_OK] and not dialogo.avvisi
    assert (dialogo.velocita_bend, dialogo.velocita_modulazione) == (200, 10)


@pytest.mark.parametrize("scritto", ["", "5", "1001"])
def test_un_numero_sbagliato_si_dice(dialogo, scritto):
    """Il campo di wx lo porterebbe dentro i limiti da sé: qui lo si dice, e la finestra resta."""
    dialogo.campo_modulazione.SetValue(scritto)
    dialogo.conferma()
    assert dialogo.avvisi == ["Scrivi una velocità da 10 a 1000."] and dialogo.esiti == []
    assert (dialogo.velocita_bend, dialogo.velocita_modulazione) == (100, 250)


def test_un_campo_vuoto_torna_al_numero_di_prima(dialogo):
    dialogo.campo_modulazione.SetValue("")
    dialogo.campo_modulazione._perso_il_fuoco(wx.FocusEvent(wx.wxEVT_KILL_FOCUS))
    assert dialogo.campo_modulazione.scritta() == 250


class SintesiFinta:
    def dici(self, *_a, **_k):
        pass


def test_dal_menu_al_file_alla_tastiera(app_wx, monkeypatch, tmp_path):
    monkeypatch.setattr(f, "RITARDO_ANNUNCIO", 1)
    file_impostazioni = str(tmp_path / "impostazioni.json")
    finestra = f.Finestra(cache={"plugin": {}}, nomi=nomi_personali.vuoti(), sintesi=SintesiFinta(), file_impostazioni=file_impostazioni)
    try:
        aperte = []

        def salva(dialogo):
            aperte.append((dialogo.velocita_bend, dialogo.velocita_modulazione))
            dialogo.velocita_bend, dialogo.velocita_modulazione = 150, 80
            return wx.ID_OK
        monkeypatch.setattr(fi.DialogoImpostazioni, "ShowModal", salva)
        finestra.apri_impostazioni()
        assert finestra.ultimo_annuncio == "Impostazioni salvate: pitch bend 150%, modulazione 80%"
        assert leggi(file_impostazioni)[0] == {"velocita_bend": 150, "velocita_modulazione": 80}
        # Annulla non cambia niente, e la seconda volta la finestra parte dai valori salvati.
        monkeypatch.setattr(fi.DialogoImpostazioni, "ShowModal", lambda dialogo: aperte.append((dialogo.velocita_bend, dialogo.velocita_modulazione)) or wx.ID_CANCEL)
        finestra.apri_impostazioni()
        assert aperte == [(100, 100), (150, 80)] and finestra.impostazioni["velocita_bend"] == 150
        # La tastiera virtuale le riceve.
        corse = []

        class Vivo:
            stato_rack = f.IN_FUNZIONE
            nota = messaggio = staticmethod(lambda *_a: None)
        finestra.vivo = Vivo()
        monkeypatch.setattr(tastiera.FinestraTastiera, "ShowModal", lambda dialogo: corse.append((dialogo.corsa_bend, dialogo.corsa_modulazione)))
        finestra.tastiera_virtuale()
        assert corse == [pytest.approx((tastiera.CORSA / 1.5, tastiera.CORSA / 0.8))]
    finally:
        finestra.vivo = None
        finestra.Destroy()
