"""I LED del pannello, dal ponte alle parole: colore, spento, fisso o quante volte lampeggia, e dove sta.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
"""

import collections
import json
import os
import re
import subprocess

import pytest

import led
from tests.test_misure import COMPILATORE, SORGENTI

VERDE, ROSSO, GIALLO, BIANCO, BLU = "#90c73e", "#ed2c24", "#ffd714", "#ffffff", "#29b2ef"


def uno(adesso=1.0, minimo=None, massimo=None, colore=VERDE, colori=None, basi=None, **altro):
    """Un LED come lo descrive il ponte: fermo e acceso, se non si dice altro."""
    massimo = adesso if massimo is None else massimo
    return {"nome": "", "basi": [colore] if basi is None else basi, "adesso": adesso, "min": adesso if minimo is None else minimo, "max": massimo, "mosso": 0.0,
            "frequenza": None, "intervalli": 0, "regolare": False, "cambiato_da": None, "accensioni": [], "colori": colori if colori is not None else ([colore] if massimo >= 0.1 else []),
            "cambi_di_colore": 0, "colore_da": None, "colore": colore if adesso >= 0.1 else None, "controllo": None, "vicino": None, "x": 10.0, "y": 10.0, **altro}


def lampeggia(volte, **altro):
    return uno(**{"adesso": 1.0, "minimo": 0.0, "massimo": 1.0, "mosso": 1.0, "frequenza": volte, "intervalli": 3, "regolare": True, "cambiato_da": 0.1, **altro})


