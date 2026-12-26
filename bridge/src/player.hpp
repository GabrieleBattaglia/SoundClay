// Il cuore dell'oggetto Player, issue 17: la playlist, i due brani che si incrociano, i passaggi. Non usa niente di
// Rack né di Windows, così le prove lo fanno girare da solo, un campione alla volta; il resto sta in player.cpp.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
// Nato il 26 dicembre 2026 col ponte 2.25.0.
//
// Ci lavorano due fili. Quello del Player, il Regista, apre i file, li decodifica un po' in anticipo, li porta alla
// frequenza del motore e decide che cosa suona dopo. Quello dell'audio, il Banco, legge i campioni già pronti e fa le
// dissolvenze. Si parlano con code senza lucchetti: il filo dell'audio non aspetta mai.
#pragma once
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <functional>
#include <memory>
#include <mutex>
#include <random>
#include <string>
#include <vector>


namespace player {

const int CANALI = 2;
const double PI = 3.14159265358979323846;

struct Campione {
	float canali[CANALI];
};


// Un brano aperto: chi lo decodifica sta in player.cpp, e nelle prove è finto.
struct Lettore {
	virtual ~Lettore() {}
	virtual int frequenza() const = 0;
	// In secondi, zero se il file non lo dice.
	virtual double durata() const = 0;
	// Scrive fino a quanti campioni stereo, e dice quanti: zero è la fine, o un guasto.
	virtual int leggi(float* dove, int quanti) = 0;
	virtual bool salta(double secondi) = 0;
};


enum StatoDelBrano {
	IGNOTO,
	BUONO,
	MANCA,
	NON_SI_LEGGE,
};
// Apre un file: se non ci riesce dà un puntatore vuoto, e in esito il perché.
typedef std::function<std::unique_ptr<Lettore>(const std::string& file, int& esito)> Apri;


struct Brano {
	int64_t id = 0;
	std::string file;
	double durata = 0.0;
	int stato = IGNOTO;
};


// Porta un brano alla frequenza del motore, con 32 punti per campione e una finestra di Kaiser. Se le frequenze sono
// uguali i campioni passano come sono.
class Flusso {
	static const int PUNTI = 32;
	static const int FASI = 512;
	static const int BLOCCO = 4096;
	std::unique_ptr<Lettore> lettore;
	double passo;
	double posto = PUNTI / 2 - 1;
	bool finito = false;
	double fine = 0.0;
	std::vector<float> dentro;
	std::vector<float> tabella;

	static double bessel(double x) {
		double somma = 1.0, termine = 1.0;
		for (int k = 1; k < 30; k++) {
			termine *= (x / (2 * k)) * (x / (2 * k));
			somma += termine;
		}
		return somma;
	}

	void preparaLaTabella() {
		// Un motore più lento del file vuole un filtro più stretto, o le acute si ripiegano.
		double taglio = std::min(1.0, 1.0 / passo) * 0.95;
		tabella.resize((FASI + 1) * PUNTI);
		for (int f = 0; f <= FASI; f++) {
			double somma = 0.0;
			std::vector<double> pesi(PUNTI);
			for (int i = 0; i < PUNTI; i++) {
				double x = i - (PUNTI / 2 - 1) - f / (double) FASI;
				double seno = std::fabs(x) < 1e-9 ? 1.0 : std::sin(PI * x * taglio) / (PI * x * taglio);
				double r = x / (PUNTI / 2);
				pesi[i] = std::fabs(r) >= 1.0 ? 0.0 : seno * bessel(8.0 * std::sqrt(1.0 - r * r)) / bessel(8.0);
				somma += pesi[i];
			}
			for (int i = 0; i < PUNTI; i++)
				tabella[f * PUNTI + i] = (float) (pesi[i] / somma);
		}
	}

	size_t campioni() const {
		return dentro.size() / CANALI;
	}

	// Toglie quello che è già servito e legge un altro blocco; alla fine del file aggiunge un po' di silenzio.
	void caricaAltri() {
		size_t vecchi = (size_t) std::max(0.0, std::floor(posto) - (PUNTI / 2 - 1));
		vecchi = std::min(vecchi, campioni());
		dentro.erase(dentro.begin(), dentro.begin() + vecchi * CANALI);
		posto -= vecchi;
		size_t prima = dentro.size();
		dentro.resize(prima + BLOCCO * CANALI);
		int letti = std::max(0, lettore->leggi(&dentro[prima], BLOCCO));
		dentro.resize(prima + letti * CANALI);
		if (letti == 0) {
			finito = true;
			fine = campioni();
			dentro.resize(dentro.size() + PUNTI * CANALI, 0.f);
		}
	}

public:
	Flusso(std::unique_ptr<Lettore> l, double motore) : lettore(std::move(l)) {
		passo = std::max(1, lettore->frequenza()) / std::max(1000.0, motore);
		dentro.assign((PUNTI / 2 - 1) * CANALI, 0.f);
		if (passo != 1.0)
			preparaLaTabella();
	}

