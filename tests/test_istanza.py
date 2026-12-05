"""Prove dell'istanza unica: il mutex, col nome di prova, e l'accordo con l'installatore.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
Nate il 5 dicembre 2026 con la revisione 1."""

import os

import istanza


def test_il_mutex_si_prende_una_volta(monkeypatch):
    monkeypatch.setenv(istanza.VARIABILE_DI_PROVA, f"prova-{os.getpid()}")
    assert istanza.nome_del_mutex() == f"SoundClay-prova-{os.getpid()}"
    try:
        assert istanza.prendi()
        # Chi arriva dopo, anche nello stesso processo, lo trova già preso.
        assert not istanza.prendi()
    finally:
        istanza.lascia()
    # Lasciato, torna libero.
    try:
        assert istanza.prendi()
    finally:
        istanza.lascia()


def test_il_nome_e_quello_dell_installatore(monkeypatch):
    monkeypatch.delenv(istanza.VARIABILE_DI_PROVA, raising=False)
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(radice, "SoundClay.iss"), encoding="utf-8") as file:
        righe = file.read().splitlines()
    assert [riga for riga in righe if riga.startswith("AppMutex=")] == [f"AppMutex={istanza.nome_del_mutex()}"]


def test_il_titolo_della_finestra():
    """La seconda copia cerca la prima dal titolo: deve restare quello che la finestra si dà."""
    from version import __version__
    assert istanza.TITOLO.match(f"SoundClay {__version__}: Senza nome")
    assert not istanza.TITOLO.match("SoundClay")
    assert not istanza.TITOLO.match("SoundClay - Esplora file")
    assert istanza.finestra_della_prima() is None or isinstance(istanza.finestra_della_prima(), int)
