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


// Il periodo, in campioni, dai momenti in cui il segnale passa verso l'alto o verso il basso. Un suono ricco può
// passare più volte in un periodo solo: si cerca il gruppo più piccolo di intervalli, da uno a otto, che si ripete,
// e per crederci la forma d'onda, spostata di un periodo, dev'essere quasi la stessa. Le pause fra una nota e
// l'altra restano fuori dal conto; due note diverse, un accordo o un rumore non danno niente: allora non c'è una
// frequenza da dire, e non si dice.
struct Periodo {
	double campioni = 0.0;
	// Quanti gruppi l'hanno confermato: con pochi serve un'altra prova.
	size_t gruppi = 0;
};


inline bool vicini(double uno, double altro, double tolleranza) {
	return std::fabs(uno - altro) <= std::max(0.5, tolleranza * std::max(uno, altro));
}


// Quanto cambia la forma d'onda dopo quel numero di campioni, anche non intero: zero se è la stessa, intorno a uno
// e mezzo se non c'entra niente. È la differenza media, sul movimento medio del segnale. Fra due campioni basta una
// retta; per i suoni acuti, che in un periodo ne hanno pochi, serve la curva vera, con sedici campioni intorno.
inline double differenza(const float* v, size_t quanti, double media, double campioni, bool curva = false) {
	size_t passo = (size_t) campioni;
	double resto = campioni - (double) passo;
	if (passo == 0 || passo + 9 >= quanti)
		return 9.0;
	double pesi[16];
	for (int p = 0; curva && p < 16; p++) {
		double x = 3.14159265358979 * (p - 7 - resto);
		pesi[p] = (std::fabs(x) < 1e-9 ? 1.0 : std::sin(x) / x) * (0.5 + 0.5 * std::cos(x / 8.5));
	}
	double diverso = 0.0;
	double mosso = 0.0;
	size_t salto = std::max<size_t>(1, (quanti - passo) / (curva ? 1000 : 4000));
	for (size_t i = curva ? 8 : 0; i + passo + 9 < quanti; i += salto) {
		double dopo = 0.0;
		if (curva) {
			for (int p = 0; p < 16; p++)
				dopo += pesi[p] * v[i + passo + p - 7];
		}
		else {
			dopo = v[i + passo] * (1.0 - resto) + v[i + passo + 1] * resto;
		}
		diverso += std::fabs(dopo - v[i]);
		mosso += std::fabs(v[i] - media);
	}
	return mosso > 0.0 ? diverso / mosso : 9.0;
}


const double QUASI_UGUALE = 0.35;


// Rack si compila in C++11, che std::gcd non ce l'ha.
inline int divisoreComune(int a, int b) {
	return b == 0 ? a : divisoreComune(b, a % b);
}


// Se la forma d'onda si ripete dopo quel periodo. Quando il periodo è di pochi campioni, o l'onda ha dei fronti
// ripidi, fra un campione e l'altro non si sa bene che cosa c'è: allora si guarda dopo due multipli che cadono
// quasi su un campione intero. Devono essere primi fra loro: se un'onda si ripete dopo tre periodi e dopo quattro
// si ripete anche dopo uno, mentre dopo due e quattro no, e sarebbe l'ottava sbagliata.
inline bool siRipete(const float* v, size_t quanti, double media, double campioni) {
	if (differenza(v, quanti, media, campioni, campioni < 8.0) < QUASI_UGUALE)
		return true;
	// Più il periodo è corto, più multipli servono per trovarne due buoni; durano comunque pochi millesimi di secondo.
	int multipli = campioni < 8.0 ? 48 : 12;
	int scelti[2] = {0, 0};
	for (int quale = 0; quale < 2; quale++) {
		double migliore = 1.0;
		for (int volte = 1; volte <= multipli; volte++) {
			if (campioni * volte * 2 > quanti || (quale == 1 && divisoreComune(volte, scelti[0]) != 1))
				continue;
			double errore = std::fabs(campioni * volte - std::round(campioni * volte));
			if (errore < migliore - 1e-9) {
				migliore = errore;
				scelti[quale] = volte;
			}
		}
		if (scelti[quale] == 0 || differenza(v, quanti, media, std::round(campioni * scelti[quale])) >= QUASI_UGUALE)
			return false;
		// Uno solo basta, se è il periodo stesso.
		if (scelti[quale] == 1)
			return true;
	}
	return true;
}