	double durata() const {
		return lettore->durata();
	}

	bool salta(double secondi) {
		return lettore->salta(secondi);
	}

	int leggi(float* dove, int quanti) {
		if (passo == 1.0)
			return std::max(0, lettore->leggi(dove, quanti));
		for (int n = 0; n < quanti; n++) {
			while (!finito && std::floor(posto) + PUNTI / 2 + 1 >= campioni())
				caricaAltri();
			if (finito && posto >= fine)
				return n;
			size_t interi = (size_t) posto;
			float f = (float) ((posto - interi) * FASI);
			int fase = std::min((int) f, FASI - 1);
			float resto = f - fase;
			const float* pesi = &tabella[fase * PUNTI];
			const float* v = &dentro[(interi - (PUNTI / 2 - 1)) * CANALI];
			float s = 0.f, d = 0.f;
			for (int i = 0; i < PUNTI; i++) {
				float peso = pesi[i] + (pesi[i + PUNTI] - pesi[i]) * resto;
				s += v[i * CANALI] * peso;
				d += v[i * CANALI + 1] * peso;
			}
			dove[n * CANALI] = s;
			dove[n * CANALI + 1] = d;
			posto += passo;
		}
		return quanti;
	}
};


// Una coda fra due fili, uno che scrive e uno che legge.
template <typename T, uint32_t N>
struct Anello {
	T dati[N];
	std::atomic<uint32_t> scritti{0}, letti{0};

	bool metti(const T& cosa) {
		uint32_t dove = scritti.load(std::memory_order_relaxed);
		if (dove - letti.load(std::memory_order_acquire) >= N)
			return false;
		dati[dove % N] = cosa;
		scritti.store(dove + 1, std::memory_order_release);
		return true;
	}
	bool togli(T& cosa) {
		uint32_t dove = letti.load(std::memory_order_relaxed);
		if (dove == scritti.load(std::memory_order_acquire))
			return false;
		cosa = dati[dove % N];
		letti.store(dove + 1, std::memory_order_release);
		return true;
	}
	bool vuoto() const {
		return letti.load(std::memory_order_acquire) == scritti.load(std::memory_order_acquire);
	}
};


enum StatoDelPiatto {
	VUOTO,   // del Regista
	PRONTO,  // caricato, il Banco non l'ha ancora preso
	GIRA,    // lo suona il Banco
	FINITO,  // il Banco ha finito, il Regista lo svuota
};


// Come i piatti di un disk jockey: su ognuno sta un brano, coi campioni già alla frequenza del motore.
struct Piatto {
	static const uint32_t MISURA = 1 << 17;
	std::vector<float> dati;
	std::atomic<uint32_t> scritti{0}, letti{0};
	std::atomic<int> stato{VUOTO};
	// Il file è stato letto fino in fondo: quello che resta nella coda è tutto.
	std::atomic<bool> letto{false};
	std::atomic<double> durata{0.0};
	// Quanti campioni del brano sono già passati, contando da dove è cominciato.
	std::atomic<int64_t> suonati{0};
	// Del Regista.
	std::unique_ptr<Flusso> flusso;
	int64_t brano = -1;
	// Del Banco: a che punto è la dissolvenza, da 0 a 1, e di quanto cambia a ogni campione.
	double livello = 1.0;
	double verso = 0.0;

	uint32_t pieni() const {
		return scritti.load(std::memory_order_acquire) - letti.load(std::memory_order_acquire);
	}
};


enum TipoDiOrdine {
	AVVIA,     // il piatto entra, e gli altri escono
	PROSSIMO,  // il piatto entrerà quando quello che suona sta per finire
	SCORDA,    // il prossimo non serve più
	FERMA,     // chi suona esce, e non entra nessuno
	RIPRENDI,  // il piatto stava uscendo, e torna
	SOSPENDI,
	RIATTACCA,
};
struct Ordine {
	int tipo;
	int piatto;
	float entra;
	float esce;
};


// Il filo dell'audio.
struct Banco {
	static const int PIATTI = 5;
	Piatto piatti[PIATTI];
	Anello<Ordine, 64> ordini;
	std::atomic<int> attivo{-1};
	std::atomic<int> prossimo{-1};
	// Quante volte la decodifica non ha tenuto il passo.
	std::atomic<uint32_t> buchi{0};
	bool sospeso = false;
	double presenza = 1.0;

	// Nessun taglio è più netto di così, o si sente uno schiocco.
	static double campioni(double secondi, double frequenza) {
		return std::max(secondi, 0.005) * frequenza;
	}

