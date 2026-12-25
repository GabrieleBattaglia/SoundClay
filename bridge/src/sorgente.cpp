// L'oggetto Sorgente app, issue 15: porta nella griglia l'audio di un programma di Windows.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
// Nato il 25 dicembre 2026 col ponte 2.22.0, dopo il prototipo strumenti/prova_cattura_app.py.
//
// Windows, dalla build 20348, dà una copia di quello che suona un processo coi suoi figli:
// ActivateAudioInterfaceAsync sul dispositivo finto VAD\Process_Loopback. Il programma continua a
// sentirsi come prima. Silenziandolo nel mixer di Windows tace anche la copia, e il volume che ha
// lì vale anche per lei: misurato col prototipo.
//
// La cattura gira in un filo suo, che cerca il programma per nome dell'eseguibile, lo segue, si
// accorge quando si chiude e lo riaggancia quando riparte. I campioni passano al filo dell'audio
// con una coda circolare senza lucchetti; lì un interpolatore li porta alla frequenza del motore, e
// ne ritocca di poco la velocità per tenere la coda piena il giusto: l'orologio di Windows e quello
// del motore non sono lo stesso.
#include "plugin.hpp"

#include <winsock2.h>
#include <windows.h>
#include <audioclient.h>
#include <audiopolicy.h>
#include <mmdeviceapi.h>
#include <tlhelp32.h>
#include <winver.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <map>
#include <mutex>
#include <set>
#include <thread>
#include <vector>


// IAudioMeterInformation, che MinGW-w64 nomina soltanto: la prima funzione dà il picco di una sessione. Sta
// fuori dal namespace anonimo perché la realizza Windows: lì dentro il compilatore, non vedendo nessuno che
// la realizzi, dà la chiamata per impossibile, e Rack cade.
struct MisuraDelPicco : IUnknown {
	virtual HRESULT STDMETHODCALLTYPE GetPeakValue(float* picco) = 0;
};


namespace {

// Le definizioni di audioclientactivationparams.h, che MinGW-w64 può non avere: i nomi sono nostri,
// così non si scontrano con le sue il giorno che ci saranno.
struct ParametriDiAttivazione {
	int tipo;  // 1, AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK
	DWORD processo;
	int modo;  // 0, PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE
};
const wchar_t* const DISPOSITIVO_FINTO = L"VAD\\Process_Loopback";
const IID IID_CLIENTE = {0x1CB9AD4C, 0xDBFA, 0x4C32, {0xB1, 0x78, 0xC2, 0xF5, 0x68, 0xA7, 0x03, 0xB2}};
const IID IID_CATTURA = {0xC8ADBD64, 0xE71E, 0x48A0, {0xA4, 0xDE, 0x18, 0x5C, 0x39, 0x5C, 0xD3, 0x17}};
const IID IID_COMPLETAMENTO = {0x41D949AB, 0x9862, 0x444A, {0x80, 0xF6, 0xC2, 0x61, 0x33, 0x4D, 0xA5, 0xEB}};
const IID IID_AGILE = {0x94EA2B94, 0xE9CC, 0x49E0, {0xC0, 0xFF, 0xEE, 0x64, 0xCA, 0x8F, 0x5B, 0x90}};
const IID IID_SCONOSCIUTO = {0x00000000, 0x0000, 0x0000, {0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46}};
const CLSID CLSID_ELENCO = {0xBCDE0395, 0xE52F, 0x467C, {0x8E, 0x3D, 0xC4, 0x57, 0x92, 0x91, 0x69, 0x2E}};
const IID IID_ELENCO = {0xA95664D2, 0x9614, 0x4F35, {0xA7, 0x46, 0xDE, 0x8D, 0xB6, 0x36, 0x17, 0xE6}};
const IID IID_SESSIONI = {0x77AA99A0, 0x1BD6, 0x484F, {0x8B, 0xC7, 0x2C, 0x65, 0x4C, 0x9A, 0x9B, 0x6F}};
const IID IID_MISURA = {0xC02216F6, 0x8C67, 0x4B5B, {0x9D, 0x00, 0xD0, 0x08, 0xE7, 0x3E, 0x00, 0x64}};
const IID IID_SESSIONE = {0xBFB7FF88, 0x7239, 0x4FC9, {0x8F, 0xA2, 0x07, 0xC9, 0x50, 0xBE, 0x9C, 0x6D}};

const int FREQUENZA = 48000;
const int CANALI = 2;
// Sotto -120 dB è silenzio: un flusso acceso che manda zeri arriva come 3e-10, e non come zero.
const float SILENZIO = 1e-6f;


// Un puntatore COM che si lascia da solo.
template <typename T>
struct Com {
	T* p = NULL;
	Com() {}
	Com(const Com&) = delete;
	Com& operator=(const Com&) = delete;
	~Com() {
		lascia();
	}
	void lascia() {
		if (p)
			p->Release();
		p = NULL;
	}
	T* operator->() const {
		return p;
	}
	explicit operator bool() const {
		return p != NULL;
	}
	void** vuoto() {
		lascia();
		return reinterpret_cast<void**>(&p);
	}
	T** indirizzo() {
		lascia();
		return &p;
	}
};


struct Maniglia {
	HANDLE h = NULL;
	explicit Maniglia(HANDLE h = NULL) : h(h == INVALID_HANDLE_VALUE ? NULL : h) {}
	Maniglia(const Maniglia&) = delete;
	Maniglia& operator=(const Maniglia&) = delete;
	~Maniglia() {
		if (h)
			CloseHandle(h);
	}
};


// COM per il filo che ci lavora, finché l'oggetto vive.
struct ComAcceso {
	bool acceso;
	ComAcceso() : acceso(SUCCEEDED(CoInitializeEx(NULL, COINIT_MULTITHREADED))) {}
	~ComAcceso() {
		if (acceso)
			CoUninitialize();
	}
};


bool stessoNome(const std::string& a, const std::string& b) {
	return string::lowercase(a) == string::lowercase(b);
}


struct Processo {
	DWORD padre = 0;
	std::string nome;
};


std::map<DWORD, Processo> processi() {
	std::map<DWORD, Processo> tutti;
	Maniglia foto(CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0));
	PROCESSENTRY32W voce;
	voce.dwSize = sizeof(voce);
	if (!foto.h || !Process32FirstW(foto.h, &voce))
		return tutti;
	do {
		Processo p;
		p.padre = voce.th32ParentProcessID;
		p.nome = string::UTF16toUTF8(voce.szExeFile);
		tutti[voce.th32ProcessID] = p;
	} while (Process32NextW(foto.h, &voce));
	return tutti;
}