@pytest.mark.parametrize(("colore", "nome"), [
    # I colori di fabbrica dei LED di Rack, e quelli trovati nei moduli installati.
    (ROSSO, "rosso"), ("#f2b120", "arancione"), (GIALLO, "giallo"), ("#fee100", "giallo"), (VERDE, "verde"), ("#22e6ef", "azzurro"), (BLU, "blu"), ("#d52bed", "viola"),
    (BIANCO, "bianco"), ("#f9e1d0", "bianco"), ("#ffaf57", "arancione"), ("#ff1a51", "rosso"), ("#45ef8a", "verde"), ("#0000ff", "blu"), ("#ff0000", "rosso"), ("#ff69b4", "rosa"),
    # Verde e rosso di Rack accesi insieme.
    ("#ffd75c", "giallo"), ("#f5ff5f", "giallo"), ("#ff8541", "arancione"),
    # Rosso e blu insieme, e due bianchi caldi.
    ("#fecaff", "viola"), ("#ffeecd", "bianco"), ("#ffd7c9", "bianco"),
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
    # Due lampi soli: il ritmo non è sicuro.
    (lampeggia(0.5, intervalli=1), "LED verde, lampeggia circa ogni 2 secondi"),
    (lampeggia(1.0, intervalli=1), "LED verde, lampeggia circa una volta al secondo"),
    (lampeggia(2.0, adesso=0.0), "LED verde, lampeggia 2 volte al secondo"),
    # Uno smorzato che lampeggia fitto non arriva a spegnersi.
    (lampeggia(12.0, minimo=0.6), "LED verde, lampeggia 12 volte al secondo"),
    (lampeggia(2.0, colori=[VERDE, ROSSO], cambi_di_colore=6, colore_da=0.1), "LED verde e rosso, lampeggia 2 volte al secondo"),
    (lampeggia(2.0, colori=[VERDE, ROSSO, BLU], cambi_di_colore=6, colore_da=0.1), "LED lampeggia 2 volte al secondo, cambiando colore"),
    # Fra mezza luce e piena luce: la radice di un mezzo è 71%.
    (lampeggia(2.0, minimo=0.707), "LED verde, lampeggia 2 volte al secondo"),
    # Il clock si è fermato: non lampeggia più, e dopo un po' è spento e basta.
    (uno(0.0, 0.0, 1.0, cambiato_da=0.8), "LED verde, spento da poco"),
    (uno(0.0, 0.0, 1.0, cambiato_da=3.0), "LED verde, spento"),
    (uno(1.0, 0.0, 1.0, cambiato_da=0.8), "LED verde, acceso da poco"),
    (uno(1.0, 0.0, 1.0, cambiato_da=3.0), "LED verde, fisso"),
    # Resta acceso a metà, dopo un picco: non è spento.
    (uno(0.45, 0.0, 1.0, cambiato_da=0.8), "LED verde, al 45% da poco"),
    (uno(0.45, 0.0, 1.0, cambiato_da=3.0), "LED verde, fisso al 45%"),
    # Da spento è fioco: acceso e spento non si dicono con la stessa frase.
    (uno(1.0, 0.37, 1.0, cambiato_da=0.8), "LED verde, acceso da poco"),
    (uno(0.37, 0.37, 1.0, cambiato_da=0.8), "LED verde, al 37% da poco"),
    # La coda di chi si spegne piano.
    (uno(0.0, 0.0, 0.2, mosso=0.0), "LED verde, spento"),
    # Non si spegne mai: la luminosità si muove, e non è un lampeggio.
    (uno(0.7, 0.6, 0.95, mosso=0.2, cambiato_da=0.8), "LED verde, varia fra 60% e 95%"),
    (uno(0.5, 0.45, 0.55, mosso=0.08), "LED verde, varia fra 45% e 55%"),
    (uno(0.5, 0.45, 0.55), "LED verde, fisso al 50%"),
    # Gli estremi sono quelli di adesso, e non di quando era spento.
    (uno(0.7, 0.0, 0.71, mosso=0.06, min_ora=0.65, max_ora=0.71, cambiato_da=3.0), "LED verde, varia fra 65% e 71%"),
    # Un colore cambiato una volta sola non alterna: si dice quello di adesso.
    (uno(colore=ROSSO, colori=[VERDE, ROSSO], cambi_di_colore=1, colore_da=0.2), "LED rosso, cambiato da poco"),
    (uno(colore=ROSSO, colori=[VERDE, ROSSO], cambi_di_colore=1, colore_da=3.0), "LED rosso, fisso"),
    (uno(colori=[VERDE, ROSSO], cambi_di_colore=4, colore_da=0.2), "LED alterna verde e rosso"),
    # Un picco solo, andata e ritorno.
    (uno(colori=[VERDE, ROSSO], cambi_di_colore=2, colore_da=0.8), "LED verde, cambiato da poco"),
    (uno(colori=[VERDE, ROSSO, BLU], colore=BLU, cambi_di_colore=5, colore_da=0.2), "LED cambia colore, ora blu"),
    # Due tinte con lo stesso nome sono un colore solo.
    (uno(colori=[GIALLO, "#fee100"], colore=GIALLO, cambi_di_colore=3, colore_da=0.1), "LED giallo, fisso"),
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


def _passo(*accensioni):
    """Un passo di sequencer: quando è stato acceso, da quanti secondi fa a quanti secondi fa."""
    acceso = bool(accensioni) and accensioni[-1][1] == 0
    return uno(1.0 if acceso else 0.0, 0.0 if accensioni else None, 1.0 if accensioni else None, colore=GIALLO, accensioni=[list(a) for a in accensioni],
               cambiato_da=accensioni[-1][0 if acceso else 1] if accensioni else None)


def test_la_luce_che_corre():
    """I passi di un sequencer: una luce sola, che non si spegne mai e si sposta."""
    corre = [_passo((1.6, 1.1)), _passo((1.1, 0.6)), _passo((0.6, 0.1)), _passo((0.1, 0)), _passo()]
    assert led.frasi({"led": _fila(*corre)}) == ["Fila di 5 LED, la luce si sposta 2 volte al secondo, ora al posto 4: giallo"]
    # Con due passi interi il ritmo c'è, con uno no.
    assert led.frasi({"led": _fila(*corre[1:])}) == ["Fila di 4 LED, la luce si sposta, ora al posto 3: giallo"]
    # Fermo da un po': la luce non si sposta più.
    fermo = [_passo((3.6, 3.1)), _passo((3.1, 2.6)), _passo((2.6, 0)), _passo()]
    assert led.frasi({"led": _fila(*fermo)}) == ["Fila di 4 LED, terzo: giallo, fisso; gli altri spenti"]
    # Gli altri passi attivi restano accesi più deboli.
    for n in (0, 4):
        corre[n]["min"] = 0.63
    assert led.frasi({"led": _fila(*corre)}) == ["Fila di 5 LED, la luce si sposta 2 volte al secondo, ora al posto 4: giallo; primo e quinto: sempre al 63%"]
    # Due che si accendono insieme, come le uscite di un divisore.
    assert "si sposta" not in led.frasi({"led": _fila(_passo((1.6, 1.55), (0.6, 0.55)), _passo((1.1, 1.05), (0.605, 0.55)), _passo((0.05, 0)))})[0]
    # Troppo veloce per vederla.
    assert "si sposta" not in led.frasi({"led": _fila(_passo((0.03, 0.02)), _passo((0.02, 0.01)), _passo((0.01, 0)))})[0]
    # Se due sono accesi insieme, se la fila resta al buio, o se un altro resta acceso, sono LED per conto loro.
    for diversi in ([_passo((1.6, 0.9)), _passo((1.1, 0.6)), _passo((0.6, 0))], [_passo((1.6, 1.5)), _passo((1.1, 1.0)), _passo((0.6, 0))], [_passo((1.6, 1.1)), _passo((1.1, 0.6)), _passo((0.6, 0)), uno(colore=GIALLO)]):
        assert "si sposta" not in led.frasi({"led": _fila(*diversi)})[0]
    assert led.frasi({"led": _fila(*[lampeggia(2.0)] * 4)}) == ["Fila di 4 LED, tutti: verde, lampeggia 2 volte al secondo"]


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
    # Di quelli senza nome si dice quanti sono in ogni posto.
    vicino = {"tipo": "uscita", "indice": 0, "nome": "Out 1"}
    sparsi = [uno(nome="Run", colore=ROSSO), uno(colore=ROSSO, vicino=vicino, x=3.0, y=3.0), *[uno(colore=ROSSO, x=80.0 + n, y=3.0 + 9 * n * n) for n in range(3)]]
    assert led.frasi({"led": sparsi, "largo": 90.0, "alto": 380.0}) == ["LED rosso, fisso: Run, vicino a Out 1, 3 in alto a destra"]
    # Le file spente finiscono nel conto.
    dati["led"] += _fila(*[uno(0.0)] * 8)
    assert led.frasi(dati)[-1] == "Altri 10 LED spenti"
    assert led.frasi({"led": _fila(*[uno(0.0)] * 8)}) == ["8 LED, tutti spenti"]
    assert led.frasi({"led": [uno(0.0, nome="Reset")]}) == ["Reset: LED verde, spento"]


PROGRAMMA = r"""
#include "led.hpp"
#include <cstdio>
#include <functional>
#include <string>
static double fase(double x) { return x - std::floor(x); }
static double caso(double n) { return fase(std::sin(n * 12.9898 + 4.1) * 43758.5453); }
typedef std::function<double(double)> Luce;
// Una fila di LED, ognuno con le sue luci, guardata in venti momenti diversi, 200 volte al secondo, e scritta come la
// manda il ponte. smorza è la lambda di setBrightnessSmooth, zero per chi si spegne di colpo.
static void fila(const char* nome, std::vector<std::vector<Luce>> led, std::vector<std::vector<ColoreLed>> basi, double durata = 4.2, double smorza = 0, double inizio = -1) {
	for (int p = 0; p < 20; p++) {
		double t0 = inizio >= 0 ? inizio : 5 + p * 0.1931; printf("%s\t[", nome);
		for (size_t n = 0; n < led.size(); n++) {
			size_t k = led[n].size(); std::vector<float> v; std::vector<double> ora(k, 0);
			for (int i = -400; i < 200 * durata; i++)
				for (size_t c = 0; c < k; c++) {
					double voluto = led[n][c](t0 + i / 200.);
					ora[c] = smorza > 0 && voluto < ora[c] ? ora[c] + (voluto - ora[c]) * (1 - std::exp(-smorza / 200)) : voluto;
					if (i >= 0) v.push_back((float) ora[c]);
				}
			AnalisiLed a = analizzaLed(v.data(), v.size() / k, basi[n], 200);
			printf("%s{\"adesso\":%.4f,\"min\":%.4f,\"max\":%.4f,\"mosso\":%.4f,\"frequenza\":%.4f,\"intervalli\":%d,\"regolare\":%s,\"cambiato_da\":%.3f,\"cambi_di_colore\":%d,\"colore_da\":%.3f,",
				n ? "," : "", a.adesso, a.minimo, a.massimo, a.mosso, a.frequenza, a.intervalli, a.regolare ? "true" : "false", a.cambiatoDa, a.cambiDiColore, a.coloreDa);
			auto tinta = [](const ColoreLed& c) { char s[16]; snprintf(s, sizeof s, "\"#%02x%02x%02x\"", (int) std::lround(c.r * 255), (int) std::lround(c.g * 255), (int) std::lround(c.b * 255)); return std::string(s); };
			std::string colori, tratti, base;
			for (const ColoreVisto& c : a.colori) colori += (colori.empty() ? "" : ",") + tinta(c.colore);
			for (const ColoreLed& c : basi[n]) base += (base.empty() ? "" : ",") + tinta(c);
			for (auto& q : a.accensioni) { char s[48]; snprintf(s, sizeof s, "%s[%.3f,%.3f]", tratti.empty() ? "" : ",", q.first, q.second); tratti += s; }
			printf("\"colori\":[%s],\"basi\":[%s],\"accensioni\":[%s],\"colore\":%s}", colori.c_str(), base.c_str(), tratti.c_str(), a.acceso ? tinta(a.colore).c_str() : "null");
		}
		printf("]\n");
	}
}
int main() {
	ColoreLed verde(.565f, .78f, .243f), rosso(.929f, .173f, .141f), giallo(1, .843f, .078f);
	typedef std::vector<std::vector<Luce>> Fila;
	auto quadra = [](double hz, double largo = .5) { return Luce([=](double t) { return fase(t * hz) < largo ? 1. : 0.; }); };
	auto uno = [&](const char* nome, Luce f, double durata = 4.2, double smorza = 0, double inizio = -1) { fila(nome, Fila{{f}}, {{verde}}, durata, smorza, inizio); };
	auto tanti = [&](const char* nome, std::vector<Luce> f, double durata = 4.2, double smorza = 0, double inizio = -1) { Fila v; std::vector<std::vector<ColoreLed>> b; for (Luce& g : f) { v.push_back({g}); b.push_back({giallo}); } fila(nome, v, b, durata, smorza, inizio); };
	uno("2 Hz", quadra(2)); uno("2 Hz in fretta", quadra(2), 2.2); uno("mezzo Hz", quadra(.5)); uno("15 Hz", quadra(15)); uno("4 Hz smorzato", quadra(4, .02), 4.2, 30); uno("12 Hz smorzato", quadra(12, .1), 4.2, 30);
	uno("onda", [](double t) { return .5 + .5 * std::sin(6.283185307 * t * 1.5); });
	uno("lampo ogni 2", quadra(.5, .05), 2.2); uno("a caso", [](double t) { return caso(std::floor(t * 6)) < .5 ? 1. : 0.; });
	uno("fisso", [](double) { return .16; }); uno("valori rotti", [](double t) { return t > 8 ? NAN : 7.; });
	uno("fermato", [](double t) { return t < 7 && fase(t * 4) < .5 ? 1. : 0.; }, 4.2, 0, 4);
	uno("sustain", [](double t) { return t < 6 ? 0. : t < 6.1 ? 1. : .16; }, 4.2, 30, 3); uno("passo acceso", [](double t) { return t < 6 ? .14 : 1.; }, 4.2, 0, 3); uno("passo spento", [](double t) { return t < 6 ? 1. : .14; }, 4.2, 0, 3);
	uno("coda", [](double t) { return t < 4.02 ? 1. : 0.; }, 4.2, 30, 4.1);
	auto due = [&](const char* nome, Luce v, Luce r, double inizio = -1) { fila(nome, Fila{{v, r}}, {{verde, rosso}}, 4.2, 30, inizio); };
	due("cambio appena", [](double t) { return t < 7.1 ? 1. : 0.; }, [](double t) { return t < 7.1 ? 0. : 1.; }, 3); due("cambio da un secondo", [](double t) { return t < 6.2 ? 1. : 0.; }, [](double t) { return t < 6.2 ? 0. : 1.; }, 3);
	due("cambio vecchio", [](double t) { return t < 4 ? 1. : 0.; }, [](double t) { return t < 4 ? 0. : 1.; }, 3); due("alterna", quadra(1), [](double t) { return fase(t) < .5 ? 0. : 1.; });
	due("insieme", [](double) { return 1.; }, [](double) { return 1.; }); due("insieme a onda", [](double t) { return .5 + .5 * std::sin(t * 12.566); }, [](double t) { return .5 + .5 * std::sin(t * 12.566); }); due("arancione", [](double) { return .25; }, [](double) { return 1.; });
	uno("mezza luce", [](double t) { return fase(t * 2) < .5 ? 1. : .5; }, 2.2); uno("mezza luce", [](double t) { return fase(t * 2) < .5 ? 1. : .5; }, 4.2, 30);
	uno("sedicesimi con pausa", [](double t) { double p = t * 10; return (int) std::floor(p) % 8 != 7 && fase(p) < .5 ? 1. : 0.; }, 4.2, 30);
	uno("lento", [](double t) { double l = 1 - fase(t * .1); return l * l; }, 4.2, 0, 11); uno("lento", [](double t) { double l = 1 - fase(t * .1); return l * l; }, 4.2, 0, 14);
	due("lampi rossi", [](double t) { return fase(t * 2) < .06 ? 0. : 1.; }, [](double t) { return fase(t * 2) < .06 ? 1. : 0.; }); due("un picco", [](double t) { return t < 6 || t > 6.3 ? 1. : 0.; }, [](double t) { return t < 6 || t > 6.3 ? 0. : 1.; }, 3);
	for (double hz : {1., 2., 4.}) {
		// I sedici passi stanno sui pulsanti: ognuno ha il suo nome, e quello di prima si sta spegnendo piano.
		std::vector<Luce> passi; for (int n = 0; n < 16; n++) passi.push_back([=](double t) { return (int) std::floor(t * hz) % 16 == n ? 1. : 0.; });
		tanti("passi col nome", passi, 4.2, 30);
	}
	std::vector<Luce> uscite; for (int n = 0; n < 6; n++) uscite.push_back([=](double t) { double p = t * 8 / (1 << n); return fase(p) * (1 << n) < .5 ? 1. : 0.; });
	tanti("divisori", uscite, 2.2, 30); tanti("divisori", uscite, 4.2, 30);
	for (double hz : {2., 4., 8.}) for (double smorza : {0., 30.}) {
		std::vector<Luce> passi; for (int n = 0; n < 8; n++) passi.push_back([=](double t) { return (int) std::floor(t * hz) % 8 == n ? 1. : 0.; });
		char nome[64]; snprintf(nome, sizeof nome, "sequencer %.0f", hz); tanti(nome, passi, 2.2, smorza); snprintf(nome, sizeof nome, "sequencer aperto %.0f", hz); tanti(nome, passi, 4.2, smorza);
		for (int n = 0; n < 8; n++) passi[n] = [=](double t) { return (int) std::floor(std::min(t, 6.) * hz) % 8 == n ? 1. : 0.; };
		tanti("sequencer fermo", passi, 4.2, smorza, 3.5);
	}
	Luce a = quadra(2), b = quadra(1.5);
	tanti("porte logiche", {[=](double t) { return 1 - a(t); }, [=](double t) { return std::max(a(t), b(t)); }, [=](double t) { return a(t) * b(t); }, [=](double t) { return std::fabs(a(t) - b(t)); }}); tanti("porte logiche", {[=](double t) { return 1 - a(t); }, [=](double t) { return std::max(a(t), b(t)); }, [=](double t) { return a(t) * b(t); }, [=](double t) { return std::fabs(a(t) - b(t)); }}, 2.2);
	tanti("divisori", {quadra(2), quadra(1), quadra(.5), quadra(.25)}); tanti("divisori", {quadra(2, .1), quadra(1, .1), quadra(.5, .1), quadra(.25, .1)}, 2.2, 30);
	std::vector<Luce> gate, tamburi; for (int n = 0; n < 8; n++) gate.push_back([=](double t) { return caso(std::floor(t * 4) * 8 + n) < .25 ? 1. : 0.; });
	tanti("gate a caso", gate); tanti("gate a caso", gate, 2.2, 30);
	tamburi = {quadra(1, .02), [=](double t) { return fase(t + .5) < .02 ? 1. : 0.; }, [=](double t) { return fase(t * 2 + .5) < .04 ? 1. : 0.; }, quadra(.5, .01)}; tanti("tamburi", tamburi, 4.2, 30);
	auto livello = [](double t) { return std::exp(-fase(t * 2) * 4) * (.6 + .4 * caso(std::floor(t * 2))); };
	std::vector<Luce> metro; for (double soglia : {.9, .6, .3, .1}) metro.push_back([=](double t) { return livello(t) > soglia ? 1. : 0.; });
	tanti("misuratore", metro); tanti("misuratore", metro, 2.2, 30);
	AnalisiLed vuoto = analizzaLed(NULL, 0, {verde}, 200); printf("vuoto\t[{\"max\":%.1f}]\n", vuoto.massimo);
}
"""


@pytest.mark.skipif(not os.path.isfile(COMPILATORE), reason="manca il compilatore del ponte")
def test_la_misura_di_un_led(tmp_path):
    """Dal nastro alle parole, su LED come se ne trovano nei moduli, e in momenti diversi: mai una cosa falsa."""
    (tmp_path / "led.cpp").write_text(PROGRAMMA, encoding="utf-8")
    ambiente = {**os.environ, "PATH": os.path.dirname(COMPILATORE) + os.pathsep + os.environ["PATH"]}
    programma = tmp_path / "led.exe"
    subprocess.run([COMPILATORE, "-std=c++11", "-O2", "-I", SORGENTI, "-o", str(programma), str(tmp_path / "led.cpp"), "-static"], check=True, env=ambiente)  # noqa: S603 - il compilatore del ponte
    uscita = subprocess.run([str(programma)], check=True, capture_output=True, text=True, env=ambiente).stdout.splitlines()  # noqa: S603 - il programma compilato qui sopra
    frasi = collections.defaultdict(set)
    for riga in uscita:
        nome, dati = riga.split("\t")
        fila = json.loads(dati)
        for n, uno in enumerate(fila):
            for chiave in ("cambiato_da", "colore_da", "frequenza"):
                uno[chiave] = uno[chiave] if uno.get(chiave, -1) > 0 or (uno.get(chiave) == 0 and chiave != "frequenza") else None
            uno.update(x=10.0 + 20 * n, y=50.0, nome="" if len(fila) > 1 else "L", controllo=None, vicino=None)
        if nome == "passi col nome":
            for n, uno in enumerate(fila, 1):
                uno["nome"] = f"Step {n}"
            frasi[nome].update(re.sub(r"\d+", "N", riga) for riga in led.righe({"led": fila}))
            assert sum("acceso" in riga for riga in led.righe({"led": fila})) <= 1
            continue
        frasi[nome].add(". ".join(led.frasi({"led": fila})) if nome != "vuoto" else str(fila))
    for nome, volte in (("2 Hz", "2 volte al secondo"), ("2 Hz in fretta", "2 volte al secondo"), ("15 Hz", "15 volte al secondo"), ("4 Hz smorzato", "4 volte al secondo"),
                        ("12 Hz smorzato", "12 volte al secondo"), ("onda", "1.5 volte al secondo")):
        assert frasi.pop(nome) == {f"L: LED verde, lampeggia {volte}"}, nome
    # Lento: con due lampi soli si dice circa, e un lampo breve ogni due secondi non passa mai per un LED spento.
    assert frasi.pop("mezzo Hz") <= {"L: LED verde, lampeggia ogni 2 secondi", "L: LED verde, lampeggia circa ogni 2 secondi"}
    assert "L: LED verde, spento" not in frasi.pop("lampo ogni 2")
    assert all("in modo irregolare" in f for f in frasi.pop("a caso"))
    # Il valore di Rack è il quadrato della luminosità: 0.16 si vede al 40%.
    assert frasi.pop("fisso") == {"L: LED verde, fisso al 40%"} and len(frasi.pop("valori rotti")) <= 2
    assert frasi.pop("fermato") == {"L: LED verde, spento da poco"} and frasi.pop("sustain") == {"L: LED verde, al 40% da poco"} and frasi.pop("coda") == {"L: LED verde, spento"}
    assert frasi.pop("passo acceso") == {"L: LED verde, acceso da poco"} and frasi.pop("passo spento") == {"L: LED verde, al 37% da poco"}
    # Il colore è quello di adesso, anche un decimo dopo che è cambiato.
    assert frasi.pop("cambio appena") == {"L: LED rosso, cambiato da poco"} == frasi.pop("cambio da un secondo") and frasi.pop("cambio vecchio") == {"L: LED rosso, fisso"}
    assert frasi.pop("alterna") <= {"L: LED alterna verde e rosso", "L: LED alterna rosso e verde"} and frasi.pop("insieme") == {"L: LED giallo, fisso"} and frasi.pop("arancione") == {"L: LED arancione, fisso"}
    assert frasi.pop("mezza luce") == {"L: LED verde, lampeggia 2 volte al secondo"} and all(f.startswith("L: LED alterna verde e ") for f in frasi.pop("lampi rossi"))
    assert frasi.pop("sedicesimi con pausa") <= {f"L: LED verde, lampeggia in modo irregolare, circa {n} volte al secondo" for n in (8, 9, 10)}
    assert all(f.startswith("L: LED verde, varia fra ") for f in frasi.pop("lento")) and frasi.pop("un picco") == {"L: LED verde, cambiato da poco"}
    # Il LED che si sta spegnendo è spento, e non a metà. A quattro passi al secondo il giro dura quattro secondi, e di
    # qualcuno si vedono due lampi.
    assert frasi.pop("passi col nome") == {f"Step N: LED giallo, {stato}" for stato in ("spento", "spento da poco", "acceso da poco", "lampeggia circa ogni N secondi")}
    assert frasi.pop("insieme a onda") == {"L: LED giallo, lampeggia 2 volte al secondo"}
    # Una luce che corre si riconosce sempre, col suo ritmo; e fermo il clock non corre più.
    for hz in (2, 4, 8):
        for nome in (f"sequencer {hz}", f"sequencer aperto {hz}"):
            assert all(f.startswith("Fila di 8 LED, la luce si sposta") for f in frasi[nome]), (nome, frasi[nome])
            assert all(f"si sposta {hz} volte al secondo, ora al posto" in f for f in frasi.pop(nome)), nome
    # LED che vanno ognuno per conto suo non sono mai una luce che si sposta.
    for nome in ("sequencer fermo", "porte logiche", "divisori", "gate a caso", "tamburi", "misuratore"):
        assert not [f for f in frasi.pop(nome) if "si sposta" in f], nome
    assert set(frasi) == {"vuoto"}


@pytest.mark.parametrize(("dato", "segno"), [
    # Lo schema di Gabriele, issue 25.
    (uno(0.0), "v"),
    (uno(), "[V]"),
    (lampeggia(3.0), "(V)3"),
    (lampeggia(2.17), "(V)2.2"),
    (lampeggia(0.5, intervalli=1), "(V)0.5"),
    (lampeggia(40.0), "{V}"),
    (lampeggia(3.3, regolare=False), "{V}"),
    (uno(0.0, 0.0, 1.0, cambiato_da=0.8), "<V>"),
    # Visto acceso, ma non da poco.
    (uno(0.0, 0.0, 1.0, cambiato_da=3.0), "V"),
    # Gli stati decisi il 29 dicembre 2026.
    (uno(1.0, 0.0, 1.0, cambiato_da=0.8), ">V<"),
    (uno(0.45, 0.0, 1.0, cambiato_da=0.8), ">V<4"),
    (uno(0.4), "[V]4"),
    (uno(0.5, 0.2, 0.8, mosso=0.3), "[V]2-8"),
    (uno(0.5, 0.46, 0.54, mosso=0.08), "[V]5"),
    (uno(0.99, 0.95, 1.0, mosso=0.05), "[V]"),
    (uno(colore=ROSSO, colori=[VERDE, ROSSO], cambi_di_colore=1, colore_da=0.2), ">R<"),
    # Due colori, sempre nello stesso ordine; di più, o senza saperlo, X.
    (uno(colori=[VERDE, ROSSO], cambi_di_colore=4, colore_da=0.2), "{RV}"),
    (uno(colori=[ROSSO, VERDE], cambi_di_colore=4, colore_da=0.2), "{RV}"),
    (lampeggia(2.0, colori=[VERDE, ROSSO], cambi_di_colore=6, colore_da=0.1), "(RV)2"),
    (uno(colori=[VERDE, ROSSO, BLU], colore=BLU, cambi_di_colore=5, colore_da=0.2), "{X}"),
    (uno(0.0, basi=[VERDE, ROSSO]), "x"),
    (uno(basi=[], colori=[], colore=None), "[X]"),
])
def test_il_segno_braille_di_un_led(dato, segno):
    assert led.riga_braille({"led": [dato]}, None, led.Memoria(), 100.0) == segno


def test_ogni_colore_ha_la_sua_lettera():
    lettere = led.lettere_dei_colori()
    assert len(set(lettere.values())) == len(lettere) == 9 and "X" not in lettere.values()
    assert all(lettera.lower() in colore for colore, lettera in lettere.items())
    for colore in ("#ffffff", "#ff0000", "#ff9900", "#ffee00", "#00ff00", "#00ffff", "#0000ff", "#d52bed", "#ff69b4"):
        assert led.nome_colore(colore) in lettere


def test_la_riga_braille_ricorda_trenta_secondi():
    memoria, basi = led.Memoria(), [VERDE, ROSSO]

    def riga(dato, ora):
        return led.riga_braille({"led": [dato]}, None, memoria, ora)
    spento = uno(0.0, basi=basi)
    assert riga(spento, 0.0) == "x"
    assert riga(uno(colore=ROSSO, basi=basi), 1.0) == "[R]"
    # Il colore di un LED a più colori resta l'ultimo visto; dopo trenta secondi la lettera torna minuscola.
    assert riga(spento, 5.0) == "R" == riga(spento, 31.0)
    assert riga(spento, 31.1) == "r"
    # Un lampo fra due letture conta da quando è finito.
    assert riga(uno(0.0, 0.0, 1.0, basi=basi, colori=[ROSSO], cambiato_da=3.0), 50.0) == "R"
    assert riga(spento, 77.0) == "R" and riga(spento, 77.1) == "r"
    # Con un altro numero di LED il pannello è cambiato, e si ricomincia.
    assert led.riga_braille({"led": [spento, spento]}, None, memoria, 78.0) == "xx"


def test_la_riga_braille_segue_le_righe_del_display():
    """Lo stesso ordine dell'area Display: prima i LED col nome, poi le file."""
    fila = [uno(1.0 if n == 1 else 0.0, colore=BIANCO, x=20.0 * n, y=50.0) for n in range(4)]
    dati = {"led": [*fila, uno(nome="Run"), uno(0.0, nome="Reset", colore=ROSSO)]}
    assert [riga.split(":")[0] for riga in led.righe(dati)] == ["Run", "Reset", *(f"Fila di 4 LED, {posto}" for posto in ("primo", "secondo", "terzo", "quarto"))]
    assert led.riga_braille(dati, None, led.Memoria(), 0.0) == "[V]rb[B]bb"


def test_i_blocchi_della_riga_braille():
    def riga(*elenco):
        return led.riga_braille({"led": [{**dato, "nome": f"L{n}"} for n, dato in enumerate(elenco)]}, None, led.Memoria(), 0.0)
    assert led.riga_braille({}, None, led.Memoria(), 0.0) == ""
    # Tredici LED fissi fanno 39 caratteri: il quattordicesimo comincia al carattere 41.
    assert riga(*[uno()] * 13) == "[V]" * 13
    assert riga(*[uno()] * 14) == "[V]" * 13 + " " + "[V]"
    assert riga(*[uno(0.0)] * 120) == "v" * 120
    # Chi non ci sta si conta, e la riga non passa mai i tre blocchi.
    assert riga(*[uno(0.0)] * 121) == "v" * 118 + "+3"
    lunga = riga(*[uno()] * 60)
    assert len(lunga) <= 120 and lunga.endswith("+22") and lunga.count("[V]") == 38
