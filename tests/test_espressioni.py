"""I conti nei campi dei valori: le stesse regole di Rack, la virgola, le unità, e il contrario della formula di Rack.

I numeri attesi vengono da Rack 2.6.6, chiesti uno per uno al parametro Frequency del VCO il 27 dicembre 2026.
"""

import math

import pytest

import espressioni
import finestra_oggetto as fo


@pytest.mark.parametrize(("testo", "atteso"), [
    ("440", 440), ("440*2", 880), ("440 / 3", 146.6667), ("261.63*2^(7/12)", 392.0021), ("(100+20)*3", 360), ("sqrt(16)*100", 400), ("sqrt 16", 4),
    ("10*log(100)", 46.0517), ("log10(100)", 2), ("2^3^2", 512), ("-2^2", -4), ("2^-1", 0.5), ("7%4", 3), ("--5", 5), (".5", 0.5), ("1e3", 1000),
    ("a4", 440), ("A4", 440), ("c", 261.6256), ("C#4", 277.1826), ("bb3", 233.0819), ("c4*2", 523.2511), ("c5v", 1), ("pow(2,3)", 8), ("2*pi", 6.2832)])
def test_i_conti(testo, atteso):
    assert espressioni.calcola(testo) == pytest.approx(atteso, rel=1e-5)


@pytest.mark.parametrize("testo", ["", " ", "ciao", "50+", "(1", "1)", "2k", "1/0", "sqrt(-1)", "440,5", "9^9^9^9", "440 Hz", "h4", "pow(2)",
                                   "__import__('os')", "().__class__", "1;2", "(" * 5000, "1+" * 5000 + "1", "-" * 5000 + "1"])
def test_quello_che_un_conto_non_e(testo):
    assert espressioni.calcola(testo) is None


@pytest.mark.parametrize(("testo", "unita", "atteso"), [
    ("440,5", " Hz", "440.5"), ("440*1,5", " Hz", "440*1.5"), ("440 Hz", " Hz", "440"), ("440hz", " Hz", "440"), ("500 ms", " ms", "500"), ("50%", "%", "50"),
    ("0,5 V", "V", "0.5"), ("60000/120 ms", " ms", "60000/120"), ("pow(2,3)", " Hz", "pow(2,3)"), ("7%4", "%", "7%4"), ("ciao", " Hz", "ciao"),
    ("500 ms", " ms/V", "500"), ("500 ms/V", " ms/V", "500"),
    # c4v è il Do in volt: la v non è l'unità.
    ("c4v", "V", "c4v"),
    # Rack di 1.234,5 prenderebbe 5: così invece lo rifiuta.
    ("1.234,5", " Hz", "1.234.5")])
def test_il_testo_per_rack(testo, unita, atteso):
    assert espressioni.preparata(testo, unita) == atteso


def test_il_nome_di_una_posizione_resta_com_e():
    assert espressioni.preparata("1,5 V", "V", ["1,5 V", "3 V"]) == "1,5 V"


FREQUENZA = {"min": -54.0, "max": 54.0, "base": 2 ** (1 / 12), "moltiplicatore": 261.6256, "unita": " Hz", "valore": 9.0}


def test_senza_rack_il_numero_e_nell_unita_che_si_legge():
    assert fo.valore_scritto(FREQUENZA, "440 Hz") == pytest.approx(9, abs=1e-4) and fo.valore_scritto(FREQUENZA, "a4*2") == pytest.approx(21, abs=1e-4)
    assert fo.valore_scritto(FREQUENZA, "-5") is None and fo.valore_scritto(FREQUENZA, "boh") is None
    assert fo.valore_scritto({"moltiplicatore": 100, "unita": "%"}, "100/3") == pytest.approx(1 / 3)
    # Una base negativa è un logaritmo, come i decibel, con lo scarto.
    decibel = {"base": -10, "moltiplicatore": 20, "scarto": 0, "unita": " dB"}
    assert fo.valore_scritto(decibel, "-6 dB") == pytest.approx(0.501187, rel=1e-5)
    for parametro, valore in ((FREQUENZA, -12.5), (decibel, 0.25), ({"moltiplicatore": 5, "scarto": 2}, 0.4)):
        mostrato = float(fo.testo_del_valore(dict(parametro, precisione=12), valore))
        assert math.isclose(fo.valore_dal_mostrato(parametro, mostrato), valore, rel_tol=1e-6)
    onde = {"min": 1.0, "posizioni": ["Sine", "Saw"]}
    assert fo.valore_scritto(onde, "saw") == 2.0


def test_lo_stesso_valore_detto_in_un_altro_modo():
    assert fo.e_gia_cosi(FREQUENZA, "220*2") and fo.e_gia_cosi(FREQUENZA, "a4") and not fo.e_gia_cosi(FREQUENZA, "441") and not fo.e_gia_cosi(FREQUENZA, "boh")
    # Bogaudio-VCO: il valore interno, 0.75, con la formula di Rack non è 440.
    assert fo.e_gia_cosi({"valore": 0.75, "testo": "440", "unita": " Hz"}, "220*2")
