// L'oggetto Player, issue 17: una playlist di file audio nella griglia, per i sottofondi dei podcast.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
// Nato il 26 dicembre 2026 col ponte 2.25.0.
//
// I file li legge Windows, con Media Foundation: MP3, M4A, WAV, FLAC e WMA, provati tutti, senza portarsi dietro
// librerie. Lo ha scelto Gabriele al posto di FFmpeg. Le sue funzioni si prendono a richiesta: le edizioni N di
// Windows possono non averle, e il ponte si deve caricare lo stesso.
// Come passano i brani, le dissolvenze e la fila stanno in player.hpp, che non sa niente di Rack. Dal ponte 2.29.0, chiesto
// da Gabriele, la musica si abbassa da sola quando agli ingressi Voce arriva qualcosa: come, è in ducking.hpp.
#include "plugin.hpp"
#include "ducking.hpp"
#include "player.hpp"

#include <winsock2.h>
#include <windows.h>
#include <initguid.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <propvarutil.h>

#include <thread>


namespace {

// Le funzioni di Media Foundation, o niente se questo Windows non le ha.
struct MediaFoundation {
	HRESULT (WINAPI* avvia)(ULONG, DWORD) = NULL;
	HRESULT (WINAPI* spegni)() = NULL;
	HRESULT (WINAPI* tipo)(IMFMediaType**) = NULL;
	HRESULT (WINAPI* apri)(LPCWSTR, IMFAttributes*, IMFSourceReader**) = NULL;

