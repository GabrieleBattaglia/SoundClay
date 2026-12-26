"""La frequenza che dice F8 dev'essere vera, o non dirsi: prove di bridge/src/misure.hpp, compilato qui.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).

Senza il compilatore del ponte, MinGW64 di MSYS2, la prova si salta: è il computer di chi usa SoundClay, e non
quello di chi compila il ponte.
"""

import os
import subprocess

import pytest

COMPILATORE = r"C:\msys64\mingw64\bin\g++.exe"
SORGENTI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bridge", "src")
PROGRAMMA = r"""
#include "misure.hpp"
#include <cstdio>
#include <functional>
static const double SR = 48000, T = 6.283185307179586;
// Un numero a caso fra 0 e 1, sempre lo stesso per lo stesso posto.
static double caso(long long n) {
	unsigned long long x = (unsigned long long) n * 2654435761ULL + 40503ULL;
	x ^= x >> 13; x *= 0x9E3779B97F4A7C15ULL; x ^= x >> 31;
	return (x % 100000) / 100000.0;
}
static double fase(double x) { return x - std::floor(x); }
// Cento finestre di quattro decimi dello stesso segnale: quante hanno una frequenza, la più bassa e la più alta.
static void prova(const char* nome, std::function<double(double)> f) {
	int quante = 0; double minima = 1e9, massima = 0;
	for (int p = 0; p < 100; p++) {
		double inizio = p * 0.377; std::vector<float> v;
		for (int i = 0; i < SR * 0.4; i++) v.push_back((float) f(inizio + i / SR));
		Analisi a = analizza(v.data(), v.size(), SR);
		if (a.frequenza > 0) { quante++; minima = std::min(minima, a.frequenza); massima = std::max(massima, a.frequenza); }
	}
	printf("%s;%d;%.3f;%.3f\n", nome, quante, quante ? minima : 0, massima);
}
int main() {
	auto seno = [](double hz, double t) { return 5 * std::sin(T * hz * t); };
	auto sega = [](double hz, double t) { return 10 * fase(hz * t) - 5; };
	prova("seno", [&](double t) { return seno(261.63, t); });
	prova("sega acuta", [&](double t) { return sega(3520, t); });
	prova("vicino al limite", [&](double t) { return seno(19000, t); });
	prova("aperto da un gate", [&](double t) { return fase(t * 4) < .3 ? seno(440, t) : 0; });
	prova("che decade", [&](double t) { return seno(440, t) * std::exp(-fase(t * 4) / 4 / .06); });
	prova("col rumore", [&](double t) { return seno(440, t) + 2 * caso((long long) std::floor(t * SR)); });
	prova("con l'ottava sotto", [&](double t) { return seno(220, t) + .8 * seno(110, t); });
	prova("ricca", [&](double t) { return seno(110, t) + 1.8 * seno(330, t) + 1.2 * seno(550, t); });
	prova("vibrato", [&](double t) { return 5 * std::sin(T * 440 * t + 2 * std::sin(T * 6 * t)); });
	prova("clock", [&](double t) { return fase(t * 20) < .5 ? 10. : 0.; });
	prova("nota che cambia", [&](double t) { return seno(fase(t * 2.5) < .5 ? 440 : 660, t); });
	prova("accordo", [&](double t) { return seno(261.6, t) + seno(329.6, t) + seno(392, t); });
	prova("arpeggio", [&](double t) { double n[] = {262, 330, 392}; return seno(n[(int) (t * 8) % 3], t); });
	prova("rumore", [&](double t) { return caso((long long) std::floor(t * SR)); });
	prova("gate a caso", [&](double t) { return caso((long long) std::floor(t * 8)) < .5 ? 10. : 0.; });
	prova("fermo", [&](double) { return 1.25; });
}
"""


@pytest.mark.skipif(not os.path.isfile(COMPILATORE), reason="manca il compilatore del ponte")
def test_la_frequenza_e_vera_o_non_si_dice(tmp_path):
    (tmp_path / "prova.cpp").write_text(PROGRAMMA, encoding="utf-8")
    ambiente = {**os.environ, "PATH": os.path.dirname(COMPILATORE) + os.pathsep + os.environ["PATH"]}
    programma = tmp_path / "prova.exe"
    subprocess.run([COMPILATORE, "-std=c++17", "-O2", "-I", SORGENTI, "-o", str(programma), str(tmp_path / "prova.cpp"), "-static"], check=True, env=ambiente)  # noqa: S603 - il compilatore del ponte
    righe = subprocess.run([str(programma)], check=True, capture_output=True, text=True, env=ambiente).stdout.splitlines()  # noqa: S603 - il programma compilato qui sopra
    esiti = {nome: (int(quante), float(minima), float(massima)) for nome, quante, minima, massima in (r.split(";") for r in righe)}
    for nome, hz, errore in (("seno", 261.63, 0.001), ("sega acuta", 3520, 0.001), ("vicino al limite", 19000, 0.001), ("aperto da un gate", 440, 0.002), ("che decade", 440, 0.002),
                             ("col rumore", 440, 0.01), ("con l'ottava sotto", 110, 0.002), ("ricca", 110, 0.002), ("vibrato", 440, 0.02), ("clock", 20, 0.002)):
        quante, minima, massima = esiti.pop(nome)
        assert quante == 100 and hz * (1 - errore) <= minima <= massima <= hz * (1 + errore), (nome, quante, minima, massima)
    # Quello che non ha una frequenza sola non ne dice nessuna.
    assert {nome: quante for nome, (quante, *_altro) in esiti.items()} == dict.fromkeys(("nota che cambia", "accordo", "arpeggio", "rumore", "gate a caso", "fermo"), 0)