ULONGLONG nascita(DWORD processo) {
	Maniglia p(OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, processo));
	FILETIME creato, chiuso, nucleo, utente;
	if (!p.h || !GetProcessTimes(p.h, &creato, &chiuso, &nucleo, &utente))
		return 0;
	return ((ULONGLONG) creato.dwHighDateTime << 32) | creato.dwLowDateTime;
}


// Il padre vero di un processo, o 0. Windows riusa i numeri: un padre nato dopo il figlio è un altro.
DWORD padreDi(const std::map<DWORD, Processo>& tutti, DWORD processo) {
	auto io = tutti.find(processo);
	if (io == tutti.end() || !io->second.padre || io->second.padre == processo || !tutti.count(io->second.padre))
		return 0;
	ULONGLONG mia = nascita(processo), sua = nascita(io->second.padre);
	return (mia && sua && sua > mia) ? 0 : io->second.padre;
}


// Il processo da catturare per un programma che suona: si risale finché il padre ha lo stesso nome,
// perché un browser suona da un suo figlio. WebView2 è il motore di altri programmi, come Teams: il
// programma è chi lo ha aperto.
DWORD radice(const std::map<DWORD, Processo>& tutti, DWORD processo) {
	for (int passo = 0; passo < 32; passo++) {
		auto io = tutti.find(processo);
		DWORD padre = padreDi(tutti, processo);
		if (io == tutti.end() || !padre)
			break;
		if (!stessoNome(io->second.nome, tutti.at(padre).nome) && !stessoNome(io->second.nome, "msedgewebview2.exe"))
			break;
		processo = padre;
	}
	return processo;
}


// Rack e tutti quelli da cui discende, come SoundClay: catturarne uno, coi suoi figli, prenderebbe
// anche Rack, e il suono girerebbe in un anello.
std::set<DWORD> vietati(const std::map<DWORD, Processo>& tutti) {
	std::set<DWORD> elenco;
	DWORD processo = GetCurrentProcessId();
	while (processo && elenco.insert(processo).second)
		processo = padreDi(tutti, processo);
	return elenco;
}


// Una voce delle proprietà di un eseguibile, come FileDescription, o "".
std::string proprieta(const std::vector<uint8_t>& dati, WORD lingua, WORD pagina, const wchar_t* voce) {
	wchar_t chiave[96];
	swprintf(chiave, 96, L"\\StringFileInfo\\%04x%04x\\%ls", lingua, pagina, voce);
	wchar_t* testo = NULL;
	UINT lettere = 0;
	if (!VerQueryValueW(dati.data(), chiave, (void**) &testo, &lettere) || !testo || !lettere)
		return "";
	return string::trim(string::UTF16toUTF8(testo));
}


// Il nome del programma dalle proprietà del suo eseguibile, o "": la descrizione, come fa il mixer di
// Windows, o il nome del prodotto se la descrizione comincia con lui, perché quella di NVDA è NVDA
// application (has UIAccess).
std::string descrizione(DWORD processo) {
	Maniglia p(OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, processo));
	wchar_t percorso[1024];
	DWORD quanto = 1024;
	if (!p.h || !QueryFullProcessImageNameW(p.h, 0, percorso, &quanto))
		return "";
	DWORD zero = 0;
	DWORD misura = GetFileVersionInfoSizeW(percorso, &zero);
	if (!misura)
		return "";
	std::vector<uint8_t> dati(misura);
	if (!GetFileVersionInfoW(percorso, 0, misura, dati.data()))
		return "";
	struct Lingua {
		WORD lingua, pagina;
	}* lingue = NULL;
	UINT byte = 0;
	if (!VerQueryValueW(dati.data(), L"\\VarFileInfo\\Translation", (void**) &lingue, &byte) || byte < sizeof(Lingua))
		return "";
	std::string lunga = proprieta(dati, lingue[0].lingua, lingue[0].pagina, L"FileDescription");
	std::string prodotto = proprieta(dati, lingue[0].lingua, lingue[0].pagina, L"ProductName");
	return !prodotto.empty() && string::startsWith(lunga, prodotto) ? prodotto : lunga;
}


