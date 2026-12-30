"""Prove delle parti di rack.py che non lanciano Rack.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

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

    def __init__(self, risposta, con_chiave=False):
        import socket
        import threading
        self.risposta = risposta
        self.con_chiave = con_chiave
        self.chiave_ricevuta = None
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
                # Come il ponte vero: la prima riga è la chiave, e non ha risposta.
                if self.con_chiave and self.chiave_ricevuta is None:
                    self.chiave_ricevuta = riga.decode("ascii").strip()
                    continue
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


def test_ponte_manda_la_chiave_per_prima():
    """Rilievo M10: il canale chiede una chiave, la prima riga, che non ha risposta."""
    import json
    import time
    servitore = ServitoreFinto(lambda r: json.dumps({"ok": True, "n": r["n"]}), con_chiave=True)
    ponte = rack.Ponte(servitore.porta, time.monotonic() + 5, chiave="0123abcd")
    try:
        assert ponte.chiedi("ping") == {"ok": True, "n": 1}
        assert servitore.chiave_ricevuta == "0123abcd"
    finally:
        ponte.chiudi()
        servitore.chiudi()


def test_rack_passa_porta_e_chiave(tmp_path, monkeypatch):
    """Rack parte con la porta e una chiave casuale nell'ambiente, e il cliente manda quella."""
    eseguibile = tmp_path / "Rack.exe"
    eseguibile.write_bytes(b"")
    visti = {}

    class ProcessoFinto:
        stdin = None
        returncode = None

        def poll(self):
            return None

    def lancia(comando, **opzioni):
        visti["ambiente"] = opzioni["env"]
        return ProcessoFinto()

    def ponte(porta, scadenza, processo=None, annulla=None, chiave=None):
        visti["ponte"] = (porta, chiave)
        return "ponte"
    monkeypatch.setattr(rack, "rack_aperto", lambda: False)
    monkeypatch.setattr(rack.subprocess, "Popen", lancia)
    monkeypatch.setattr(rack, "Ponte", ponte)
    r = rack.Rack(str(tmp_path / "utente"), eseguibile=str(eseguibile))
    assert r.avvia(str(tmp_path / "patch.vcv")) == "ponte"
    r.registro.close()
    ambiente = visti["ambiente"]
    assert len(ambiente["SOUNDCLAY_CHIAVE"]) == 32
    assert visti["ponte"] == (int(ambiente["SOUNDCLAY_PORTA"]), ambiente["SOUNDCLAY_CHIAVE"])
    assert (r.porta, r.chiave) == visti["ponte"]
    # Un avvio nuovo, una chiave nuova.
    r.avvia(str(tmp_path / "patch.vcv"))
    r.registro.close()
    assert visti["ambiente"]["SOUNDCLAY_CHIAVE"] != ambiente["SOUNDCLAY_CHIAVE"]


def test_versione_minima_del_ponte(tmp_path):
    """Rilievo M12: il ponte dei sorgenti non è mai più vecchio di quello che SoundClay richiede."""
    import json
    import os
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(radice, "bridge", "plugin.json"), encoding="utf-8") as f:
        dei_sorgenti = json.load(f)["version"]
    assert not rack.ponte_vecchio(dei_sorgenti)
    assert rack.ponte_vecchio("2.22.1") and rack.ponte_vecchio("2.22.0") and rack.ponte_vecchio("2.21.0") and rack.ponte_vecchio("2.20.0") and rack.ponte_vecchio("2.19.0") and rack.ponte_vecchio("2.18.0") and rack.ponte_vecchio("2.17.0") and rack.ponte_vecchio("2.16.0") and rack.ponte_vecchio("2.15.0") and rack.ponte_vecchio("2.14.0") and rack.ponte_vecchio("2.13.0") and rack.ponte_vecchio("2.12.0") and rack.ponte_vecchio("2.11.5") and rack.ponte_vecchio("2.9") and rack.ponte_vecchio("")
    assert not rack.ponte_vecchio(rack.PONTE_MINIMO) and not rack.ponte_vecchio("3.0.0")
    (tmp_path / "plugin.json").write_text(json.dumps({"version": "2.10.0"}), encoding="utf-8")
    with pytest.raises(rack.PonteVecchio, match=r"versione 2\.10\.0"):
        rack.controlla_ponte(str(tmp_path))
    (tmp_path / "plugin.json").write_text(json.dumps({"version": rack.PONTE_MINIMO}), encoding="utf-8")
    rack.controlla_ponte(str(tmp_path))


