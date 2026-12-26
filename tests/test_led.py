"""I LED del pannello, dal ponte alle parole: colore, spento, fisso o quante volte lampeggia, e dove sta.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
"""

import os
import subprocess

import pytest

import led
from tests.test_misure import COMPILATORE, SORGENTI

VERDE, ROSSO, GIALLO, BIANCO, BLU = "#90c73e", "#ed2c24", "#ffd714", "#ffffff", "#29b2ef"


def uno(adesso=1.0, minimo=None, massimo=None, colore=VERDE, colori=None, basi=None, **altro):
    """Un LED come lo descrive il ponte: fermo e acceso, se non si dice altro."""
    massimo = adesso if massimo is None else massimo
    return {"nome": "", "basi": [colore] if basi is None else basi, "adesso": adesso, "min": adesso if minimo is None else minimo, "max": massimo, "salite": 0, "discese": 0,
            "frequenza": None, "regolare": False, "cambiato_da": None, "colori": colori if colori is not None else ([colore] if massimo >= 0.04 else []),
            "colore": colore if adesso >= 0.04 else None, "controllo": None, "vicino": None, "x": 10.0, "y": 10.0, **altro}


def lampeggia(volte, **altro):
    return uno(**{"adesso": 1.0, "minimo": 0.0, "massimo": 1.0, "salite": 3, "discese": 3, "frequenza": volte, "regolare": True, "cambiato_da": 0.1, **altro})


@pytest.mark.parametrize(("colore", "nome"), [
    # I colori di fabbrica dei LED di Rack, e quelli trovati nei moduli installati.
    (ROSSO, "rosso"), ("#f2b120", "arancione"), (GIALLO, "giallo"), ("#fee100", "giallo"), (VERDE, "verde"), ("#22e6ef", "azzurro"), (BLU, "blu"), ("#d52bed", "viola"),
    (BIANCO, "bianco"), ("#f9e1d0", "bianco"), ("#ffaf57", "arancione"), ("#ff1a51", "rosso"), ("#45ef8a", "verde"), ("#0000ff", "blu"), ("#ff0000", "rosso"), ("#ff69b4", "rosa"),
    ("#000000", ""), (None, ""), ("verde", ""),
])
def test_il_nome_di_un_colore(colore, nome):
    assert led.nome_colore(colore) == nome


@pytest.mark.parametrize(("dato", "atteso"), [
    (uno(), "LED verde, fisso"),
    (uno(0.4), "LED verde, fisso al 40%"),
    # Da spento il colore si sa solo se è uno; il residuo di chi si spegne piano non è una luce.
    (uno(0.0), "LED verde, spento"),
    (uno(0.02), "LED verde, spento"),
    (uno(0.0, basi=[VERDE, ROSSO]), "LED spento"),
    (uno(0.0, basi=[], colori=[]), "LED spento"),
    (uno(basi=[], colori=[], colore=None), "LED fisso"),
    (lampeggia(2.0), "LED verde, lampeggia 2 volte al secondo"),
    (lampeggia(2.17), "LED verde, lampeggia 2.2 volte al secondo"),
    (lampeggia(1.0), "LED verde, lampeggia una volta al secondo"),
    (lampeggia(0.5), "LED verde, lampeggia ogni 2 secondi"),
    (lampeggia(12.4), "LED verde, lampeggia 12 volte al secondo"),
    (lampeggia(40.0), "LED verde, lampeggia velocissimo"),
    (lampeggia(3.3, regolare=False), "LED verde, lampeggia in modo irregolare, circa 3 volte al secondo"),
    (lampeggia(1.0, regolare=False), "LED verde, lampeggia in modo irregolare, circa una volta al secondo"),
    (lampeggia(0.4, regolare=False), "LED verde, lampeggia in modo irregolare, meno di una volta al secondo"),
    (lampeggia(2.0, adesso=0.0), "LED verde, lampeggia 2 volte al secondo"),
    (lampeggia(2.0, colori=[VERDE, ROSSO]), "LED verde e rosso, lampeggia 2 volte al secondo"),
    # Il clock si è fermato: non lampeggia più, e dopo un po' è spento e basta.
    (uno(0.0, 0.0, 1.0, colore=VERDE, cambiato_da=0.8), "LED verde, spento da poco"),
    (uno(0.0, 0.0, 1.0, colore=VERDE, cambiato_da=3.0), "LED verde, spento"),
    (uno(1.0, 0.0, 1.0, cambiato_da=0.8), "LED verde, acceso da poco"),
    (uno(1.0, 0.0, 1.0, cambiato_da=3.0), "LED verde, fisso"),
    # Non si spegne mai: la luminosità si muove, e non è un lampeggio.
    (uno(0.7, 0.6, 0.95, cambiato_da=0.3), "LED verde, varia fra 60% e 95%"),
    (uno(0.5, 0.45, 0.55), "LED verde, varia fra 45% e 55%"),
    (uno(colori=[VERDE, ROSSO]), "LED alterna verde e rosso"),
    (uno(colori=[VERDE, ROSSO, BLU], colore=BLU), "LED cambia colore, ora blu"),
    # Due tinte con lo stesso nome sono un colore solo.
    (uno(colori=[GIALLO, "#fee100"], colore=GIALLO), "LED giallo, fisso"),
])
def test_che_cosa_dice_un_led(dato, atteso):
    colore, stato, _peso = led.aspetto(dato)
    assert led._descritto(colore, stato, True) == atteso


