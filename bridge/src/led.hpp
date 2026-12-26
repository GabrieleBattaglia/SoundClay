// L'analisi di un LED del pannello: quanto è acceso, di che colore, e se lampeggia. Non usa niente di Rack.
// Dalla 2.28.0, chiesta da Gabriele per F9.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <utility>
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
	// Le luminosità, da zero a uno, come si vedono sullo schermo.
	float adesso = 0.f;
	float minimo = 0.f;
	float massimo = 0.f;
	// Quanto si è mosso nell'ultimo mezzo secondo, o nell'ultimo secondo e mezzo se in tutto quel tempo non si è mai
	// fermato; e fra quanto e quanto è stato nell'ultimo secondo e mezzo.
	float mosso = 0.f;
	float minimoOra = 0.f;
	float massimoOra = 0.f;
	int salite = 0;
	int discese = 0;
	// Quante volte si accende al secondo, o zero se non si è acceso o spento almeno due volte. intervalli dice su
	// quanti lampi è fatto il conto: con uno solo non si può sapere se è regolare.
	double frequenza = 0.0;
	int intervalli = 0;
	bool regolare = false;
	// Da quanti secondi non si accende e non si spegne; meno uno se non l'ha mai fatto.
	double cambiatoDa = -1.0;
	// Quando è stato acceso, dal più vecchio: da quanti secondi fa a quanti secondi fa.
	std::vector<std::pair<double, double>> accensioni;
	// Dal più visto; vuoto se è rimasto spento. I colori di passaggio, fra uno e l'altro, non contano.
	std::vector<ColoreVisto> colori;
	int cambiDiColore = 0;
	double coloreDa = -1.0;
	// Il colore di adesso, se è acceso.
	bool acceso = false;
	ColoreLed colore;
};


// Sotto questa luminosità un LED è spento: tanti moduli lasciano un residuo mentre si spegne.
const float LED_SPENTO = 0.1f;
// Quanto deve cambiare la luminosità perché si parli di accendersi e spegnersi.
const float LED_CAMBIA = 0.25f;
// Un colore è fermo se in questo tempo, in secondi, non cambia: fra un colore e l'altro, chi si spegne piano ne passa
// altri, che nessuno ha voluto.
const double LED_COLORE_FERMO = 0.05;


inline float distanza(const ColoreLed& a, const ColoreLed& b) {
	return std::fabs(a.r - b.r) + std::fabs(a.g - b.g) + std::fabs(a.b - b.b);
}


inline float luceValida(float valore) {
	return std::isfinite(valore) ? std::min(1.f, std::max(0.f, valore)) : 0.f;
}