	template <typename F>
	static void prendi(F& funzione, HMODULE da, const char* nome) {
		funzione = da ? reinterpret_cast<F>(reinterpret_cast<void*>(GetProcAddress(da, nome))) : NULL;
	}
	MediaFoundation() {
		HMODULE base = LoadLibraryExW(L"mfplat.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
		HMODULE lettura = LoadLibraryExW(L"mfreadwrite.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
		prendi(avvia, base, "MFStartup");
		prendi(spegni, base, "MFShutdown");
		prendi(tipo, base, "MFCreateMediaType");
		prendi(apri, lettura, "MFCreateSourceReaderFromURL");
	}
	bool cE() const {
		return avvia && spegni && tipo && apri;
	}
};


MediaFoundation& windows() {
	static MediaFoundation mf;
	return mf;
}


// Un file aperto con Media Foundation, letto in virgola mobile e portato a due canali.
struct LettoreDiWindows : player::Lettore {
	IMFSourceReader* lettore = NULL;
	int hz = 0;
	int canali = 0;
	double secondi = 0.0;
	bool interrotto = false;
	// Quanto di ogni canale del file va a sinistra e a destra.
	std::vector<float> aSinistra, aDestra;
	// Quello che è avanzato dell'ultimo pezzo dato da Windows.
	std::vector<float> avanzo;
	size_t dove = 0;

	~LettoreDiWindows() override {
		if (lettore)
			lettore->Release();
	}

	bool comincia(const std::wstring& file) {
		const DWORD PRIMO = (DWORD) MF_SOURCE_READER_FIRST_AUDIO_STREAM;
		if (FAILED(windows().apri(file.c_str(), NULL, &lettore)) || !lettore)
			return false;
		// Un video ha anche altro: qui serve solo l'audio.
		lettore->SetStreamSelection((DWORD) MF_SOURCE_READER_ALL_STREAMS, FALSE);
		if (FAILED(lettore->SetStreamSelection(PRIMO, TRUE)))
			return false;
		IMFMediaType* voluto = NULL;
		if (FAILED(windows().tipo(&voluto)))
			return false;
		voluto->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Audio);
		voluto->SetGUID(MF_MT_SUBTYPE, MFAudioFormat_Float);
		HRESULT esito = lettore->SetCurrentMediaType(PRIMO, NULL, voluto);
		voluto->Release();
		if (FAILED(esito))
			return false;
		IMFMediaType* vero = NULL;
		if (FAILED(lettore->GetCurrentMediaType(PRIMO, &vero)))
			return false;
		UINT32 f = 0, c = 0;
		vero->GetUINT32(MF_MT_AUDIO_SAMPLES_PER_SECOND, &f);
		vero->GetUINT32(MF_MT_AUDIO_NUM_CHANNELS, &c);
		UINT32 dove = 0;
		if (FAILED(vero->GetUINT32(MF_MT_AUDIO_CHANNEL_MASK, &dove)))
			dove = 0;
		vero->Release();
		hz = (int) f;
		canali = (int) c;
		disponiICanali(dove);
		PROPVARIANT durata;
		memset(&durata, 0, sizeof(durata));
		if (SUCCEEDED(lettore->GetPresentationAttribute((DWORD) MF_SOURCE_READER_MEDIASOURCE, MF_PD_DURATION, &durata)) && durata.vt == VT_UI8)
			secondi = durata.uhVal.QuadPart / 1e7;
		return hz > 0 && canali > 0;
	}

	// Ogni canale dal suo lato. Il surround va un po' più piano, il centro da tutte e due le parti, e i bassi, che
	// ripetono quello che c'è già, si saltano. I lati li dice il file, coi bit di Windows; se non li dice, si va
	// secondo quanti canali ha.
	void disponiICanali(UINT32 dove) {
		static const UINT32 DI_SOLITO[9] = {0, 0x4, 0x3, 0x7, 0x33, 0x37, 0x3F, 0x13F, 0x63F};
		int quanti = 0;
		for (UINT32 bit = dove; bit; bit &= bit - 1)
			quanti++;
		if (quanti != canali)
			dove = canali < 9 ? DI_SOLITO[canali] : 0;
		aSinistra.assign(canali, 0.f);
		aDestra.assign(canali, 0.f);
		if (canali <= 2) {
			aSinistra[0] = 1.f;
			aDestra[canali - 1] = 1.f;
			return;
		}
		// Davanti, dietro, di fianco e in alto, a sinistra e a destra; il resto è al centro.
		const UINT32 SINISTRA = 0x1 | 0x10 | 0x40 | 0x200 | 0x1000 | 0x8000;
		const UINT32 DESTRA = 0x2 | 0x20 | 0x80 | 0x400 | 0x4000 | 0x20000;
		const UINT32 BASSI = 0x8;
		int c = 0;
		for (UINT32 bit = 1; dove && bit && c < canali; bit <<= 1) {
			if (!(dove & bit))
				continue;
			float quanto = bit == BASSI ? 0.f : bit <= 0x2 ? 1.f : 0.7f;
			aSinistra[c] = bit & DESTRA ? 0.f : quanto;
			aDestra[c] = bit & SINISTRA ? 0.f : quanto;
			c++;
		}
		// Di un file con più canali di quelli che Windows sa nominare, uno per parte.
		for (; c < canali; c++)
			(c % 2 ? aDestra : aSinistra)[c] = c < 2 ? 1.f : 0.7f;
	}

	int frequenza() const override {
		return hz;
	}
	bool guasto() const override {
		return interrotto;
	}
	double durata() const override {
		return secondi;
	}

	bool salta(double a) override {
		PROPVARIANT posto;
		memset(&posto, 0, sizeof(posto));
		posto.vt = VT_I8;
		posto.hVal.QuadPart = (LONGLONG) (std::max(0.0, a) * 1e7);
		avanzo.clear();
		dove = 0;
		const GUID IN_CENTO_NANOSECONDI = {0, 0, 0, {0, 0, 0, 0, 0, 0, 0, 0}};
		return SUCCEEDED(lettore->SetCurrentPosition(IN_CENTO_NANOSECONDI, posto));
	}

	// Un altro pezzo da Windows, in avanzo. Falso alla fine del file, o se è guasto da lì in poi.
	bool altro() {
		for (;;) {
			DWORD segni = 0;
			IMFSample* pezzo = NULL;
			HRESULT esito = lettore->ReadSample((DWORD) MF_SOURCE_READER_FIRST_AUDIO_STREAM, 0, NULL, &segni, NULL, &pezzo);
			if (FAILED(esito) || (segni & (MF_SOURCE_READERF_ENDOFSTREAM | MF_SOURCE_READERF_ERROR))) {
				interrotto = FAILED(esito) || (segni & MF_SOURCE_READERF_ERROR);
				if (pezzo)
					pezzo->Release();
				return false;
			}
			if (!pezzo)
				continue;
			IMFMediaBuffer* memoria = NULL;
			BYTE* dati = NULL;
			DWORD lunghi = 0;
			avanzo.clear();
			dove = 0;
			if (SUCCEEDED(pezzo->ConvertToContiguousBuffer(&memoria)) && SUCCEEDED(memoria->Lock(&dati, NULL, &lunghi))) {
				const float* v = reinterpret_cast<const float*>(dati);
				size_t quanti = lunghi / sizeof(float) / canali;
				avanzo.resize(quanti * player::CANALI);
				for (size_t i = 0; i < quanti; i++, v += canali) {
					float s = 0.f, d = 0.f;
					for (int c = 0; c < canali; c++) {
						s += v[c] * aSinistra[c];
						d += v[c] * aDestra[c];
					}
					avanzo[i * 2] = std::isfinite(s) ? s : 0.f;
					avanzo[i * 2 + 1] = std::isfinite(d) ? d : 0.f;
				}
				memoria->Unlock();
			}
			if (memoria)
				memoria->Release();
			pezzo->Release();
			if (!avanzo.empty())
				return true;
		}
	}

	int leggi(float* uscita, int quanti) override {
		int fatti = 0;
		while (fatti < quanti) {
			if (dove >= avanzo.size() && !altro())
				break;
			int adesso = (int) std::min<size_t>(quanti - fatti, (avanzo.size() - dove) / player::CANALI);
			std::copy(avanzo.begin() + dove, avanzo.begin() + dove + adesso * player::CANALI, uscita + fatti * player::CANALI);
			dove += adesso * player::CANALI;
			fatti += adesso;
		}
		return fatti;
	}
};


std::unique_ptr<player::Lettore> apriColWindows(const std::string& file, int& esito) {
	std::wstring nome = string::UTF8toUTF16(file);
	DWORD che = GetFileAttributesW(nome.c_str());
	esito = che == INVALID_FILE_ATTRIBUTES || (che & FILE_ATTRIBUTE_DIRECTORY) ? player::MANCA : player::NON_SI_LEGGE;
	if (esito == player::MANCA || !windows().cE())
		return std::unique_ptr<player::Lettore>();
	std::unique_ptr<LettoreDiWindows> lettore(new LettoreDiWindows);
	if (!lettore->comincia(nome)) {
		// Un file che qualcuno sta ancora copiando non è guasto: vale come uno che manca, e si riprova.
		HANDLE prova = CreateFileW(nome.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
		if (prova != INVALID_HANDLE_VALUE)
			CloseHandle(prova);
		else if (GetLastError() == ERROR_SHARING_VIOLATION)
			esito = player::MANCA;
		return std::unique_ptr<player::Lettore>();
	}
	esito = player::BUONO;
	return std::unique_ptr<player::Lettore>(lettore.release());
}


// "3:20", o "1:02:05" se passa l'ora.
std::string tempo(double secondi) {
	int s = (int) std::max(0.0, secondi + 0.5);
	return s >= 3600 ? string::f("%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60) : string::f("%d:%02d", s / 60, s % 60);
}


struct Player : Module {
	enum ParamIds {
		PLAY_PARAM,
		PAUSA_PARAM,
		STOP_PARAM,
		SUCCESSIVO_PARAM,
		PRECEDENTE_PARAM,
		VOLUME_PARAM,
		DISSOLVENZA_PARAM,
		RIPETI_PARAM,
		CASUALE_PARAM,
		REGISTRAZIONE_PARAM,
		DUCKING_PARAM,
		ABBASSA_PARAM,
		SOGLIA_PARAM,
		ANTICIPO_PARAM,
		ATTACCO_PARAM,
		TENUTA_PARAM,
		RILASCIO_PARAM,
		VOCI_PARAM,
		PARAMS_LEN
	};
	enum InputIds {
		PLAY_INPUT,
		STOP_INPUT,
		PAUSA_INPUT,
		SUCCESSIVO_INPUT,
		PRECEDENTE_INPUT,
		VAI_INPUT,
		VOLUME_INPUT,
		VOCE_SINISTRA_INPUT,
		VOCE_DESTRA_INPUT,
		INPUTS_LEN
	};
	enum OutputIds {
		SINISTRA_OUTPUT,
		DESTRA_OUTPUT,
		DUCKING_SINISTRA_OUTPUT,
		DUCKING_DESTRA_OUTPUT,
		OUTPUTS_LEN
	};
	enum LightIds {
		SUONA_LIGHT,
		GIU_LIGHT,
		LIGHTS_LEN
	};

	player::Regista regista;
	std::thread filo, filoDelleMisure;
	std::mutex mutexFilo;
	dsp::BooleanTrigger pulsanti[5];
	// Una tastiera a più voci manda ogni nota su un canale diverso: si guardano tutti.
	dsp::SchmittTrigger impulsi[5][PORT_MAX_CHANNELS];
	int canaliPrima[5] = {};
	int contatore = 0;
	// Vai al brano, per ogni canale: il posto che la tensione indica, da quanti campioni è fermo, e quello a cui si è
	// già andati, se il canale si è già guardato una volta.
	struct Canale {
		int posto = -1;
		int fermoDa = 0;
		int andatoA = -1;
		bool visto = false;
	};
	Canale canaliDelVai[PORT_MAX_CHANNELS];
	int attesaDelVai = 0;
	int canaleDelVai = 0;
	ducking::Ducking ducking;
	ducking::Valori valoriDelDucking;
	// Per il Display, dal filo dell'audio: la voce più forte dell'ultimo mezzo secondo, e di quanto la musica è giù.
	std::atomic<float> voceDetta{-120.f}, giuDetto{0.f};

	Player() : regista(apriColWindows) {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configButton(PLAY_PARAM, "Play");
		configButton(PAUSA_PARAM, "Pausa");
		configButton(STOP_PARAM, "Stop");
		configButton(SUCCESSIVO_PARAM, "Brano successivo");
		configButton(PRECEDENTE_PARAM, "Brano precedente");
		// Come il Livello della Sorgente app: la metà è -12 dB, e il massimo è +12.
		configParam(VOLUME_PARAM, 0.f, 2.f, 1.f, "Volume", " dB", -10, 40);
		configParam(DISSOLVENZA_PARAM, 0.f, 10.f, 0.f, "Dissolvenza", " s");
		configSwitch(RIPETI_PARAM, 0.f, 1.f, 0.f, "Ripeti", {"spento", "acceso"});
		configSwitch(CASUALE_PARAM, 0.f, 1.f, 0.f, "Casuale", {"spento", "acceso"});
		// Dal ponte 2.26.0, chiesto da Gabriele. Lo legge SoundClay, quando accende e spegne la registrazione.
		configSwitch(REGISTRAZIONE_PARAM, 0.f, 1.f, 1.f, "Parte con la registrazione", {"no", "sì"});
		// Dal ponte 2.29.0, il ducking. Senza un cavo negli ingressi Voce non succede niente.
		ducking::Valori v;
		configSwitch(DUCKING_PARAM, 0.f, 1.f, 1.f, "Ducking", {"spento", "acceso"});
		configParam(ABBASSA_PARAM, 0.f, ducking::ABBASSA_MASSIMO, v.abbassa, "Ducking quanto abbassa", " dB");
		configParam(SOGLIA_PARAM, ducking::SOGLIA_MINIMA, 0.f, v.soglia, "Ducking soglia", " dB");
		configParam(ANTICIPO_PARAM, 0.f, ducking::ANTICIPO_MASSIMO, v.anticipo, "Ducking anticipo", " s");
		configParam(ATTACCO_PARAM, 0.f, 2.f, v.attacco, "Ducking attacco", " s");
		configParam(TENUTA_PARAM, 0.f, 5.f, v.tenuta, "Ducking tenuta", " s");
		configParam(RILASCIO_PARAM, 0.f, 10.f, v.rilascio, "Ducking rilascio", " s");
		// Come il Volume della musica.
		configParam(VOCI_PARAM, 0.f, 2.f, 1.f, "Ducking volume delle voci", " dB", -10, 40);
		// Dei valori a caso qui non hanno senso: farebbero partire la musica a un volume qualunque.
		for (engine::ParamQuantity* q : paramQuantities)
			q->randomizeEnabled = false;
		configInput(PLAY_INPUT, "Play");
		configInput(STOP_INPUT, "Stop");
		configInput(PAUSA_INPUT, "Pausa");
		configInput(SUCCESSIVO_INPUT, "Brano successivo");
		configInput(PRECEDENTE_INPUT, "Brano precedente");
		configInput(VAI_INPUT, "Vai al brano");
		configInput(VOLUME_INPUT, "Volume");
		configInput(VOCE_SINISTRA_INPUT, "Voce sinistra");
		configInput(VOCE_DESTRA_INPUT, "Voce destra");
		configOutput(SINISTRA_OUTPUT, "Sinistra");
		configOutput(DESTRA_OUTPUT, "Destra");
		configOutput(DUCKING_SINISTRA_OUTPUT, "Ducking sinistra");
		configOutput(DUCKING_DESTRA_OUTPUT, "Ducking destra");
		configLight(SUONA_LIGHT, "Suona");
		configLight(GIU_LIGHT, "Musica abbassata");
		// Un canale che compare già alto è una nota nuova: senza averlo mai visto basso, l'impulso non scatterebbe.
		for (int i = 0; i < 5; i++) {
			for (int c = 0; c < PORT_MAX_CHANNELS; c++)
				impulsi[i][c].process(0.f, 0.1f, 1.f);
		}
	}

	~Player() {
		regista.fine = true;
		aspettaLaFine(filo);
		aspettaLaFine(filoDelleMisure);
	}

	// Un filo può essere fermo dentro Windows, che aspetta un disco di rete spento: si annulla quell'attesa, o a togliere
	// il modulo si fermerebbe tutto.
	static void aspettaLaFine(std::thread& chi) {
		if (!chi.joinable())
			return;
		HANDLE maniglia = (HANDLE) pthread_gethandle(chi.native_handle());
		while (maniglia && WaitForSingleObject(maniglia, 10) == WAIT_TIMEOUT)
			CancelSynchronousIo(maniglia);
		chi.join();
	}

	// Quello che serve a un filo per leggere i file.
	struct ColWindows {
		bool com, mf;
		ColWindows() {
			com = SUCCEEDED(CoInitializeEx(NULL, COINIT_MULTITHREADED));
			mf = windows().cE() && SUCCEEDED(windows().avvia(MF_VERSION, MFSTARTUP_LITE));
		}
		~ColWindows() {
			if (mf)
				windows().spegni();
			if (com)
				CoUninitialize();
		}
	};

	// Il filo nasce con la prima playlist: il modulo che la cache dei nomi descrive e butta non ne ha.
	void svegliaIlFilo() {
		std::lock_guard<std::mutex> chiuso(mutexFilo);
		if (filo.joinable())
			return;
		// I comandi arrivati quando non c'era niente da suonare: non devono far partire la musica adesso.
		player::Comando vecchio;
		while (regista.comandi.togli(vecchio)) {}
		filo = std::thread([this]() {
			system::setThreadName("SoundClay player");
			ColWindows lettori;
			while (!regista.fine)
				std::this_thread::sleep_for(std::chrono::milliseconds(regista.passo()));
			// I file aperti si chiudono qui, prima di spegnere Media Foundation.
			for (player::Piatto& p : regista.banco.piatti)
				p.flusso.reset();
		});
		filoDelleMisure = std::thread([this]() {
			system::setThreadName("SoundClay durate");
			ColWindows lettori;
			typedef std::chrono::steady_clock Orologio;
			Orologio::time_point prossimo = Orologio::now() + std::chrono::seconds(5);
			while (!regista.fine) {
				bool aperto = regista.misura(false);
				if (!aperto && Orologio::now() >= prossimo) {
					// Ogni cinque secondi si guarda se i file che mancavano sono tornati, tutti quelli che si riesce in due
					// decimi. Un disco che non risponde fa aspettare: si riprova più di rado.
					Orologio::time_point inizio = Orologio::now();
					for (int n = regista.foto(false).mancanti; n > 0 && !regista.fine && Orologio::now() - inizio < std::chrono::milliseconds(200); n--) {
						if (!regista.misura(true))
							break;
					}
					Orologio::time_point adesso = Orologio::now();
					prossimo = adesso + std::max<Orologio::duration>(std::chrono::seconds(5), (adesso - inizio) * 10);
				}
				std::this_thread::sleep_for(std::chrono::milliseconds(aperto ? 1 : 50));
			}
		});
	}

	void metti(const std::vector<player::Brano>& brani) {
		regista.metti(brani);
		if (!brani.empty())
			svegliaIlFilo();
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);
		regista.premi(player::STOP);
		metti(std::vector<player::Brano>());
	}

	void comanda(int tipo, int64_t numero = 0) {
		regista.premi(tipo, numero);
	}

	// Un brano per semitono, col primo a 0 V, il Do centrale. Da solo salta quando la tensione cambia; se anche Play ha
	// un cavo aspetta il suo impulso, e così una tastiera, col gate in Play, suona i brani come note.
	// canaleDiPlay è il canale su cui è arrivato l'impulso, o -1.
	void guardaIlVai(float frequenza, int canaleDiPlay) {
		int quanti = inputs[VAI_INPUT].getChannels();
		// Senza cavo, o coi canali che se ne vanno: quando tornano si guarda soltanto dove sono.
		for (int c = quanti; c < PORT_MAX_CHANNELS && canaliDelVai[c].visto; c++)
			canaliDelVai[c] = Canale();
		if (quanti == 0) {
			attesaDelVai = 0;
			if (canaleDiPlay >= 0)
				comanda(player::PLAY);
			return;
		}
		// Due millesimi di secondo: la nota può arrivare un attimo dopo il gate, e una tensione che scivola non vale.
		int attesa = std::max(1, (int) (frequenza * 0.002f));
		bool conPlay = inputs[PLAY_INPUT].isConnected();
		if (canaleDiPlay >= 0) {
			attesaDelVai = attesa;
			canaleDelVai = canaleDiPlay;
		}
		else if (conPlay && attesaDelVai > 0 && --attesaDelVai == 0) {
			comanda(player::VAI_AL_POSTO, postoDi(inputs[VAI_INPUT].getPolyVoltage(canaleDelVai)));
		}
		for (int c = 0; c < quanti; c++) {
			Canale& k = canaliDelVai[c];
			int adesso = postoDi(inputs[VAI_INPUT].getVoltage(c));
			k.fermoDa = adesso == k.posto ? std::min(k.fermoDa + 1, attesa) : 0;
			k.posto = adesso;
			if (!conPlay && k.fermoDa < attesa)
				continue;
			if (!conPlay && k.visto && k.posto != k.andatoA)
				comanda(player::VAI_AL_POSTO, k.posto);
			k.andatoA = k.posto;
			k.visto = true;
		}
	}

	static int postoDi(float volt) {
		return (int) std::floor(clamp(volt, -12.f, 12.f) * 12.f + 0.5f);
	}

	void process(const ProcessArgs& args) override {
		static const int COMANDI[5] = {player::PLAY, player::PAUSA, player::STOP, player::SUCCESSIVO, player::PRECEDENTE};
		static const int INGRESSI[5] = {PLAY_INPUT, PAUSA_INPUT, STOP_INPUT, SUCCESSIVO_INPUT, PRECEDENTE_INPUT};
		if (--contatore <= 0) {
			contatore = 32;
			regista.motore.store(args.sampleRate, std::memory_order_relaxed);
			regista.dissolvenza.store(params[DISSOLVENZA_PARAM].getValue(), std::memory_order_relaxed);
			regista.ripeti.store(params[RIPETI_PARAM].getValue() > 0.5f, std::memory_order_relaxed);
			regista.casuale.store(params[CASUALE_PARAM].getValue() > 0.5f, std::memory_order_relaxed);
			lights[SUONA_LIGHT].setBrightness(regista.banco.attivo.load(std::memory_order_relaxed) >= 0 && !regista.banco.sospeso ? 1.f : 0.f);
			valoriDelDucking.acceso = params[DUCKING_PARAM].getValue() > 0.5f;
			valoriDelDucking.voci = params[VOCI_PARAM].getValue() * params[VOCI_PARAM].getValue();
			valoriDelDucking.abbassa = params[ABBASSA_PARAM].getValue();
			valoriDelDucking.soglia = params[SOGLIA_PARAM].getValue();
			valoriDelDucking.anticipo = params[ANTICIPO_PARAM].getValue();
			valoriDelDucking.attacco = params[ATTACCO_PARAM].getValue();
			valoriDelDucking.tenuta = params[TENUTA_PARAM].getValue();
			valoriDelDucking.rilascio = params[RILASCIO_PARAM].getValue();
			lights[GIU_LIGHT].setBrightness(ducking.subito.posto > 0.f ? 1.f : 0.f);
			// Scende di 40 dB al secondo: il numero si fa leggere, e fra una parola e l'altra non cade a zero.
			voceDetta.store(std::max(ducking.livello(), voceDetta.load(std::memory_order_relaxed) - 40.f * 32.f * args.sampleTime), std::memory_order_relaxed);
			giuDetto.store(ducking.giu(), std::memory_order_relaxed);
		}
		int canaleDiPlay = -1;
		for (int i = 0; i < 5; i++) {
			if (pulsanti[i].process(params[PLAY_PARAM + i].getValue() > 0.5f))
				comanda(COMANDI[i]);
			// Anche quelli che c'erano fino a un attimo fa, che adesso valgono zero e tornano bassi.
			int canale = -1, quanti = inputs[INGRESSI[i]].getChannels();
			for (int c = 0; c < std::max(quanti, canaliPrima[i]); c++) {
				if (impulsi[i][c].process(c < quanti ? inputs[INGRESSI[i]].getVoltage(c) : 0.f, 0.1f, 1.f))
					canale = c;
			}
			canaliPrima[i] = quanti;
			if (canale >= 0 && i > 0)
				comanda(COMANDI[i]);
			else if (canale >= 0)
				canaleDiPlay = canale;
		}
		guardaIlVai(args.sampleRate, canaleDiPlay);
		player::Campione c = regista.banco.avanti(params[DISSOLVENZA_PARAM].getValue(), args.sampleRate);
		// Il massimo di un file è 10 V, come l'Audio 2: a Volume 0 dB suona com'è registrato.
		float volume = params[VOLUME_PARAM].getValue();
		volume = volume * volume * 10.f;
		if (inputs[VOLUME_INPUT].isConnected())
			volume *= clamp(inputs[VOLUME_INPUT].getVoltage() / 10.f, 0.f, 1.f);
		float s = c.canali[0] * volume;
		float d = c.canali[1] * volume;
		float voceS, voceD;
		ascoltaLeVoci(voceS, voceD);
		ducking::Uscite u = ducking.avanti(s, d, voceS, voceD, valoriDelDucking, args.sampleRate);
		manda(SINISTRA_OUTPUT, u.sinistra, u.destra);
		manda(DUCKING_SINISTRA_OUTPUT, u.duckingSinistra, u.duckingDestra);
	}

	// Da spento la musica tace, ma le voci alla registrazione arrivano lo stesso, senza ritardo. configBypass non basta:
	// con un cavo solo la voce resterebbe da una parte.
	void processBypass(const ProcessArgs& args) override {
		float voceS, voceD;
		ascoltaLeVoci(voceS, voceD);
		float voci = params[VOCI_PARAM].getValue();
		manda(SINISTRA_OUTPUT, 0.f, 0.f);
		manda(DUCKING_SINISTRA_OUTPUT, voceS * voci * voci, voceD * voci * voci);
	}

	// Quello che era nel ritardo quando si è spento, riaccendendolo uscirebbe fuori tempo.
	void onUnBypass(const UnBypassEvent& e) override {
		ducking.pulisci();
		Module::onUnBypass(e);
	}

	// Un cavo solo in Voce, da una parte qualunque, vale per tutte e due: la voce di un microfono sta al centro.
	void ascoltaLeVoci(float& s, float& d) {
		bool aSinistra = inputs[VOCE_SINISTRA_INPUT].isConnected(), aDestra = inputs[VOCE_DESTRA_INPUT].isConnected();
		s = inputs[aSinistra ? VOCE_SINISTRA_INPUT : VOCE_DESTRA_INPUT].getVoltageSum();
		d = aDestra ? inputs[VOCE_DESTRA_INPUT].getVoltageSum() : s;
	}

	// Due uscite, sinistra e la seguente. Con la sola sinistra collegata esce il mono.
	void manda(int uscita, float s, float d) {
		if (outputs[uscita].isConnected() && !outputs[uscita + 1].isConnected())
			s = (s + d) / 2.f;
		outputs[uscita].setVoltage(s);
		outputs[uscita + 1].setVoltage(d);
	}

	json_t* dataToJson() override {
		json_t* dati = json_object();
		json_t* lista = json_array();
		for (const player::Brano& b : regista.foto().brani) {
			json_t* brano = json_object();
			json_object_set_new(brano, "id", json_integer(b.id));
			json_object_set_new(brano, "file", testoSano(b.file.c_str()));
			if (b.durata > 0.0)
				json_object_set_new(brano, "durata", reale(std::round(b.durata * 100) / 100));
			json_array_append_new(lista, brano);
		}
		json_object_set_new(dati, "playlist", lista);
		json_object_set_new(dati, "brano", json_integer(regista.brano()));
		return dati;
	}

	void dataFromJson(json_t* dati) override {
		// Il motore qui è fermo: si passa soltanto la lista, e i file li apre il filo.
		json_t* lista = json_object_get(dati, "playlist");
		json_t* corrente = json_object_get(dati, "brano");
		if (json_is_integer(corrente))
			regista.scegli(json_integer_value(corrente));
		if (!json_is_array(lista))
			return;
		std::vector<player::Brano> brani;
		size_t i;
		json_t* voce;
		// Ogni brano ha un id suo: a uno che non ce l'ha, o ce l'ha uguale a un altro, se ne dà uno nuovo. La stessa
		// regola è in playlist.di, dalla parte di SoundClay.
		int64_t massimo = 0;
		json_array_foreach(lista, i, voce) {
			json_t* id = json_object_get(voce, "id");
			if (json_is_string(json_object_get(voce, "file")) && json_is_integer(id))
				massimo = std::max<int64_t>(massimo, json_integer_value(id));
		}
		std::set<int64_t> visti;
		json_array_foreach(lista, i, voce) {
			json_t* file = json_object_get(voce, "file");
			if (!json_is_string(file))
				continue;
			player::Brano b;
			json_t* id = json_object_get(voce, "id");
			b.id = json_is_integer(id) ? json_integer_value(id) : 0;
			if (b.id <= 0 || !visti.insert(b.id).second) {
				b.id = ++massimo;
				visti.insert(b.id);
			}
			b.file = json_string_value(file);
			b.durata = json_number_value(json_object_get(voce, "durata"));
			brani.push_back(b);
		}
		metti(brani);
	}

	// Le righe del Display: il brano, il tempo, quelli che mancano, e il ducking.
	std::string riga(int quale) {
		if (quale == 3) {
			if (!inputs[VOCE_SINISTRA_INPUT].isConnected() && !inputs[VOCE_DESTRA_INPUT].isConnected())
				return "";
			float voce = voceDetta.load(std::memory_order_relaxed), giu = giuDetto.load(std::memory_order_relaxed);
			std::string prima = voce < ducking::SOGLIA_MINIMA ? "Nessuna voce" : string::f("Voce %.0f dB", voce);
			return prima + (giu < 0.5f ? ", musica piena" : giu >= ducking::ABBASSA_MASSIMO ? ", musica zitta" : string::f(", musica giù di %.0f dB", giu));
		}
		player::Foto f = regista.foto(false);
		if (quale == 2) {
			if (!windows().cE())
				return "In questo Windows mancano i lettori multimediali";
			// Una nota ripetuta non cambia la tensione del suo canale: senza il Gate non la si può vedere.
			if (f.mancanti == 0 && inputs[VAI_INPUT].getChannels() > 1 && !inputs[PLAY_INPUT].isConnected())
				return "Tastiera a più voci: collega il Gate a Play";
			return f.mancanti == 0 ? "" : f.mancanti == 1 ? "1 brano non si trova o non si legge" : string::f("%d brani non si trovano o non si leggono", f.mancanti);
		}
		if (f.quanti == 0)
			return quale == 0 ? "Playlist vuota" : "";
		std::string nome = system::getStem(f.file);
		if (quale == 0) {
			static const char* STATI[] = {"Fermo,", "Suona", "In pausa,", "Si ferma,"};
			if (f.posto < 0)
				return std::string(STATI[f.stato]) + " un brano tolto dalla playlist";
			return string::f("%s %d di %d: %s", STATI[f.stato], f.posto + 1, f.quanti, nome.c_str());
		}
		if (f.durata <= 0.0)
			return "";
		return f.stato == player::FERMO ? "Dura " + tempo(f.durata) : "Mancano " + tempo(f.durata - f.posizione) + " di " + tempo(f.durata);
	}
};


struct RigaDelPlayer : app::LedDisplayChoice {
	Player* player = NULL;
	int quale = 0;
	void step() override {
		if (player)
			text = player->riga(quale);
		app::LedDisplayChoice::step();
	}
};


struct PlayerWidget : ModuleWidget {
	PlayerWidget(Player* module) {
		setModule(module);
		box.size = Vec(RACK_GRID_WIDTH * 12, RACK_GRID_HEIGHT);
		for (int i = 0; i < 4; i++) {
			RigaDelPlayer* riga = createWidget<RigaDelPlayer>(mm2px(Vec(1.0, 9.0 + 6.5 * i)));
			riga->box.size = mm2px(Vec(58.0, 6.3));
			riga->player = module;
			riga->quale = i;
			addChild(riga);
		}
		for (int i = 0; i < 5; i++)
			addParam(createParamCentered<VCVButton>(mm2px(Vec(8.0 + 11.2 * i, 41.0)), module, Player::PLAY_PARAM + i));
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(8.0, 53.5)), module, Player::VOLUME_PARAM));
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(20.0, 53.5)), module, Player::DISSOLVENZA_PARAM));
		addParam(createParamCentered<CKSS>(mm2px(Vec(32.0, 53.5)), module, Player::RIPETI_PARAM));
		addParam(createParamCentered<CKSS>(mm2px(Vec(42.0, 53.5)), module, Player::CASUALE_PARAM));
		addParam(createParamCentered<CKSS>(mm2px(Vec(52.0, 53.5)), module, Player::REGISTRAZIONE_PARAM));
		addParam(createParamCentered<CKSS>(mm2px(Vec(5.0, 66.0)), module, Player::DUCKING_PARAM));
		for (int i = Player::ABBASSA_PARAM; i <= Player::VOCI_PARAM; i++)
			addParam(createParamCentered<Trimpot>(mm2px(Vec(12.5 + 7.2 * (i - Player::ABBASSA_PARAM), 66.0)), module, i));
		for (int i = 0; i < Player::INPUTS_LEN; i++)
			addInput(createInputCentered<PJ301MPort>(mm2px(Vec(8.0 + 11.2 * (i % 5), 78.0 + 13.0 * (i / 5))), module, i));
		addChild(createLightCentered<MediumLight<GreenLight>>(mm2px(Vec(50.0, 91.0)), module, Player::SUONA_LIGHT));
		addChild(createLightCentered<MediumLight<YellowLight>>(mm2px(Vec(56.0, 91.0)), module, Player::GIU_LIGHT));
		for (int i = 0; i < Player::OUTPUTS_LEN; i++)
			addOutput(createOutputCentered<PJ301MPort>(mm2px(Vec(9.0 + 14.3 * i, 110.0)), module, i));
	}
};

}  // namespace