def test_finche_non_e_misurato_non_e_fisso():
    assert led.righe({"led": [uno(nome="Run")], "led_completi": False}) == ["Run: LED verde, acceso"]
    assert led.righe({"led": [uno(nome="Run")]}) == ["Run: LED verde, fisso"]
    assert led.righe({}) == [] == led.frasi({"led": []})


def test_da_dove_viene_il_nome():
    """Il suo, quello del controllo su cui sta, con F2 se c'è; altrimenti il posto, e mai un nome indovinato."""
    sotto = {"tipo": "parametro", "indice": 3, "nome": "Mute"}
    anonimo = {"tipo": "parametro", "indice": 4, "nome": "#5"}
    vicino = {"tipo": "uscita", "indice": 0, "nome": "Out 1"}
    dati = {"largo": 90.0, "alto": 380.0, "led": [
        uno(nome="Phase", controllo=sotto, x=10.0, y=5.0), uno(controllo=sotto, vicino=vicino, x=30.0, y=70.0), uno(controllo=anonimo, x=50.0, y=100.0),
        uno(vicino=vicino, x=15.0, y=200.0), uno(x=5.0, y=20.0), uno(x=80.0, y=360.0), uno(x=45.0, y=190.0), {**uno(nome="Suona"), "x": None, "basi": [], "colori": [], "colore": None}]}
    assert [riga.split(":")[0] for riga in led.righe(dati)] == ["Phase", "Mute", "Suona", "LED su #5", "LED vicino a Out 1", "LED in alto a sinistra", "LED in basso a destra", "LED al centro"]
    con_f2 = led.righe(dati, lambda tipo, indice, nome: "Silenzio" if (tipo, indice) == ("parametro", 3) else "Cassa" if tipo == "uscita" else nome)
    assert con_f2[1] == "Silenzio: LED verde, fisso" and con_f2[4] == "LED vicino a Cassa: verde, fisso"
    # Due con lo stesso nome si contano.
    assert led.righe({"led": [uno(nome="Fader"), uno(0.0, nome="Fader")]}) == ["Fader numero 1: LED verde, fisso", "Fader numero 2: LED verde, spento"]


def _fila(*dati, y=100.0, passo=20.0, verticale=False):
    return [{**d, **({"x": y, "y": 10.0 + n * passo} if verticale else {"x": 10.0 + n * passo, "y": y})} for n, d in enumerate(dati)]


def test_una_fila():
    """L'esempio di Gabriele: "fila di 8 LED, quarto LED blu lampeggiante 2 volte al secondo"."""
    spento = uno(0.0, colore=BLU)
    fila = _fila(spento, spento, spento, lampeggia(2.0, colore=BLU), *[spento] * 4)
    assert led.frasi({"led": fila}) == ["Fila di 8 LED, quarto: blu, lampeggia 2 volte al secondo; gli altri spenti"]
    righe = led.righe({"led": fila})
    assert len(righe) == 8 and righe[3] == "Fila di 8 LED, quarto: blu, lampeggia 2 volte al secondo" and righe[7] == "Fila di 8 LED, ottavo: blu, spento"
    acceso = uno(colore=BLU)
    assert led.frasi({"led": _fila(acceso, spento, acceso, spento, acceso)}) == ["Fila di 5 LED, primo, terzo e quinto: blu, fisso; gli altri spenti"]
    assert led.frasi({"led": _fila(acceso, spento, acceso)}) == ["Fila di 3 LED, primo e terzo: blu, fisso; l'altro spento"]
    assert led.frasi({"led": _fila(*[acceso] * 4, verticale=True)}) == ["Colonna di 4 LED, tutti: blu, fisso"]
    # Due LED non sono una fila, e nemmeno tre a distanze diverse o di colori diversi.
    assert led._file(_fila(acceso, acceso)) == []
    storti = _fila(acceso, acceso, acceso)
    storti[2]["x"] += 25
    assert led._file(storti) == [] == led._file(_fila(acceso, uno(), acceso))
    # Due file si contano dall'alto, e una griglia si legge per il verso più lungo.
    assert [titolo for titolo, _t in led._disponi({"led": [*_fila(*[acceso] * 4, y=200.0), *_fila(*[acceso] * 4, y=100.0)]}, None)[1]] == ["Fila 1, di 4 LED", "Fila 2, di 4 LED"]
    griglia = [riga for n in range(3) for riga in _fila(*[spento] * 5, y=100.0 + 20 * n)]
    assert [(verso, len(tratto)) for tratto, verso in led._file(griglia)] == [("fila", 5)] * 3
    assert led.ordinale(16) == "sedicesimo" and led.ordinale(17) == "numero 17"


