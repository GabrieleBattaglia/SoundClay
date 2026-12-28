// Prove del ducking del Player, bridge/src/ducking.hpp, che gira da solo, un campione alla volta: le compila e le lancia
// test_ducking.py.
// Autori: Gabriele Battaglia (IZ4APU) & Yannez (Claude Opus 5.6, UltraCode).
#include "ducking.hpp"
#include <cstdarg>
#include <cstdio>
#include <functional>
#include <random>
using namespace ducking;
static int male = 0;
static void vero(bool si, const char* formato, ...) {
	if (si) return;
	male++;
	va_list a;
	va_start(a, formato);
	vprintf(formato, a);
	va_end(a);
	printf("\n");
}
static const float SR = 48000.f;
typedef std::function<float(double)> Segnale;
static const Segnale ZITTO = [](double) { return 0.f; };
static Segnale seno(double hz, double picco, double da = 0, double a = 1e9) {
	return [=](double t) { return t >= da && t < a ? (float) (picco * std::sin(6.283185307179586 * hz * t)) : 0.f; };
}
static Segnale fisso(double v) { return [=](double) { return (float) v; }; }
struct Giro {
	Ducking d;
	Valori v;
	double t = 0;
	std::vector<Uscite> u;
	std::vector<float> guadagni;
	// Valori suoi, e non quelli con cui il Player nasce: cambiare quelli non tocca le prove.
	Giro() {
		v.abbassa = 15.f;
		v.soglia = -50.f;
		v.anticipo = 0.3f;
		v.attacco = 0.25f;
		v.tenuta = 0.5f;
		v.rilascio = 1.5f;
	}
	void gira(double secondi, const Segnale& musica, const Segnale& voce, const Segnale& voceDestra, float sr = SR) {
		for (long long n = (long long) std::llround(secondi * sr); n > 0; n--, t += 1.0 / sr) {
			u.push_back(d.avanti(musica(t), -musica(t), voce(t), voceDestra(t), v, sr));
			guadagni.push_back(d.subito.guadagno);
		}
	}
	void gira(double secondi, const Segnale& musica, const Segnale& voce) { gira(secondi, musica, voce, voce); }
	size_t a(double secondi) const { return (size_t) std::llround(secondi * SR); }
	float db(double secondi) const { return 20.f * std::log10(guadagni[a(secondi)] + 1e-9f); }
};
int main() {
	{   // Senza voci: Sinistra e Destra sono la musica com'e', e Ducking la stessa, ritardata al campione.
		Giro g;
		g.gira(1.0, seno(441, 5), ZITTO);
		size_t r = g.a(g.v.anticipo);
		for (size_t i = g.a(0.4); i < g.u.size(); i += 7) {
			vero(std::fabs(g.u[i].sinistra - seno(441, 5)(i / (double) SR)) < 1e-3, "musica");
			vero(g.u[i].duckingSinistra == g.u[i - r].sinistra && g.u[i].duckingDestra == g.u[i - r].destra, "ritardo a %zu", i);
		}
		vero(g.guadagni.back() == 1.f, "piena %f", g.guadagni.back());
	}
	{   // La cronologia: due scatti nello stesso istante, uno nella musica e uno nella voce, escono insieme dopo l'anticipo.
		Giro g;
		g.v.anticipo = 1.f;
		g.v.abbassa = 0.f;
		auto scatto = [](double t) { return std::fabs(t - 1.5) < 1e-6 ? 3.f : 0.f; };
		g.gira(3.0, scatto, scatto);
		vero(g.u[g.a(1.5)].sinistra == 3.f, "scatto subito %f", g.u[g.a(1.5)].sinistra);
		vero(std::fabs(g.u[g.a(2.5)].duckingSinistra - 6.f) < 1e-5 && std::fabs(g.u[g.a(2.5)].duckingDestra) < 1e-5, "scatti insieme %f", g.u[g.a(2.5)].duckingSinistra);
	}
	// Una voce fra 2 e 3 secondi, forte o piano, a sinistra, a destra o al centro: la musica scende sempre della stessa misura.
	for (float picco : {0.1f, 1.f, 9.f}) for (int lato = 0; lato < 3; lato++) for (float abbassa : {6.f, 15.f, 40.f}) {
		Giro g;
		g.v.abbassa = abbassa;
		Segnale voce = seno(200, picco, 2, 3);
		g.gira(7.0, fisso(2), lato == 1 ? ZITTO : voce, lato == 0 ? ZITTO : voce);
		vero(g.db(1.99) == 0.f, "prima %f", g.db(1.99));
		vero(std::fabs(g.db(2.9) + abbassa) < 0.01, "picco %.1f lato %d: %.2f invece di %.1f", picco, lato, g.db(2.9), -abbassa);
		// In 0.25 secondi e' giu': quando la voce comincia nelle uscite Ducking, dopo 0.3, la musica e' gia' in fondo.
		vero(g.db(2.26) < -abbassa + 0.05, "attacco: a 2.26 %.2f", g.db(2.26));
		vero(std::fabs(g.u[g.a(2.299)].duckingSinistra - 2 * std::pow(10, -abbassa / 20)) < 0.01, "prima della voce, nel file: %f", g.u[g.a(2.299)].duckingSinistra);
		// La tenuta, mezzo secondo dalla fine della voce, e poi il rilascio, un secondo e mezzo.
		vero(std::fabs(g.db(3.45) + abbassa) < 0.01, "tenuta %.2f", g.db(3.45));
		vero(g.db(4.2) < -abbassa * 0.3 && g.db(4.2) > -abbassa * 0.8, "a meta' del rilascio %.2f di %.1f", g.db(4.2), abbassa);
		vero(g.db(5.15) == 0.f, "tornata piena %.2f", g.db(5.15));
	}
	// I due lati, ognuno col suo: la musica di destra e' il contrario di quella di sinistra, e le voci sono diverse.
	for (float anticipo : {0.f, 0.3f, 1.f}) {
		Giro g;
		g.v.anticipo = anticipo;
		g.gira(3.0, fisso(2), fisso(1), fisso(-3));
		Uscite u = g.u.back();
		float giu = 2 * std::pow(10.f, -15 / 20.f);
		vero(std::fabs(u.sinistra - giu) < 1e-4 && std::fabs(u.destra + giu) < 1e-4, "in cuffia %f %f", u.sinistra, u.destra);
		vero(std::fabs(u.duckingSinistra - giu - 1) < 1e-4 && std::fabs(u.duckingDestra + giu + 3) < 1e-4, "nel file %f %f", u.duckingSinistra, u.duckingDestra);
	}
	// Nel file la voce finisce dopo, dell'anticipo: la tenuta conta da li'. In cuffia da quando finisce dal vivo.
	for (float anticipo : {0.f, 0.3f, 1.f}) for (float tenuta : {0.f, 0.5f}) for (float parola : {0.2f, 2.f}) {
		Giro g;
		g.v.anticipo = anticipo;
		g.v.tenuta = tenuta;
		g.v.rilascio = 0.5f;
		g.v.attacco = 0.1f;
		g.v.voci = 0.f;
		g.gira(7.0, fisso(2), seno(200, 1, 2, 2 + parola));
		float fine = 2 + parola + anticipo;
		// Dal suono che esce: con le voci a zero nelle uscite Ducking resta la musica, 2 V quando e' piena.
		auto nelFile = [&](double x) { return 20.f * std::log10(g.u[g.a(x)].duckingSinistra / 2 + 1e-9f); };
		vero(nelFile(fine) < -14.99, "anticipo %.1f tenuta %.1f parola %.1f: all'ultima parola la musica e' a %.2f", anticipo, tenuta, parola, nelFile(fine));
		vero(nelFile(fine + tenuta) < -14.9 && nelFile(fine + tenuta + 0.75) > -0.01, "nel file risale fra %.2f e %.2f", nelFile(fine + tenuta), nelFile(fine + tenuta + 0.75));
		vero(g.db(2 + parola + tenuta) < -14.9 && g.db(2 + parola + tenuta + 0.75) > -0.01, "in cuffia risale fra %.2f e %.2f", g.db(2 + parola + tenuta), g.db(2 + parola + tenuta + 0.75));
	}
	// L'attacco dura quanto dice, e a meta' e' a meta' strada.
	for (float attacco : {0.05f, 0.5f, 2.f}) {
		Giro g;
		g.v.attacco = attacco;
		g.gira(4.0, fisso(2), seno(200, 1, 1));
		vero(std::fabs(g.db(1 + attacco / 2) + 7.5) < 0.6 && g.db(1 + attacco * 0.9) > -14.9 && g.db(1 + attacco + 0.01) < -14.99, "attacco %.2f: %.2f a meta'", attacco, g.db(1 + attacco / 2));
	}
	{   // Vicino alla soglia non balla: una volta giu', fino a 3 dB sotto resta giu'. La soglia a -50 dB e' 0.0316 V efficaci.
		Giro g;
		g.v.tenuta = 0.f;
		g.v.attacco = g.v.rilascio = 0.01f;
		g.gira(3.0, fisso(2), [](double t) { return t < 1 ? 0.034f : t < 2 ? 0.025f : 0.02f; });
		vero(g.db(0.9) < -14.9 && g.db(1.9) < -14.9 && g.db(2.9) == 0.f, "isteresi %.2f %.2f %.2f", g.db(0.9), g.db(1.9), g.db(2.9));
		Giro h;
		h.gira(1.0, fisso(2), fisso(0.025));
		vero(h.db(0.9) == 0.f, "sotto la soglia, da su, non scende: %.2f", h.db(0.9));
	}
	{   // Svuotato, come quando il Player si riaccende, la voce di prima non esce.
		Giro g;
		g.gira(1.0, fisso(2), fisso(3));
		g.d.pulisci();
		size_t da = g.u.size();
		g.gira(1.0, ZITTO, ZITTO);
		for (size_t i = da; i < g.u.size(); i++) vero(g.u[i].duckingSinistra == 0.f && g.u[i].duckingDestra == 0.f, "voce vecchia %f", g.u[i].duckingSinistra);
	}
	{   // Le pause fra le parole, piu' corte della tenuta, non la fanno risalire; sotto la soglia non succede niente.
		Giro g;
		g.gira(6.0, fisso(2), [](double t) { return t > 1 && std::fmod(t, 0.7) < 0.3 ? 1.f * (float) std::sin(1500 * t) : 0.f; });
		float massimo = -100;
		for (double t = 1.8; t < 5.9; t += 0.001) massimo = std::max(massimo, g.db(t));
		vero(massimo < -14.99, "fra le parole risale a %.2f", massimo);
		Giro h;
		h.gira(2.0, fisso(2), seno(200, 0.03));
		vero(h.guadagni.back() == 1.f, "sotto la soglia %f", h.guadagni.back());
	}
	{   // Al massimo e' silenzio vero, e il rilascio lungo dura quanto dice.
		Giro g;
		g.v.abbassa = ABBASSA_MASSIMO;
		g.v.rilascio = 10.f;
		g.v.tenuta = 0.f;
		g.gira(12.5, fisso(2), seno(200, 1, 1, 2));
		vero(g.u[g.a(1.9)].sinistra == 0.f, "silenzio %g", g.u[g.a(1.9)].sinistra);
		vero(g.guadagni[g.a(11.5)] < 1.f && g.guadagni[g.a(12.2)] == 1.f, "rilascio di dieci secondi %f %f", g.guadagni[g.a(11.5)], g.guadagni[g.a(12.2)]);
	}
	{   // Le manopole girate mentre suona non fanno scatti: ne' l'anticipo, ne' quanto abbassa.
		Giro g;
		Segnale musica = seno(100, 5), voce = seno(150, 2);
		std::mt19937 caso(7);
		for (int n = 0; n < 60; n++) {
			g.v.anticipo = (caso() % 101) / 100.f;
			g.v.abbassa = (float) (caso() % 61);
			g.gira(0.013 + (caso() % 50) / 1000.0, musica, voce);
		}
		float salto = 0;
		for (size_t i = 1; i < g.u.size(); i++) salto = std::max(salto, std::max(std::fabs(g.u[i].duckingSinistra - g.u[i - 1].duckingSinistra), std::fabs(g.u[i].sinistra - g.u[i - 1].sinistra)));
		// Le due onde piene, da sole, passano di 0.1 V da un campione all'altro; il passaggio ne aggiunge 14 in 960 campioni.
		vero(salto < 0.16, "salto %f V", salto);
	}
	{   // Un valore che non e' un numero non resta nella media, e cambiare frequenza non lascia niente di sporco.
		Giro g;
		g.gira(0.5, fisso(2), [](double t) { return t > 0.1 && t < 0.2 ? NAN : 0.f; }, [](double t) { return t > 0.3 && t < 0.31 ? INFINITY : 0.f; });
		vero(std::isfinite(g.d.quadrato) && g.guadagni.back() == 1.f && std::isfinite(g.u.back().duckingSinistra), "non numeri");
		for (float sr : {44100.f, 96000.f, 192000.f, 11025.f}) {
			g.gira(1.2, fisso(2), ZITTO, ZITTO, sr);
			vero(g.d.ritardo == (size_t) std::floor(0.3f * sr + 0.5f), "ritardo a %.0f: %zu", sr, g.d.ritardo);
			vero(std::fabs(g.u.back().duckingSinistra - 2.f) < 1e-5, "a %.0f %f", sr, g.u.back().duckingSinistra);
		}
	}
	{   // Da spento la musica resta piena, e le uscite Ducking mandano lo stesso tutto insieme; riacceso torna a scendere.
		Giro g;
		g.v.acceso = false;
		g.gira(2.0, fisso(2), fisso(1));
		vero(g.guadagni.back() == 1.f && std::fabs(g.u.back().duckingSinistra - 3.f) < 1e-5, "da spento %f %f", g.guadagni.back(), g.u.back().duckingSinistra);
		g.v.acceso = true;
		g.gira(1.0, fisso(2), fisso(1));
		vero(std::fabs(g.d.giu() - 15.f) < 0.01, "riacceso %f", g.d.giu());
	}
	{   // Il volume delle voci vale solo nelle uscite Ducking: la soglia le ascolta com'erano, e girarlo non fa scatti.
		Giro g;
		g.v.voci = 0.f;
		g.gira(2.0, fisso(2), fisso(1));
		vero(std::fabs(g.d.giu() - 15.f) < 0.01 && std::fabs(g.u.back().duckingSinistra - g.u.back().sinistra) < 1e-5, "voci a zero %f", g.u.back().duckingSinistra);
		g.v.voci = 4.f;
		g.gira(2.0, fisso(2), fisso(1));
		vero(std::fabs(g.u.back().duckingSinistra - g.u.back().sinistra - 4.f) < 1e-4, "voci a quattro %f", g.u.back().duckingSinistra);
		float salto = 0;
		for (size_t i = 1; i < g.u.size(); i++) salto = std::max(salto, std::fabs(g.u[i].duckingSinistra - g.u[i - 1].duckingSinistra));
		vero(salto < 1.1f, "salto %f", salto);
		salto = 0;
		for (size_t i = g.a(1.99); i < g.u.size(); i++) salto = std::max(salto, std::fabs(g.u[i].duckingSinistra - g.u[i - 1].duckingSinistra));
		vero(salto < 0.01f, "salto girando il volume %f", salto);
	}
	{   // Il Display.
		Giro g;
		g.gira(1.0, fisso(2), seno(200, 1));
		vero(std::fabs(g.d.livello() + 23.f) < 0.5, "livello %.1f", g.d.livello());
		vero(std::fabs(g.d.giu() - 15.f) < 0.01, "giu' %.2f", g.d.giu());
	}
	printf("difetti %d\n", male);
	return male != 0;
}