	void entra(int i, double secondi, double frequenza) {
		Piatto& p = piatti[i];
		// L'inizio di un brano comincia da solo: senza dissolvenza va com'è.
		p.livello = secondi > 0.0 ? 0.0 : 1.0;
		p.verso = secondi > 0.0 ? 1.0 / campioni(secondi, frequenza) : 0.0;
		p.stato.store(GIRA, std::memory_order_release);
		attivo.store(i, std::memory_order_release);
	}

	void escono(double secondi, double frequenza) {
		int a = attivo.load(std::memory_order_relaxed);
		for (int i = 0; i < PIATTI; i++) {
			Piatto& p = piatti[i];
			if (p.stato.load(std::memory_order_relaxed) != GIRA)
				continue;
			// Chi stava già uscendo lascia il posto subito: due brani insieme bastano.
			double quanto = i == a ? secondi : 0.02;
			double nuovo = -1.0 / campioni(quanto, frequenza);
			p.verso = i == a ? nuovo : std::min(p.verso, nuovo);
		}
		attivo.store(-1, std::memory_order_release);
	}

	void scordaIlProssimo() {
		int p = prossimo.load(std::memory_order_relaxed);
		if (p >= 0)
			piatti[p].stato.store(FINITO, std::memory_order_release);
		prossimo.store(-1, std::memory_order_release);
	}

	void esegui(const Ordine& o, double frequenza) {
		switch (o.tipo) {
			case AVVIA:
				escono(o.esce, frequenza);
				entra(o.piatto, o.entra, frequenza);
				break;
			case PROSSIMO:
				prossimo.store(o.piatto, std::memory_order_release);
				break;
			case SCORDA:
				scordaIlProssimo();
				break;
			case FERMA:
				scordaIlProssimo();
				escono(o.esce, frequenza);
				break;
			case RIPRENDI:
				if (piatti[o.piatto].stato.load(std::memory_order_relaxed) == GIRA) {
					piatti[o.piatto].verso = 1.0 / campioni(o.entra, frequenza);
					attivo.store(o.piatto, std::memory_order_release);
				}
				break;
			case SOSPENDI:
				sospeso = true;
				break;
			case RIATTACCA:
				sospeso = false;
				break;
		}
	}

	// Se è il momento di passare al brano dopo. Con la dissolvenza si comincia quando a quello che suona manca
	// altrettanto; senza, esattamente quando i suoi campioni finiscono.
	void guardaIlPassaggio(double dissolvenza, double frequenza) {
		int a = attivo.load(std::memory_order_relaxed);
		int p = prossimo.load(std::memory_order_relaxed);
		if (a < 0 || p < 0)
			return;
		Piatto& adesso = piatti[a];
		Piatto& dopo = piatti[p];
		bool letto = adesso.letto.load(std::memory_order_acquire);
		double secondi = dissolvenza;
		// Un brano corto non può stare tutto in una dissolvenza.
		for (double d : {adesso.durata.load(std::memory_order_relaxed), dopo.durata.load(std::memory_order_relaxed)}) {
			if (d > 0.0)
				secondi = std::min(secondi, d / 2);
		}
		double mancano;
		if (letto)
			mancano = adesso.pieni();
		else if (secondi > 0.0 && adesso.durata.load(std::memory_order_relaxed) > 0.0)
			mancano = adesso.durata.load(std::memory_order_relaxed) * frequenza - adesso.suonati.load(std::memory_order_relaxed);
		else
			return;
		if (mancano > secondi * frequenza)
			return;
		double quanto = std::max(0.0, std::min(secondi, mancano / frequenza));
		escono(quanto, frequenza);
		prossimo.store(-1, std::memory_order_release);
		entra(p, quanto, frequenza);
	}

	Campione avanti(double dissolvenza, double frequenza) {
		Campione esce = {{0.f, 0.f}};
		Ordine o;
		while (ordini.togli(o))
			esegui(o, frequenza);
		// La pausa abbassa in un centesimo di secondo, e poi ferma tutto dov'è.
		presenza += (sospeso ? -1.0 : 1.0) / (0.01 * frequenza);
		presenza = std::max(0.0, std::min(1.0, presenza));
		if (sospeso && presenza <= 0.0)
			return esce;
		guardaIlPassaggio(dissolvenza, frequenza);
		for (int i = 0; i < PIATTI; i++) {
			Piatto& p = piatti[i];
			if (p.stato.load(std::memory_order_acquire) != GIRA)
				continue;
			// Prima si guarda se il file è finito, poi se c'è ancora qualcosa: al contrario, l'ultimo pezzo arrivato in
			// mezzo si perderebbe.
			bool letto = p.letto.load(std::memory_order_acquire);
			if (p.pieni() == 0) {
				if (letto)
					lascia(i);
				else
					buchi.fetch_add(1, std::memory_order_relaxed);
				continue;
			}
			uint32_t dove = p.letti.load(std::memory_order_relaxed);
			const float* c = &p.dati[(dove % Piatto::MISURA) * CANALI];
			// Seno e coseno: a metà strada i due brani insieme hanno la stessa forza di uno solo.
			float volume = p.livello >= 1.0 ? 1.f : (float) std::sin(p.livello * PI / 2);
			for (int canale = 0; canale < CANALI; canale++)
				esce.canali[canale] += c[canale] * volume;
			p.letti.store(dove + 1, std::memory_order_release);
			p.suonati.fetch_add(1, std::memory_order_relaxed);
			p.livello = std::min(1.0, p.livello + p.verso);
			if (p.livello <= 0.0 && p.verso < 0.0)
				lascia(i);
		}
		for (int canale = 0; canale < CANALI; canale++)
			esce.canali[canale] *= (float) presenza;
		return esce;
	}

