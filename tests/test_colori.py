"""Prove dei colori dei cavi: la tavolozza, i nomi, la regola del numero di cavi.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, con la voce 1 del piano preso da RackAccess. Dalla 1.23.0, del 14
dicembre 2026, la regola del nero e le maiuscole dei colori scelti a mano.
"""

import colori
import griglia as g


def test_la_tavolozza():
    assert len(colori.TAVOLOZZA) == 12
    assert colori.nomi() == ["nero", "rosso", "giallo", "verde", "blu", "viola", "arancione", "azzurro", "rosa", "bianco", "grigio",
                             "marrone"]
    # Il nero è il primo; poi i cinque colori di fabbrica di Rack, nel suo ordine.
    assert colori.PRIMO == "#000000"
    assert [e for e, _n in colori.TAVOLOZZA[1:6]] == ["#f3374b", "#ffb437", "#00b56e", "#3695ef", "#8b4ade"]
    assert len({e for e, _n in colori.TAVOLOZZA}) == 12


def test_i_nomi():
    assert colori.nome("#f3374b") == "rosso"
    assert colori.nome("#3695EF") == "blu"
    assert colori.nome("#8b5a2bff") == "marrone"
    # Un colore fuori tavolozza si dice col più vicino: i colori di Rack 1, e qualche colore puro.
    assert colori.nome("#c91847") == "rosso"
    assert colori.nome("#0c8e15") == "verde"
    assert colori.nome("#0986ad") == "blu"
    assert colori.nome("#ffffff") == "bianco"
    assert colori.nome("#000000") == "nero"
    assert colori.nome("#202020") == "nero"
    assert colori.nome("#00ffff") == "azzurro"
    assert colori.nome("verde") == "di colore sconosciuto"
    assert colori.nome(None) == "di colore sconosciuto"


def test_detto_minuscolo_o_maiuscolo():
    # La regola in minuscolo, il colore scelto a mano TUTTO MAIUSCOLO.
    assert colori.detto("#f3374b") == "rosso"
    assert colori.detto("#f3374b", a_mano=True) == "ROSSO"


def test_normale_e_per_numero():
    assert colori.normale("#F3374BFF") == "#f3374b"
    assert colori.normale("#f3374") is None and colori.normale("f3374b0") is None and colori.normale("#gggggg") is None
    assert [colori.nome(colori.per_numero(n)) for n in (1, 2, 3, 11, 12)] == ["nero", "rosso", "giallo", "grigio", "marrone"]
    # Dal dodicesimo in su il marrone; un numero sotto l'uno vale come uno.
    assert colori.per_numero(40) == "#8b5a2b" and colori.per_numero(0) == "#000000"


def _vco():
    return g.Oggetto("Fundamental", "VCO", "VCO", ingressi=["V/Oct", "FM"], uscite=["Sine"])


def test_la_regola_del_numero_di_cavi():
    griglia = g.Griglia(3, 1)
    a, b, c = _vco(), _vco(), _vco()
    for colonna, oggetto in enumerate((a, b, c)):
        griglia.metti(colonna, 0, oggetto)
    # Il primo cavo di un'uscita è nero, il secondo nasce rosso; ricolora rende rosso anche il primo.
    primo, _ = griglia.collega(a, 0, b, 0)
    assert primo.colore == "#000000"
    secondo, _ = griglia.collega(a, 0, c, 0)
    assert secondo.colore == "#f3374b"
    assert griglia.ricolora() == [primo] and primo.colore == "#f3374b"
    # Un colore dato senza a_mano non conta: vale la regola.
    terzo, _ = griglia.collega(b, 0, c, 1, colore="#3695ef")
    assert (terzo.colore, terzo.a_mano) == ("#000000", False)
    # Scelto a mano resta, anche quando l'uscita cambia numero di cavi. Si aggiunge al terzo, sullo
    # stesso ingresso, e il terzo diventa rosso: dalla 2.10.1 conta il capo che ha più cavi.
    quarto, altri = griglia.collega(a, 0, c, 1, colore="#8B5A2B", a_mano=True)
    assert (quarto.colore, quarto.a_mano, altri) == ("#8b5a2b", True, [terzo])
    assert griglia.ricolora() == [primo, secondo, terzo] and primo.colore == secondo.colore == "#ffb437"
    assert terzo.colore == griglia.colore_della_regola(terzo) == "#f3374b"
    # Togliendo cavi, quelli rimasti tornano indietro nella scala; uno scelto a mano non si muove.
    griglia.scollega(secondo)
    griglia.scollega(primo)
    assert griglia.ricolora() == [] and quarto.colore == "#8b5a2b"
    # Un capo da tre e uno da due: vince il tre, e i due modi di contare dicono lo stesso.
    altri_tre = [griglia.collega(b, 0, oggetto, porta)[0] for oggetto, porta in ((a, 1), (b, 1))]
    griglia.ricolora()
    assert [c.colore for c in (terzo, *altri_tre)] == ["#ffb437"] * 3 == [griglia.colore_della_regola(c) for c in (terzo, *altri_tre)]
    for cavo in altri_tre:
        griglia.scollega(cavo)
    # Un colore scelto a mano ma guasto non vale: il cavo segue la regola.
    griglia.scollega(terzo)
    quinto, _ = griglia.collega(b, 0, a, 0, colore="guasto", a_mano=True)
    assert (quinto.colore, quinto.a_mano) == ("#000000", False)