struct Programma {
	std::string eseguibile;
	std::string nome;
	DWORD processo = 0;
};


// Un processo che ha un flusso audio: se in questo momento è acceso, e il suo picco.
struct Flusso {
	bool acceso = false;
	float picco = 0.f;
};


// I processi che hanno un flusso audio, su tutte le uscite accese.
std::map<DWORD, Flusso> processiCheSuonano() {
	std::map<DWORD, Flusso> trovati;
	Com<IMMDeviceEnumerator> elenco;
	Com<IMMDeviceCollection> uscite;
	if (FAILED(CoCreateInstance(CLSID_ELENCO, NULL, CLSCTX_ALL, IID_ELENCO, elenco.vuoto()))
		|| FAILED(elenco->EnumAudioEndpoints(eRender, DEVICE_STATE_ACTIVE, uscite.indirizzo())))
		return trovati;
	UINT quante = 0;
	uscite->GetCount(&quante);
	for (UINT i = 0; i < quante; i++) {
		Com<IMMDevice> uscita;
		Com<IAudioSessionManager2> gestore;
		Com<IAudioSessionEnumerator> sessioni;
		int quanteSessioni = 0;
		if (FAILED(uscite->Item(i, uscita.indirizzo())) || FAILED(uscita->Activate(IID_SESSIONI, CLSCTX_ALL, NULL, gestore.vuoto()))
			|| FAILED(gestore->GetSessionEnumerator(sessioni.indirizzo())) || FAILED(sessioni->GetCount(&quanteSessioni)))
			continue;
		for (int j = 0; j < quanteSessioni; j++) {
			Com<IAudioSessionControl> sessione;
			Com<IAudioSessionControl2> dettagli;
			AudioSessionState stato = AudioSessionStateExpired;
			DWORD processo = 0;
			if (FAILED(sessioni->GetSession(j, sessione.indirizzo())) || FAILED(sessione->QueryInterface(IID_SESSIONE, dettagli.vuoto())))
				continue;
			// I suoni di sistema, il processo 0, non sono un programma; una sessione scaduta è di uno chiuso.
			if (dettagli->IsSystemSoundsSession() == S_OK || FAILED(dettagli->GetState(&stato)) || stato == AudioSessionStateExpired
				|| FAILED(dettagli->GetProcessId(&processo)) || !processo)
				continue;
			Flusso& flusso = trovati[processo];
			flusso.acceso = flusso.acceso || stato == AudioSessionStateActive;
			Com<MisuraDelPicco> misura;
			float picco = 0.f;
			if (SUCCEEDED(sessione->QueryInterface(IID_MISURA, misura.vuoto())) && SUCCEEDED(misura->GetPeakValue(&picco)))
				flusso.picco = std::max(flusso.picco, picco);
		}
	}
	return trovati;
}


// I programmi da proporre: uno per eseguibile, in ordine di nome, senza Rack e SoundClay.
std::vector<Programma> programmi() {
	ComAcceso com;
	std::map<DWORD, Processo> tutti = processi();
	std::set<DWORD> esclusi = vietati(tutti);
	std::map<std::string, Programma> perNome;
	for (auto& voce : processiCheSuonano()) {
		DWORD suona = voce.first;
		if (!tutti.count(suona))
			continue;
		DWORD capo = radice(tutti, suona);
		if (esclusi.count(suona) || esclusi.count(capo))
			continue;
		Programma p;
		p.eseguibile = tutti.at(capo).nome;
		p.processo = capo;
		if (perNome.count(string::lowercase(p.eseguibile)))
			continue;
		p.nome = descrizione(capo);
		if (p.nome.empty())
			p.nome = string::lowercase(system::getExtension(p.eseguibile)) == ".exe" ? system::getStem(p.eseguibile) : p.eseguibile;
		perNome[string::lowercase(p.eseguibile)] = p;
	}
	std::vector<Programma> elenco;
	for (auto& voce : perNome)
		elenco.push_back(voce.second);
	std::sort(elenco.begin(), elenco.end(), [](const Programma& a, const Programma& b) {
		return string::lowercase(a.nome) < string::lowercase(b.nome);
	});
	return elenco;
}