	void lascia(int i) {
		if (attivo.load(std::memory_order_relaxed) == i)
			attivo.store(-1, std::memory_order_release);
		piatti[i].stato.store(FINITO, std::memory_order_release);
	}
};


enum StatoDelPlayer {
	FERMO,
	SUONA,
	IN_PAUSA,
	SI_FERMA,  // la dissolvenza dello stop
};


enum TipoDiComando {
	PLAY,
	STOP,
	PAUSA,
	SUCCESSIVO,
	PRECEDENTE,
	VAI_AL_POSTO,  // il numero è il posto nella playlist, da zero
	VAI_AL_BRANO,  // il numero è l'id del brano
};
struct Comando {
	int tipo;
	int64_t numero;
};


// Quello che si vede da fuori.
struct Foto {
	int stato = FERMO;
	int posto = -1;  // nella playlist, da zero
	int quanti = 0;
	int mancanti = 0;
	std::string file;
	double posizione = 0.0;
	double durata = 0.0;
	std::vector<Brano> brani;
};


// Il filo del Player.
class Regista {
public:
	Banco banco;
	std::atomic<double> motore{48000.0};
	std::atomic<float> dissolvenza{0.f};
	std::atomic<bool> ripeti{false};
	std::atomic<bool> casuale{false};
	// I pulsanti e gli ingressi, dal filo dell'audio.
	Anello<Comando, 64> comandi;

private:
	Apri apri;
	std::mt19937 caso;
	// Sotto il lucchetto: la playlist come la vedono gli altri fili, e i comandi che arrivano da SoundClay.
	std::mutex mutex;
	std::vector<Brano> esposti;
	std::vector<Comando> daFuori;
	int64_t correnteEsposto = -1;
	int64_t daRiaprire = -1;
	bool listaNuova = false;
	std::atomic<int> stato{FERMO};
	// Solo del filo del Player.
	std::vector<Brano> brani;
	std::vector<Comando> attesa;
	// La fila dei brani, per id, e a che punto si è: col Casuale continua a crescere, un giro dopo l'altro.
	std::vector<int64_t> fila;
	int punto = -1;
	int64_t corrente = -1;
	int pronto = -1;
	int fermando = -1;
	int puntoPronto = -1;
	bool ripresa = false;
	bool nienteDopo = false;
	bool eraCasuale = false;
	bool eraRipeti = false;
	double frequenza = 48000.0;

	static int cerca(const std::vector<Brano>& dove, int64_t id) {
		for (size_t i = 0; i < dove.size(); i++) {
			if (dove[i].id == id)
				return (int) i;
		}
		return -1;
	}

	bool ordina(int tipo, int piatto = -1, double entra = 0.0, double esce = 0.0) {
		Ordine o = {tipo, piatto, (float) entra, (float) esce};
		return banco.ordini.metti(o);
	}

	// Una mescolata nuova; il primo non è quello che si è appena sentito.
	std::vector<int64_t> mescolata(int64_t appena) {
		std::vector<int64_t> nuovi;
		for (const Brano& b : brani)
			nuovi.push_back(b.id);
		std::shuffle(nuovi.begin(), nuovi.end(), caso);
		if (nuovi.size() > 1 && nuovi[0] == appena)
			std::swap(nuovi[0], nuovi[1 + caso() % (nuovi.size() - 1)]);
		return nuovi;
	}

	// La fila rifatta da capo, tenendo il brano corrente dov'è.
	void rifaiLaFila() {
		if (casuale) {
			fila = mescolata(-1);
			std::vector<int64_t>::iterator lui = std::find(fila.begin(), fila.end(), corrente);
			if (lui != fila.end())
				std::iter_swap(fila.begin(), lui);
			punto = lui != fila.end() ? 0 : -1;
			return;
		}
		fila.clear();
		for (const Brano& b : brani)
			fila.push_back(b.id);
		punto = cerca(brani, corrente);
	}

