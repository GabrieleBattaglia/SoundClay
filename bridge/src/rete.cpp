// Il canale TCP del ponte e i lucchetti, scritti con le API di Windows.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
// Un cliente alla volta, cioè SoundClay; richieste e risposte sono righe di testo chiuse da
// un ritorno a capo. Il canale ascolta solo su 127.0.0.1, mai sulla rete, e chi si collega
// deve mandare per prima riga la chiave che SoundClay ha dato a Rack: senza, il canale si chiude.
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <string>
#include "rete.hpp"


namespace {

// Prima della chiave un cliente non può far accumulare più di così.
const size_t MASSIMO_PRIMA_DELLA_CHIAVE = 1024;
// Una richiesta sola, lo stato di un modulo compreso, non passa mai questa misura: oltre, il cliente
// non sta mandando righe, e il canale si chiude invece di riempire la memoria di Rack.
const size_t MASSIMO_PER_RIGA = 64 * 1024 * 1024;
// Se accept fallisce, il filo riprova dopo questa pausa, in millisecondi, e non a vuoto.
const DWORD PAUSA_DOPO_ACCEPT_FALLITA = 200;

struct Avvio {
	int porta;
	std::string chiave;
	Esecutore esegui;
	Registro registra;
};


bool inviaTutto(SOCKET cliente, const std::string& testo) {
	size_t inviati = 0;
	while (inviati < testo.size()) {
		int n = send(cliente, testo.data() + inviati, (int) (testo.size() - inviati), 0);
		if (n == SOCKET_ERROR)
			return false;
		inviati += (size_t) n;
	}
	return true;
}


// Il confronto guarda tutta la chiave anche quando sa già che è sbagliata.
bool stessaChiave(const std::string& ricevuta, const std::string& attesa) {
	unsigned char diverso = ricevuta.size() == attesa.size() ? 0 : 1;
	for (size_t i = 0; i < attesa.size(); i++)
		diverso |= (unsigned char) ((i < ricevuta.size() ? ricevuta[i] : 0) ^ attesa[i]);
	return diverso == 0;
}


void servi(Avvio* avvio, SOCKET cliente) {
	std::string accumulo;
	char blocco[8192];
	bool riconosciuto = false;
	for (;;) {
		int n = recv(cliente, blocco, sizeof(blocco), 0);
		if (n <= 0)
			return;
		accumulo.append(blocco, (size_t) n);
		if (!riconosciuto && accumulo.find('\n') == std::string::npos && accumulo.size() > MASSIMO_PRIMA_DELLA_CHIAVE) {
			avvio->registra("SoundClay: cliente rifiutato, non ha mandato la chiave");
			return;
		}
		if (accumulo.size() > MASSIMO_PER_RIGA && accumulo.find('\n') == std::string::npos) {
			avvio->registra("SoundClay: cliente scollegato, una riga senza fine oltre i 64 MB");
			return;
		}
		size_t fine;
		while ((fine = accumulo.find('\n')) != std::string::npos) {
			std::string riga = accumulo.substr(0, fine);
			accumulo.erase(0, fine + 1);
			if (!riga.empty() && riga[riga.size() - 1] == '\r')
				riga.erase(riga.size() - 1);
			if (riga.empty())
				continue;
			// La prima riga è la chiave, e non ha risposta: chi la sbaglia trova il canale chiuso.
			if (!riconosciuto) {
				if (!stessaChiave(riga, avvio->chiave)) {
					avvio->registra("SoundClay: cliente rifiutato, chiave sbagliata");
					return;
				}
				riconosciuto = true;
				continue;
			}
			std::string risposta = avvio->esegui(riga);
			risposta += '\n';
			if (!inviaTutto(cliente, risposta))
				return;
		}
	}
}


DWORD WINAPI filo(LPVOID parametro) {
	Avvio* avvio = (Avvio*) parametro;
	WSADATA dati;
	if (WSAStartup(MAKEWORD(2, 2), &dati) != 0) {
		avvio->registra("SoundClay: WSAStartup non riuscito, il ponte resta muto");
		return 1;
	}
	SOCKET ascolto = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
	if (ascolto == INVALID_SOCKET) {
		avvio->registra("SoundClay: socket non creato, il ponte resta muto");
		return 1;
	}
	// Nessun altro programma può prendere la stessa porta mentre la teniamo noi.
	BOOL esclusivo = TRUE;
	setsockopt(ascolto, SOL_SOCKET, SO_EXCLUSIVEADDRUSE, (const char*) &esclusivo, sizeof(esclusivo));
	sockaddr_in indirizzo;
	ZeroMemory(&indirizzo, sizeof(indirizzo));
	indirizzo.sin_family = AF_INET;
	indirizzo.sin_port = htons((u_short) avvio->porta);
	indirizzo.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
	if (bind(ascolto, (sockaddr*) &indirizzo, sizeof(indirizzo)) == SOCKET_ERROR || listen(ascolto, 1) == SOCKET_ERROR) {
		avvio->registra("SoundClay: porta " + std::to_string(avvio->porta) + " non disponibile, il ponte resta muto");
		closesocket(ascolto);
		return 1;
	}
	avvio->registra("SoundClay: il ponte ascolta su 127.0.0.1:" + std::to_string(avvio->porta));
	for (;;) {
		SOCKET cliente = accept(ascolto, NULL, NULL);
		if (cliente == INVALID_SOCKET) {
			Sleep(PAUSA_DOPO_ACCEPT_FALLITA);
			continue;
		}
		// Le risposte partono subito, senza aspettare di riempire un pacchetto.
		BOOL subito = TRUE;
		setsockopt(cliente, IPPROTO_TCP, TCP_NODELAY, (const char*) &subito, sizeof(subito));
		avvio->registra("SoundClay: cliente collegato");
		servi(avvio, cliente);
		closesocket(cliente);
		avvio->registra("SoundClay: cliente scollegato");
	}
	return 0;
}

} // namespace


bool reteAvvia(int porta, const std::string& chiave, Esecutore esegui, Registro registra) {
	// L'avvio vive quanto il processo: il filo non finisce mai prima di Rack.
	Avvio* avvio = new Avvio;
	avvio->porta = porta;
	avvio->chiave = chiave;
	avvio->esegui = esegui;
	avvio->registra = registra;
	HANDLE maniglia = CreateThread(NULL, 0, filo, avvio, 0, NULL);
	if (maniglia == NULL) {
		delete avvio;
		return false;
	}
	CloseHandle(maniglia);
	return true;
}


void* lucchettoCrea() {
	CRITICAL_SECTION* sezione = new CRITICAL_SECTION;
	InitializeCriticalSection(sezione);
	return sezione;
}


void lucchettoPrendi(void* lucchetto) {
	EnterCriticalSection((CRITICAL_SECTION*) lucchetto);
}


void lucchettoLascia(void* lucchetto) {
	LeaveCriticalSection((CRITICAL_SECTION*) lucchetto);
}