// Il processo da catturare per quell'eseguibile, o 0 se è chiuso. Fra più copie aperte vale quella che si
// sente, poi quella che si sta già ascoltando, che può essere solo in pausa, poi una col flusso acceso, una
// col flusso fermo, e la più vecchia.
DWORD cercaProcesso(const std::string& eseguibile, DWORD ascoltato) {
	std::map<DWORD, Processo> tutti = processi();
	std::set<DWORD> esclusi = vietati(tutti), candidati;
	for (auto& voce : tutti) {
		if (!stessoNome(voce.second.nome, eseguibile))
			continue;
		DWORD capo = radice(tutti, voce.first);
		if (stessoNome(tutti.at(capo).nome, eseguibile) && !esclusi.count(capo))
			candidati.insert(capo);
	}
	if (candidati.size() > 1) {
		DWORD migliore = 0;
		int voto = 0;
		for (auto& voce : processiCheSuonano()) {
			DWORD capo = tutti.count(voce.first) ? radice(tutti, voce.first) : 0;
			if (!candidati.count(capo))
				continue;
			int suo = voce.second.picco > SILENZIO ? 3 : (voce.second.acceso ? 2 : 1);
			// A pari merito resta quella che si sta ascoltando.
			if (suo > voto || (suo == voto && capo == ascoltato)) {
				migliore = capo;
				voto = suo;
			}
		}
		if (voto < 3 && candidati.count(ascoltato))
			return ascoltato;
		if (migliore)
			return migliore;
	}
	DWORD scelto = 0;
	ULONGLONG prima = 0;
	for (DWORD candidato : candidati) {
		ULONGLONG quando = nascita(candidato);
		if (!scelto || quando < prima) {
			scelto = candidato;
			prima = quando;
		}
	}
	return scelto;
}


// Chi riceve il risultato dell'attivazione, che Windows dà in un filo suo. Vive finché qualcuno lo
// tiene: se chi aspettava rinuncia, Windows può chiamarlo lo stesso.
struct Completamento : IActivateAudioInterfaceCompletionHandler {
	std::atomic<ULONG> riferimenti{1};
	HANDLE pronto = CreateEventW(NULL, TRUE, FALSE, NULL);

	virtual ~Completamento() {
		CloseHandle(pronto);
	}
	HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid, void** esce) override {
		if (IsEqualGUID(iid, IID_SCONOSCIUTO) || IsEqualGUID(iid, IID_AGILE) || IsEqualGUID(iid, IID_COMPLETAMENTO)) {
			*esce = static_cast<IActivateAudioInterfaceCompletionHandler*>(this);
			AddRef();
			return S_OK;
		}
		*esce = NULL;
		return E_NOINTERFACE;
	}
	ULONG STDMETHODCALLTYPE AddRef() override {
		return ++riferimenti;
	}
	ULONG STDMETHODCALLTYPE Release() override {
		ULONG rimasti = --riferimenti;
		if (!rimasti)
			delete this;
		return rimasti;
	}
	HRESULT STDMETHODCALLTYPE ActivateCompleted(IActivateAudioInterfaceAsyncOperation*) override {
		SetEvent(pronto);
		return S_OK;
	}
};


// ActivateAudioInterfaceAsync si prende a mano: su un Windows che non l'ha il ponte si carica lo stesso.
typedef HRESULT(WINAPI* Attiva)(LPCWSTR, REFIID, PROPVARIANT*, IActivateAudioInterfaceCompletionHandler*, IActivateAudioInterfaceAsyncOperation**);

Attiva attivazione() {
	static Attiva funzione = []() {
		HMODULE libreria = LoadLibraryW(L"Mmdevapi.dll");
		return libreria ? reinterpret_cast<Attiva>(reinterpret_cast<void*>(GetProcAddress(libreria, "ActivateAudioInterfaceAsync"))) : NULL;
	}();
	return funzione;
}


// Il numero di build di Windows, quello vero: GetVersionEx dice quello che il programma dichiara.
DWORD buildDiWindows() {
	static DWORD build = []() -> DWORD {
		typedef LONG(WINAPI* Leggi)(OSVERSIONINFOW*);
		OSVERSIONINFOW versione;
		memset(&versione, 0, sizeof(versione));
		versione.dwOSVersionInfoSize = sizeof(versione);
		HMODULE libreria = GetModuleHandleW(L"ntdll.dll");
		Leggi leggi = libreria ? reinterpret_cast<Leggi>(reinterpret_cast<void*>(GetProcAddress(libreria, "RtlGetVersion"))) : NULL;
		return leggi && !leggi(&versione) ? versione.dwBuildNumber : 0;
	}();
	return build;
}
// La cattura di un processo è documentata dalla 20348, e qualcuno la usa dalla 19041, Windows 10 2004: lì
// si prova, e se non riesce la colpa è di Windows e non del programma.
const DWORD BUILD_SICURA = 20348, BUILD_MINIMA = 19041;


struct Campione {
	float canali[CANALI];
};


// La coda fra i due fili: uno scrive, uno legge, nessun lucchetto. Un terzo di secondo basta e avanza.
struct Coda {
	static const uint32_t MISURA = 16384;  // una potenza di due
	std::array<Campione, MISURA> dati;
	std::atomic<uint32_t> scritti{0}, letti{0};
	// Quante volte la cattura si è interrotta: un vuoto che viene da lì non è colpa dei blocchi della scheda.
	std::atomic<uint32_t> interruzioni{0};