	// La playlist è cambiata: chi c'era resta, coi suoi dati, e chi suona continua anche se è stato tolto.
	void prendiLaLista() {
		std::vector<Brano> nuovi;
		{
			std::lock_guard<std::mutex> chiuso(mutex);
			if (!listaNuova)
				return;
			listaNuova = false;
			nuovi = esposti;
			// Riaprendo una patch, il brano a cui si era arrivati.
			if (daRiaprire >= 0 && stato == FERMO)
				corrente = daRiaprire;
			daRiaprire = -1;
		}
		std::vector<Brano> vecchi = brani;
		brani = nuovi;
		nienteDopo = false;
		if (casuale) {
			std::vector<int64_t> tenuti;
			int nuovoPunto = -1;
			for (size_t i = 0; i < fila.size(); i++) {
				if (cerca(brani, fila[i]) < 0)
					continue;
				tenuti.push_back(fila[i]);
				if ((int) i <= punto)
					nuovoPunto = (int) tenuti.size() - 1;
			}
			// Quelli aggiunti si infilano a caso fra quelli che devono ancora venire.
			for (const Brano& b : brani) {
				if (std::find(tenuti.begin(), tenuti.end(), b.id) == tenuti.end())
					tenuti.insert(tenuti.begin() + (nuovoPunto + 1) + caso() % (tenuti.size() - nuovoPunto), b.id);
			}
			fila = tenuti;
			punto = nuovoPunto;
		}
		else {
			fila.clear();
			for (const Brano& b : brani)
				fila.push_back(b.id);
			punto = cerca(brani, corrente);
			// Tolto quello che suona, dopo viene quello che gli stava sotto.
			if (punto < 0 && corrente >= 0 && !fila.empty()) {
				punto = (int) fila.size() - 1;
				for (int i = cerca(vecchi, corrente) + 1; i < (int) vecchi.size(); i++) {
					int posto = cerca(brani, vecchi[i].id);
					if (posto >= 0) {
						punto = posto - 1;
						break;
					}
				}
			}
		}
		if (stato == FERMO && cerca(brani, corrente) < 0) {
			corrente = fila.empty() ? -1 : fila[(size_t) std::max(0, std::min((int) fila.size() - 1, punto + 1))];
			punto = (int) (std::find(fila.begin(), fila.end(), corrente) - fila.begin());
		}
		rifaiIlProssimo();
		esponi();
	}

	void esponi() {
		std::lock_guard<std::mutex> chiuso(mutex);
		correnteEsposto = corrente;
		if (listaNuova)
			return;
		esposti = brani;
	}

	void segna(int64_t id, int nuovo, double durata) {
		int i = cerca(brani, id);
		if (i < 0)
			return;
		brani[i].stato = nuovo;
		if (durata > 0.0)
			brani[i].durata = durata;
		std::lock_guard<std::mutex> chiuso(mutex);
		int fuori = cerca(esposti, id);
		if (fuori >= 0 && esposti[fuori].file == brani[i].file) {
			esposti[fuori].stato = nuovo;
			esposti[fuori].durata = brani[i].durata;
		}
	}

	// Il brano su un piatto libero, coi primi campioni già pronti; -1 se non ci sono piatti, -2 se non si apre.
	int carica(int64_t id, double da = 0.0) {
		int posto = cerca(brani, id);
		if (posto < 0)
			return -2;
		int libero = -1;
		for (int i = 0; i < Banco::PIATTI && libero < 0; i++) {
			if (banco.piatti[i].stato.load(std::memory_order_acquire) == VUOTO)
				libero = i;
		}
		if (libero < 0)
			return -1;
		int esito = NON_SI_LEGGE;
		std::unique_ptr<Lettore> lettore = apri(brani[posto].file, esito);
		if (!lettore) {
			segna(id, esito, 0.0);
			return -2;
		}
		Piatto& p = banco.piatti[libero];
		p.flusso.reset(new Flusso(std::move(lettore), frequenza));
		double durata = p.flusso->durata();
		segna(id, BUONO, durata);
		p.dati.resize((size_t) Piatto::MISURA * CANALI);
		p.scritti = 0;
		p.letti = 0;
		p.letto = false;
		p.brano = id;
		p.durata = durata;
		p.suonati = 0;
		if (da > 0.0 && p.flusso->salta(da))
			p.suonati = (int64_t) (da * frequenza);
		riempi(p, (uint32_t) (frequenza * 0.1));
		p.stato.store(PRONTO, std::memory_order_release);
		return libero;
	}