class _ProcessoFinto:
    """Un Rack finto per chiudi: prende l'Invio sullo stdin e si chiude, oppure no."""

    def __init__(self, si_chiude=True, stdin_rotto=False):
        import io
        self.si_chiude, self.ucciso, self.attese = si_chiude, False, []
        self.stdin = io.BytesIO()
        if stdin_rotto:
            self.stdin.close()
            self.stdin = _StdinRotto()

    def wait(self, timeout=None):
        import subprocess
        self.attese.append(timeout)
        if not self.si_chiude and not self.ucciso:
            raise subprocess.TimeoutExpired("Rack.exe", timeout)
        return 0

    def kill(self):
        self.ucciso = True


class _StdinRotto:
    def write(self, dati):
        raise BrokenPipeError("Rack non legge più")


class _Chiudibile:
    def __init__(self):
        self.chiuso = False

    def chiudi(self):
        self.chiuso = True

    close = chiudi


def _rack_da_chiudere(tmp_path, processo):
    r = rack.Rack(str(tmp_path))
    r.processo, r.ponte, r.registro = processo, _Chiudibile(), _Chiudibile()
    return r, r.ponte, r.registro


def test_rack_si_chiude_con_un_invio(tmp_path):
    """Rilievo M14: Rack.chiudi manda un Invio sullo stdin, aspetta, e lascia tutto chiuso."""
    processo = _ProcessoFinto()
    scritto = processo.stdin
    r, ponte, registro = _rack_da_chiudere(tmp_path, processo)
    scritti = []
    scritto.close = lambda: scritti.append(scritto.getvalue())
    assert r.chiudi(attesa=3) is True
    assert scritti == [b"\n"] and processo.attese == [3] and not processo.ucciso
    assert ponte.chiuso and registro.chiuso
    assert (r.processo, r.ponte, r.registro) == (None, None, None)
    # Chiuderlo due volte non fa niente.
    assert r.chiudi() is True


def test_rack_che_non_si_chiude_viene_terminato(tmp_path):
    processo = _ProcessoFinto(si_chiude=False)
    r, _ponte, registro = _rack_da_chiudere(tmp_path, processo)
    assert r.chiudi(attesa=1) is False
    assert processo.ucciso and processo.attese == [1, 10]
    assert registro.chiuso and r.processo is None


def test_rack_con_lo_stdin_rotto_si_aspetta_lo_stesso(tmp_path):
    processo = _ProcessoFinto(stdin_rotto=True)
    r, _ponte, _registro = _rack_da_chiudere(tmp_path, processo)
    assert r.chiudi(attesa=2) is True
    assert processo.attese == [2]


def test_rack_in_un_blocco_with_si_chiude(tmp_path):
    processo = _ProcessoFinto()
    with rack.Rack(str(tmp_path)) as r:
        r.processo = processo
    assert r.processo is None and processo.attese == [rack.ATTESA_CHIUSURA]


def test_ponte_uguale_anche_nelle_sottocartelle(tmp_path):
    """Rilievo B1: un ponte con una sottocartella, come la res dei plugin di Rack, si riconosce
    uguale, e una differenza là dentro si vede."""
    compilato, utente = tmp_path / "compilato", tmp_path / "utente"
    (compilato / "res").mkdir(parents=True)
    (compilato / "plugin.dll").write_bytes(b"dll")
    (compilato / "res" / "pannello.svg").write_text("uno", encoding="utf-8")
    rack.installa_ponte(str(utente), str(compilato))
    installato = utente / "plugins-win-x64" / "SoundClay"
    assert rack._uguali(str(compilato), str(installato))
    (installato / "res" / "pannello.svg").write_text("due", encoding="utf-8")
    assert not rack._uguali(str(compilato), str(installato))
    rack.installa_ponte(str(utente), str(compilato))
    assert (installato / "res" / "pannello.svg").read_text(encoding="utf-8") == "uno"
    (installato / "res" / "in_piu.txt").write_text("x", encoding="utf-8")
    assert not rack._uguali(str(compilato), str(installato))


def test_rack_che_non_parte_non_lascia_file_aperti(tmp_path, monkeypatch):
    """Rilievo B1: se Windows rifiuta di lanciare Rack, il file della sua uscita si richiude."""
    eseguibile = tmp_path / "Rack.exe"
    eseguibile.write_bytes(b"")

    def rifiuta(comando, **opzioni):
        raise OSError("non è un'applicazione valida")
    monkeypatch.setattr(rack, "rack_aperto", lambda: False)
    monkeypatch.setattr(rack.subprocess, "Popen", rifiuta)
    r = rack.Rack(str(tmp_path / "utente"), eseguibile=str(eseguibile))
    with pytest.raises(OSError, match="applicazione valida"):
        r.avvia(str(tmp_path / "patch.vcv"))
    assert r.registro is None
    # Il file non è più tenuto: si può cancellare.
    (tmp_path / "utente" / "uscita_rack.txt").unlink()


