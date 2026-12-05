"""Prove dei numeri senza zeri inutili.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

from numeri import leggibile


def test_zeri_inutili():
    assert leggibile("3.000") == "3"
    assert leggibile("Rate: 3.000 Hz") == "Rate: 3 Hz"
    assert leggibile("2.500") == "2.5"
    assert leggibile("-12.040 dB") == "-12.04 dB"
    assert leggibile("-0.000") == "0"
    assert leggibile("da -5.00 a 5.00 V") == "da -5 a 5 V"
    assert leggibile("3.000Hz") == "3Hz"


def test_numeri_che_restano():
    assert leggibile("261.63 Hz") == "261.63 Hz"
    assert leggibile("0.001") == "0.001"
    assert leggibile("Versione 2.6.6") == "Versione 2.6.6"
    assert leggibile("C4") == "C4"
    assert leggibile("100") == "100"
    assert leggibile("") == ""
    assert leggibile(None) is None
