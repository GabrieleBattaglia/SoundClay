"""Prove dei campi di testo del pannello: la riga del Fronte e il dialogo, dalla 1.17.0.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import wx

import campi_testo as ct

NOTE = {"indice": 0, "etichetta": "", "multiriga": True, "password": False, "testo": "Basso acido\nseconda riga\nterza\n\n"}


def test_nome_del_campo():
    assert ct.nome_campo(NOTE) == "Testo"
    assert ct.nome_campo(dict(NOTE, multiriga=False)) == "Casella di testo"
    # Il segnaposto di Rack, senza i puntini in fondo, come fa RackAccess.
    assert ct.nome_campo(dict(NOTE, etichetta="Enter name...")) == "Enter name"
    assert ct.nome_campo(dict(NOTE, etichetta=". . ")) == "Testo"


def test_riga_del_fronte():
    # Le righe vuote in fondo non contano.
    assert ct.testo_riga(NOTE) == "Testo: Basso acido, 3 righe"
    assert ct.testo_riga(dict(NOTE, testo="\n  \nsolo questa\n")) == "Testo: solo questa, 3 righe"
    assert ct.testo_riga(dict(NOTE, multiriga=False, testo="Basso")) == "Casella di testo: Basso"
    assert ct.testo_riga(dict(NOTE, testo="")) == "Testo: vuoto"
    assert ct.testo_riga(dict(NOTE, testo=" \n ")) == "Testo: vuoto"
    assert ct.testo_riga(dict(NOTE, testo="a\r\nb")) == "Testo: a, 2 righe"
    # Un campo password non dice mai il suo testo.
    assert ct.testo_riga(dict(NOTE, multiriga=False, password=True, etichetta="Chiave", testo="")) == "Chiave, password"


def test_tasti_che_confermano():
    invio, tastierino = wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER
    # Nei campi a più righe Invio va a capo, e conferma Ctrl+Invio.
    assert not ct.e_conferma(invio, False, False, False, True)
    assert ct.e_conferma(invio, True, False, False, True)
    assert ct.e_conferma(tastierino, True, False, False, True)
    # In quelli a una riga conferma anche Invio da solo.
    assert ct.e_conferma(invio, False, False, False, False)
    assert ct.e_conferma(invio, True, False, False, False)
    assert not ct.e_conferma(invio, True, True, False, True)
    assert not ct.e_conferma(invio, True, False, True, True)
    assert not ct.e_conferma(ord("A"), True, False, False, True)


def _gancio(dialogo, codice, ctrl=False, oggetto=None):
    evento = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
    evento.SetKeyCode(codice)
    evento.SetControlDown(ctrl)
    evento.SetEventObject(oggetto or dialogo.campo)
    chiusi = []
    dialogo.EndModal = chiusi.append
    dialogo._gancio(evento)
    return chiusi


def test_dialogo_a_piu_righe(app_wx):
    dialogo = ct.DialogoCampo(None, "Testo di Notes", NOTE)
    try:
        assert dialogo.GetTitle() == "Testo di Notes"
        assert dialogo.campo.IsMultiLine()
        assert dialogo.testo() == NOTE["testo"]
        # Il cursore parte dall'inizio, per leggere dalla prima riga.
        assert dialogo.campo.GetInsertionPoint() == 0
        etichette = [f.GetLabel() for f in dialogo.campo.GetParent().GetChildren() if isinstance(f, wx.StaticText)]
        assert etichette == ["Testo, Ctrl+Invio conferma:"]
        assert _gancio(dialogo, wx.WXK_RETURN, ctrl=True) == [wx.ID_OK]
        assert _gancio(dialogo, wx.WXK_RETURN) == []
        # Sui pulsanti Ctrl+Invio fa quello che fa sempre.
        assert _gancio(dialogo, wx.WXK_RETURN, ctrl=True, oggetto=dialogo.FindWindow(wx.ID_CANCEL)) == []
        dialogo.campo.SetValue("prima\nseconda")
        assert dialogo.testo() == "prima\nseconda"
    finally:
        dialogo.Destroy()


def test_dialogo_a_una_riga(app_wx):
    dialogo = ct.DialogoCampo(None, "Casella di testo di CTX", dict(NOTE, multiriga=False, testo="Basso"))
    try:
        assert not dialogo.campo.IsMultiLine()
        # Il testo è tutto selezionato: scrivendo si sostituisce.
        assert dialogo.campo.GetSelection() == (0, 5)
        assert _gancio(dialogo, wx.WXK_RETURN) == [wx.ID_OK]
        assert dialogo.FindWindow(wx.ID_OK).GetLabel() == "OK"
    finally:
        dialogo.Destroy()


def test_dialogo_di_una_password(app_wx):
    dialogo = ct.DialogoCampo(None, "Chiave", dict(NOTE, multiriga=False, password=True, etichetta="Chiave", testo="segreta"))
    try:
        assert dialogo.campo.HasFlag(wx.TE_PASSWORD)
        # Parte vuoto: il testo di una password non si legge mai.
        assert dialogo.testo() == ""
    finally:
        dialogo.Destroy()