def test_il_controllo_degli_aggiornamenti_e_spento(tmp_path, monkeypatch):
    """Issue 28: con quel controllo acceso, chiuso entro quattro secondi, Rack a volte non esce. Si spegne prima di
    lanciarlo, e le altre impostazioni restano."""
    import json
    eseguibile, utente, viste = tmp_path / "Rack.exe", tmp_path / "utente", []
    eseguibile.write_bytes(b"")
    file = utente / "settings.json"

    def lancia(_comando, **_opzioni):
        viste.append(json.loads(file.read_text(encoding="utf-8")))
        raise OSError("basta così")
    monkeypatch.setattr(rack, "rack_aperto", lambda: False)
    monkeypatch.setattr(rack.subprocess, "Popen", lancia)
    for prima in (None, {"autoCheckUpdates": True, "threadCount": 2}):
        if prima is not None:
            file.write_text(json.dumps(prima), encoding="utf-8")
        with pytest.raises(OSError, match="basta"):
            rack.Rack(str(utente), eseguibile=str(eseguibile)).avvia(str(tmp_path / "patch.vcv"))
    assert viste == [{"autoCheckUpdates": False}, {"autoCheckUpdates": False, "threadCount": 2}]
    # Già spento non si riscrive; guasto, o che non è un oggetto, resta com'è.
    monkeypatch.setattr(rack.file_json, "scrivi", lambda *_a: pytest.fail("non si doveva scrivere"))
    for contenuto in ('{"autoCheckUpdates": false}', "guasto", "[1]"):
        file.write_text(contenuto, encoding="utf-8")
        rack.spegni_il_controllo_degli_aggiornamenti(str(utente))
        assert file.read_text(encoding="utf-8") == contenuto

    def negato(*_a):
        raise PermissionError("negato")
    monkeypatch.setattr(rack.file_json, "scrivi", negato)
    file.unlink()
    rack.spegni_il_controllo_degli_aggiornamenti(str(utente))
    assert not file.exists()


def test_rack_aperto_e_percorso_dei_programmi(monkeypatch):
    """Rilievo B1: il mutex si cerca con le maniglie a 64 bit, e Rack sta nei Programmi di Windows."""
    assert rack.rack_aperto() in (True, False)
    import os
    programmi = os.environ.get("PROGRAMW6432") or os.environ.get("PROGRAMFILES")
    assert os.path.join(programmi, "VCV", "Rack2Free", "Rack.exe") == rack.RACK_PREDEFINITO


def test_richiesta_con_un_numero_non_finito_non_parte():
    """Rilievo B2: NaN non è JSON, e il ponte non lo leggerebbe. La richiesta non parte, l'errore
    è di quel comando solo, e il canale resta in ordine per il comando seguente."""
    import json
    viste = []

    def risposta(richiesta):
        viste.append(richiesta["cmd"])
        return json.dumps({"ok": True, "n": richiesta["n"]})
    servitore, ponte = _ponte(risposta)
    try:
        rifiuto = ponte.chiedi("param", valore=float("nan"))
        assert rifiuto["ok"] is False and rifiuto["errore"].startswith("richiesta non valida")
        assert ponte.chiedi("param", valore=float("inf"))["ok"] is False
        assert ponte.chiedi("ping") == {"ok": True, "n": 1}
        assert viste == ["ping"]
    finally:
        ponte.chiudi()
        servitore.chiudi()


def test_errore_senza_numero_e_del_comando():
    """Rilievo B2: una richiesta che il ponte non riesce a leggere torna senza il numero. È un
    errore di quel comando, non un canale fuori ordine che chiude Rack."""
    import json
    servitore, ponte = _ponte(lambda r: json.dumps({"ok": False, "errore": "richiesta non valida"} if r["cmd"] == "strano"
                                                   else {"ok": True, "n": r["n"]}))
    try:
        assert ponte.chiedi("strano") == {"ok": False, "errore": "richiesta non valida"}
        with pytest.raises(RuntimeError, match="strano: richiesta non valida"):
            ponte.esigi("strano")
        assert ponte.chiedi("ping") == {"ok": True, "n": 3}
    finally:
        ponte.chiudi()
        servitore.chiudi()