	uint32_t pieni() const {
		return scritti.load(std::memory_order_acquire) - letti.load(std::memory_order_acquire);
	}
	void scrivi(const float* campioni, uint32_t quanti) {
		uint32_t dove = scritti.load(std::memory_order_relaxed);
		// Se chi legge è fermo i campioni nuovi si perdono: li raggiungerà quando riparte.
		uint32_t posto = MISURA - (dove - letti.load(std::memory_order_acquire));
		quanti = std::min(quanti, posto);
		for (uint32_t i = 0; i < quanti; i++)
			for (int c = 0; c < CANALI; c++)
				dati[(dove + i) % MISURA].canali[c] = campioni ? campioni[i * CANALI + c] : 0.f;
		scritti.store(dove + quanti, std::memory_order_release);
	}
	const Campione& guarda(uint32_t avanti) const {
		return dati[(letti.load(std::memory_order_relaxed) + avanti) % MISURA];
	}
	void consuma(uint32_t quanti) {
		letti.store(letti.load(std::memory_order_relaxed) + quanti, std::memory_order_release);
	}
};


enum Stato {
	SENZA_PROGRAMMA,
	CHIUSO,
	IN_ASCOLTO,
	NON_RIUSCITO,
	WINDOWS_VECCHIO,
};


// Il filo della cattura e quello che gli altri fili ne sanno.
struct Cattura {
	Coda coda;
	std::atomic<int> stato{SENZA_PROGRAMMA};
	std::atomic<bool> fine{false};
	std::mutex mutex;
	std::string eseguibile;  // sotto il lucchetto
	HANDLE sveglia = CreateEventW(NULL, FALSE, FALSE, NULL);
	std::thread filo;

	~Cattura() {
		fine = true;
		SetEvent(sveglia);
		if (filo.joinable())
			filo.join();
		CloseHandle(sveglia);
	}

	void scegli(const std::string& nuovo) {
		{
			std::lock_guard<std::mutex> chiuso(mutex);
			if (eseguibile == nuovo)
				return;
			eseguibile = nuovo;
		}
		// Il filo nasce col primo programma: il modulo che la cache dei nomi descrive e butta non ne ha.
		if (!filo.joinable() && !nuovo.empty())
			filo = std::thread([this]() {
				lavora();
			});
		SetEvent(sveglia);
	}

	std::string scelto() {
		std::lock_guard<std::mutex> chiuso(mutex);
		return eseguibile;
	}

	void lavora() {
		system::setThreadName("SoundClay app");
		ComAcceso com;
		while (!fine) {
			std::string nome = scelto();
			if (nome.empty()) {
				stato = SENZA_PROGRAMMA;
				WaitForSingleObject(sveglia, INFINITE);
				continue;
			}
			DWORD processo = cercaProcesso(nome, 0);
			if (!processo) {
				stato = CHIUSO;
				WaitForSingleObject(sveglia, 1000);
				continue;
			}
			// Su un Windows che non sa farlo non si riprova finché non si sceglie altro.
			if (!ascolta(nome, processo))
				WaitForSingleObject(sveglia, stato == WINDOWS_VECCHIO ? INFINITE : 2000);
		}
	}

	// Il tentativo non è riuscito: nel registro va una volta, non a ogni prova.
	bool nonRiuscito(const std::string& nome, HRESULT esito) {
		int nuovo = buildDiWindows() < BUILD_SICURA ? WINDOWS_VECCHIO : NON_RIUSCITO;
		if (stato.exchange(nuovo) != nuovo)
			WARN("Sorgente app: %s non si ascolta, 0x%08lx", nome.c_str(), (unsigned long) esito);
		return false;
	}