// Un LED con più colori ha una luce per colore, e quello che si vede è la loro somma a schermo. Il valore di una luce
// è il quadrato della luminosità: come ModuleLightWidget di Rack, se ne fa la radice prima di sommare. Il colore torna
// con la componente più forte a uno: la luminosità è a parte.
inline float sommaDiLuci(const float* luci, const std::vector<ColoreLed>& basi, ColoreLed& colore) {
	float buio = 1.f, r = 0.f, g = 0.f, b = 0.f;
	for (size_t k = 0; k < basi.size(); k++) {
		float quanto = std::sqrt(luceValida(luci[k]));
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


// Quando passa verso l'alto e verso il basso, con due soglie, perché un tremolio in mezzo non conti.
inline void passaggi(const std::vector<float>& livelli, float bassa, float alta, std::vector<size_t>& salite, std::vector<size_t>& discese) {
	bool su = livelli[0] >= (bassa + alta) / 2;
	for (size_t i = 1; i < livelli.size(); i++) {
		if (!su && livelli[i] >= alta) {
			su = true;
			salite.push_back(i);
		}
		else if (su && livelli[i] <= bassa) {
			su = false;
			discese.push_back(i);
		}
	}
}


// Le volte che la luce cresce o cala di LED_CAMBIA dall'ultimo punto basso o alto: vede anche i lampi fitti che non
// arrivano a spegnersi, quando una pausa ha abbassato il minimo di tutto il nastro.
inline void lampiFitti(const std::vector<float>& livelli, std::vector<size_t>& salite, std::vector<size_t>& discese) {
	float alto = livelli[0], basso = livelli[0];
	int verso = 0;
	for (size_t i = 1; i < livelli.size(); i++) {
		float v = livelli[i];
		alto = std::max(alto, v);
		basso = std::min(basso, v);
		if (verso >= 0 && v <= alto - LED_CAMBIA) {
			discese.push_back(i);
			verso = -1;
			basso = v;
		}
		else if (verso <= 0 && v >= basso + LED_CAMBIA) {
			salite.push_back(i);
			verso = 1;
			alto = v;
		}
	}
}


// Di quanto si muove la luce in un tratto.
inline float ampiezza(const std::vector<float>& livelli, size_t da, size_t a) {
	return *std::max_element(livelli.begin() + da, livelli.begin() + a) - *std::min_element(livelli.begin() + da, livelli.begin() + a);
}


// campioni ha una riga per istante, dal più vecchio, e in ogni riga una luce per colore, nell'ordine di basi.
// alSecondo è quante righe fanno un secondo.
inline AnalisiLed analizzaLed(const float* campioni, size_t righe, const std::vector<ColoreLed>& basi, double alSecondo) {
	AnalisiLed a;
	size_t larga = basi.size();
	if (righe == 0 || larga == 0)
		return a;
	std::vector<float> livelli(righe);
	std::vector<ColoreLed> visti(righe);
	for (size_t i = 0; i < righe; i++)
		livelli[i] = sommaDiLuci(campioni + i * larga, basi, visti[i]);
	// Un LED che si sta spegnendo in fretta è già spento: di ogni luce che cala conta dove si poserà, e non la
	// luminosità, o il colore, che ha di passaggio in questo istante.
	std::vector<float> posate(campioni + (righe - 1) * larga, campioni + righe * larga);
	bool cala = false;
	for (size_t k = 0; k < larga && righe > 3; k++) {
		float ora = std::sqrt(luceValida(posate[k]));
		if (std::sqrt(luceValida(campioni[(righe - 4) * larga + k])) - ora < 0.02f)
			continue;
		float minimo = ora;
		for (size_t i = 0; i < righe; i++)
			minimo = std::min(minimo, std::sqrt(luceValida(campioni[i * larga + k])));
		posate[k] = minimo < ora * 0.9f ? minimo * minimo : 0.f;
		cala = true;
	}
	a.adesso = sommaDiLuci(posate.data(), basi, a.colore);
	a.minimo = *std::min_element(livelli.begin(), livelli.end());
	a.massimo = *std::max_element(livelli.begin(), livelli.end());
	a.acceso = a.adesso >= LED_SPENTO;
	a.mosso = ampiezza(livelli, righe - std::min(righe, (size_t) (alSecondo / 2) + 1), righe);
	// Chi si muove piano ma senza fermarsi mai, come un LFO lento, non ha cambiato da poco: sta cambiando.
	size_t fetta = std::max<size_t>(2, (size_t) (alSecondo * 0.15)), ultime = std::min(righe, fetta * 10);
	bool maiFermo = righe >= fetta * 10;
	for (size_t f = 0; maiFermo && f < 10; f++)
		maiFermo = ampiezza(livelli, righe - (f + 1) * fetta, righe - f * fetta) >= 0.001f;
	if (maiFermo)
		a.mosso = ampiezza(livelli, righe - ultime, righe);
	a.minimoOra = *std::min_element(livelli.end() - ultime, livelli.end());
	a.massimoOra = *std::max_element(livelli.end() - ultime, livelli.end());

	float escursione = a.massimo - a.minimo;
	if (escursione >= LED_CAMBIA) {
		std::vector<size_t> salite, discese;
		passaggi(livelli, a.minimo + escursione * 0.4f, a.minimo + escursione * 0.6f, salite, discese);
		std::vector<size_t> su, giu;
		lampiFitti(livelli, su, giu);
		if (std::max(su.size(), giu.size()) > std::max(salite.size(), discese.size()) + 1) {
			salite.swap(su);
			discese.swap(giu);
		}
		a.salite = (int) salite.size();
		a.discese = (int) discese.size();
		size_t ultimo = std::max(salite.empty() ? 0 : salite.back(), discese.empty() ? 0 : discese.back());
		if (ultimo > 0)
			a.cambiatoDa = (righe - 1 - ultimo) / alSecondo;
		// Di chi si spegne piano le salite sono più nette: si usano le discese solo se se ne sono viste di più.
		const std::vector<size_t>& momenti = salite.size() >= discese.size() ? salite : discese;
		if (momenti.size() >= 2) {
			size_t corto = righe, lungo = 0;
			for (size_t i = 1; i < momenti.size(); i++) {
				corto = std::min(corto, momenti[i] - momenti[i - 1]);
				lungo = std::max(lungo, momenti[i] - momenti[i - 1]);
			}
			// Se da un po' non cambia più, il clock si è fermato: quello che lampeggiava non lampeggia adesso.
			if (righe - 1 - momenti.back() <= lungo * 1.8 + 2.0) {
				a.frequenza = alSecondo * (momenti.size() - 1) / (double) (momenti.back() - momenti.front());
				a.intervalli = (int) momenti.size() - 1;
				// Le righe sono a passi: a un lampeggio veloce si perdona un passo in più o in meno.
				a.regolare = lungo <= corto * 1.3 + 2.0;
			}
		}
		if (a.frequenza == 0.0 && (cala || maiFermo))
			a.cambiatoDa = cala ? 0.0 : -1.0;
		// Le accensioni, con una soglia più alta: di una luce che si spegne piano la coda non conta.
		salite.clear();
		discese.clear();
		passaggi(livelli, a.minimo + escursione * 0.7f, a.minimo + escursione * 0.8f, salite, discese);
		if (discese.size() > salite.size() || (discese.size() == salite.size() && !salite.empty() && discese[0] < salite[0]) || (salite.empty() && discese.empty()))
			salite.insert(salite.begin(), 0);
		for (size_t i = 0; i < salite.size(); i++)
			a.accensioni.push_back(std::make_pair((righe - 1 - salite[i]) / alSecondo, i < discese.size() ? (righe - 1 - discese[i]) / alSecondo : 0.0));
	}

	// I colori, solo mentre è acceso davvero: di un LED che si sta spegnendo non si vede quasi niente. E solo quelli
	// fermi, se ce ne sono; un LED che sfuma di continuo non ne ha, e allora valgono tutti.
	float soglia = std::max(LED_SPENTO, a.massimo * 0.5f);
	size_t passo = (size_t) std::max(1.0, LED_COLORE_FERMO * alSecondo);
	std::vector<bool> fermo(righe, false);
	size_t accesi = 0, fermi = 0;
	for (size_t i = 0; i < righe; i++) {
		if (livelli[i] < soglia)
			continue;
		bool prima = i >= passo && livelli[i - passo] >= soglia && distanza(visti[i], visti[i - passo]) < 0.06f;
		bool dopo = i + passo < righe && livelli[i + passo] >= soglia && distanza(visti[i], visti[i + passo]) < 0.06f;
		fermo[i] = prima || dopo;
		accesi++;
		fermi += fermo[i];
	}
	bool sfuma = fermi * 2 < accesi;
	// Un lampo di un altro colore può essere troppo breve per essere fermo: fra due momenti dello stesso colore, senza
	// buio in mezzo, il punto più lontano è un colore visto, se di lampi così ce ne sono almeno due.
	std::vector<size_t> lampi;
	size_t prima = righe, lontano = righe;
	for (size_t i = 0; i < righe && !sfuma; i++) {
		if (livelli[i] < soglia)
			prima = righe;
		else if (fermo[i]) {
			if (prima < righe && lontano < righe && distanza(visti[i], visti[prima]) < 0.35f && distanza(visti[lontano], visti[prima]) >= 0.35f)
				lampi.push_back(lontano);
			prima = i;
			lontano = righe;
		}
		else if (prima < righe && (lontano == righe || distanza(visti[i], visti[prima]) > distanza(visti[lontano], visti[prima])))
			lontano = i;
	}
	if (lampi.size() >= 2)
		for (size_t lampo : lampi)
			fermo[lampo] = true;
	// I tratti di un colore solo, con quando comincia e quanto dura.
	struct Tratto {
		size_t quale;
		size_t inizio;
		size_t quante;
	};
	std::vector<ColoreLed> tinte;
	// Di ogni colore si mostra il momento più luminoso: più debole, verde e rosso insieme passano dal giallo all'arancione.
	std::vector<size_t> migliori;
	std::vector<Tratto> veri;
	for (size_t i = 0; i < righe; i++) {
		if (livelli[i] < soglia || !(fermo[i] || sfuma))
			continue;
		size_t c = 0;
		while (c < tinte.size() && distanza(tinte[c], visti[i]) >= 0.35f)
			c++;
		if (c == tinte.size()) {
			if (tinte.size() >= 8)
				continue;
			tinte.push_back(visti[i]);
			migliori.push_back(i);
		}
		if (livelli[i] > livelli[migliori[c]])
			migliori[c] = i;
		if (veri.empty() || veri.back().quale != c)
			veri.push_back(Tratto{c, i, 0});
		veri.back().quante++;
	}
	// Appena cambiato, il colore di adesso non è ancora fermo: se è un altro si dice lo stesso.
	bool appena = a.acceso && !veri.empty() && distanza(a.colore, tinte[veri.back().quale]) >= 0.35f;
	if (appena && veri.size() == 1) {
		tinte.push_back(a.colore);
		migliori.push_back(righe - 1);
		veri.push_back(Tratto{tinte.size() - 1, righe - 1, 1});
	}
	accesi = 0;
	std::vector<size_t> quanti(tinte.size(), 0);
	for (const Tratto& t : veri) {
		quanti[t.quale] += t.quante;
		accesi += t.quante;
	}
	for (size_t c = 0; c < tinte.size(); c++) {
		if (quanti[c] == 0)
			continue;
		ColoreVisto visto;
		visto.colore = c + 1 == tinte.size() && appena ? tinte[c] : visti[migliori[c]];
		visto.parte = quanti[c] / (float) accesi;
		a.colori.push_back(visto);
	}
	std::stable_sort(a.colori.begin(), a.colori.end(), [](const ColoreVisto& x, const ColoreVisto& y) { return x.parte > y.parte; });
	if (veri.size() > 1) {
		a.cambiDiColore = (int) veri.size() - 1;
		a.coloreDa = appena ? 0.0 : (righe - 1 - veri.back().inizio) / alSecondo;
	}
	a.minimo = std::min(a.minimo, a.adesso);
	return a;
}
