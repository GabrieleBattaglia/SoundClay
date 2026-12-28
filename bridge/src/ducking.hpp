// Il ducking del Player: la musica si abbassa quando arriva una voce, e in due uscite in più le voci e la musica escono
// insieme, ritardate della stessa misura, così la musica è già scesa quando la voce comincia.
// Autori: Gabriele Battaglia (IZ4APU) & Yannez (Claude Opus 5.6, UltraCode).
// Nato il 28 dicembre 2026 col ponte 2.29.0, chiesto da Gabriele al posto del compressore degli esempi 15 e 17.
//
// Non sa niente di Rack, come player.hpp: le prove lo fanno girare da solo, un campione alla volta.
// Non è un compressore. Appena la voce passa la soglia la musica scende di quanto si è chiesto, e non di più se la voce è
// forte: un'app piano la abbassa come NVDA. Finché la voce c'è, e per la tenuta dopo, la musica resta giù. Le discese sono
// due: cominciano insieme, ma nelle uscite ritardate la voce finisce dopo, e lì la musica resta giù di altrettanto.
#pragma once

#include <algorithm>
#include <cmath>
#include <vector>


namespace ducking {

// Il massimo è il silenzio.
static const float ABBASSA_MASSIMO = 60.f;
static const float SOGLIA_MINIMA = -80.f;
static const float ANTICIPO_MASSIMO = 1.f;
// Il livello della voce è una media su un centesimo di secondo: fra un'onda e l'altra di una voce bassa non cade.
static const float MEDIA = 0.01f;
// Una volta giù, la voce deve scendere di 3 dB sotto la soglia prima che la tenuta cominci a contare.
static const float ISTERESI = 0.70794578f;
// In quanto un anticipo cambiato passa da quello di prima a quello nuovo, e la profondità al suo valore, senza scatti.
static const float SFUMATURA = 0.02f;


struct Valori {
	// Da spento la musica resta piena; le uscite Ducking mandano lo stesso le voci e la musica, ritardate insieme.
	bool acceso = true;
	// Decibel di quanto si abbassa la musica, sempre positivi; della soglia, dove 0 è il massimo di Windows, 10 V.
	float abbassa = 20.f;
	float soglia = -50.f;
	// Secondi.
	float anticipo = 0.3f;
	float attacco = 0.25f;
	float tenuta = 0.5f;
	float rilascio = 2.f;
	// Quanto forti sono le voci nelle uscite Ducking, 1 come arrivano. La soglia le ascolta prima.
	float voci = 1.f;
};


struct Uscite {
	// La musica già abbassata, subito.
	float sinistra = 0.f, destra = 0.f;
	// Le voci e la musica abbassata, ritardate dell'anticipo.
	float duckingSinistra = 0.f, duckingDestra = 0.f;
};


// La musica che scende e risale.
struct Discesa {
	// Da 0, musica piena, a 1, musica giù del tutto; e per quanti secondi ancora resta giù.
	float posto = 0.f, resta = 0.f;
	float guadagno = 1.f;

	void avanti(bool voce, const Valori& v, float tenuta, float profondita, float dt);
};


struct Ducking {
	float hz = 0.f;
	// L'anello dei ritardi: musica sinistra e destra, voce sinistra e destra.
	std::vector<float> anello;
	size_t lungo = 0, testa = 0;
	// Il ritardo che si sente, quello che arriva, e quanti campioni mancano al passaggio.
	size_t ritardo = 0, nuovo = 0;
	int passaggio = 0, passaggioIntero = 1;
	float quadrato = 0.f;
	bool sopra = false;
	Discesa subito, registrata;
	// La soglia in volt al quadrato, da rifare solo quando cambia.
	float sogliaDb = 1.f, sogliaQuadra = 0.f;
	float profondita = -1.f;
	float voci = -1.f;

	static float decibel(float db) {
		return std::pow(10.f, db / 20.f);
	}

	// Il guadagno quando la discesa è a quel posto: in decibel, con partenza e arrivo morbidi.
	static float guadagnoA(float posto, float abbassa) {
		float g = decibel(-abbassa * posto * posto * (3.f - 2.f * posto));
		if (abbassa < ABBASSA_MASSIMO - 0.01f)
			return g;
		float fondo = decibel(-ABBASSA_MASSIMO);
		return std::max(0.f, (g - fondo) / (1.f - fondo));
	}

	void prepara(float frequenza) {
		hz = frequenza;
		lungo = (size_t) std::ceil(hz * ANTICIPO_MASSIMO) + 1;
		anello.assign(lungo * 4, 0.f);
		passaggioIntero = std::max(1, (int) (hz * SFUMATURA));
		pulisci();
	}

