// L'analisi di una finestra di campioni di un canale: non usa niente di Rack.
// Dalla 2.24.0, issue 19 di Gabriele.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>


struct Analisi {
	bool valida = false;
	float adesso = 0.f;
	float minimo = 0.f;
	float massimo = 0.f;
	double media = 0.0;
	int salite = 0;
	// In hertz, o zero se il segnale non si ripete uguale nella finestra.
	double frequenza = 0.0;
	bool dueLivelli = false;
};


// Il periodo, in campioni, dai momenti in cui il segnale passa verso l'alto o verso il basso. Un suono
// ricco può passare più volte in un periodo solo: si cerca il gruppo più piccolo di intervalli, da uno a otto,
// che si ripete uguale. Zero se non se ne trova nessuno: allora non è una frequenza, e non si dice.
inline double periodo(const std::vector<double>& passaggi) {
	size_t intervalli = passaggi.size() < 2 ? 0 : passaggi.size() - 1;
	for (size_t k = 1; k <= 8 && 2 * k <= intervalli; k++) {
		size_t confronti = 0;
		size_t uguali = 0;
		for (size_t i = 0; i + 2 * k < passaggi.size(); i++) {
			double primo = passaggi[i + k] - passaggi[i];
			double secondo = passaggi[i + 2 * k] - passaggi[i + k];
			confronti++;
			if (std::fabs(primo - secondo) <= std::max(1.0, 0.03 * std::max(primo, secondo)))
				uguali++;
		}
		if (confronti > 0 && uguali * 20 >= confronti * 19) {
			size_t gruppi = intervalli / k;
			return (passaggi[gruppi * k] - passaggi[0]) / gruppi;
		}
	}
	return 0.0;
}


inline Analisi analizza(const float* v, size_t quanti, double campionamento) {
	Analisi a;
	if (quanti == 0)
		return a;
	a.minimo = a.massimo = v[0];
	for (size_t i = 0; i < quanti; i++) {
		if (!std::isfinite(v[i]))
			return a;
		a.minimo = std::min(a.minimo, v[i]);
		a.massimo = std::max(a.massimo, v[i]);
		a.media += v[i];
	}
	a.media /= quanti;
	a.adesso = v[quanti - 1];
	a.valida = true;
	float ampiezza = a.massimo - a.minimo;
	if (ampiezza < 0.01f)
		return a;
	// I passaggi per la metà, con un'isteresi di un decimo dell'ampiezza per parte: un po' di rumore non li
	// moltiplica. Il momento si interpola fra due campioni.
	float meta = (a.massimo + a.minimo) / 2.f;
	float isteresi = ampiezza * 0.1f;
	std::vector<double> su, giu;
	double ultimo = 0.0;
	bool passato = false;
	size_t agliEstremi = 0;
	float vicino = std::max(0.02f, ampiezza * 0.02f);
	bool sopra = v[0] > meta;
	// Prima di contare, il segnale dev'essere stato davvero da una parte.
	bool sicuro = std::fabs(v[0] - meta) > isteresi;
	for (size_t i = 0; i < quanti; i++) {
		if (v[i] - a.minimo <= vicino || a.massimo - v[i] <= vicino)
			agliEstremi++;
		if (i > 0 && (v[i - 1] > meta) != (v[i] > meta)) {
			ultimo = (i - 1) + (meta - v[i - 1]) / (double) (v[i] - v[i - 1]);
			passato = true;
		}
		if (!sicuro) {
			if (std::fabs(v[i] - meta) > isteresi) {
				sicuro = true;
				sopra = v[i] > meta;
			}
			continue;
		}
		if (!sopra && v[i] > meta + isteresi) {
			sopra = true;
			su.push_back(passato ? ultimo : (double) i);
		}
		else if (sopra && v[i] < meta - isteresi) {
			sopra = false;
			giu.push_back(passato ? ultimo : (double) i);
		}
	}
	a.salite = (int) su.size();
	a.dueLivelli = agliEstremi * 100 >= quanti * 97;
	double campioni = periodo(su);
	if (campioni <= 0.0)
		campioni = periodo(giu);
	// Un'onda lenta sta nella finestra una volta e mezza: il periodo è buono se le salite e le discese
	// dicono lo stesso.
	if (campioni <= 0.0 && su.size() == 2 && giu.size() == 2) {
		double primo = su[1] - su[0];
		double secondo = giu[1] - giu[0];
		if (std::fabs(primo - secondo) <= 0.03 * std::max(primo, secondo))
			campioni = (primo + secondo) / 2.0;
	}
	if (campioni > 0.0)
		a.frequenza = campionamento / campioni;
	return a;
}
