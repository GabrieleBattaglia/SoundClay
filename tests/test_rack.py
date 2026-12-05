"""Prove delle parti di rack.py che non lanciano Rack."""

import pytest

import rack


def test_rack_assente(tmp_path):
    with pytest.raises(rack.RackAssente):
        rack.Rack(str(tmp_path / "utente"), str(tmp_path / "Rack.exe")).avvia(str(tmp_path / "patch.vcv"))
    assert not (tmp_path / "utente").exists()


def test_versione_installata(tmp_path):
    eseguibile = tmp_path / "Rack.exe"
    assert rack.versione_installata(str(eseguibile)) == rack.VERSIONE_DI_RISERVA
    (tmp_path / "CHANGELOG.html").write_text("<h1>Changelog</h1>\n<h3>2.6.7 (2026-03-01)</h3>\n<h3>2.6.6</h3>", encoding="utf-8")
    assert rack.versione_installata(str(eseguibile)) == "2.6.7"


class ServitoreFinto:
    """Un ponte finto su 127.0.0.1: per ogni riga ricevuta risponde con risposta(richiesta), una
    riga di testo, o chiude il canale se risposta dà None."""

    def __init__(self, risposta):
        import socket
        import threading
        self.risposta = risposta
        self.ascolto = socket.socket()
        self.ascolto.bind(("127.0.0.1", 0))
        self.ascolto.listen(1)
        self.porta = self.ascolto.getsockname()[1]
        self.filo = threading.Thread(target=self._servi, daemon=True)
        self.filo.start()

    def _servi(self):
        import json
        cliente, _indirizzo = self.ascolto.accept()
        with cliente, cliente.makefile("rb") as righe:
            for riga in righe:
                testo = self.risposta(json.loads(riga))
                if testo is None:
                    return
                cliente.sendall(testo.encode("utf-8") + b"\n")

    def chiudi(self):
        self.ascolto.close()
        self.filo.join(2)


def _ponte(risposta, **opzioni):
    import time
    servitore = ServitoreFinto(risposta)
    return servitore, rack.Ponte(servitore.porta, time.monotonic() + 5, **opzioni)


def test_ponte_chiede_ed_esige():
    import json
    servitore, ponte = _ponte(lambda r: json.dumps({"ok": r["cmd"] == "ping", "n": r["n"], "errore": "sconosciuto", "eco": r.get("valore")}))
    try:
        assert ponte.chiedi("ping", valore=3) == {"ok": True, "n": 1, "errore": "sconosciuto", "eco": 3}
        assert ponte.chiedi("altro")["ok"] is False
        with pytest.raises(RuntimeError, match="altro: sconosciuto"):
            ponte.esigi("altro")
    finally:
        ponte.chiudi()
        servitore.chiudi()


def test_ponte_caduto_se_il_canale_si_chiude_o_la_risposta_non_e_la_sua():
    import json
    servitore, ponte = _ponte(lambda r: None)
    try:
        with pytest.raises(rack.PonteCaduto, match="ha chiuso il canale durante ping"):
            ponte.chiedi("ping")
    finally:
        ponte.chiudi()
        servitore.chiudi()
    servitore, ponte = _ponte(lambda r: json.dumps({"ok": True, "n": r["n"] + 7}))
    try:
        with pytest.raises(rack.PonteCaduto, match="fuori ordine"):
            ponte.chiedi("ping")
    finally:
        ponte.chiudi()
        servitore.chiudi()


def test_ponte_avvio_annullato():
    """Rilievo M2: chi chiude SoundClay mentre Rack si avvia non aspetta il ponte fino alla scadenza."""
    import time
    inizio = time.monotonic()
    with pytest.raises(rack.PonteCaduto, match="avvio annullato"):
        rack.Ponte(rack.porta_libera(), inizio + 60, annulla=lambda: True)
    assert time.monotonic() - inizio < 5
