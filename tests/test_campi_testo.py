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
        assert etichette == ["Testo, Ctrl+Invio salva e chiude:"]
        assert _gancio(dialogo, wx.WXK_RETURN, ctrl=True) == [wx.ID_OK]
        assert _gancio(dialogo, wx.WXK_RETURN) == []
        # Sui pulsanti Ctrl+Invio fa quello che fa sempre.
        assert _gancio(dialogo, wx.WXK_RETURN, ctrl=True, oggetto=dialogo.FindWindow(wx.ID_CANCEL)) == []
        dialogo.campo.SetValue("prima\nseconda")
        assert dialogo.testo() == "prima\nseconda"
    finally:
        dialogo.Destroy()


def test_esc_chiede_se_salvare(app_wx, monkeypatch):
    """Dalla 2.13.0, issue 16: in un campo a più righe Esc non butta via il testo cambiato."""
    domande, risposte = [], [wx.YES, wx.NO]
    monkeypatch.setattr(wx, "MessageBox", lambda testo, titolo, stile, genitore: domande.append((testo, titolo, stile)) or risposte.pop(0))
    dialogo = ct.DialogoCampo(None, "Testo di Notes", NOTE)
    try:
        # Col testo di partenza chiude e basta, da qualunque controllo.
        assert _gancio(dialogo, wx.WXK_ESCAPE) == [wx.ID_CANCEL] and domande == []
        assert _gancio(dialogo, wx.WXK_ESCAPE, oggetto=dialogo.FindWindow(wx.ID_OK)) == [wx.ID_CANCEL] and domande == []
        dialogo.campo.SetValue("cambiato")
        # Sì salva e chiude, No chiude senza salvare: niente Annulla nella domanda, e Sì è il predefinito.
        assert _gancio(dialogo, wx.WXK_ESCAPE) == [wx.ID_OK]
        assert domande == [("Il testo è cambiato. Salvarlo?", "Testo di Notes", wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION)]
        assert _gancio(dialogo, wx.WXK_ESCAPE) == [wx.ID_CANCEL] and len(domande) == 2
        # Rimesso com'era, non c'è niente da salvare. Alt+F4 fa come Esc.
        dialogo.campo.SetValue(NOTE["testo"])
        chiusi = []
        dialogo.EndModal = chiusi.append
        dialogo.Close()
        assert chiusi == [wx.ID_CANCEL] and len(domande) == 2
    finally:
        dialogo.Destroy()


def test_un_testo_lungo(app_wx):
    """Dalla 2.13.0, issue 16: oltre i 64 mila caratteri il testo c'è tutto, col cursore all'inizio."""
    lungo = "\n".join(f"Riga {n}, perché no" for n in range(5000))
    dialogo = ct.DialogoCampo(None, "Testo di Notes", dict(NOTE, testo=lungo))
    try:
        assert len(lungo) > 65536 and dialogo.testo() == lungo and dialogo.campo.GetInsertionPoint() == 0
    finally:
        dialogo.Destroy()


def test_dialogo_a_una_riga(app_wx, senza_avvisi):
    dialogo = ct.DialogoCampo(None, "Casella di testo di CTX", dict(NOTE, multiriga=False, testo="Basso"))
    try:
        assert not dialogo.campo.IsMultiLine()
        # Il testo è tutto selezionato: scrivendo si sostituisce.
        assert dialogo.campo.GetSelection() == (0, 5)
        assert _gancio(dialogo, wx.WXK_RETURN) == [wx.ID_OK]
        assert dialogo.FindWindow(wx.ID_OK).GetLabel() == "OK"
        # Qui Esc resta quello dei dialoghi di Windows, che preme Annulla: niente domanda.
        dialogo.campo.SetValue("Altro")
        assert _gancio(dialogo, wx.WXK_ESCAPE) == []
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
