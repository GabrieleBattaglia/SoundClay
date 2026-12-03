// Il canale TCP del ponte e i lucchetti, scritti con le API di Windows.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
// Un cliente alla volta, cioè SoundClay; richieste e risposte sono righe di testo chiuse da
// un ritorno a capo. Il canale ascolta solo su 127.0.0.1, mai sulla rete.
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <string>
#include "rete.hpp"


namespace {

struct Avvio {
	int porta;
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


void servi(Avvio* avvio, SOCKET cliente) {
	std::string accumulo;
	char blocco[8192];
	for (;;) {
		int n = recv(cliente, blocco, sizeof(blocco), 0);
		if (n <= 0)
			return;
		accumulo.append(blocco, (size_t) n);
		size_t fine;
		while ((fine = accumulo.find('\n')) != std::string::npos) {
			std::string riga = accumulo.substr(0, fine);
			accumulo.erase(0, fine + 1);
			if (!riga.empty() && riga[riga.size() - 1] == '\r')
				riga.erase(riga.size() - 1);
			if (riga.empty())
				continue;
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
		if (cliente == INVALID_SOCKET)
			continue;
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


bool reteAvvia(int porta, Esecutore esegui, Registro registra) {
	// L'avvio vive quanto il processo: il filo non finisce mai prima di Rack.
	Avvio* avvio = new Avvio;
	avvio->porta = porta;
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
