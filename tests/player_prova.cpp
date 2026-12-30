// Prove del cuore del Player, bridge/src/player.hpp, che gira da solo, un campione alla volta: le compila e le lancia
// test_player.py. I brani sono finti: valori costanti, così si vede chi suona, o una nota da misurare.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
#include "player.hpp"
#include <cstdio>
#include <cstdlib>
#include <map>
#include <set>
#include <thread>
using namespace player;
struct Finto : Lettore {
	int sr;
	long long quanti, dove = 0;
	double valore, hz, dichiarata;
	Finto(int s, double secondi, double v, double h, double d) : sr(s), quanti((long long) std::llround(secondi * s)), valore(v), hz(h), dichiarata(d) {}
	int frequenza() const override {
		return sr;
	}
	double durata() const override {
		return dichiarata;
	}
	int leggi(float* o, int n) override {
		int i = 0;
		for (; i < n && dove < quanti; i++, dove++) {
			float x = (float) (hz > 0 ? valore * std::sin(2 * PI * hz * dove / sr) : valore);
			o[2 * i] = x;
			o[2 * i + 1] = -x;
		}
		return i;
	}
	bool salta(double s) override {
		dove = std::min(quanti, (long long) (s * sr));
		return true;
	}
};
struct Tipo {
	int sr;
	double secondi, valore, hz, dichiarata;
	// Quanti secondi ci mette ad aprirsi: intanto il filo dell'audio va avanti da solo.
	double attesa;
};
static std::map<std::string, Tipo> dischi;
static std::function<void(double)> intanto;
static int aperture = 0;
static std::unique_ptr<Lettore> apri(const std::string& f, int& esito) {
	aperture++;
	auto t = dischi.find(f);
	if (t != dischi.end() && t->second.attesa > 0 && intanto) intanto(t->second.attesa);
	if (t == dischi.end() || t->second.sr < 0) {
		esito = MANCA;
		return std::unique_ptr<Lettore>();
	}
	if (t->second.sr == 0) {
		esito = NON_SI_LEGGE;
		return std::unique_ptr<Lettore>();
	}
	esito = BUONO;
	return std::unique_ptr<Lettore>(new Finto(t->second.sr, t->second.secondi, t->second.valore, t->second.hz, t->second.dichiarata));
}
struct Prova {
	Regista r;
	double sr = 48000, fade = 0;
	std::vector<float> s;
	long long t = 0;
	explicit Prova(uint32_t seme = 7) : r(apri, seme) {}
	void lista(const std::vector<std::string>& f, int64_t da = 1) {
		std::vector<Brano> b;
		for (size_t i = 0; i < f.size(); i++) {
			Brano x;
			x.id = da + i;
			x.file = f[i];
			b.push_back(x);
		}
		r.metti(b);
	}
	void gira(double secondi) {
		r.motore = sr;
		r.dissolvenza = (float) fade;
		for (long long i = 0, n = std::llround(secondi * sr); i < n; i++, t++) {
			if (t % 256 == 0) {
				intanto = [this](double s) { ascolta(s); };
				for (int g = 0; g < 4 && r.passo() == 1; g++) {}
				// L'altro filo: le sue attese non fermano nessuno.
				intanto = nullptr;
				r.misura(false);
			}
			ascolta(1 / sr);
		}
	}
	void ascolta(double secondi) {
		for (long long i = 0, n = std::llround(secondi * sr); i < n; i++) s.push_back(r.banco.avanti(fade, sr).canali[0]);
	}
	void fai(int tipo, int64_t n = 0) {
		r.premi(tipo, n);
	}
};
static int male = 0;
#define VERO(c, ...) do { if (!(c)) { male++; printf("MALE riga %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
// I tratti di valore costante nell'uscita: (valore, quanti campioni).
static std::vector<std::pair<float, long long>> tratti(const std::vector<float>& s) {
	std::vector<std::pair<float, long long>> r;
	for (float x : s) {
		x = std::round(x * 1000) / 1000;
		if (r.empty() || r.back().first != x) r.push_back({x, 0});
		r.back().second++;
	}
	return r;
}
// Le prove si dividono in parti, per farle girare insieme: quale, e quante.
static int parte = 0, parti = 1;
static bool mio() {
	static int quale = 0;
	return quale++ % parti == parte;
}
static void i_casi() {
	if (mio()) {
		// Senza dissolvenza i brani si toccano al campione.
		Prova p;
		p.lista({"a", "b", "c"});
		p.gira(.2);
		VERO(p.r.foto().stato == FERMO && p.r.foto().posto == 0, "all'inizio fermo sul primo, posto %d", p.r.foto().posto);
		VERO(p.r.foto().brani[1].durata == 1.5, "durate misurate");
		p.fai(PLAY);
		p.gira(5);
		auto t = tratti(p.s);
		VERO(t.size() == 5 && t[1].first == .1f && t[1].second == 48000 && t[2].second == 72000 && t[3].second == 48000, "tratti %d", (int) t.size());
		for (auto& x : t) printf("%.1fx%lld ", x.first, x.second);
		printf("\n");
		VERO(p.r.foto().stato == FERMO && p.r.foto().posto == 0, "alla fine fermo, sul primo");
		VERO(p.r.banco.buchi == 0, "buchi %u", p.r.banco.buchi.load());
	}
	if (mio()) {
		// Con mezzo secondo di dissolvenza: entra, si incrociano, e a meta' la forza e' la stessa.
		Prova p;
		p.fade = .5;
		p.lista({"a", "b", "c"});
		p.gira(.2);
		p.s.clear();
		p.fai(PLAY);
		p.gira(5);
		long long primo = 0;
		while (p.s[primo] == 0) primo++;
		long long ultimo = p.s.size() - 1;
		while (p.s[ultimo] == 0) ultimo--;
		double lungo = (ultimo - primo) / 48000.;
		VERO(std::fabs(lungo - 2.5) < .01, "dura %.3f", lungo);
		float m = p.s[primo + 24000 + 12000];
		VERO(std::fabs(m - .3 * std::sqrt(.5)) < .002, "a meta' %.4f", m);
		VERO(p.s[primo + 4800] < .05 && p.s[primo + 4800] > .02, "entrata %.3f", p.s[primo + 4800]);
	}
	if (mio()) {
		// Lo stop sfuma, un altro lo taglia; play mentre sfuma riprende da li'.
		Prova p;
		p.fade = 2;
		p.lista({"lungo"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(4);
		VERO(std::fabs(p.s.back() - .4) < 1e-3, "pieno");
		p.fai(STOP);
		p.gira(1);
		VERO(p.r.foto().stato == SI_FERMA && p.s.back() > .2 && p.s.back() < .35, "sfuma %.3f", p.s.back());
		p.fai(PLAY);
		p.gira(1.5);
		VERO(p.r.foto().stato == SUONA && std::fabs(p.s.back() - .4) < 1e-3, "ripreso %.3f", p.s.back());
		double pos = p.r.foto().posizione;
		VERO(std::fabs(pos - 6.5) < .1, "posizione %.2f", pos);
		p.fai(STOP);
		p.gira(.3);
		p.fai(STOP);
		p.gira(.1);
		VERO(p.r.foto().stato == FERMO && p.s.back() == 0, "fermo subito, stato %d", p.r.foto().stato);
		p.fai(PLAY);
		p.gira(.2);
		VERO(p.r.foto().posizione < .3, "da capo");
		p.fai(STOP);
		p.gira(3);
		VERO(p.r.foto().stato == FERMO && p.s.back() == 0, "fermo");
	}
	if (mio()) {
		// La pausa tiene il posto.
		Prova p;
		p.lista({"lungo"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(1);
		p.fai(PAUSA);
		p.gira(1);
		double a = p.r.foto().posizione;
		VERO(p.r.foto().stato == IN_PAUSA && p.s.back() == 0, "pausa");
		p.gira(2);
		VERO(p.r.foto().posizione == a, "tenuto");
		p.fai(PLAY);
		p.gira(.5);
		VERO(p.r.foto().stato == SUONA && std::fabs(p.r.foto().posizione - a - .5) < .03 && p.s.back() == .4f, "ripreso");
		p.fai(PAUSA);
		p.gira(.2);
		p.fai(SUCCESSIVO);
		p.gira(.2);
		VERO(p.r.foto().stato == IN_PAUSA, "un brano solo, senza ripeti non c'e' il successivo");
		p.fai(STOP);
		p.gira(.2);
		VERO(p.r.foto().stato == FERMO, "stop dalla pausa");
	}
	if (mio()) {
		// Successivo e precedente, e i tre secondi.
		Prova p;
		p.lista({"lungo", "lungo2", "lungo"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(1);
		p.fai(SUCCESSIVO);
		p.gira(1);
		VERO(p.r.foto().posto == 1 && p.s.back() == .5f, "successivo");
		p.fai(PRECEDENTE);
		p.gira(1);
		VERO(p.r.foto().posto == 0, "precedente entro tre secondi");
		p.fai(SUCCESSIVO);
		p.gira(4);
		p.fai(PRECEDENTE);
		p.gira(1);
		VERO(p.r.foto().posto == 1 && p.r.foto().posizione < 1.1, "dopo, ricomincia: posto %d a %.1f", p.r.foto().posto, p.r.foto().posizione);
		p.fai(SUCCESSIVO);
		p.fai(SUCCESSIVO);
		p.gira(1);
		VERO(p.r.foto().posto == 2, "in fondo resta");
		p.r.ripeti = true;
		p.fai(SUCCESSIVO);
		p.gira(1);
		VERO(p.r.foto().posto == 0, "col ripeti torna al primo");
		p.fai(STOP);
		p.gira(.2);
		p.fai(SUCCESSIVO);
		p.gira(.2);
		VERO(p.r.foto().posto == 1 && p.r.foto().stato == FERMO && p.s.back() == 0, "da fermo sceglie");
		p.fai(PLAY);
		p.gira(.3);
		VERO(p.s.back() == .5f, "e play suona quello");
		p.r.comanda(VAI_AL_BRANO, 3);
		p.gira(.3);
		VERO(p.r.foto().posto == 2, "vai");
		p.fai(VAI_AL_POSTO, 9);
		p.gira(.3);
		VERO(p.r.foto().posto == 2, "vai fuori lista");
	}
	if (mio()) {
		// Brani che mancano e file guasti si saltano, e si segnano.
		Prova p;
		p.lista({"no", "a", "guasto", "c", "no2"});
		p.gira(.2);
		VERO(p.r.foto().mancanti == 3, "mancanti %d", p.r.foto().mancanti);
		p.s.clear();
		p.fai(PLAY);
		p.gira(4);
		auto t = tratti(p.s);
		VERO(t.size() == 4 && t[1].second == 48000 && t[2].second == 48000, "saltati");
		VERO(p.r.foto().stato == FERMO, "fine");
		p.lista({"no", "guasto"}, 20);
		p.fai(PLAY);
		p.gira(1);
		VERO(p.r.foto().stato == FERMO, "nessuno si legge");
		p.lista({});
		p.fai(PLAY);
		p.fai(SUCCESSIVO);
		p.gira(.5);
		VERO(p.r.foto().stato == FERMO && p.r.foto().quanti == 0 && p.r.foto().posto == -1, "vuota");
	}
	if (mio()) {
		// Durate dichiarate male, o non dichiarate.
		for (double f : {0., 1.}) for (const char* chi : {"bugiardo", "modesto", "muto"}) {
			Prova p;
			p.fade = f;
			p.lista({chi, "lungo2"});
			p.gira(.2);
			p.s.clear();
			p.fai(PLAY);
			p.gira(14);
			long long zeri = 0;
			for (size_t i = 2000; i < p.s.size(); i++) zeri += p.s[i] == 0;
			VERO(zeri < 10 && p.r.foto().posto == 1 && std::fabs(p.s.back() - .5) < 1e-3, "%s con %.0f: zeri %lld, posto %d", chi, f, zeri, p.r.foto().posto);
		}
	}
	if (mio()) {
		// Casuale: ogni giro li fa tutti una volta, e fra un giro e l'altro non si ripete.
		for (int seme = 0; seme < 30; seme++) {
			Prova p(seme);
			p.r.casuale = true;
			p.r.ripeti = true;
			p.lista({"b1", "b2", "b3", "b4", "b5"});
			p.gira(.2);
			p.s.clear();
			p.fai(PLAY);
			p.gira(12.05);
			auto t = tratti(p.s);
			std::vector<float> v;
			for (auto& x : t) if (x.first > 0) {
				v.push_back(x.first);
			}
			VERO((int) v.size() >= 40 && std::none_of(t.begin() + 1, t.end(), [](std::pair<float, long long> x) { return x.first == 0; }), "casuale %d: %d brani", seme, (int) v.size());
			for (size_t g = 0; g + 5 <= v.size(); g += 5) VERO(std::set<float>(v.begin() + g, v.begin() + g + 5).size() == 5, "seme %d giro %d", seme, (int) g / 5);
		}
		Prova p(3);
		p.r.casuale = true;
		p.lista({"b1", "b2", "b3", "b4", "b5"});
		p.gira(.2);
		p.s.clear();
		p.fai(PLAY);
		p.gira(3);
		VERO(tratti(p.s).size() == 7 && p.r.foto().stato == FERMO, "casuale senza ripeti, un giro solo: %d", (int) tratti(p.s).size());
	}
	if (mio()) {
		// Issue 23, dal ponte 2.29.2: con dei file che non si aprono, fra un giro e l'altro non si ripete lo stesso. I brani
		// uguali di fila farebbero un tratto solo, lungo il doppio.
		const std::vector<std::vector<std::string>> liste = {{"b1", "b2", "b3", "no"}, {"no", "b1", "guasto", "b2"}, {"b1", "no", "b2", "no2", "b3", "guasto"}};
		for (size_t quale = 0; quale < liste.size(); quale++) for (int seme = 0; seme < 20; seme++) {
			size_t buoni = quale == 1 ? 2 : 3;
			Prova p(seme);
			p.r.casuale = p.r.ripeti = true;
			p.lista(liste[quale]);
			p.gira(.2);
			p.s.clear();
			p.fai(PLAY);
			p.gira(4.55);
			std::vector<float> v;
			long long lungo = 0;
			auto t = tratti(p.s);
			for (auto& x : t) if (x.first > 0) {
				v.push_back(x.first);
				lungo = std::max(lungo, x.second);
			}
			VERO(lungo <= 14402, "lista %d, seme %d: due volte di fila, %lld campioni", (int) quale, seme, lungo);
			for (size_t g = 0; g + buoni <= v.size(); g += buoni) VERO(std::set<float>(v.begin() + g, v.begin() + g + buoni).size() == buoni, "lista %d, seme %d, giro %d", (int) quale, seme, (int) (g / buoni));
			// Anche col Successivo, premuto a metà di ogni brano.
			for (int volta = 0; volta < 12; volta++) {
				float prima = p.s.back();
				p.fai(SUCCESSIVO);
				p.gira(.03);
				VERO(p.s.back() > 0 && p.s.back() != prima, "lista %d, seme %d: il successivo di %.1f e' lui", (int) quale, seme, prima);
			}
		}
	}
	if (mio()) {
		// Dal ponte 2.29.1: prima di una registrazione, col Casuale, la fila si rimescola, primo brano compreso.
		std::map<int, int> primi;
		std::set<std::vector<int>> ordini;
		for (int seme = 0; seme < 30; seme++) {
			Prova p(seme);
			p.r.casuale = p.r.ripeti = true;
			p.lista({"b1", "b2", "b3", "b4", "b5"});
			p.gira(.2);
			int ultimo = -1;
			for (int volta = 0; volta < 6; volta++) {
				p.fai(MESCOLA);
				p.fai(PLAY);
				p.s.clear();
				p.gira(1.45);
				std::vector<int> v;
				for (auto& x : tratti(p.s)) if (x.first > 0) v.push_back((int) std::lround(x.first * 10));
				VERO(v.size() >= 5 && std::set<int>(v.begin(), v.begin() + 5).size() == 5, "seme %d: un giro non li fa tutti, %d", seme, (int) v.size());
				VERO(v[0] != ultimo, "seme %d volta %d: riparte da %d, che suonava", seme, volta, ultimo);
				primi[v[0]]++;
				ordini.insert(std::vector<int>(v.begin(), v.begin() + std::min<size_t>(5, v.size())));
				ultimo = (int) std::lround(p.s.back() * 10);
				p.fai(STOP);
				p.gira(.1);
			}
		}
		// 180 avvii: tutti e cinque i brani ne cominciano una buona parte, e gli ordini sono quasi tutti i 120 che ci sono.
		for (int b = 1; b <= 5; b++) VERO(primi[b] >= 18, "il brano %d comincia solo %d volte su 180", b, primi[b]);
		VERO(ordini.size() >= 75, "ordini diversi %d", (int) ordini.size());
		// Chi suona o e' in pausa non si tocca, e senza Casuale il brano scelto resta quello.
		for (int caso = 0; caso < 3; caso++) for (int seme = 0; seme < 10; seme++) {
			Prova p(seme);
			p.r.casuale = caso < 2;
			p.lista({"a", "b", "c", "lungo", "lungo2"});
			p.gira(.1);
			p.fai(caso < 2 ? VAI_AL_BRANO : SUCCESSIVO, 4);
			p.gira(.1);
			if (caso == 1) p.fai(PAUSA);
			p.gira(.1);
			int prima = p.r.foto().posto;
			p.fai(MESCOLA);
			p.gira(.1);
			VERO(p.r.foto().posto == prima && prima == (caso < 2 ? 3 : 1), "caso %d: da %d a %d", caso, prima, p.r.foto().posto);
			p.fai(PLAY);
			p.gira(.1);
			VERO(p.r.foto().posto == prima && p.r.foto().stato == SUONA && std::fabs(p.s.back() - (caso < 2 ? .4 : .2)) < 1e-3, "caso %d: poi %d, %.2f", caso, p.r.foto().posto, p.s.back());
		}
		// Appena sentito e' chi ha suonato per ultimo, e non quello su cui il Player aspetta: la playlist finita da se', col
		// Ripeti spento, ne ha gia' scelto un altro, e da fermo lo sceglie anche il Successivo.
		for (int caso = 0; caso < 2; caso++) for (int quanti = 2; quanti <= 5; quanti++) for (int seme = 0; seme < 20; seme++) {
			Prova p(seme);
			p.r.casuale = true;
			std::vector<std::string> nomi = {"b1", "b2", "b3", "b4", "b5"};
			nomi.resize(quanti);
			p.lista(nomi);
			p.gira(.1);
			p.fai(PLAY);
			p.s.clear();
			p.gira(caso ? .15 : 1.6);
			int ultimo = -1;
			for (auto& x : tratti(p.s)) if (x.first > 0) ultimo = (int) std::lround(x.first * 10);
			if (caso) {
				p.fai(STOP);
				p.gira(.05);
				p.fai(SUCCESSIVO);
				p.gira(.05);
			}
			VERO(p.r.foto().stato == FERMO, "caso %d, %d brani, seme %d: non e' fermo", caso, quanti, seme);
			p.fai(MESCOLA);
			p.fai(PLAY);
			p.gira(.1);
			int primo = (int) std::lround(p.s.back() * 10);
			VERO(primo > 0 && primo != ultimo, "caso %d, %d brani, seme %d: riparte da %d, appena sentito", caso, quanti, seme, primo);
		}
		// Un file che manca non fa da primo: chi e' stato appena sentito partirebbe al suo posto.
		for (int mancano = 1; mancano <= 2; mancano++) for (int seme = 0; seme < 40; seme++) {
			Prova p(seme);
			p.r.casuale = p.r.ripeti = true;
			p.lista(mancano == 1 ? std::vector<std::string>{"b1", "nonce", "b2"} : std::vector<std::string>{"nonce", "b1", "nonce2", "b2"});
			p.gira(.2);
			p.fai(PLAY);
			p.gira(.1);
			int ultimo = (int) std::lround(p.s.back() * 10);
			p.fai(STOP);
			p.gira(.1);
			p.fai(MESCOLA);
			p.fai(PLAY);
			p.gira(.1);
			int primo = (int) std::lround(p.s.back() * 10);
			VERO(ultimo > 0 && primo > 0 && primo != ultimo, "%d mancano, seme %d: riparte da %d", mancano, seme, primo);
		}
		// Mentre lo stop sfuma: la dissolvenza si accorcia, e si comincia da un altro brano.
		for (int seme = 0; seme < 20; seme++) {
			Prova p(seme);
			p.r.casuale = p.r.ripeti = true;
			p.lista({"lungo", "lungo2", "variabile"});
			p.gira(.1);
			p.fai(PLAY);
			p.gira(.2);
			float ultimo = p.s.back();
			p.fade = 1;
			p.fai(STOP);
			p.gira(.3);
			VERO(p.r.foto().stato == SI_FERMA, "seme %d: non sfuma, %d", seme, p.r.foto().stato);
			p.fai(MESCOLA);
			p.fai(PLAY);
			p.gira(1.3);
			VERO(p.r.foto().stato == SUONA && p.s.back() > .01f && std::fabs(p.s.back() - ultimo) > 1e-3, "seme %d: stato %d, da %.2f a %.2f", seme, p.r.foto().stato, ultimo, p.s.back());
		}
		// SoundClay cambia la playlist rimandando al modulo tutti i suoi dati, col brano su cui aspetta: chi ha suonato per
		// ultimo non cambia.
		for (int caso = 0; caso < 2; caso++) for (int seme = 0; seme < 60; seme++) {
			Prova p(seme);
			p.r.casuale = true;
			p.lista({"b1", "b2", "b3", "b4"});
			p.gira(.1);
			p.fai(PLAY);
			p.s.clear();
			p.gira(caso ? .15 : 1.4);
			int ultimo = -1;
			for (auto& x : tratti(p.s)) if (x.first > 0) ultimo = (int) std::lround(x.first * 10);
			if (caso) {
				p.fai(STOP);
				p.gira(.05);
				p.fai(SUCCESSIVO);
				p.gira(.05);
			}
			p.r.scegli(p.r.brano());
			p.lista({"b1", "b2", "b3", "b4", "b5"});
			p.gira(.1);
			p.fai(MESCOLA);
			p.fai(PLAY);
			p.gira(.1);
			int primo = (int) std::lround(p.s.back() * 10);
			VERO(primo > 0 && primo != ultimo, "playlist cambiata, caso %d, seme %d: riparte da %d, appena sentito", caso, seme, primo);
		}
		// Chi non puo' fare da primo cede il posto a uno qualunque: fra cinque brani torna secondo una volta su quattro.
		int secondi = 0;
		for (int seme = 0; seme < 300; seme++) {
			Prova p(seme);
			p.r.scorta = .5;
			p.r.casuale = true;
			p.lista({"b1", "b2", "b3", "b4", "b5"});
			p.gira(.03);
			p.fai(PLAY);
			p.gira(.05);
			int ultimo = (int) std::lround(p.s.back() * 10);
			p.fai(STOP);
			p.gira(.04);
			p.fai(MESCOLA);
			p.fai(PLAY);
			p.gira(.05);
			p.fai(SUCCESSIVO);
			p.gira(.06);
			secondi += (int) std::lround(p.s.back() * 10) == ultimo;
		}
		VERO(secondi > 45 && secondi < 100, "l'appena sentito torna secondo %d volte su 300", secondi);
		// Una pausa subito dopo, col filo del Player in ritardo: il Banco si zittisce da se', e chi sfumava resta a meta'. La
		// mescolata che si ritenta non deve aspettarlo per sempre.
		for (int ritardo = 90; ritardo <= 130; ritardo++) {
			Prova p(ritardo);
			p.r.casuale = p.r.ripeti = true;
			p.lista({"lungo", "lungo2", "variabile"});
			p.gira(.1);
			p.fai(PLAY);
			p.gira(.2);
			p.fade = 1;
			p.fai(STOP);
			p.gira(.3);
			p.fai(MESCOLA);
			p.fai(PAUSA);
			p.ascolta(ritardo / 1000.);
			p.t = 0;
			p.gira(.5);
			VERO(p.r.foto().stato == FERMO, "ritardo %d: resta nello stato %d", ritardo, p.r.foto().stato);
			p.fai(PLAY);
			p.gira(1.2);
			VERO(p.r.foto().stato == SUONA && p.s.back() > .3f, "ritardo %d: poi stato %d, %.2f", ritardo, p.r.foto().stato, p.s.back());
		}
		// Playlist vuota, di un brano solo, e coi primi file che mancano: parte lo stesso chi puo'.
		Prova vuota(1);
		vuota.r.casuale = true;
		vuota.fai(MESCOLA);
		vuota.fai(PLAY);
		vuota.gira(.2);
		VERO(vuota.r.foto().stato == FERMO, "vuota: %d", vuota.r.foto().stato);
		for (int seme = 0; seme < 20; seme++) {
			Prova p(seme);
			p.r.casuale = true;
			p.lista(seme % 2 ? std::vector<std::string>{"lungo"} : std::vector<std::string>{"nonce", "nonce2", "nonce3", "lungo"});
			p.gira(.1);
			p.fai(MESCOLA);
			p.fai(PLAY);
			p.gira(.4);
			VERO(p.r.foto().stato == SUONA && std::fabs(p.s.back() - .4) < 1e-3, "seme %d: stato %d, %.2f", seme, p.r.foto().stato, p.s.back());
		}
	}
	if (mio()) {
		// La playlist cambia mentre suona.
		Prova p;
		p.lista({"lungo", "a", "b"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(1);
		std::vector<Brano> l = p.r.foto().brani;
		std::swap(l[1], l[2]);
		p.r.metti(l);
		p.gira(.2);
		VERO(p.r.foto().posto == 0 && p.s.back() == .4f, "resta");
		p.fai(SUCCESSIVO);
		p.gira(.3);
		VERO(p.s.back() == .2f, "nuovo ordine");
		l.erase(l.begin() + 1);
		p.r.metti(l);
		p.gira(.5);
		VERO(p.s.back() == .2f && p.r.foto().posto == -1, "tolto, ma continua");
		p.gira(1);
		VERO(p.s.back() == .1f && p.r.foto().posto == 1, "poi quello che gli stava sotto");
		p.gira(1.5);
		VERO(p.r.foto().stato == FERMO, "fine");
	}
	if (mio()) {
		// Un'aggiunta all'ultimo momento, quando il prossimo e' gia' caricato.
		Prova p;
		p.lista({"a", "b"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(.5);
		std::vector<Brano> l = p.r.foto().brani;
		Brano n;
		n.id = 9;
		n.file = "c";
		l.insert(l.begin() + 1, n);
		p.r.metti(l);
		p.gira(.8);
		VERO(p.s.back() == .3f, "il nuovo prende il posto: %.2f", p.s.back());
	}
	if (mio()) {
		// Frequenze diverse: la nota, il rumore e la durata.
		for (const char* chi : {"la44", "la96"}) for (double sr : {44100., 48000., 96000., 192000.}) {
			Prova p;
			p.sr = sr;
			p.lista({chi});
			p.gira(.1);
			p.s.clear();
			p.fai(PLAY);
			p.gira(3.5);
			size_t a = 0;
			while (p.s[a] == 0) a++;
			size_t z = p.s.size() - 1;
			while (std::fabs(p.s[z]) < 1e-6) z--;
			double dura = (z - a) / sr;
			size_t n = (size_t) (sr * 2), da = a + (size_t) (sr * .3);
			double c = 0, q = 0, e = 0, w = 2 * PI * 1000 / sr;
			for (size_t i = 0; i < n; i++) {
				c += p.s[da + i] * std::cos(w * i);
				q += p.s[da + i] * std::sin(w * i);
			}
			c *= 2. / n;
			q *= 2. / n;
			for (size_t i = 0; i < n; i++) {
				double x = p.s[da + i] - c * std::cos(w * i) - q * std::sin(w * i);
				e += x * x;
			}
			double db = 10 * std::log10((c * c + q * q) / 2 / (e / n + 1e-30));
			VERO(db > 85 && std::fabs(std::sqrt(c * c + q * q) - .5) < .002 && std::fabs(dura - 3) < .002, "%s a %.0f: %.0f dB, ampiezza %.4f, dura %.4f", chi, sr, db, std::sqrt(c * c + q * q), dura);
		}
	}
	if (mio()) {
		// Il motore cambia frequenza a meta' brano.
		Prova p;
		p.lista({"lungo"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(2);
		double prima = p.r.foto().posizione;
		p.sr = 96000;
		p.gira(1);
		VERO(std::fabs(p.r.foto().posizione - prima - 1) < .1 && std::fabs(p.s.back() - .4) < 1e-3, "posizione da %.2f a %.2f, %.3f", prima, p.r.foto().posizione, p.s.back());
	}
	if (mio()) {
		// Riaprire una patch: il brano a cui si era.
		Prova p;
		p.lista({"a", "b", "c"});
		p.r.scegli(3);
		p.gira(.1);
		VERO(p.r.foto().posto == 2, "ripreso dal terzo: %d", p.r.foto().posto);
		p.fai(PLAY);
		p.gira(.3);
		VERO(p.s.back() == .3f, "e lo suona");
	}
	if (mio()) {
		// Un file che si apre piano, più di quanto dura quello di prima: si aspetta, e la playlist non è finita.
		Prova p;
		p.lista({"a", "lento", "c"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(6);
		std::vector<float> v;
		for (auto& x : tratti(p.s)) if (x.first > 0) v.push_back(x.first);
		VERO(v == std::vector<float>({.1f, .9f, .3f}) && p.r.foto().stato == FERMO, "col lento %d brani", (int) v.size());
	}
	if (mio()) {
		// Stacchi cortissimi che ci mettono quasi quanto durano.
		Prova p;
		p.lista({"stacco1", "stacco2", "stacco3"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(1);
		std::set<float> v;
		for (auto& x : tratti(p.s)) v.insert(x.first);
		VERO(v.size() == 4, "stacchi %d", (int) v.size() - 1);
	}
	if (mio()) {
		// Un MP3 a velocita' variabile dichiara la meta': con la dissolvenza deve suonare intero lo stesso.
		for (double f : {0., 3., 10.}) {
			Prova p;
			p.fade = f;
			p.lista({"variabile", "lungo2"});
			p.gira(.1);
			p.s.clear();
			p.fai(PLAY);
			p.gira(48);
			VERO(p.r.foto().posto == 0, "variabile con %.0f: gia' passato", f);
			VERO(std::fabs(p.r.foto().brani[0].durata - 60) < .1, "durata corretta %.1f", p.r.foto().brani[0].durata);
			p.gira(13);
			VERO(p.r.foto().posto == 1 && std::fabs(p.s.back() - .5) < 1e-3, "variabile con %.0f: poi posto %d, %.3f", f, p.r.foto().posto, p.s.back());
		}
	}
	if (mio()) {
		// Tolto l'ultimo mentre suona e aggiunto un altro: dopo suona quello, con un id nuovo o con lo stesso.
		for (int64_t id : {3, 9}) {
			Prova p;
			p.lista({"a", "b", "c"});
			p.gira(.1);
			p.r.comanda(VAI_AL_BRANO, 3);
			p.gira(.2);
			std::vector<Brano> l = p.r.foto().brani;
			l.pop_back();
			p.r.metti(l);
			p.gira(.1);
			Brano n;
			n.id = id;
			n.file = "lungo2";
			l.push_back(n);
			p.r.metti(l);
			p.gira(.1);
			VERO(p.s.back() == .3f && p.r.foto().posto == -1, "tolto, suona ancora: posto %d", p.r.foto().posto);
			p.gira(1);
			VERO(p.s.back() == .5f && p.r.foto().posto == 2, "poi il nuovo, id %d: %.1f posto %d", (int) id, p.s.back(), p.r.foto().posto);
		}
	}
	if (mio()) {
		// Lo stesso scambio in un colpo solo, con l'id riusato.
		Prova p;
		p.lista({"lungo"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(.3);
		p.lista({"lungo2"});
		p.gira(.3);
		VERO(p.s.back() == .4f && p.r.foto().posto == -1 && p.r.foto().stato == SUONA, "suona quello tolto, posto %d", p.r.foto().posto);
		p.fai(SUCCESSIVO);
		p.gira(.3);
		VERO(p.s.back() == .5f && p.r.foto().posto == 0, "poi il nuovo %.1f", p.s.back());
	}
	if (mio()) {
		// Un file che torna, e con lui gli altri dello stesso disco.
		Prova p;
		p.lista({"a", "disco1", "disco2"});
		p.gira(.1);
		VERO(p.r.foto().mancanti == 2, "mancano %d", p.r.foto().mancanti);
		p.r.misura(true);
		VERO(p.r.foto().mancanti == 2, "mancano ancora");
		dischi["disco1"] = dischi["disco2"] = dischi["b"];
		p.r.misura(true);
		p.r.misura(true);
		p.gira(.1);
		VERO(p.r.foto().mancanti == 0 && p.r.foto().brani[2].durata == 1.5, "tornati, mancano %d", p.r.foto().mancanti);
		VERO(!p.r.misura(true), "non c'e' piu' niente da guardare");
		dischi.erase("disco1");
		dischi.erase("disco2");
	}
	if (mio()) {
		// Dalla pausa allo stop, o a un altro brano: di quello in pausa non si deve sentire piu' niente.
		for (int comando : {STOP, SUCCESSIVO, VAI_AL_POSTO}) {
			Prova p;
			p.fade = 1;
			p.lista({"lungo", "muto0"});
			p.gira(.1);
			p.fai(PLAY);
			p.gira(3);
			p.fai(PAUSA);
			p.gira(.3);
			p.s.clear();
			p.fai(comando, 1);
			p.gira(.5);
			float massimo = 0;
			for (float x : p.s) massimo = std::max(massimo, std::fabs(x));
			VERO(massimo == 0, "comando %d dalla pausa: si sente %.3f", comando, massimo);
		}
	}
	if (mio()) {
		// Col Casuale acceso, incollati i dati di un altro Player: Play suona il brano mostrato.
		for (int seme = 0; seme < 30; seme++) {
			Prova p(seme);
			p.r.casuale = true;
			p.lista({"a", "b", "c", "lungo", "lungo2"});
			p.gira(.1);
			p.r.scegli(4);
			p.lista({"a", "b", "c", "lungo", "lungo2"});
			p.gira(.1);
			VERO(p.r.foto().posto == 3, "mostrato %d", p.r.foto().posto);
			p.fai(PLAY);
			p.gira(.2);
			VERO(p.s.back() == .4f, "seme %d: suona %.1f", seme, p.s.back());
		}
	}
	if (mio()) {
		// Durante la dissolvenza dello stop il tempo continua a scorrere.
		Prova p;
		p.fade = 2;
		p.lista({"lungo"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(5);
		p.fai(STOP);
		p.gira(1);
		VERO(p.r.foto().stato == SI_FERMA && std::fabs(p.r.foto().posizione - 6) < .1, "posizione %.2f", p.r.foto().posizione);
	}
	if (mio()) {
		// Una playlist di file spariti: pochi per volta, e lo stop non aspetta la fine della ricerca.
		Prova p;
		std::vector<std::string> l(60, "no");
		l.push_back("lungo");
		p.lista(l);
		p.gira(1);
		p.r.comanda(PLAY);
		aperture = 0;
		p.r.passo();
		VERO(aperture <= 4, "aperti %d in un giro", aperture);
		p.r.comanda(STOP);
		for (int i = 0; i < 5; i++) p.r.passo();
		VERO(aperture <= 4 && p.r.foto().stato == FERMO, "dopo lo stop aperti %d", aperture);
		p.r.comanda(PLAY);
		p.gira(.5);
		VERO(p.s.back() == .4f && p.r.foto().posto == 60, "poi trova quello buono: posto %d", p.r.foto().posto);
		// Quando il modulo se ne va non si apre piu' niente.
		p.r.comanda(PRECEDENTE);
		p.r.fine = true;
		aperture = 0;
		p.r.passo();
		VERO(aperture == 0, "aperti %d alla fine", aperture);
	}
	if (mio()) {
		// Il prossimo entra e finisce mentre il Regista e' fermo ad aprire un altro file: poi si va avanti lo stesso.
		Prova p;
		p.lista({"a", "dieci", "lungo", "via"});
		p.gira(.3);
		p.fai(PLAY);
		p.gira(.5);
		dischi["via"].attesa = 12;
		p.fai(VAI_AL_POSTO, 3);
		p.gira(14);
		dischi["via"].attesa = 0;
		VERO(p.r.foto().stato == SUONA && p.r.foto().posto == 2 && p.s.back() == .4f, "stato %d posto %d, %.1f", p.r.foto().stato, p.r.foto().posto, p.s.back());
	}
	if (mio()) {
		// Stop e Pausa si sentono subito, anche se il Regista e' fermo su un disco che non risponde.
		for (int comando : {SUCCESSIVO, VAI_AL_POSTO}) for (int zitta : {STOP, PAUSA}) {
			Prova p;
			p.lista({"lungo", "via", "via", "via", "via", "lungo2"});
			p.gira(.3);
			p.fai(PLAY);
			p.gira(3);
			dischi["via"].attesa = 5;
			p.fai(comando, 1);
			bool messo = false;
			size_t quando = 0;
			for (int i = 0; i < 40; i++) {
				intanto = [&](double s) {
					p.ascolta(.1);
					if (!messo) {
						quando = p.s.size();
						p.fai(zitta);
						messo = true;
					}
					p.ascolta(s - .1);
				};
				p.r.passo();
				p.ascolta(256 / 48000.);
			}
			intanto = nullptr;
			dischi["via"].attesa = 0;
			size_t u = p.s.size();
			while (u && p.s[u - 1] == 0) u--;
			VERO(messo && (double) u - quando < .15 * 48000, "comando %d, zitta %d: suona ancora %.2f s", comando, zitta, ((double) u - quando) / 48000);
			p.fai(PLAY);
			p.gira(.5);
			VERO(p.s.back() != 0 && p.r.foto().stato == SUONA, "comando %d, zitta %d: poi play non va", comando, zitta);
			p.fai(PAUSA);
			p.gira(.2);
			VERO(p.s.back() == 0 && p.r.foto().stato == IN_PAUSA, "e la pausa");
			p.fai(PAUSA);
			p.gira(.2);
			VERO(p.s.back() != 0, "e la ripresa");
		}
	}
	if (mio()) {
		// Stop e Pausa nel vuoto, mentre il brano dopo si apre piano: non si deve sentire neanche l'inizio, e lo stato
		// lo dice subito.
		for (int zitta : {STOP, PAUSA}) for (double fade : {0., 5.}) for (int come = 0; come < 3; come++) {
			Prova p;
			p.fade = fade;
			p.lista({"a", "lungo", "lungo2"});
			p.gira(.2);
			bool messo = false;
			size_t quando = 0;
			int visto = -1;
			auto premi = [&](double s) {
				p.ascolta(s - 1);
				if (!messo) {
					quando = p.s.size();
					// Scelto dalla finestra della playlist un attimo prima: arriva da un'altra strada.
					if (come == 2) p.r.comanda(VAI_AL_BRANO, 3);
					p.fai(zitta);
					messo = true;
				}
				p.ascolta(1);
				if (visto < 0) visto = p.r.foto().stato;
			};
			dischi["lungo"].attesa = 3;
			// Il primo brano finisce prima che il secondo si sia aperto; o il secondo si sceglie a mano.
			if (come == 0) p.fai(PLAY);
			else p.r.comanda(VAI_AL_BRANO, 2);
			for (int i = 0; i < 700; i++) {
				if (!messo) intanto = premi;
				p.r.passo();
				intanto = nullptr;
				p.ascolta(256 / 48000.);
			}
			dischi["lungo"].attesa = 0;
			size_t u = p.s.size();
			while (u && p.s[u - 1] == 0) u--;
			int atteso = zitta == STOP ? FERMO : IN_PAUSA;
			VERO(messo && (u <= quando || u - quando < .15 * 48000), "zitta %d, fade %.0f, caso %d: suona per %.2f s", zitta, fade, come, u <= quando ? 0 : (u - quando) / 48000.);
			VERO(p.r.foto().stato == atteso, "zitta %d, fade %.0f, caso %d: alla fine stato %d", zitta, fade, come, p.r.foto().stato);
			VERO(visto != SUONA, "zitta %d, caso %d: diceva ancora Suona", zitta, come);
			p.fai(PLAY);
			p.gira(1);
			VERO(p.s.back() != 0 && p.r.foto().stato == SUONA, "zitta %d, fade %.0f, caso %d: poi play non va, stato %d", zitta, fade, come, p.r.foto().stato);
		}
	}
	if (mio()) {
		// Uno stop a Player vuoto non deve lasciarlo muto.
		Prova p;
		p.fai(STOP);
		p.ascolta(.5);
		Comando vecchio;
		while (p.r.comandi.togli(vecchio)) {}
		p.lista({"lungo"});
		p.gira(.1);
		p.fai(PLAY);
		p.gira(.5);
		VERO(p.s.back() == .4f, "muto dopo uno stop a vuoto");
	}
	if (mio()) {
		// Casuale e Ripeti con molti file mancanti: i buoni si trovano sempre.
		for (int seme = 0; seme < 30; seme++) {
			Prova p(seme);
			p.r.scorta = 2.5;
			p.r.casuale = p.r.ripeti = true;
			p.lista({"no", "b", "no2", "no3"});
			p.gira(.2);
			p.fai(PLAY);
			p.gira(8);
			VERO(p.r.foto().stato == SUONA, "seme %d: fermo", seme);
		}
	}
	if (mio()) {
		// La durata contata leggendo tutto non torna quella dichiarata, nemmeno al secondo ascolto.
		Prova p;
		p.r.ripeti = true;
		p.lista({"variabile"});
		p.gira(.2);
		p.fai(PLAY);
		p.gira(45);
		VERO(std::fabs(p.r.foto().brani[0].durata - 60) < .1, "al primo giro %.1f", p.r.foto().brani[0].durata);
		p.gira(30);
		VERO(p.r.foto().posizione < 20 && std::fabs(p.r.foto().durata - 60) < .1, "al secondo giro %.1f a %.1f", p.r.foto().durata, p.r.foto().posizione);
	}
	if (mio()) {
		// Il precedente, coi file di prima che mancano e rispondono piano, non diventa un da capo.
		Prova p;
		p.lista({"lungo", "via", "via", "via", "via", "via", "lungo2"});
		p.gira(.5);
		p.fai(VAI_AL_POSTO, 6);
		p.gira(1.5);
		dischi["via"].attesa = .5;
		p.fai(PRECEDENTE);
		p.gira(1.5);
		dischi["via"].attesa = 0;
		VERO(p.r.foto().posto == 0, "precedente lento: posto %d", p.r.foto().posto);
	}
	if (mio()) {
		// Un file che torna mentre suona l'ultimo brano buono viene dopo di lui.
		Prova p;
		p.lista({"dieci", "disco3"});
		p.gira(.3);
		p.fai(PLAY);
		p.gira(5);
		dischi["disco3"] = dischi["lungo2"];
		p.r.misura(true);
		p.gira(6);
		VERO(p.r.foto().posto == 1 && p.s.back() == .5f, "tornato: posto %d", p.r.foto().posto);
		dischi.erase("disco3");
	}
	if (mio()) {
		// Il motore cambia frequenza mentre lo stop sfuma: il play di dopo ha la nota giusta.
		Prova p;
		p.fade = 5;
		p.lista({"nota"});
		p.gira(.3);
		p.fai(PLAY);
		p.gira(8);
		p.fai(STOP);
		p.gira(1);
		p.sr = 96000;
		p.gira(1);
		p.fai(PLAY);
		p.gira(8);
		int periodi = 0;
		for (size_t i = p.s.size() - 96000; i < p.s.size(); i++) periodi += p.s[i - 1] <= 0 && p.s[i] > 0;
		VERO(std::abs(periodi - 1000) < 3 && p.r.foto().stato == SUONA, "la nota e' a %d Hz", periodi);
	}
	if (mio()) {
		// Tre fili veri insieme, coi blocchi grandi e stacchi piu' corti dei blocchi: la musica non si deve mai incantare.
		for (int volta = 0; volta < 3; volta++) {
			Prova p(volta);
			p.r.scorta = 2.5;
			p.r.ripeti = true;
			p.r.casuale = volta % 2;
			p.lista({"stacco1", "stacco2", "stacco3", "no"});
			std::atomic<bool> basta{false};
			std::atomic<int> muti{0};
			intanto = nullptr;
			std::thread regista([&] {
				while (!basta) std::this_thread::sleep_for(std::chrono::milliseconds(p.r.passo()));
			});
			std::thread misure([&] {
				for (int i = 0; !basta; i++) {
					p.r.misura(i % 10 == 9);
					std::this_thread::sleep_for(std::chrono::milliseconds(5));
				}
			});
			std::mt19937 g(volta);
			int fila = 0;
			for (int blocco = 0; blocco < 150; blocco++) {
				if (blocco == 2) p.fai(PLAY);
				if (blocco > 5 && blocco < 90 && g() % 10 == 0) p.r.comanda(g() % 2 ? SUCCESSIVO : VAI_AL_POSTO, g() % 4);
				bool suona = false;
				for (int i = 0; i < 512; i++) suona = p.r.banco.avanti(0, 48000).canali[0] != 0 || suona;
				fila = suona ? 0 : fila + 1;
				if (blocco > 5 && fila > 50) muti++;
				std::this_thread::sleep_for(std::chrono::milliseconds(8));
			}
			basta = true;
			regista.join();
			misure.join();
			VERO(muti == 0 && p.r.foto().stato == SUONA, "volta %d: muto per %d blocchi, stato %d", volta, muti.load(), p.r.foto().stato);
		}
	}
	if (mio()) {
		// Migliaia di brani: chi cambia la playlist tiene fermo il motore, e deve fare presto.
		std::vector<Brano> l(5000);
		for (size_t i = 0; i < l.size(); i++) {
			l[i].id = i + 1;
			l[i].file = "C:\\Musica\\Una cartella qualunque\\brano " + std::to_string(i) + ".mp3";
		}
		Prova p;
		p.r.metti(l);
		p.r.metti(l);
		VERO(p.r.foto().quanti == 5000 && p.r.foto(false).brani.empty(), "tanti brani");
	}
}


int main(int quanti, char** argomenti) {
	dischi = {
		{"a", {48000, 1.0, .1, 0, 1.0}},
		{"b", {48000, 1.5, .2, 0, 1.5}},
		{"c", {48000, 1.0, .3, 0, 1.0}},
		{"lungo", {48000, 60, .4, 0, 60}},
		{"lungo2", {48000, 60, .5, 0, 60}},
		{"bugiardo", {48000, 5, .6, 0, 9}},
		{"modesto", {48000, 9, .7, 0, 5}},
		{"variabile", {48000, 60, .7, 0, 28.7}},
		{"muto", {48000, 1, .8, 0, 0}},
		{"muto0", {48000, 60, 0, 0, 60}},
		{"dieci", {48000, 10, .2, 0, 10}},
		{"nota", {48000, 60, .5, 1000, 60}},
		// Uno che manca, su un disco che a volte risponde piano.
		{"via", {-1, 0, 0, 0, 0}},
		{"lento", {48000, 1, .9, 0, 1, 2.5}},
		{"stacco1", {48000, .05, .1, 0, .05, .03}},
		{"stacco2", {48000, .05, .2, 0, .05, .03}},
		{"stacco3", {48000, .05, .3, 0, .05, .03}},
		{"guasto", {0, 0, 0, 0, 0}},
		{"la44", {44100, 3, .5, 1000, 3}},
		{"la96", {96000, 3, .5, 1000, 3}},
	};
	for (int i = 1; i <= 5; i++) dischi["b" + std::to_string(i)] = {48000, .3, i * .1, 0, .3};
	if (quanti > 2) {
		parte = std::atoi(argomenti[1]);
		parti = std::atoi(argomenti[2]);
	}
	i_casi();
	{
		// Alla rinfusa: comandi, liste, interruttori. Poi deve ancora obbedire.
		const char* nomi[] = {"a", "b", "c", "lungo", "lungo2", "bugiardo", "modesto", "muto", "no", "guasto", "la44", "b1"};
		for (int seme = parte; seme < 150; seme += parti) {
			std::mt19937 g(seme);
			Prova p(seme);
			// Con meno scorta si decodifica meno, e la prova dura un quarto.
			p.r.scorta = 2.5;
			p.lista({"a", "lungo", "b"});
			std::vector<Brano> l;
			int64_t id = 100;
			float massimo = 0;
			for (int n = 0; n < 60; n++) {
				int c = g() % 12;
				if (c < 5) p.fai(c);
				else if (c == 5) p.fai(VAI_AL_POSTO, g() % 6);
				else if (c == 6) p.r.ripeti = g() % 2;
				else if (c == 7) p.r.casuale = g() % 2;
				else if (c == 8) p.fade = (g() % 4) * .5;
				else if (c == 9 && g() % 4 == 0) p.sr = g() % 2 ? 44100 : 48000;
				else {
					l = p.r.foto().brani;
					if (g() % 2 && !l.empty()) l.erase(l.begin() + g() % l.size());
					else {
						Brano b;
						b.id = id++;
						b.file = nomi[g() % 12];
						l.insert(l.begin() + g() % (l.size() + 1), b);
					}
					if (l.size() > 1 && g() % 3 == 0) std::swap(l[g() % l.size()], l[g() % l.size()]);
					p.r.metti(l);
				}
				p.gira((g() % 100) / 100. * .8);
			}
			for (float x : p.s) massimo = std::max(massimo, std::fabs(x));
			VERO(massimo < 2.f, "seme %d: massimo %.2f", seme, massimo);
			p.fai(STOP);
			p.gira(2.1);
			p.fai(STOP);
			p.gira(.2);
			Foto f = p.r.foto();
			VERO(f.stato == FERMO && p.s.back() == 0, "seme %d: dopo lo stop stato %d, %.3f", seme, f.stato, p.s.back());
			int occupati = 0;
			for (auto& x : p.r.banco.piatti) occupati += x.stato != VUOTO;
			VERO(occupati == 0, "seme %d: piatti occupati %d", seme, occupati);
			p.fade = 0;
			p.r.casuale = false;
			p.lista({"lungo", "lungo2"}, 9000);
			p.gira(.2);
			p.r.comanda(VAI_AL_BRANO, 9001);
			p.gira(.3);
			f = p.r.foto();
			VERO(f.stato == SUONA && f.posto == 1 && std::fabs(p.s.back() - .5) < 1e-4, "seme %d: poi stato %d posto %d %.2f", seme, f.stato, f.posto, p.s.back());
			VERO(p.r.banco.buchi == 0, "seme %d buchi %u", seme, p.r.banco.buchi.load());
		}
	}
	printf("difetti %d\n", male);
	return male != 0;
}