def test_la_luce_che_corre():
    """I passi di un sequencer: ognuno si accende una volta, e adesso ce n'è acceso uno."""
    def passo(da, acceso=False):
        return uno(1.0 if acceso else 0.0, 0.0, 1.0, colore=GIALLO, cambiato_da=da)
    corre = _fila(passo(1.6), passo(1.1), passo(0.1, True), uno(0.0, colore=GIALLO), uno(0.0, colore=GIALLO))
    assert led.frasi({"led": corre}) == ["Fila di 5 LED, la luce si sposta, ora al posto 3: giallo"]
    # Se lampeggiano insieme non corre niente, e con due accesi nemmeno.
    insieme = _fila(*[lampeggia(2.0)] * 4)
    assert led.frasi({"led": insieme}) == ["Fila di 4 LED, tutti: verde, lampeggia 2 volte al secondo"]
    assert "si sposta" not in led.frasi({"led": _fila(passo(1.6), passo(0.5, True), passo(0.1, True), passo(2.0))})[0]


def test_alla_voce_prima_chi_lampeggia():
    dati = {"led": [uno(0.0, nome="Reset", colore=BIANCO), uno(nome="Run", colore=BIANCO), lampeggia(2.0, nome="Clock", colore=ROSSO)]}
    # Uno solo spento si dice col suo nome.
    assert led.frasi(dati) == ["Clock: LED rosso, lampeggia 2 volte al secondo", "Run: LED bianco, fisso", "Reset: LED bianco, spento"]
    dati["led"].append(uno(0.0, nome="Hold"))
    assert led.frasi(dati)[2:] == ["Altri 2 LED spenti"]
    # Almeno tre uguali si dicono insieme.
    dati["led"] += [uno(nome="Step 1", colore=BIANCO), uno(nome="Step 2", colore=BIANCO)]
    assert led.frasi(dati)[1] == "LED bianco, fisso: Run, Step 1, Step 2"
    # Quelli numerati di seguito, in breve; due soli si dicono per nome.
    assert led._insieme(["Step 10", "Run", "Step 1", "Step 3", "Step 2", "Step 9"]) == "da Step 1 a Step 3, Step 9, Step 10, Run"
    assert led._insieme([f"Step {n} trigger" for n in range(1, 9)]) == "da Step 1 trigger a Step 8 trigger"
    # Le file spente finiscono nel conto.
    dati["led"] += _fila(*[uno(0.0)] * 8)
    assert led.frasi(dati)[-1] == "Altri 10 LED spenti"
    assert led.frasi({"led": _fila(*[uno(0.0)] * 8)}) == ["8 LED, tutti spenti"]
    assert led.frasi({"led": [uno(0.0, nome="Reset")]}) == ["Reset: LED verde, spento"]