	// Decodifica finché nel piatto ce ne sono almeno tanti, o fino alla fine del file.
	void riempi(Piatto& p, uint32_t almeno) {
		const uint32_t BLOCCO = 2048;
		almeno = std::min(almeno, Piatto::MISURA - BLOCCO);
		while (!p.letto.load(std::memory_order_relaxed) && p.pieni() < almeno) {
			uint32_t dove = p.scritti.load(std::memory_order_relaxed);
			// Un blocco alla volta, senza scavalcare il fondo della coda.
			uint32_t quanti = std::min(BLOCCO, Piatto::MISURA - dove % Piatto::MISURA);
			int letti = p.flusso->leggi(&p.dati[(dove % Piatto::MISURA) * CANALI], (int) quanti);
			p.scritti.store(dove + letti, std::memory_order_release);
			if (letti < (int) quanti) {
				// La durata vera, che nei file a velocità variabile può non essere quella dichiarata.
				double vera = (p.suonati.load() + p.pieni()) / frequenza;
				p.durata = vera;
				p.letto.store(true, std::memory_order_release);
			}
		}
	}

	void svuotaIPiatti() {
		for (Piatto& p : banco.piatti) {
			if (p.stato.load(std::memory_order_acquire) == FINITO) {
				p.flusso.reset();
				p.brano = -1;
				p.stato.store(VUOTO, std::memory_order_release);
			}
		}
	}

	// Il posto dopo o prima nella fila, o -1. Col Casuale e il Ripeti la fila si allunga con una mescolata nuova.
	int vicino(int da, int verso) {
		int dove = da + verso;
		if (fila.empty())
			return -1;
		if (dove >= (int) fila.size()) {
			if (!ripeti)
				return -1;
			if (!casuale)
				return 0;
			std::vector<int64_t> altri = mescolata(fila.back());
			fila.insert(fila.end(), altri.begin(), altri.end());
			return dove;
		}
		if (dove < 0)
			return ripeti && !casuale ? (int) fila.size() - 1 : -1;
		return dove;
	}

	// Carica il primo brano che si legge, a partire da quel posto nella fila e andando in quel verso.
	// Dà il piatto, e in dove il posto; -1 se i piatti sono occupati, -2 se non se ne legge nessuno.
	int caricaDa(int posto, int verso, int& dove) {
		for (size_t prove = 0; posto >= 0 && prove < std::max<size_t>(1, brani.size()); prove++) {
			int piatto = carica(fila[posto]);
			if (piatto >= -1) {
				dove = posto;
				return piatto;
			}
			posto = vicino(posto, verso);
		}
		return -2;
	}

	double limitata(int piatto) const {
		double secondi = dissolvenza.load();
		double durata = banco.piatti[piatto].durata.load();
		return durata > 0.0 ? std::min(secondi, durata / 2) : secondi;
	}

	// Il piatto entra adesso.
	void avvia(int piatto, int posto, bool netto) {
		scordaIlPronto();
		double secondi = limitata(piatto);
		if (netto || stato == IN_PAUSA)
			ordina(RIATTACCA);
		ordina(AVVIA, piatto, secondi, netto || stato == IN_PAUSA ? 0.0 : secondi);
		punto = posto;
		corrente = fila[posto];
		stato = SUONA;
		fermando = -1;
		ripresa = false;
		nienteDopo = false;
		accorciaLaFila();
		esponi();
	}

	void accorciaLaFila() {
		int n = (int) brani.size();
		if (casuale && n > 0 && punto >= 3 * n) {
			fila.erase(fila.begin(), fila.begin() + n);
			punto -= n;
		}
	}

	void scordaIlPronto() {
		if (pronto >= 0)
			ordina(SCORDA);
		pronto = -1;
	}

	void rifaiIlProssimo() {
		// Se il passaggio è già cominciato non c'è niente da rifare.
		if (pronto >= 0 && banco.attivo.load() != pronto)
			scordaIlPronto();
		nienteDopo = false;
	}

	double posizione(int piatto) const {
		return banco.piatti[piatto].suonati.load() / frequenza;
	}