// Un accordo si ripete quasi, dopo pochi periodi della sua nota più bassa, e poi se ne allontana. Se il periodo
// viene da un gruppo di passaggi, un ciclo dev'essere quasi uguale anche all'ottavo dopo, o a quanti ce ne stanno in
// mezza finestra. Si confrontano i cicli veri, da un passaggio all'altro, ognuno sulla sua durata e sulla sua
// ampiezza: così un vibrato, o una nota che si spegne, non contano.
inline bool restaUguale(const std::vector<double>& passaggi, size_t k, const float* v, size_t quanti, double media, double campioni) {
	const int PUNTI = 64;
	size_t volte = (size_t) std::max(1, std::min(8, (int) (quanti / 2 / campioni)));
	std::vector<double> diversi;
	auto ciclo = [&](size_t i, double* punti) {
		double dura = passaggi[i + k] - passaggi[i];
		if (!vicini(dura, campioni, 0.05))
			return false;
		double mosso = 0.0;
		for (int p = 0; p < PUNTI; p++) {
			double dove = passaggi[i] + dura * p / PUNTI;
			size_t sotto = std::min((size_t) dove, quanti - 2);
			punti[p] = v[sotto] * (1.0 - (dove - sotto)) + v[sotto + 1] * (dove - sotto) - media;
			mosso += std::fabs(punti[p]) / PUNTI;
		}
		for (int p = 0; p < PUNTI && mosso > 0.0; p++)
			punti[p] /= mosso;
		return mosso > 0.0;
	};
	double uno[PUNTI], altro[PUNTI];
	for (size_t i = 0; i + (volte + 1) * k < passaggi.size(); i++) {
		if (!ciclo(i, uno) || !ciclo(i + volte * k, altro))
			continue;
		double diverso = 0.0;
		for (int p = 0; p < PUNTI; p++)
			diverso += std::fabs(uno[p] - altro[p]) / PUNTI;
		diversi.push_back(diverso);
	}
	if (diversi.empty())
		return false;
	std::nth_element(diversi.begin(), diversi.begin() + diversi.size() / 2, diversi.end());
	return diversi[diversi.size() / 2] < QUASI_UGUALE;
}


inline Periodo periodo(const std::vector<double>& passaggi, const float* v, size_t quanti, double media) {
	size_t intervalli = passaggi.size() < 2 ? 0 : passaggi.size() - 1;
	for (size_t k = 1; k <= 8 && 2 * k <= intervalli; k++) {
		std::vector<double> gruppi;
		for (size_t i = 0; i + k < passaggi.size(); i++)
			gruppi.push_back(passaggi[i + k] - passaggi[i]);
		// Ogni gruppo dura quasi come quello che lo segue?
		size_t regolari = 0;
		for (size_t i = 0; i + k < gruppi.size(); i++)
			regolari += vicini(gruppi[i], gruppi[i + k], 0.03) ? 1 : 0;
		if (regolari * 4 < (gruppi.size() - k) * 3)
			continue;
		// E quasi tutti come quello di mezzo? Se no la frequenza cambia, e non ce n'è una da dire: gruppi più lunghi
		// farebbero solo la media.
		std::vector<double> ordinati = gruppi;
		std::nth_element(ordinati.begin(), ordinati.begin() + ordinati.size() / 2, ordinati.end());
		double mediana = ordinati[ordinati.size() / 2];
		size_t uguali = 0;
		double somma = 0.0;
		size_t precisi = 0;
		for (double gruppo : gruppi) {
			uguali += vicini(gruppo, mediana, 0.05) ? 1 : 0;
			// Un'onda dai fronti netti passa da un campione all'altro, e i suoi intervalli si alternano: 54, 55, 54.
			if (std::fabs(gruppo - mediana) <= std::max(1.05, 0.01 * mediana)) {
				somma += gruppo;
				precisi++;
			}
		}
		if (uguali * 4 < gruppi.size() * 3)
			break;
		if (siRipete(v, quanti, media, somma / precisi) && (k == 1 || restaUguale(passaggi, k, v, quanti, media, somma / precisi))) {
			Periodo trovato;
			trovato.campioni = somma / precisi;
			trovato.gruppi = uguali;
			// Col rumore i passaggi ballano, e ne servono di più perché sembrino regolari: il periodo vero può
			// essere una parte di quello trovato.
			for (size_t parti = k; parti > 1; parti--) {
				if (siRipete(v, quanti, media, somma / precisi / parti)) {
					trovato.campioni = somma / precisi / parti;
					break;
				}
			}
			return trovato;
		}
	}
	return Periodo();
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
	Periodo salendo = periodo(su, v, quanti, a.media);
	Periodo scendendo = periodo(giu, v, quanti, a.media);
	Periodo migliore = salendo.gruppi >= scendendo.gruppi ? salendo : scendendo;
	double campioni = 0.0;
	if (migliore.gruppi >= 4) {
		campioni = migliore.campioni;
	}
	else if (!a.dueLivelli) {
		// Un'onda lenta sta nella finestra poche volte: il periodo è buono se le salite e le discese dicono lo
		// stesso. Con due livelli non basta: i passi a caso di una sequenza cadono anche loro su una griglia.
		if (salendo.gruppi > 0 && scendendo.gruppi > 0 && vicini(salendo.campioni, scendendo.campioni, 0.03))
			campioni = (salendo.campioni + scendendo.campioni) / 2.0;
		else if (salendo.gruppi > 0 && giu.size() == 2 && vicini(salendo.campioni, giu[1] - giu[0], 0.03))
			campioni = salendo.campioni;
		else if (scendendo.gruppi > 0 && su.size() == 2 && vicini(scendendo.campioni, su[1] - su[0], 0.03))
			campioni = scendendo.campioni;
		else if (su.size() == 2 && giu.size() == 2 && vicini(su[1] - su[0], giu[1] - giu[0], 0.03) && siRipete(v, quanti, a.media, su[1] - su[0]))
			campioni = (su[1] - su[0] + giu[1] - giu[0]) / 2.0;
	}
	if (campioni > 0.0)
		a.frequenza = campionamento / campioni;
	return a;
}