PROGRAMMA = r"""
#include "led.hpp"
#include <cstdio>
#include <functional>
static double fase(double x) { return x - std::floor(x); }
// Dieci partenze dello stesso LED, a 200 righe al secondo: i conti più bassi e più alti.
static void prova(const char* nome, std::vector<ColoreLed> basi, std::function<double(double, int)> f, double durata = 4.2) {
	double minima = 1e9, massima = 0, da = 0; int regolari = 0; AnalisiLed a;
	for (int p = 0; p < 10; p++) {
		std::vector<float> v;
		for (int i = 0; i < 200 * durata; i++)
			for (size_t c = 0; c < basi.size(); c++) v.push_back((float) f(p * 0.137 + i / 200., (int) c));
		a = analizzaLed(v.data(), v.size() / basi.size(), basi, 200);
		minima = std::min(minima, a.frequenza); massima = std::max(massima, a.frequenza); regolari += a.regolare; da = a.cambiatoDa;
	}
	printf("%s;%.3f;%.3f;%d;%.2f;%.2f;%.2f;%d", nome, minima, massima, regolari, da, a.minimo, a.massimo, (int) a.colori.size());
	for (const ColoreVisto& c : a.colori) printf(";%.1f %.1f %.1f %.2f", c.colore.r, c.colore.g, c.colore.b, c.parte);
	printf("\n");
}
int main() {
	std::vector<ColoreLed> verde{ColoreLed(0, 1, 0)}, due{ColoreLed(0, 1, 0), ColoreLed(1, 0, 0)};
	auto clock = [](double hz) { return [hz](double t, int) { return fase(t * hz) < .5 ? 1. : 0.; }; };
	prova("due al secondo", verde, clock(2));
	prova("uno ogni due", verde, clock(.5));
	prova("quindici", verde, clock(15));
	prova("che si spegne piano", verde, [](double t, int) { return std::exp(-fase(t * 4) / 4 * 30); });
	prova("onda", verde, [](double t, int) { return .5 + .5 * std::sin(6.283185307 * t * 1.5); });
	prova("a caso", verde, [](double t, int) { double n = std::floor(t * 6); return fase(std::sin(n * 12.9898) * 43758.5453) < .5 ? 1. : 0.; });
	prova("fisso", verde, [](double, int) { return .4; });
	prova("fermato", verde, [](double t, int) { return t < 2.5 && fase(t * 4) < .5 ? 1. : 0.; });
	prova("valori rotti", verde, [](double t, int) { return t > 3 ? NAN : 7.; });
	prova("alterna", due, [](double t, int c) { return (fase(t * 2) < .5) == (c == 0) ? 1. : 0.; });
	prova("insieme", due, [](double, int) { return 1.; });
	AnalisiLed vuoto = analizzaLed(NULL, 0, verde, 200); printf("vuoto;%.1f;%d\n", vuoto.massimo, (int) vuoto.colori.size());
}
"""


@pytest.mark.skipif(not os.path.isfile(COMPILATORE), reason="manca il compilatore del ponte")
def test_la_misura_di_un_led(tmp_path):
    (tmp_path / "led.cpp").write_text(PROGRAMMA, encoding="utf-8")
    ambiente = {**os.environ, "PATH": os.path.dirname(COMPILATORE) + os.pathsep + os.environ["PATH"]}
    programma = tmp_path / "led.exe"
    subprocess.run([COMPILATORE, "-std=c++11", "-O2", "-I", SORGENTI, "-o", str(programma), str(tmp_path / "led.cpp"), "-static"], check=True, env=ambiente)  # noqa: S603 - il compilatore del ponte
    uscita = subprocess.run([str(programma)], check=True, capture_output=True, text=True, env=ambiente).stdout.splitlines()  # noqa: S603 - il programma compilato qui sopra
    esiti = {riga.split(";")[0]: riga.split(";")[1:] for riga in uscita}
    for nome, hz in (("due al secondo", 2), ("uno ogni due", 0.5), ("quindici", 15), ("che si spegne piano", 4), ("onda", 1.5)):
        minima, massima, regolari = float(esiti[nome][0]), float(esiti[nome][1]), int(esiti[nome][2])
        assert hz * 0.99 <= minima <= massima <= hz * 1.01 and regolari == 10, (nome, esiti[nome])
    assert float(esiti["a caso"][0]) > 0 and int(esiti["a caso"][2]) < 10
    assert esiti["fisso"][:3] == ["0.000", "0.000", "0"] and esiti["fisso"][3:6] == ["-1.00", "0.40", "0.40"]
    # Fermato da più di un secondo: niente frequenza, e si sa da quando.
    assert esiti["fermato"][1] == "0.000" and float(esiti["fermato"][3]) > 1
    # Valori oltre il massimo e non numerici non fanno danni.
    assert esiti["valori rotti"][4:6] == ["0.00", "1.00"]
    # Verde e rosso che si alternano restano due colori, e la luminosità è ferma; insieme fanno il giallo.
    assert esiti["alterna"][1] == "0.000" and esiti["alterna"][6] == "2" and sorted(c[:11] for c in esiti["alterna"][7:]) == ["0.0 1.0 0.0", "1.0 0.0 0.0"]
    assert esiti["insieme"][6:] == ["1", "1.0 1.0 0.0 1.00"]
    assert esiti["vuoto"] == ["0.0", "0"]