	// Ascolta il processo finché si chiude o si sceglie altro. Falso se non si riesce ad ascoltarlo.
	bool ascolta(const std::string& nome, DWORD processo) {
		if (!attivazione() || buildDiWindows() < BUILD_MINIMA) {
			stato = WINDOWS_VECCHIO;
			return false;
		}
		ParametriDiAttivazione parametri = {1, processo, 0};
		PROPVARIANT variante;
		memset(&variante, 0, sizeof(variante));
		variante.vt = VT_BLOB;
		variante.blob.cbSize = sizeof(parametri);
		variante.blob.pBlobData = reinterpret_cast<BYTE*>(&parametri);
		Com<Completamento> completamento;
		completamento.p = new Completamento;
		Com<IActivateAudioInterfaceAsyncOperation> operazione;
		HRESULT esito = attivazione()(DISPOSITIVO_FINTO, IID_CLIENTE, &variante, completamento.p, operazione.indirizzo());
		if (FAILED(esito))
			return nonRiuscito(nome, esito);
		// Di solito è questione di millisecondi. Se Windows non risponde, chiudere o scegliere altro non aspetta:
		// il completamento conta chi lo tiene, e può arrivare dopo.
		HANDLE risposta[2] = {completamento->pronto, sveglia};
		DWORD chiRisponde;
		do {
			chiRisponde = WaitForMultipleObjects(2, risposta, FALSE, 5000);
			if (chiRisponde == WAIT_OBJECT_0 + 1 && (fine || scelto() != nome))
				return true;
		} while (chiRisponde == WAIT_OBJECT_0 + 1);
		if (chiRisponde != WAIT_OBJECT_0)
			return nonRiuscito(nome, HRESULT_FROM_WIN32(ERROR_TIMEOUT));
		HRESULT attivato = E_FAIL;
		Com<IUnknown> trovato;
		Com<IAudioClient> cliente;
		Com<IAudioCaptureClient> lettore;
		operazione->GetActivateResult(&attivato, trovato.indirizzo());
		if (FAILED(attivato) || !trovato || FAILED(trovato->QueryInterface(IID_CLIENTE, cliente.vuoto())))
			return nonRiuscito(nome, attivato);
		WAVEFORMATEX formato;
		memset(&formato, 0, sizeof(formato));
		formato.wFormatTag = 3;  // WAVE_FORMAT_IEEE_FLOAT
		formato.nChannels = CANALI;
		formato.nSamplesPerSec = FREQUENZA;
		formato.wBitsPerSample = 32;
		formato.nBlockAlign = CANALI * 4;
		formato.nAvgBytesPerSec = FREQUENZA * CANALI * 4;
		Maniglia arrivati(CreateEventW(NULL, FALSE, FALSE, NULL));
		Maniglia vivo(OpenProcess(SYNCHRONIZE, FALSE, processo));
		// Loopback, a eventi, col convertitore di Windows; il buffer è di 20 ms.
		esito = cliente->Initialize(AUDCLNT_SHAREMODE_SHARED, 0x00020000 | 0x00040000 | 0x80000000, 200000, 0, &formato, NULL);
		if (SUCCEEDED(esito))
			esito = cliente->SetEventHandle(arrivati.h);
		if (SUCCEEDED(esito))
			esito = cliente->GetService(IID_CATTURA, lettore.vuoto());
		if (SUCCEEDED(esito))
			esito = cliente->Start();
		if (FAILED(esito))
			return nonRiuscito(nome, esito);
		stato = IN_ASCOLTO;
		bool riuscito = true;
		uint32_t zitti = 0;
		while (!fine) {
			HANDLE attesi[3] = {sveglia, arrivati.h, vivo.h};
			DWORD chi = WaitForMultipleObjects(vivo.h ? 3 : 2, attesi, FALSE, 1000);
			if (chi == WAIT_OBJECT_0 && scelto() != nome)
				break;
			if (chi == WAIT_OBJECT_0 + 2)
				break;
			// Dopo due secondi di silenzio si guarda se a suonare è un'altra copia del programma, o, senza il
			// permesso di aspettare il processo, se c'è ancora.
			if (chi == WAIT_TIMEOUT || zitti >= 2 * FREQUENZA) {
				zitti = 0;
				if (cercaProcesso(nome, processo) != processo)
					break;
			}
			UINT32 quanti = 0;
			while (SUCCEEDED(esito = lettore->GetNextPacketSize(&quanti)) && quanti) {
				BYTE* dati = NULL;
				DWORD segni = 0;
				if (FAILED(esito = lettore->GetBuffer(&dati, &quanti, &segni, NULL, NULL)))
					break;
				const float* campioni = segni & AUDCLNT_BUFFERFLAGS_SILENT ? NULL : reinterpret_cast<const float*>(dati);
				bool zitto = !campioni || std::all_of(campioni, campioni + quanti * CANALI, [](float c) {
					return std::fabs(c) < SILENZIO;
				});
				zitti = zitto ? zitti + quanti : 0;
				coda.scrivi(campioni, quanti);
				lettore->ReleaseBuffer(quanti);
			}
			if (FAILED(esito)) {
				riuscito = false;
				break;
			}
		}
		coda.interruzioni++;
		cliente->Stop();
		// Chi legge lo stato non trova In ascolto mentre si cerca di nuovo.
		stato = CHIUSO;
		return riuscito;
	}
};


// Dalla coda ai campioni del motore: 16 punti per campione, con una tabella di seni cardinali sotto
// una finestra di Blackman. La coda deve restare vicina ad attesa: di poco la regola la velocità di
// lettura, ritoccata al più dello 0.1%, meno di due centesimi di semitono; se è molto più piena si
// salta in avanti, con una dissolvenza di 5 ms fra il punto vecchio e il nuovo. Se la coda si svuota
// si ricomincia con un'attesa più lunga: la scheda chiede blocchi più grandi del previsto.
struct Lettore {
	static const int PUNTI = 16;
	static const int FASI = 256;
	static const int DISSOLVENZA = FREQUENZA / 200;
	static const int ATTESA_MINIMA = FREQUENZA * 4 / 100;
	static const int ATTESA_MASSIMA = FREQUENZA / 10;
	float tabella[FASI + 1][PUNTI];
	double passo = 1.0;
	double fase = 0.0;
	double pieno = 0.0;
	int attesa = ATTESA_MINIMA;
	bool avviato = false;
	uint32_t interruzioni = 0;
	// Quanti campioni si stanno saltando, e quanti ne mancano alla fine della dissolvenza.
	uint32_t distanza = 0;
	int rimasti = 0;