	// Falso se bisogna riprovare fra poco, perché i piatti sono tutti occupati.
	bool esegui(const Comando& c) {
		int adesso = banco.attivo.load();
		int dove = -1;
		int piatto = -2;
		switch (c.tipo) {
			case PLAY:
				if (stato == IN_PAUSA) {
					ordina(RIATTACCA);
					stato = SUONA;
				}
				else if (stato == SI_FERMA && fermando >= 0) {
					ordina(RIPRENDI, fermando, limitata(fermando));
					stato = SUONA;
					ripresa = true;
				}
				else if (stato == FERMO && !fila.empty()) {
					piatto = caricaDa(std::max(0, punto), 1, dove);
					if (piatto == -1)
						return false;
					if (piatto >= 0)
						avvia(piatto, dove, false);
				}
				return true;
			case STOP:
				if (stato == SUONA || stato == IN_PAUSA) {
					fermando = adesso;
					pronto = -1;
					ordina(FERMA, -1, 0.0, stato == IN_PAUSA || adesso < 0 ? 0.0 : limitata(adesso));
					if (stato == IN_PAUSA)
						ordina(RIATTACCA);
					stato = SI_FERMA;
				}
				else if (stato == SI_FERMA && fermando >= 0) {
					// Un secondo stop non aspetta la dissolvenza.
					ordina(RIPRENDI, fermando, 1.0);
					ordina(FERMA);
				}
				return true;
			case PAUSA:
				if (stato == SUONA) {
					ordina(SOSPENDI);
					stato = IN_PAUSA;
				}
				else if (stato == IN_PAUSA) {
					ordina(RIATTACCA);
					stato = SUONA;
				}
				return true;
			case SUCCESSIVO:
			case PRECEDENTE: {
				int verso = c.tipo == SUCCESSIVO ? 1 : -1;
				if (fila.empty())
					return true;
				// Come nei lettori musicali: dopo i primi tre secondi il precedente ricomincia il brano.
				bool daCapo = verso < 0 && adesso >= 0 && posizione(adesso) > 3.0;
				int posto = daCapo ? punto : vicino(punto, verso);
				if (posto < 0 && verso < 0)
					posto = 0;
				if (posto < 0)
					return true;
				if (stato == FERMO) {
					// Da fermo si sceglie soltanto.
					punto = posto;
					corrente = fila[posto];
					esponi();
					return true;
				}
				piatto = caricaDa(posto, daCapo ? 1 : verso, dove);
				if (piatto == -1)
					return false;
				if (piatto >= 0)
					avvia(piatto, dove, false);
				return true;
			}
			case VAI_AL_POSTO:
			case VAI_AL_BRANO: {
				int posto = c.tipo == VAI_AL_BRANO ? cerca(brani, c.numero) : c.numero >= 0 && c.numero < (int64_t) brani.size() ? (int) c.numero : -1;
				if (posto < 0)
					return true;
				piatto = carica(brani[posto].id);
				if (piatto == -1)
					return false;
				if (piatto < 0)
					return true;
				dove = posto;
				if (casuale) {
					// Prende il posto subito dopo quello di adesso, e più avanti non torna.
					std::vector<int64_t>::iterator poi = std::find(fila.begin() + (punto + 1), fila.end(), brani[posto].id);
					if (poi != fila.end())
						fila.erase(poi);
					dove = punto + 1;
					fila.insert(fila.begin() + dove, brani[posto].id);
				}
				avvia(piatto, dove, false);
				return true;
			}
		}
		return true;
	}

	// Il Banco è passato da sé al brano dopo, o ha finito.
	void seguiIlBanco() {
		if (!banco.ordini.vuoto())
			return;
		int adesso = banco.attivo.load();
		if (pronto >= 0 && adesso == pronto) {
			pronto = -1;
			punto = puntoPronto;
			corrente = banco.piatti[adesso].brano;
			nienteDopo = false;
			accorciaLaFila();
			esponi();
		}
		if (stato == SUONA && adesso < 0) {
			if (ripresa) {
				// Il brano si era spento un attimo prima di riprenderlo: si ricomincia.
				ripresa = false;
				int dove = -1;
				int piatto = caricaDa(std::max(0, punto), 1, dove);
				if (piatto >= 0) {
					avvia(piatto, dove, false);
					return;
				}
			}
			// La playlist è finita: il prossimo play riparte dal primo.
			stato = FERMO;
			scordaIlPronto();
			if (casuale)
				fila = mescolata(corrente);
			punto = fila.empty() ? -1 : 0;
			corrente = fila.empty() ? -1 : fila[0];
			esponi();
		}
		if (adesso >= 0)
			ripresa = false;
		if (stato == SI_FERMA) {
			bool gira = false;
			for (const Piatto& p : banco.piatti)
				gira = gira || p.stato.load() == GIRA;
			if (!gira) {
				stato = FERMO;
				fermando = -1;
				if (cerca(brani, corrente) < 0) {
					punto = fila.empty() ? -1 : std::max(0, std::min((int) fila.size() - 1, punto + 1));
					corrente = fila.empty() ? -1 : fila[punto];
					esponi();
				}
			}
		}
	}

	void preparaIlProssimo() {
		int adesso = banco.attivo.load();
		if (stato != SUONA || pronto >= 0 || nienteDopo || adesso < 0 || !banco.ordini.vuoto())
			return;
		const Piatto& p = banco.piatti[adesso];
		double durata = p.durata.load();
		// Un paio di secondi prima di quando servirà.
		if (!p.letto.load() && (durata <= 0.0 || durata - posizione(adesso) > dissolvenza.load() + 2.0))
			return;
		int posto = vicino(punto, 1);
		int dove = -1;
		int piatto = posto < 0 ? -2 : caricaDa(posto, 1, dove);
		if (piatto >= 0) {
			pronto = piatto;
			puntoPronto = dove;
			ordina(PROSSIMO, piatto);
		}
		else if (piatto == -2) {
			nienteDopo = true;
		}
	}

