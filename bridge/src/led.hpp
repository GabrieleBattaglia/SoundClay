// L'analisi di un LED del pannello: quanto è acceso, di che colore, e se lampeggia. Non usa niente di Rack.
// Dalla 2.28.0, chiesta da Gabriele per F9.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <vector>


struct ColoreLed {
	float r = 0.f;
	float g = 0.f;
	float b = 0.f;
	ColoreLed() {}
	ColoreLed(float r, float g, float b) : r(r), g(g), b(b) {}
};


// Un colore visto mentre il LED era acceso, e per quanta parte di quel tempo.
struct ColoreVisto {
	ColoreLed colore;
	float parte = 0.f;
};


struct AnalisiLed {
	float adesso = 0.f;
	float minimo = 0.f;
	float massimo = 0.f;
	int salite = 0;
	int discese = 0;
	// Quante volte si accende al secondo, o zero se non si è acceso o spento almeno due volte.
	double frequenza = 0.0;
	bool regolare = false;
	// Da quanti secondi non si accende e non si spegne; meno uno se non l'ha mai fatto.
	double cambiatoDa = -1.0;
	// Dal più visto; vuoto se è rimasto spento.
	std::vector<ColoreVisto> colori;
	// Il colore di adesso, se è acceso.
	bool acceso = false;
	ColoreLed colore;
};


// Sotto questa luminosità un LED è spento: tanti moduli lasciano un residuo mentre si spegne.
const float LED_SPENTO = 0.04f;
// Quanto deve cambiare la luminosità perché si parli di accendersi e spegnersi.
const float LED_CAMBIA = 0.25f;


inline float luceValida(float valore) {
	return std::isfinite(valore) ? std::min(1.f, std::max(0.f, valore)) : 0.f;
}


// Un LED con più colori ha una luce per colore, e quello che si vede è la loro somma a schermo, come la fa Rack.
// Il colore torna con la componente più forte a uno: la luminosità è a parte.
inline float sommaDiLuci(const float* luci, const std::vector<ColoreLed>& basi, ColoreLed& colore) {
	float buio = 1.f, r = 0.f, g = 0.f, b = 0.f;
	for (size_t k = 0; k < basi.size(); k++) {
		float quanto = luceValida(luci[k]);
		buio *= 1.f - quanto;
		float kr = basi[k].r * quanto, kg = basi[k].g * quanto, kb = basi[k].b * quanto;
		r += kr - r * kr;
		g += kg - g * kg;
		b += kb - b * kb;
	}
	float forte = std::max(r, std::max(g, b));
	if (forte > 0.f)
		colore = ColoreLed(r / forte, g / forte, b / forte);
	return 1.f - buio;
}


// campioni ha una riga per istante, dal più vecchio, e in ogni riga una luminosità per colore, nell'ordine di basi.
// al_secondo è quante righe fanno un secondo.
inline AnalisiLed analizzaLed(const float* campioni, size_t righe, const std::vector<ColoreLed>& basi, double al_secondo) {
	AnalisiLed a;
	size_t larga = basi.size();
	if (righe == 0 || larga == 0)
		return a;
	std::vector<float> livelli(righe);
	std::vector<ColoreLed> visti(righe);
	for (size_t i = 0; i < righe; i++)
		livelli[i] = sommaDiLuci(campioni + i * larga, basi, visti[i]);
	a.adesso = livelli[righe - 1];
	a.minimo = *std::min_element(livelli.begin(), livelli.end());
	a.massimo = *std::max_element(livelli.begin(), livelli.end());
	a.acceso = a.adesso >= LED_SPENTO;
	a.colore = visti[righe - 1];

	// Quando si accende e quando si spegne, con due soglie, perché un tremolio in mezzo non conti.
	float escursione = a.massimo - a.minimo;
	if (escursione >= LED_CAMBIA) {
		float alta = a.minimo + escursione * 0.6f, bassa = a.minimo + escursione * 0.4f;
		std::vector<size_t> salite, discese;
		bool su = livelli[0] >= a.minimo + escursione * 0.5f;
		for (size_t i = 1; i < righe; i++) {
			if (!su && livelli[i] >= alta) {
				su = true;
				salite.push_back(i);
			}
			else if (su && livelli[i] <= bassa) {
				su = false;
				discese.push_back(i);
			}
		}
		a.salite = (int) salite.size();
		a.discese = (int) discese.size();
		// Chi si spegne piano ha le salite nette e le discese no: si contano le salite, se ce ne sono abbastanza.
		const std::vector<size_t>& momenti = salite.size() >= 2 ? salite : discese;
		size_t ultimo = std::max(salite.empty() ? 0 : salite.back(), discese.empty() ? 0 : discese.back());
		if (ultimo > 0)
			a.cambiatoDa = (righe - 1 - ultimo) / al_secondo;
		if (momenti.size() >= 2) {
			size_t corto = righe, lungo = 0;
			for (size_t i = 1; i < momenti.size(); i++) {
				corto = std::min(corto, momenti[i] - momenti[i - 1]);
				lungo = std::max(lungo, momenti[i] - momenti[i - 1]);
			}
			// Se da un po' non cambia più, il clock si è fermato: quello che lampeggiava non lampeggia adesso.
			if (righe - 1 - momenti.back() <= lungo * 1.8 + 2.0)
				a.frequenza = al_secondo * (momenti.size() - 1) / (double) (momenti.back() - momenti.front());
			// Le righe sono a passi: a un lampeggio veloce si perdona un passo in più o in meno.
			a.regolare = lungo <= corto * 1.3 + 2.0;
		}
	}

	// I colori, solo mentre è acceso davvero: di un LED che si sta spegnendo non si vede quasi niente.
	float soglia = std::max(LED_SPENTO, a.massimo * 0.3f);
	size_t accesi = 0;
	std::vector<size_t> quanti;
	for (size_t i = 0; i < righe; i++) {
		if (livelli[i] < soglia)
			continue;
		accesi++;
		size_t c = 0;
		for (; c < a.colori.size(); c++) {
			const ColoreLed& q = a.colori[c].colore;
			if (std::fabs(q.r - visti[i].r) + std::fabs(q.g - visti[i].g) + std::fabs(q.b - visti[i].b) < 0.35f)
				break;
		}
		if (c < a.colori.size())
			quanti[c]++;
		else if (a.colori.size() < 8) {
			ColoreVisto nuovo;
			nuovo.colore = visti[i];
			a.colori.push_back(nuovo);
			quanti.push_back(1);
		}
	}
	for (size_t c = 0; c < a.colori.size(); c++)
		a.colori[c].parte = quanti[c] / (float) accesi;
	std::stable_sort(a.colori.begin(), a.colori.end(), [](const ColoreVisto& x, const ColoreVisto& y) { return x.parte > y.parte; });
	return a;
}