	Lettore() {
		frequenza(FREQUENZA);
	}

	void frequenza(float motore) {
		passo = FREQUENZA / (double) std::max(motore, 1000.f);
		// Un motore più lento della cattura vuole un filtro più stretto, o le acute si ripiegano.
		double taglio = std::min(1.0, 1.0 / passo) * 0.95;
		for (int f = 0; f <= FASI; f++) {
			double somma = 0.0;
			for (int i = 0; i < PUNTI; i++) {
				double x = i - (PUNTI / 2 - 1) - f / (double) FASI;
				double seno = std::fabs(x) < 1e-9 ? 1.0 : std::sin(M_PI * x * taglio) / (M_PI * x * taglio);
				double posto = (x + PUNTI / 2) / PUNTI;
				double finestra = posto <= 0.0 || posto >= 1.0 ? 0.0 : 0.42 - 0.5 * std::cos(2 * M_PI * posto) + 0.08 * std::cos(4 * M_PI * posto);
				tabella[f][i] = (float) (seno * finestra);
				somma += seno * finestra;
			}
			for (int i = 0; i < PUNTI; i++)
				tabella[f][i] /= (float) somma;
		}
	}

	void somma(Campione& esce, const Coda& coda, uint32_t da, float volume) const {
		float posto = (float) (fase * FASI);
		int f = std::min((int) posto, FASI - 1);
		float resto = posto - f;
		for (int i = 0; i < PUNTI; i++) {
			const Campione& c = coda.guarda(da + i);
			float peso = (tabella[f][i] + (tabella[f + 1][i] - tabella[f][i]) * resto) * volume;
			for (int canale = 0; canale < CANALI; canale++)
				esce.canali[canale] += c.canali[canale] * peso;
		}
	}

	Campione prossimo(Coda& coda) {
		Campione esce = {{0.f, 0.f}};
		uint32_t pieni = coda.pieni();
		if (!avviato) {
			// Si comincia, e si ricomincia dopo un vuoto, con la coda piena il giusto.
			if (pieni < (uint32_t) attesa)
				return esce;
			coda.consuma(pieni - attesa);
			pieni = attesa;
			pieno = attesa;
			fase = 0.0;
			rimasti = 0;
			avviato = true;
		}
		if (pieni < distanza * (rimasti > 0) + PUNTI + 4) {
			avviato = false;
			uint32_t adesso = coda.interruzioni.load(std::memory_order_relaxed);
			if (adesso == interruzioni)
				attesa = std::min(attesa + FREQUENZA / 100, (int) ATTESA_MASSIMA);
			interruzioni = adesso;
			return esce;
		}
		pieno += (pieni - pieno) * 4e-5;
		if (!rimasti && (pieno > attesa * 1.7 || pieni > Coda::MISURA / 2)) {
			distanza = pieni - std::min(pieni, (uint32_t) attesa);
			rimasti = DISSOLVENZA;
		}
		if (rimasti > 0) {
			float nuovo = 1.f - rimasti / (float) DISSOLVENZA;
			somma(esce, coda, 0, 1.f - nuovo);
			somma(esce, coda, distanza, nuovo);
			if (!--rimasti) {
				coda.consuma(distanza);
				pieno = attesa;
			}
		}
		else
			somma(esce, coda, 0, 1.f);
		double ritocco = clamp((float) ((pieno - attesa) / attesa) * 0.01f, -0.001f, 0.001f);
		fase += passo * (1.0 + ritocco);
		uint32_t interi = (uint32_t) fase;
		fase -= interi;
		coda.consuma(interi);
		return esce;
	}
};


struct SorgenteApp : Module {
	enum ParamIds {
		LIVELLO_PARAM,
		PARAMS_LEN
	};
	enum OutputIds {
		SINISTRA_OUTPUT,
		DESTRA_OUTPUT,
		OUTPUTS_LEN
	};
	enum LightIds {
		ASCOLTO_LIGHT,
		LIGHTS_LEN
	};

	Cattura cattura;
	Lettore lettore;
	// Il nome da mostrare, come NVDA: si tiene nella patch, perché un programma chiuso non lo sa dire.
	std::mutex mutexNome;
	std::string nome;

	SorgenteApp() {
		config(PARAMS_LEN, 0, OUTPUTS_LEN, LIGHTS_LEN);
		// Come il Level dell'Audio 2: la metà è -12 dB, e il massimo è +12.
		configParam(LIVELLO_PARAM, 0.f, 2.f, 1.f, "Livello", " dB", -10, 40);
		configOutput(SINISTRA_OUTPUT, "Sinistra");
		configOutput(DESTRA_OUTPUT, "Destra");
		configLight(ASCOLTO_LIGHT, "In ascolto");
	}

	void onSampleRateChange(const SampleRateChangeEvent& e) override {
		lettore.frequenza(e.sampleRate);
	}

