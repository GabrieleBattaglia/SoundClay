// Prove del cuore del Player, bridge/src/player.hpp, che gira da solo, un campione alla volta: le compila e le lancia
// test_player.py. I brani sono finti: valori costanti, così si vede chi suona, o una nota da misurare.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
#include "player.hpp"
#include <cstdio>
#include <map>
#include <set>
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
};
static std::map<std::string, Tipo> dischi;
static std::unique_ptr<Lettore> apri(const std::string& f, int& esito) {
	auto t = dischi.find(f);
	if (t == dischi.end()) {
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
				for (int g = 0; g < 4 && r.passo() == 1; g++) {}
			}
			Campione c = r.banco.avanti(fade, sr);
			s.push_back(c.canali[0]);
		}
	}
	void fai(int tipo, int64_t n = 0) {
		Comando c = {tipo, n};
		r.comandi.metti(c);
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
int main() {
	dischi = {{"a", {48000, 1.0, .1, 0, 1.0}}, {"b", {48000, 1.5, .2, 0, 1.5}}, {"c", {48000, 1.0, .3, 0, 1.0}}, {"lungo", {48000, 60, .4, 0, 60}}, {"lungo2", {48000, 60, .5, 0, 60}}, {"bugiardo", {48000, 5, .6, 0, 9}}, {"modesto", {48000, 9, .7, 0, 5}}, {"muto", {48000, 1, .8, 0, 0}}, {"guasto", {0, 0, 0, 0, 0}}, {"la44", {44100, 3, .5, 1000, 3}}, {"la96", {96000, 3, .5, 1000, 3}}};
	{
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
	{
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
	{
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
	{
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
	{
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
	{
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
	{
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
	{
		// Casuale: ogni giro li fa tutti una volta, e fra un giro e l'altro non si ripete.
		for (int seme = 0; seme < 30; seme++) {
			dischi["b1"] = {48000, .3, .1, 0, .3};
			dischi["b2"] = {48000, .3, .2, 0, .3};
			dischi["b3"] = {48000, .3, .3, 0, .3};
			dischi["b4"] = {48000, .3, .4, 0, .3};
			dischi["b5"] = {48000, .3, .5, 0, .3};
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
	{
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
	{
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
	{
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
	{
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
	{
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
	{
		// Alla rinfusa: comandi, liste, interruttori. Poi deve ancora obbedire.
		const char* nomi[] = {"a", "b", "c", "lungo", "lungo2", "bugiardo", "modesto", "muto", "no", "guasto", "la44", "b1"};
		for (int seme = 0; seme < 150; seme++) {
			std::mt19937 g(seme);
			Prova p(seme);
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