	// La frequenza del motore è cambiata: quello che è già decodificato non vale più.
	void cambiaFrequenza() {
		double nuova = motore.load();
		if (std::fabs(nuova - frequenza) < 1.0 || !banco.ordini.vuoto())
			return;
		int adesso = banco.attivo.load();
		double dove = adesso >= 0 ? posizione(adesso) : 0.0;
		int64_t chi = adesso >= 0 ? banco.piatti[adesso].brano : -1;
		frequenza = nuova;
		scordaIlPronto();
		nienteDopo = false;
		if (chi < 0)
			return;
		int piatto = carica(chi, dove);
		if (piatto >= 0)
			ordina(AVVIA, piatto, 0.005, 0.005);
	}

	// Le durate dei brani appena aggiunti, uno per volta quando non c'è altro da fare.
	bool misuraUnaDurata() {
		for (const Brano& b : brani) {
			if (b.stato != IGNOTO)
				continue;
			int esito = NON_SI_LEGGE;
			int64_t id = b.id;
			std::unique_ptr<Lettore> lettore = apri(b.file, esito);
			segna(id, lettore ? BUONO : esito, lettore ? lettore->durata() : 0.0);
			return true;
		}
		return false;
	}

public:
	explicit Regista(Apri a, uint32_t seme = std::random_device()()) : apri(a), caso(seme) {}

	// Un giro del filo: dà quanti millisecondi aspettare prima del prossimo.
	int passo() {
		svuotaIPiatti();
		seguiIlBanco();
		prendiLaLista();
		if (casuale != eraCasuale) {
			eraCasuale = casuale;
			rifaiLaFila();
			rifaiIlProssimo();
		}
		if (ripeti != eraRipeti) {
			eraRipeti = ripeti;
			rifaiIlProssimo();
		}
		cambiaFrequenza();
		Comando c;
		while (comandi.togli(c))
			attesa.push_back(c);
		{
			std::lock_guard<std::mutex> chiuso(mutex);
			attesa.insert(attesa.end(), daFuori.begin(), daFuori.end());
			daFuori.clear();
		}
		// Un comando alla volta: il successivo deve vedere che cosa ha fatto il Banco del precedente.
		if (!attesa.empty() && banco.ordini.vuoto() && esegui(attesa.front()))
			attesa.erase(attesa.begin());
		preparaIlProssimo();
		bool pieni = true;
		for (Piatto& p : banco.piatti) {
			int s = p.stato.load(std::memory_order_acquire);
			if (s != GIRA && s != PRONTO)
				continue;
			uint32_t prima = p.pieni();
			riempi(p, std::min(prima + 16384, Piatto::MISURA));
			pieni = pieni && (p.letto || p.pieni() > Piatto::MISURA / 2);
		}
		if (!pieni)
			return 1;
		if (misuraUnaDurata())
			return 1;
		return attesa.empty() ? 10 : 2;
	}

	// Dagli altri fili.
	void metti(const std::vector<Brano>& nuovi) {
		std::lock_guard<std::mutex> chiuso(mutex);
		std::vector<Brano> lista = nuovi;
		for (Brano& b : lista) {
			int c = cerca(esposti, b.id);
			// Di un brano che c'era già si sa già tutto.
			if (c >= 0 && esposti[c].file == b.file && esposti[c].stato == BUONO) {
				b.durata = esposti[c].durata;
				b.stato = BUONO;
			}
		}
		esposti = lista;
		listaNuova = true;
	}

	void comanda(int tipo, int64_t numero = 0) {
		std::lock_guard<std::mutex> chiuso(mutex);
		Comando c = {tipo, numero};
		daFuori.push_back(c);
	}

	// Il brano da cui ripartire, riaprendo una patch.
	void scegli(int64_t id) {
		std::lock_guard<std::mutex> chiuso(mutex);
		if (stato == FERMO) {
			correnteEsposto = id;
			daRiaprire = id;
		}
	}

	Foto foto() {
		Foto f;
		f.stato = stato;
		int a = banco.attivo.load();
		{
			std::lock_guard<std::mutex> chiuso(mutex);
			f.brani = esposti;
			f.posto = cerca(esposti, correnteEsposto);
		}
		f.quanti = (int) f.brani.size();
		for (const Brano& b : f.brani)
			f.mancanti += b.stato == MANCA || b.stato == NON_SI_LEGGE;
		if (f.posto >= 0) {
			f.file = f.brani[f.posto].file;
			f.durata = f.brani[f.posto].durata;
		}
		if (a >= 0 && f.stato != FERMO) {
			f.posizione = banco.piatti[a].suonati.load() / motore.load();
			if (banco.piatti[a].durata.load() > 0.0)
				f.durata = banco.piatti[a].durata.load();
		}
		return f;
	}

	int64_t brano() {
		std::lock_guard<std::mutex> chiuso(mutex);
		return correnteEsposto;
	}
};

}  // namespace player