	// Come appena nato: quello che era per strada non deve uscire dopo, per esempio quando il Player si riaccende.
	void pulisci() {
		std::fill(anello.begin(), anello.end(), 0.f);
		testa = ritardo = nuovo = 0;
		passaggio = 0;
		quadrato = 0.f;
		sopra = false;
		subito = registrata = Discesa();
		profondita = voci = -1.f;
	}

	const float* aRitardo(size_t quanto) const {
		return &anello[((testa + lungo - quanto) % lungo) * 4];
	}

	Uscite avanti(float musicaSinistra, float musicaDestra, float voceSinistra, float voceDestra, const Valori& v, float frequenza) {
		if (frequenza != hz || anello.empty())
			prepara(frequenza);
		float dt = 1.f / hz;
		// Un modulo guasto può mandare valori che non sono numeri: nella media non se ne andrebbero più.
		if (!std::isfinite(voceSinistra * voceSinistra))
			voceSinistra = 0.f;
		if (!std::isfinite(voceDestra * voceDestra))
			voceDestra = 0.f;
		// Il livello, sul canale più forte: una voce tutta da una parte vale come una al centro. In volt al quadrato.
		float adesso = std::max(voceSinistra * voceSinistra, voceDestra * voceDestra);
		quadrato += (adesso - quadrato) * std::min(1.f, dt / MEDIA);
		if (v.soglia != sogliaDb) {
			sogliaDb = v.soglia;
			sogliaQuadra = 100.f * std::pow(10.f, v.soglia / 10.f);
		}
		sopra = quadrato >= sogliaQuadra * (sopra ? ISTERESI * ISTERESI : 1.f);
		size_t voluto = std::min(lungo - 1, (size_t) std::max(0.f, std::floor(v.anticipo * hz + 0.5f)));
		// Alla prima volta vale subito, poi una manopola girata con la musica giù non fa uno scatto.
		bool prima = profondita < 0.f;
		profondita = prima ? v.abbassa : profondita + (v.abbassa - profondita) * std::min(1.f, dt / SFUMATURA);
		if (std::fabs(profondita - v.abbassa) < 0.001f)
			profondita = v.abbassa;
		voci = voci < 0.f ? v.voci : voci + (v.voci - voci) * std::min(1.f, dt / SFUMATURA);
		if (std::fabs(voci - v.voci) < 0.001f)
			voci = v.voci;
		if (prima)
			ritardo = voluto;
		subito.avanti(sopra, v, v.tenuta, profondita, dt);
		registrata.avanti(sopra, v, std::max(0.f, v.tenuta) + std::max(ritardo, voluto) * dt, profondita, dt);
		float guadagno = registrata.guadagno;

		float* qui = &anello[testa * 4];
		qui[0] = musicaSinistra;
		qui[1] = musicaDestra;
		qui[2] = voceSinistra;
		qui[3] = voceDestra;
		if (passaggio == 0 && voluto != ritardo) {
			nuovo = voluto;
			passaggio = passaggioIntero;
		}
		const float* a = aRitardo(ritardo);
		float s = a[0] * guadagno + a[2] * voci;
		float d = a[1] * guadagno + a[3] * voci;
		if (passaggio > 0) {
			const float* b = aRitardo(nuovo);
			float quanto = 1.f - (float) passaggio / passaggioIntero;
			s += (b[0] * guadagno + b[2] * voci - s) * quanto;
			d += (b[1] * guadagno + b[3] * voci - d) * quanto;
			if (--passaggio == 0)
				ritardo = nuovo;
		}
		testa = testa + 1 == lungo ? 0 : testa + 1;

		Uscite u;
		u.sinistra = musicaSinistra * subito.guadagno;
		u.destra = musicaDestra * subito.guadagno;
		u.duckingSinistra = s;
		u.duckingDestra = d;
		return u;
	}

	// Per il Display, in decibel: il livello della voce, dove 0 è 10 V, e di quanto la musica è giù adesso, in cuffia.
	float livello() const {
		return 10.f * std::log10(quadrato / 100.f + 1e-12f);
	}
	float giu() const {
		return subito.guadagno <= 0.f ? ABBASSA_MASSIMO : std::min(ABBASSA_MASSIMO, -20.f * std::log10(subito.guadagno));
	}
};


inline void Discesa::avanti(bool voce, const Valori& v, float tenuta, float profondita, float dt) {
	if (voce)
		resta = std::max(0.f, tenuta);
	else if (resta > 0.f)
		resta -= dt;
	bool giu = v.acceso && (voce || resta > 0.f);
	posto = giu ? std::min(1.f, posto + dt / std::max(0.001f, v.attacco)) : std::max(0.f, posto - dt / std::max(0.001f, v.rilascio));
	guadagno = posto <= 0.f ? 1.f : Ducking::guadagnoA(posto, profondita);
}

}  // namespace ducking