	// Da spento il modulo non legge, e la coda si ferma a quel momento: riacceso, si riparte da adesso.
	void onUnBypass(const UnBypassEvent&) override {
		cattura.coda.consuma(cattura.coda.pieni());
		lettore.avviato = false;
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);
		scegli("", "");
	}

	void scegli(const std::string& eseguibile, const std::string& mostrato) {
		{
			std::lock_guard<std::mutex> chiuso(mutexNome);
			nome = eseguibile.empty() ? "" : (mostrato.empty() ? eseguibile : mostrato);
		}
		cattura.scegli(eseguibile);
	}

	std::string mostrato() {
		std::lock_guard<std::mutex> chiuso(mutexNome);
		return nome;
	}

	std::string testoDelloStato() {
		std::string chi = mostrato();
		switch (cattura.stato.load()) {
			case IN_ASCOLTO: return chi + ": in ascolto";
			case CHIUSO: return chi + ": chiuso, aspetto che riparta";
			case NON_RIUSCITO: return chi + ": Windows non ne dà l'audio";
			case WINDOWS_VECCHIO: return "Serve Windows 11";
			default: return "Nessuna app scelta";
		}
	}

	void process(const ProcessArgs&) override {
		Campione c = lettore.prossimo(cattura.coda);
		// Il massimo di Windows è 10 V, come l'Audio 2: a Livello 0 dB il volume resta quello.
		float livello = params[LIVELLO_PARAM].getValue();
		livello = livello * livello * 10.f;
		outputs[SINISTRA_OUTPUT].setVoltage(c.canali[0] * livello);
		outputs[DESTRA_OUTPUT].setVoltage(c.canali[1] * livello);
		lights[ASCOLTO_LIGHT].setBrightness(cattura.stato.load(std::memory_order_relaxed) == IN_ASCOLTO ? 1.f : 0.f);
	}

	json_t* dataToJson() override {
		json_t* dati = json_object();
		json_object_set_new(dati, "app", testoSano(cattura.scelto().c_str()));
		json_object_set_new(dati, "nome", testoSano(mostrato().c_str()));
		return dati;
	}

	void dataFromJson(json_t* dati) override {
		json_t* app = json_object_get(dati, "app");
		json_t* mostrato = json_object_get(dati, "nome");
		if (json_is_string(app))
			scegli(json_string_value(app), json_is_string(mostrato) ? json_string_value(mostrato) : "");
	}
};


// Lo stato, scritto sul pannello: SoundClay lo legge nel Display.
struct TestoDelloStato : app::LedDisplayChoice {
	SorgenteApp* sorgente = NULL;
	void step() override {
		if (sorgente)
			text = sorgente->testoDelloStato();
		app::LedDisplayChoice::step();
	}
};


struct SorgenteAppWidget : ModuleWidget {
	SorgenteAppWidget(SorgenteApp* module) {
		setModule(module);
		box.size = Vec(RACK_GRID_WIDTH * 8, RACK_GRID_HEIGHT);
		TestoDelloStato* stato = createWidget<TestoDelloStato>(mm2px(Vec(1.0, 14.0)));
		stato->box.size = mm2px(Vec(38.0, 10.0));
		stato->sorgente = module;
		addChild(stato);
		addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(20.32, 48.0)), module, SorgenteApp::LIVELLO_PARAM));
		addChild(createLightCentered<MediumLight<GreenLight>>(mm2px(Vec(20.32, 70.0)), module, SorgenteApp::ASCOLTO_LIGHT));
		addOutput(createOutputCentered<PJ301MPort>(mm2px(Vec(12.0, 105.0)), module, SorgenteApp::SINISTRA_OUTPUT));
		addOutput(createOutputCentered<PJ301MPort>(mm2px(Vec(28.0, 105.0)), module, SorgenteApp::DESTRA_OUTPUT));
	}

	// SoundClay ne fa la riga App del Fronte: una scelta, col programma in uso a destra.
	void appendContextMenu(ui::Menu* menu) override {
		SorgenteApp* sorgente = getModule<SorgenteApp>();
		std::string mostrato = sorgente->mostrato();
		menu->addChild(new ui::MenuSeparator);
		menu->addChild(createSubmenuItem("App", mostrato.empty() ? "nessuna" : mostrato, [=](ui::Menu* figlio) {
			std::string scelto = sorgente->cattura.scelto();
			figlio->addChild(createCheckMenuItem("nessuna", "", [=]() {
				return scelto.empty();
			}, [=]() {
				sorgente->scegli("", "");
			}));
			bool presente = scelto.empty();
			for (const Programma& p : programmi()) {
				bool lui = stessoNome(p.eseguibile, scelto);
				presente = presente || lui;
				figlio->addChild(createCheckMenuItem(p.nome, "", [=]() {
					return lui;
				}, [=]() {
					sorgente->scegli(p.eseguibile, p.nome);
				}));
			}
			// Il programma scelto resta fra le voci anche se in questo momento non suona, o è chiuso.
			if (!presente)
				figlio->addChild(createCheckMenuItem(mostrato, "", []() {
					return true;
				}, []() {}));
		}));
	}
};

}  // namespace


Model* modelSorgenteApp = createModel<SorgenteApp, SorgenteAppWidget>("SorgenteApp");
