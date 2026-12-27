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
    ("440,5", " Hz", "440.5"), ("440*1,5", " Hz", "660"), ("440 Hz", " Hz", "440"), ("440hz", " Hz", "440"), ("500 ms", " ms", "500"), ("50%", "%", "50"),
    ("0,5 V", "V", "0.5"), ("60000/120 ms", " ms", "60000/120"), ("60000/120/4", " ms", "125"), ("c4*2", " Hz", "523.2511306"), ("(-3)^2+1", "", "10"), ("sqrt 16", "", "4"), ("pow(2,3)", " Hz", "8"), ("7%4", "%", "3"), ("50%+10%", "%", "60"), ("50% + 10", "%", "60"), ("100%-35%", "%", "65"), ("(50%)*2", "%", "100"), ("ciao", " Hz", "ciao"),
    ("500 ms", " ms/V", "500"), ("500 ms/V", " ms/V", "500"),
    # Una nota e una frazione semplice restano: in Surge XT 3/2 è un rapporto.
    ("c#4", " Hz", "c#4"), ("A-1", "", "A-1"), ("C#-1", "", "C#-1"), ("3/2", "", "3/2"), ("-12", " dB", "-12"), ("-inf", " dB", "-inf"),
    # Una virgola di troppo accanto a una funzione: tinyexpr prenderebbe 5, così rifiuta.
    ("pow(2,3)*1,5", " Hz", "pow(2.3)*1.5"),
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
    # Una posizione che non c'è non si prende per una nota, e 0 è il minimo, come in Rack.
    assert fo.valore_scritto(onde, "c0") is None and fo.valore_scritto(onde, "2") is None
    assert fo.valore_scritto({"base": 1000.0, "moltiplicatore": 1.0, "unita": " ms"}, "0") == -math.inf
    # Un livello chiuso si legge -inf dB, e riscriverlo lo lascia chiuso.
    livello = {"min": 0.0, "max": 2.0, "base": -10, "moltiplicatore": 20, "unita": " dB", "valore": 0.0}
    assert fo.testo_del_valore(livello, 0.0) == "-inf" and fo.valore_scritto(livello, "-inf dB") == 0.0 and fo.e_gia_cosi(livello, "-inf")


def test_i_moduli_con_una_formula_loro():
    """Bogaudio e Surge XT scrivono gli hertz da sé: lo dice il testo col valore di nascita. Process e gli altri no."""
    bogaudio = {"valore": 0.0, "min": -3.0, "max": 6.0, "testo": "261.63", "unita": " Hz"}
    surge = {"valore": 0.0, "min": -5.0, "max": 5.0, "testo": "261.63 Hz (~C4)", "unita": ""}
    assert fo.con_una_formula_sua(bogaudio) and fo.con_una_formula_sua(surge)
    for normale in ({"valore": 0.5, "moltiplicatore": 100, "testo": "50", "unita": "%"}, {"valore": 0.0, "base": 1000.0, "testo": "0", "unita": " ms/V"},
                    {"valore": 0.333333, "testo": "0.33"}, {"valore": 1.0, "posizioni": ["1", "2"], "testo": "2"}, {"valore": 4.0, "testo": "4.00 V"}, {"valore": 0.0, "testo": "OFF"}):
        assert not fo.con_una_formula_sua(normale), normale
    parole = {"valore": 0.0, "min": 0.0, "max": 11.0, "testo": "C"}
    assert fo.solo_a_parole(parole) and not fo.solo_a_parole(surge) and not fo.solo_a_parole({"valore": 1.0, "posizioni": ["C", "D"], "testo": "D"})
    a4 = {"valore": 0.75, "testo": "440 Hz (~A4)", "unita": ""}
    assert all(fo.e_gia_cosi(a4, t) for t in ("440 hz", "220*2 Hz", "440 Hz (~A4)")) and not any(fo.e_gia_cosi(a4, t) for t in ("4", "44 Hz"))
    # Il testo della cache ha i suoi zeri, e qualche spazio davanti.
    assert fo.lo_stesso_testo({"valore": 4.0, "testo": "4.00 V", "unita": ""}, "4.00 V") and fo.lo_stesso_testo({"valore": 1.0, "testo": " 13.75 Hz (~A-1)"}, "13.75 Hz (~A-1)")
    assert fo.e_gia_cosi(surge, "261.63") and fo.e_gia_cosi(surge, "c4") and not fo.e_gia_cosi(surge, "440")


def test_i_limiti_scambiati():
    """PWM di Octaves dichiara minimo 0.5 e massimo 0: le frecce non saltano a zero."""
    import wx
    pwm = {"valore": 0.25, "min": 0.5, "max": 0.0}
    destra, sinistra = fo.nuovo_valore(pwm, wx.WXK_RIGHT), fo.nuovo_valore(pwm, wx.WXK_LEFT)
    assert sorted((destra, sinistra)) == pytest.approx([0.245, 0.255]) and fo.nuovo_valore(pwm, wx.WXK_HOME) == 0.0


def test_lo_stesso_valore_detto_in_un_altro_modo():
    assert fo.e_gia_cosi(FREQUENZA, "220*2") and fo.e_gia_cosi(FREQUENZA, "a4") and not fo.e_gia_cosi(FREQUENZA, "441") and not fo.e_gia_cosi(FREQUENZA, "boh")
    modo = {"valore": 1.0, "testo": "Hard", "posizioni": ["Soft", "Hard"]}
    assert fo.e_gia_cosi(modo, "hard") and not fo.e_gia_cosi(modo, "Soft")
    # Bogaudio-VCO: il valore interno, 0.75, con la formula di Rack non è 440.
    assert fo.e_gia_cosi({"valore": 0.75, "testo": "440", "unita": " Hz"}, "220*2")
