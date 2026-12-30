// Il cuore dell'oggetto Player, issue 17: la playlist, i due brani che si incrociano, i passaggi. Non usa niente di
// Rack né di Windows, così le prove lo fanno girare da solo, un campione alla volta; il resto sta in player.cpp.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
// Nato il 26 dicembre 2026 col ponte 2.25.0.
//
// Ci lavorano tre fili. Quello del Player, il Regista, apre i file, li decodifica in anticipo, li porta alla frequenza
// del motore e decide che cosa suona dopo. Quello dell'audio, il Banco, legge i campioni già pronti e fa le dissolvenze.
// Si parlano con code senza lucchetti: il filo dell'audio non aspetta mai. Il terzo misura le durate, e guarda se i
// file che mancavano sono tornati: un disco lento, o di rete, non deve fermare la musica.
#pragma once
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <functional>
#include <memory>
#include <mutex>
#include <random>
#include <set>
#include <string>
#include <unordered_map>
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
	// Vero se la lettura si è interrotta prima della fine, per esempio perché hanno tolto il disco.
	virtual bool guasto() const {
		return false;
	}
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
	// La durata è quella contata leggendolo tutto, e non quella dichiarata.
	bool contata = false;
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

	bool guasto() const {
		return lettore->guasto();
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
	// Quanti campioni ci stanno, sempre una potenza di due.
	uint32_t misura = 0;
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
	std::string file;
	// Del Banco: a che punto è la dissolvenza, da 0 a 1, e di quanto cambia a ogni campione.
	double livello = 1.0;
	double verso = 0.0;

	uint32_t pieni() const {
		return scritti.load(std::memory_order_acquire) - letti.load(std::memory_order_acquire);
	}
	void prepara(double campioni) {
		uint32_t serve = 1 << 17;
		while (serve < campioni && serve < (1u << 24))
			serve *= 2;
		misura = serve;
		dati.resize((size_t) misura * CANALI);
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
	std::atomic<uint32_t> eseguiti{0};
	std::atomic<int> attivo{-1};
	std::atomic<int> prossimo{-1};
	// Quante volte la decodifica non ha tenuto il passo.
	std::atomic<uint32_t> buchi{0};
	bool sospeso = false;
	double presenza = 1.0;
	// Gli stop e le pause chiesti dai pulsanti, e quelli di cui il Regista si è occupato: se è fermo su un file lento
	// il Banco tace da sé, e il Regista rimette tutto a posto quando si libera.
	std::atomic<uint32_t> chiesti{0};
	std::atomic<uint32_t> uditi{0};
	// L'ultimo chiesto, STOP o PAUSA: finché il Regista non lo sente, lo stato vero è già questo.
	std::atomic<int> ultimoChiesto{0};
	bool urgente = false;
	int aspetta = 0;

	// Vero se c'è uno stop, o una pausa, di cui il Regista non si è ancora occupato.
	bool daSentire() const {
		return (int32_t) (uditi.load(std::memory_order_acquire) - chiesti.load(std::memory_order_acquire)) < 0;
	}

	// Nessun taglio è più netto di così, o si sente uno schiocco.
	static double campioni(double secondi, double frequenza) {
		return std::max(secondi, 0.005) * frequenza;
	}

	// Per il Regista: tutti gli ordini dati sono stati eseguiti fino in fondo, e non soltanto tolti dalla coda.
	bool fatti() const {
		return eseguiti.load(std::memory_order_acquire) == ordini.scritti.load(std::memory_order_relaxed);
	}

	void entra(int i, double secondi, double frequenza) {
		Piatto& p = piatti[i];
		// L'inizio di un brano comincia da solo: senza dissolvenza va com'è.
		p.livello = secondi > 0.0 ? 0.0 : 1.0;
		p.verso = secondi > 0.0 ? 1.0 / campioni(secondi, frequenza) : 0.0;
		p.stato.store(GIRA, std::memory_order_release);
		attivo.store(i, std::memory_order_release);
	}

	// resta dice che subito dopo entra un altro: il Regista non deve vedere un attimo senza nessuno, che per lui è la
	// fine della playlist.
	void escono(double secondi, double frequenza, bool resta = false) {
		int a = attivo.load(std::memory_order_relaxed);
		for (int i = 0; i < PIATTI; i++) {
			Piatto& p = piatti[i];
			if (p.stato.load(std::memory_order_relaxed) != GIRA)
				continue;
			if (sospeso && presenza <= 0.0) {
				// In pausa non si sente già più niente: sfumarlo adesso, mentre la pausa finisce, sarebbe uno schiocco.
				p.stato.store(FINITO, std::memory_order_release);
				continue;
			}
			// Chi stava già uscendo lascia il posto subito: due brani insieme bastano.
			double quanto = i == a ? secondi : 0.02;
			double nuovo = -1.0 / campioni(quanto, frequenza);
			p.verso = i == a ? nuovo : std::min(p.verso, nuovo);
		}
		if (!resta)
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
				escono(o.esce, frequenza, true);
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
				// Se intanto è arrivato un altro stop, o un'altra pausa, resta zitto.
				sospeso = daSentire();
				break;
		}
	}

	// Se è il momento di passare al brano dopo. Con la dissolvenza si comincia quando a quello che suona manca
	// altrettanto; senza, esattamente quando i suoi campioni finiscono. Quanto manca si sa solo a file letto tutto: la
	// durata dichiarata, in un MP3 a velocità variabile, può essere la metà di quella vera.
	void guardaIlPassaggio(double dissolvenza, double frequenza) {
		int a = attivo.load(std::memory_order_relaxed);
		int p = prossimo.load(std::memory_order_relaxed);
		if (p < 0)
			return;
		if (a < 0) {
			// Il file si è aperto così piano che quello di prima è già finito: entra appena c'è.
			prossimo.store(-1, std::memory_order_release);
			entra(p, 0.0, frequenza);
			return;
		}
		Piatto& adesso = piatti[a];
		Piatto& dopo = piatti[p];
		if (!adesso.letto.load(std::memory_order_acquire))
			return;
		double secondi = dissolvenza;
		// Un brano corto non può stare tutto in una dissolvenza.
		for (double d : {adesso.durata.load(std::memory_order_relaxed), dopo.durata.load(std::memory_order_relaxed)}) {
			if (d > 0.0)
				secondi = std::min(secondi, d / 2);
		}
		double mancano = adesso.pieni();
		if (mancano > secondi * frequenza)
			return;
		double quanto = std::min(secondi, mancano / frequenza);
		escono(quanto, frequenza, true);
		prossimo.store(-1, std::memory_order_release);
		entra(p, quanto, frequenza);
	}

	Campione avanti(double dissolvenza, double frequenza) {
		Campione esce = {{0.f, 0.f}};
		Ordine o;
		while (ordini.togli(o)) {
			esegui(o, frequenza);
			eseguiti.fetch_add(1, std::memory_order_release);
		}
		if (urgente) {
			if (!daSentire())
				urgente = false;
			else if (++aspetta > 0.1 * frequenza) {
				urgente = false;
				sospeso = true;
			}
		}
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
			const float* c = &p.dati[(size_t) (dove % p.misura) * CANALI];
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
	MESCOLA,       // da fermo, o mentre si ferma, col Casuale: un ordine nuovo, primo compreso
};
struct Comando {
	int tipo;
	int64_t numero;
	// Quando è arrivato, contando insieme quelli dei pulsanti e quelli di SoundClay.
	uint32_t arrivo;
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


// Al posto dell'id, per il brano che suona dopo essere stato tolto dalla playlist, quando l'id ce l'ha un altro file.
const int64_t TOLTO = -2;


// Il filo del Player.
class Regista {
public:
	Banco banco;
	// Il modulo sta per sparire: nessun altro file si apre.
	std::atomic<bool> fine{false};
	// Quanti secondi si decodificano in anticipo, almeno. Devono bastare per la dissolvenza più lunga, che parte solo a
	// file letto tutto, e per aspettare un file seguente che si apre piano.
	double scorta = 14.0;
	std::atomic<double> motore{48000.0};
	std::atomic<float> dissolvenza{0.f};
	std::atomic<bool> ripeti{false};
	std::atomic<bool> casuale{false};
	// I pulsanti e gli ingressi, dal filo dell'audio.
	Anello<Comando, 64> comandi;
	std::atomic<uint32_t> arrivi{0};
	// Il filo del Player gira: solo allora c'è chi sente uno stop, e chi rimette la voce dopo.
	std::atomic<bool> vivo{false};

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
	// Quello che ha trovato il filo delle misure, da portare in brani; e l'ultimo mancante che ha ricontrollato.
	std::vector<Brano> misurati;
	int64_t ricontrollato = -1;
	std::atomic<int> stato{FERMO};
	// Solo del filo del Player.
	std::vector<Brano> brani;
	std::vector<Comando> attesa;
	// La fila dei brani, per id, e a che punto si è: col Casuale continua a crescere, un giro dopo l'altro.
	std::vector<int64_t> fila;
	int punto = -1;
	int64_t corrente = -1;
	// Chi ha suonato per ultimo: da fermo corrente può essere già un altro, scelto ma non ancora sentito.
	int64_t sentito = -1;
	int pronto = -1;
	std::atomic<int> fermando{-1};
	int puntoPronto = -1;
	// Un prossimo disdetto: se il Banco l'aveva già fatto entrare, è lui che suona.
	int disdetto = -1;
	// I brani che la ricerca in corso ha già trovato illeggibili, e se il primo comando in attesa va ritentato.
	std::set<int64_t> provati;
	bool ritenta = false;
	// Del precedente che si ritenta: com'era quando è stato premuto.
	bool daCapo = false;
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

	// Un file che manca o non si legge: nella fila c'è, ma non suona.
	static bool nonSiApre(const Brano& b) {
		return b.stato == MANCA || b.stato == NON_SI_LEGGE;
	}

	// Una mescolata nuova; il primo non è quello che si è appena sentito, né uno che si sa già che non si apre: al suo
	// posto partirebbe il secondo, che può essere proprio quello appena sentito. Chi non può fare da primo si scambia con
	// uno a caso, e non col primo buono: tornerebbe secondo quasi sempre.
	std::vector<int64_t> mescolata(int64_t appena) {
		std::vector<Brano*> ordine;
		for (Brano& b : brani)
			ordine.push_back(&b);
		std::shuffle(ordine.begin(), ordine.end(), caso);
		std::vector<size_t> buoni;
		for (size_t i = 0; i < ordine.size(); i++) {
			if (ordine[i]->id != appena && !nonSiApre(*ordine[i]))
				buoni.push_back(i);
		}
		if (!buoni.empty() && buoni[0] != 0)
			std::swap(ordine[0], ordine[buoni[caso() % buoni.size()]]);
		std::vector<int64_t> nuovi;
		for (const Brano* b : ordine)
			nuovi.push_back(b->id);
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
		std::vector<Brano> vecchi;
		bool riaperto = false;
		{
			std::lock_guard<std::mutex> chiuso(mutex);
			if (!listaNuova)
				return;
			listaNuova = false;
			vecchi.swap(brani);
			brani = esposti;
			misurati.clear();
			// Riaprendo una patch, il brano a cui si era arrivati.
			riaperto = daRiaprire >= 0 && stato == FERMO;
			if (riaperto) {
				corrente = daRiaprire;
				// SoundClay cambia la playlist rimandando tutti i dati del modulo, brano compreso: chi ha già suonato qui resta.
				if (sentito == -1)
					sentito = daRiaprire;
			}
			daRiaprire = -1;
		}
		// Un id che adesso ha un altro file è un brano nuovo, e quello di prima è stato tolto.
		std::unordered_map<int64_t, size_t> prima;
		for (size_t i = 0; i < vecchi.size(); i++)
			prima[vecchi[i].id] = i;
		std::set<int64_t> cambiati;
		for (const Brano& b : brani) {
			std::unordered_map<int64_t, size_t>::iterator lui = prima.find(b.id);
			if (lui != prima.end() && vecchi[lui->second].file != b.file)
				cambiati.insert(b.id);
		}
		int eraA = riaperto ? -1 : cerca(vecchi, corrente);
		if (!riaperto && cambiati.count(corrente))
			corrente = TOLTO;
		if (cambiati.count(sentito))
			sentito = TOLTO;
		// Di quello che suona si guarda il file che suona davvero: poteva essere stato tolto già prima.
		for (int i = 0; i < Banco::PIATTI; i++) {
			Piatto& p = banco.piatti[i];
			int posto = p.stato.load() == VUOTO ? -1 : cerca(brani, p.brano);
			if (posto < 0 || brani[posto].file == p.file)
				continue;
			if (corrente == p.brano && i == banco.attivo.load())
				corrente = TOLTO;
			p.brano = TOLTO;
		}
		nienteDopo = false;
		if (casuale) {
			std::vector<int64_t> tenuti;
			int nuovoPunto = -1;
			for (size_t i = 0; i < fila.size(); i++) {
				if (cerca(brani, fila[i]) < 0 || cambiati.count(fila[i]))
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
			if (riaperto)
				rifaiLaFila();
		}
		else {
			std::vector<int64_t> eraCosi;
			eraCosi.swap(fila);
			int eraPunto = std::min(punto, (int) eraCosi.size() - 1);
			for (const Brano& b : brani)
				fila.push_back(b.id);
			punto = cerca(brani, corrente);
			// Tolto quello che suona, dopo viene quello che gli stava sotto.
			if (punto < 0 && eraA >= 0 && !fila.empty()) {
				punto = (int) fila.size() - 1;
				for (int i = corrente == TOLTO ? eraA : eraA + 1; i < (int) vecchi.size(); i++) {
					int posto = cerca(brani, vecchi[i].id);
					if (posto >= 0) {
						punto = posto - 1;
						break;
					}
				}
			}
			else {
				// Era già stato tolto prima: si resta dopo lo stesso brano, e quelli aggiunti in fondo vengono dopo.
				for (int i = eraPunto; i >= 0 && punto < 0; i--)
					punto = cerca(brani, eraCosi[i]);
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
		prendiLeMisure();
		esposti = brani;
	}

	// Col lucchetto già chiuso.
	void prendiLeMisure() {
		for (const Brano& m : misurati) {
			int i = cerca(brani, m.id);
			if (i < 0 || brani[i].file != m.file)
				continue;
			// Uno che prima non si leggeva può venire dopo quello di adesso.
			if (m.stato == BUONO && brani[i].stato != BUONO)
				nienteDopo = false;
			brani[i] = m;
		}
		misurati.clear();
	}

	void segna(int64_t id, int nuovo, double durata, bool contata = false) {
		int i = cerca(brani, id);
		if (i < 0)
			return;
		brani[i].stato = nuovo;
		if (durata > 0.0 && (contata || !brani[i].contata))
			brani[i].durata = durata;
		brani[i].contata = brani[i].contata || contata;
		std::lock_guard<std::mutex> chiuso(mutex);
		int fuori = cerca(esposti, id);
		if (fuori >= 0 && esposti[fuori].file == brani[i].file) {
			esposti[fuori].stato = nuovo;
			esposti[fuori].durata = brani[i].durata;
			esposti[fuori].contata = brani[i].contata;
		}
	}

	// Il brano su un piatto libero, coi primi campioni già pronti; -1 se non ci sono piatti, -2 se non si apre.
	int carica(int64_t id) {
		int posto = cerca(brani, id);
		return posto < 0 ? -2 : carica(id, brani[posto].file, 0.0);
	}

	int carica(int64_t id, const std::string& file, double da) {
		int libero = -1;
		for (int i = 0; i < Banco::PIATTI && libero < 0; i++) {
			if (banco.piatti[i].stato.load(std::memory_order_acquire) == VUOTO)
				libero = i;
		}
		if (libero < 0)
			return -1;
		int esito = NON_SI_LEGGE;
		std::unique_ptr<Lettore> lettore = apri(file, esito);
		if (!lettore) {
			segna(id, esito, 0.0);
			return -2;
		}
		Piatto& p = banco.piatti[libero];
		p.flusso.reset(new Flusso(std::move(lettore), frequenza));
		double durata = p.flusso->durata();
		segna(id, BUONO, durata);
		int suo = cerca(brani, id);
		if (suo >= 0 && brani[suo].contata && brani[suo].file == file)
			durata = brani[suo].durata;
		p.prepara(scorta * frequenza);
		if (libero == disdetto)
			disdetto = -1;
		p.scritti = 0;
		p.letti = 0;
		p.letto = false;
		p.brano = id;
		p.file = file;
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
		almeno = std::min(almeno, p.misura - BLOCCO);
		while (!fine && !p.letto.load(std::memory_order_relaxed) && p.pieni() < almeno) {
			uint32_t dove = p.scritti.load(std::memory_order_relaxed);
			// Un blocco alla volta, senza scavalcare il fondo della coda.
			uint32_t quanti = std::min(BLOCCO, p.misura - dove % p.misura);
			int letti = p.flusso->leggi(&p.dati[(size_t) (dove % p.misura) * CANALI], (int) quanti);
			p.scritti.store(dove + letti, std::memory_order_release);
			if (letti < (int) quanti) {
				// La durata vera, che nei file a velocità variabile può non essere quella dichiarata.
				double vera = (p.suonati.load() + p.pieni()) / frequenza;
				if (std::fabs(vera - p.durata) > 0.5 && !p.flusso->guasto())
					segna(p.brano, BUONO, vera, true);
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
			// Dal ponte 2.29.2, issue 23: chi ha suonato per ultimo non è l'ultimo della fila, se quello non si apre.
			size_t ultimo = fila.size() - 1;
			for (int suo = cerca(brani, fila[ultimo]); ultimo > 0 && suo >= 0 && nonSiApre(brani[suo]); suo = cerca(brani, fila[ultimo]))
				ultimo--;
			std::vector<int64_t> altri = mescolata(fila[ultimo]);
			fila.insert(fila.end(), altri.begin(), altri.end());
			return dove;
		}
		if (dove < 0)
			return ripeti && !casuale ? (int) fila.size() - 1 : -1;
		return dove;
	}

	// Carica il primo brano che si legge, a partire da quel posto nella fila e andando in quel verso.
	// Dà il piatto, e in dove il posto; -1 se i piatti sono occupati, -2 se non se ne legge nessuno, -3 se la ricerca
	// continua al prossimo giro. Pochi file alla volta: con una playlist di file spariti, su un disco lento, fino alla
	// fine della ricerca non risponderebbe neanche lo stop.
	int caricaDa(int posto, int verso, int& dove) {
		int aperti = 0;
		std::chrono::steady_clock::time_point inizio = std::chrono::steady_clock::now();
		// Due giri: col Casuale il primo può essere il resto della mescolata di adesso, e i brani buoni stare nella nuova.
		for (size_t prove = 0; posto >= 0 && prove < 2 * brani.size(); prove++) {
			if (!provati.count(fila[posto])) {
				if (aperti == 4 || fine || (aperti > 0 && std::chrono::steady_clock::now() - inizio > std::chrono::milliseconds(50)))
					return -3;
				int piatto = carica(fila[posto]);
				if (piatto >= -1) {
					dove = posto;
					return piatto;
				}
				provati.insert(fila[posto]);
				aperti++;
			}
			posto = vicino(posto, verso);
		}
		provati.clear();
		return -2;
	}

	double limitata(int piatto) const {
		double secondi = dissolvenza.load();
		double durata = banco.piatti[piatto].durata.load();
		return durata > 0.0 ? std::min(secondi, durata / 2) : secondi;
	}

	// Il piatto entra adesso.
	void avvia(int piatto, int posto) {
		scordaIlPronto();
		provati.clear();
		double secondi = limitata(piatto);
		ordina(AVVIA, piatto, secondi, stato == IN_PAUSA ? 0.0 : secondi);
		// Dopo, e non prima: in pausa quello di adesso se ne va senza farsi sentire.
		if (stato == IN_PAUSA)
			ordina(RIATTACCA);
		punto = posto;
		corrente = sentito = fila[posto];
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
		if (pronto >= 0) {
			ordina(SCORDA);
			disdetto = pronto;
		}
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
		// Prima degli ordini: quando il Banco li ha eseguiti deve sapere già che qui si è sentito.
		if ((c.tipo == STOP || c.tipo == PAUSA) && c.numero > 0)
			banco.uditi.store((uint32_t) c.numero, std::memory_order_release);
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
					if (piatto == -1 || piatto == -3)
						return false;
					if (piatto >= 0)
						avvia(piatto, dove);
				}
				return true;
			case STOP:
				provati.clear();
				if (stato == SUONA || stato == IN_PAUSA) {
					fermando = adesso;
					pronto = -1;
					ordina(FERMA, -1, 0.0, stato == IN_PAUSA || adesso < 0 ? 0.0 : limitata(adesso));
					stato = SI_FERMA;
				}
				else if (stato == SI_FERMA && fermando >= 0) {
					// Un secondo stop non aspetta la dissolvenza.
					ordina(RIPRENDI, fermando, 1.0);
					ordina(FERMA);
				}
				// Sempre: il Banco può aver taciuto da sé.
				ordina(RIATTACCA);
				return true;
			case PAUSA:
				if (stato == SUONA) {
					ordina(SOSPENDI);
					stato = IN_PAUSA;
				}
				else {
					ordina(RIATTACCA);
					if (stato == IN_PAUSA)
						stato = SUONA;
				}
				return true;
			case MESCOLA:
				// Dal ponte 2.29.1, chiesto da Gabriele: ogni registrazione comincia da un brano diverso. Chi suona, o è in
				// pausa, non si tocca, e senza il Casuale il brano scelto resta quello.
				if (casuale && stato == SI_FERMA) {
					// Lo stop sta ancora sfumando: come con un secondo stop non si aspetta, e si riprova da fermo. Il fermo si
					// ripete: se intanto il Banco si è zittito per una pausa, è quello che gli fa lasciare chi era a metà.
					if (fermando >= 0) {
						if (!ritenta)
							ordina(RIPRENDI, fermando, 1.0);
						ordina(FERMA);
					}
					return false;
				}
				if (stato == FERMO && casuale && !brani.empty()) {
					scordaIlPronto();
					nienteDopo = false;
					fila = mescolata(sentito);
					punto = 0;
					corrente = fila[0];
					esponi();
				}
				return true;
			case SUCCESSIVO:
			case PRECEDENTE: {
				int verso = c.tipo == SUCCESSIVO ? 1 : -1;
				if (fila.empty())
					return true;
				// Come nei lettori musicali: dopo i primi tre secondi il precedente ricomincia il brano.
				if (!ritenta)
					daCapo = verso < 0 && adesso >= 0 && posizione(adesso) > 3.0;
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
				if (piatto == -1 || piatto == -3)
					return false;
				if (piatto >= 0)
					avvia(piatto, dove);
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
				avvia(piatto, dove);
				return true;
			}
		}
		return true;
	}

	// Il Banco è passato da sé al brano dopo, o ha finito.
	void seguiIlBanco() {
		if (!banco.fatti())
			return;
		int adesso = banco.attivo.load();
		if (disdetto >= 0) {
			if (adesso == disdetto) {
				// Era già entrato quando è stato disdetto.
				corrente = sentito = banco.piatti[adesso].brano;
				std::vector<int64_t>::iterator lui = std::find(fila.begin() + std::max(0, punto), fila.end(), corrente);
				if (lui != fila.end())
					punto = (int) (lui - fila.begin());
				nienteDopo = false;
				esponi();
			}
			disdetto = -1;
		}
		int suo = pronto < 0 ? VUOTO : banco.piatti[pronto].stato.load(std::memory_order_acquire);
		// O è lui che suona, o è già finito mentre questo filo era fermo su un file lento.
		if (pronto >= 0 && (adesso == pronto || (suo != PRONTO && suo != GIRA))) {
			corrente = adesso == pronto ? banco.piatti[adesso].brano : puntoPronto < (int) fila.size() ? fila[puntoPronto] : corrente;
			sentito = corrente;
			pronto = -1;
			punto = puntoPronto;
			nienteDopo = false;
			accorciaLaFila();
			esponi();
		}
		// Se dopo c'è ancora qualcosa la playlist non è finita: è un file che si sta aprendo piano.
		if (stato == SUONA && adesso < 0 && pronto < 0 && (ripresa || nienteDopo)) {
			if (ripresa) {
				// Il brano si era spento un attimo prima di riprenderlo: si ricomincia.
				int dove = -1;
				int piatto = caricaDa(std::max(0, punto), 1, dove);
				if (piatto == -1 || piatto == -3)
					return;
				ripresa = false;
				if (piatto >= 0) {
					avvia(piatto, dove);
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

	// Appena il file di adesso è letto tutto: mancano ancora parecchi secondi, e uno che si apre piano fa in tempo.
	void preparaIlProssimo() {
		if (stato != SUONA || pronto >= 0 || nienteDopo || ripresa || !attesa.empty() || !banco.fatti())
			return;
		int adesso = banco.attivo.load();
		if (adesso >= 0 && !banco.piatti[adesso].letto.load())
			return;
		int posto = vicino(punto, 1);
		int dove = -1;
		int piatto = posto < 0 ? -2 : caricaDa(posto, 1, dove);
		if (piatto >= 0) {
			pronto = piatto;
			puntoPronto = dove;
			provati.clear();
			ordina(PROSSIMO, piatto);
		}
		else if (piatto == -2) {
			nienteDopo = true;
		}
	}

	// La frequenza del motore è cambiata: quello che è già decodificato non vale più.
	void cambiaFrequenza() {
		double nuova = motore.load();
		if (std::fabs(nuova - frequenza) < 1.0 || !banco.fatti())
			return;
		int adesso = banco.attivo.load();
		if (stato == SI_FERMA && fermando >= 0) {
			// Quello che sfuma andrebbe già alla velocità sbagliata: si ferma subito, come con un secondo stop.
			ordina(RIPRENDI, fermando, 1.0);
			ordina(FERMA);
		}
		double dove = adesso >= 0 ? posizione(adesso) : 0.0;
		double vecchia = frequenza;
		frequenza = nuova;
		scordaIlPronto();
		nienteDopo = false;
		if (adesso < 0)
			return;
		// Anche se intanto è stato tolto dalla playlist.
		int piatto = carica(banco.piatti[adesso].brano, std::string(banco.piatti[adesso].file), dove);
		if (piatto >= 0)
			ordina(AVVIA, piatto, 0.005, 0.005);
		else if (piatto == -1)
			frequenza = vecchia;
	}

public:
	explicit Regista(Apri a, uint32_t seme = std::random_device()()) : apri(a), caso(seme) {}

	// Un giro del filo: dà quanti millisecondi aspettare prima del prossimo.
	int passo() {
		vivo = true;
		svuotaIPiatti();
		{
			std::lock_guard<std::mutex> chiuso(mutex);
			if (!listaNuova)
				prendiLeMisure();
		}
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
		// Un brano scelto prima dello stop va eseguito prima: arrivano da due strade diverse. Chi si sta ritentando
		// resta il primo.
		std::stable_sort(attesa.begin() + (ritenta ? 1 : 0), attesa.end(), [](const Comando& a, const Comando& b) {
			return (int32_t) (a.arrivo - b.arrivo) < 0;
		});
		// Un comando alla volta: il successivo deve vedere che cosa ha fatto il Banco del precedente.
		if (!attesa.empty() && banco.fatti()) {
			if (ritenta) {
				// Uno stop non aspetta chi sta ancora cercando un brano che si legga.
				for (size_t i = attesa.size() - 1; i > 0; i--) {
					if (attesa[i].tipo == STOP) {
						attesa.erase(attesa.begin(), attesa.begin() + i);
						break;
					}
				}
			}
			ritenta = !esegui(attesa.front());
			if (!ritenta)
				attesa.erase(attesa.begin());
		}
		preparaIlProssimo();
		bool pieni = true;
		for (Piatto& p : banco.piatti) {
			int s = p.stato.load(std::memory_order_acquire);
			if (s != GIRA && s != PRONTO)
				continue;
			uint32_t prima = p.pieni();
			riempi(p, std::min(prima + 16384, p.misura));
			pieni = pieni && (p.letto || p.pieni() > p.misura / 2);
		}
		return !pieni ? 1 : attesa.empty() ? 10 : 2;
	}

	// Del filo delle misure: apre un brano di cui non si sa ancora niente e ne dice la durata. Se non ce ne sono, con
	// ancheMancanti ne riprova uno che mancava: se è tornato, magari col suo disco, si riprovano anche gli altri.
	// Falso se non c'era niente da aprire.
	bool misura(bool ancheMancanti) {
		Brano b;
		{
			std::lock_guard<std::mutex> chiuso(mutex);
			int scelto = -1;
			for (size_t i = 0; i < esposti.size() && scelto < 0; i++) {
				if (esposti[i].stato == IGNOTO)
					scelto = (int) i;
			}
			int da = cerca(esposti, ricontrollato);
			for (size_t i = 1; ancheMancanti && i <= esposti.size() && scelto < 0; i++) {
				size_t posto = (da + i) % esposti.size();
				if (esposti[posto].stato == MANCA)
					scelto = (int) posto;
			}
			if (scelto < 0)
				return false;
			b = esposti[scelto];
		}
		int esito = NON_SI_LEGGE;
		std::unique_ptr<Lettore> lettore = apri(b.file, esito);
		bool tornato = lettore && b.stato == MANCA;
		b.stato = lettore ? BUONO : esito;
		if (lettore && lettore->durata() > 0.0 && !b.contata)
			b.durata = lettore->durata();
		lettore.reset();
		std::lock_guard<std::mutex> chiuso(mutex);
		ricontrollato = b.id;
		for (Brano& e : esposti) {
			if (e.id == b.id && e.file == b.file) {
				if (e.contata && !b.contata) {
					b.durata = e.durata;
					b.contata = true;
				}
				e = b;
			}
			else if (tornato && e.stato == MANCA)
				e.stato = IGNOTO;
			else
				continue;
			misurati.push_back(e);
		}
		return true;
	}

	// Dagli altri fili.
	void metti(const std::vector<Brano>& nuovi) {
		// Il motore di Rack intanto è fermo: con migliaia di brani cercarli uno per uno farebbe saltare l'audio.
		std::vector<Brano> lista = nuovi;
		std::lock_guard<std::mutex> chiuso(mutex);
		std::unordered_map<int64_t, const Brano*> noti;
		for (const Brano& e : esposti)
			noti[e.id] = &e;
		for (Brano& b : lista) {
			std::unordered_map<int64_t, const Brano*>::iterator lui = noti.find(b.id);
			// Di un brano che c'era già si sa già tutto.
			if (lui != noti.end() && lui->second->file == b.file && lui->second->stato == BUONO) {
				b.durata = lui->second->durata;
				b.stato = BUONO;
				b.contata = lui->second->contata;
			}
		}
		noti.clear();
		esposti.swap(lista);
		listaNuova = true;
	}

	// Dal filo dell'audio.
	void premi(int tipo, int64_t numero = 0) {
		bool zitto = tipo == STOP || tipo == PAUSA;
		Comando c = {tipo, zitto ? (int64_t) (uint32_t) (banco.chiesti + 1) : numero, arrivi.fetch_add(1)};
		// Senza il filo del Player il comando si butta: contarlo lascerebbe il Banco zitto per sempre.
		if (!comandi.metti(c) || !zitto || !vivo)
			return;
		banco.ultimoChiesto = tipo;
		banco.chiesti++;
		// Anche se adesso non suona niente: un file può stare per aprirsi.
		banco.urgente = true;
		banco.aspetta = 0;
	}

	void comanda(int tipo, int64_t numero = 0) {
		std::lock_guard<std::mutex> chiuso(mutex);
		Comando c = {tipo, numero, arrivi.fetch_add(1)};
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

	// Senza conBrani non copia la playlist: il Display la guarda a ogni fotogramma.
	Foto foto(bool conBrani = true) {
		Foto f;
		bool zitto = banco.daSentire();
		f.stato = stato;
		// La musica tace già, anche se il Regista è ancora fermo ad aprire un file.
		if (zitto && f.stato == SUONA)
			f.stato = banco.ultimoChiesto == STOP ? SI_FERMA : IN_PAUSA;
		int a = banco.attivo.load();
		// Durante la dissolvenza dello stop suona ancora lui.
		if (a < 0 && f.stato == SI_FERMA)
			a = fermando;
		{
			std::lock_guard<std::mutex> chiuso(mutex);
			f.quanti = (int) esposti.size();
			f.posto = cerca(esposti, correnteEsposto);
			for (const Brano& b : esposti)
				f.mancanti += nonSiApre(b);
			if (f.posto >= 0) {
				f.file = esposti[f.posto].file;
				f.durata = esposti[f.posto].durata;
			}
			if (conBrani)
				f.brani = esposti;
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