Model* modelPlayer = createModel<Player, PlayerWidget>("Player");


// Per il comando player: la playlist com'è adesso, coi brani che non si leggono, il salto a un brano e, da fermo, una
// mescolata nuova. NULL se il modulo non è un Player.
json_t* playerStato(engine::Module* m, json_t* vai, bool mescola) {
	Player* p = dynamic_cast<Player*>(m);
	if (!p)
		return NULL;
	if (json_is_integer(vai)) {
		p->regista.comanda(player::VAI_AL_BRANO, json_integer_value(vai));
		p->svegliaIlFilo();
	}
	if (mescola)
		p->regista.comanda(player::MESCOLA);
	static const char* STATI[] = {"fermo", "suona", "pausa", "si_ferma"};
	static const char* BRANI[] = {"ignoto", "buono", "manca", "non_si_legge"};
	player::Foto f = p->regista.foto();
	json_t* r = json_object();
	json_object_set_new(r, "stato", json_string(STATI[f.stato]));
	json_object_set_new(r, "brano", json_integer(f.posto >= 0 ? f.brani[f.posto].id : -1));
	json_object_set_new(r, "posizione", reale(f.posizione));
	json_object_set_new(r, "durata", reale(f.durata));
	json_object_set_new(r, "buchi", json_integer(p->regista.banco.buchi.load()));
	json_t* brani = json_array();
	for (const player::Brano& b : f.brani) {
		json_t* o = json_object();
		json_object_set_new(o, "id", json_integer(b.id));
		json_object_set_new(o, "file", testoSano(b.file.c_str()));
		json_object_set_new(o, "durata", reale(b.durata));
		json_object_set_new(o, "stato", json_string(BRANI[b.stato]));
		json_array_append_new(brani, o);
	}
	json_object_set_new(r, "brani", brani);
	return r;
}
