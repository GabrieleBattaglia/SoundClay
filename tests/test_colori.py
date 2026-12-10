"""Prove dei colori dei cavi: la tavolozza, i nomi, il giro dei cavi nuovi.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 1 del piano preso da RackAccess.
"""

import colori
import griglia as g


def test_la_tavolozza():
    assert len(colori.TAVOLOZZA) == 11
    assert colori.nomi() == ["rosso", "giallo", "verde", "blu", "viola", "arancione", "azzurro", "rosa", "bianco", "grigio", "marrone"]
    # I primi cinque sono i colori di fabbrica di Rack, nel suo ordine.
    assert [e for e, _n in colori.TAVOLOZZA[:5]] == ["#f3374b", "#ffb437", "#00b56e", "#3695ef", "#8b4ade"]
    assert len({e for e, _n in colori.TAVOLOZZA}) == 11


def test_i_nomi():
    assert colori.nome("#f3374b") == "rosso"
    assert colori.nome("#3695EF") == "blu"
    assert colori.nome("#8b5a2bff") == "marrone"
    # Un colore fuori tavolozza si dice col più vicino: i colori di Rack 1, e qualche colore puro.
    assert colori.nome("#c91847") == "rosso"
    assert colori.nome("#0c8e15") == "verde"
    assert colori.nome("#0986ad") == "blu"
    assert colori.nome("#ffffff") == "bianco"
    assert colori.nome("#000000") == "grigio"
    assert colori.nome("#00ffff") == "azzurro"
    assert colori.nome("verde") == "di colore sconosciuto"
    assert colori.nome(None) == "di colore sconosciuto"


def test_normale_e_dopo():
    assert colori.normale("#F3374BFF") == "#f3374b"
    assert colori.normale("#f3374") is None and colori.normale("f3374b0") is None and colori.normale("#gggggg") is None
    assert colori.dopo("#f3374b") == "#ffb437"
    assert colori.dopo("#8b5a2b") == "#f3374b"
    assert colori.dopo("#c91847") == "#ffb437"
    assert colori.dopo("guasto") == colori.PRIMO


def _vco():
    return g.Oggetto("Fundamental", "VCO", "VCO", ingressi=["V/Oct", "FM"], uscite=["Sine"])


def test_il_giro_dei_cavi_nuovi():
    griglia = g.Griglia(3, 1)
    a, b, c = _vco(), _vco(), _vco()
    for colonna, oggetto in enumerate((a, b, c)):
        griglia.metti(colonna, 0, oggetto)
    assert griglia.prossimo_colore() == "#f3374b"
    primo, _ = griglia.collega(a, 0, b, 0)
    secondo, _ = griglia.collega(a, 0, c, 0)
    assert (primo.colore, secondo.colore) == ("#f3374b", "#ffb437")
    # Il colore dato vale, e il giro riparte da lui.
    terzo, _ = griglia.collega(b, 0, c, 1, colore="#8B5A2B")
    assert terzo.colore == "#8b5a2b" and griglia.prossimo_colore() == "#f3374b"
    # Sostituendo un cavo, il nuovo segue l'ultimo fatto, anche se l'ultimo è quello che se ne va.
    quarto, tolto = griglia.collega(a, 0, c, 1)
    assert tolto is terzo and quarto.colore == "#f3374b"
    # Una griglia senza cavi ricomincia dal rosso.
    assert g.Griglia().prossimo_colore() == "#f3374b"
