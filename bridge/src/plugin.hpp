// Il ponte di SoundClay, plugin di VCV Rack 2.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
#pragma once
#include <rack.hpp>
#include <cmath>
#include <string>

using namespace rack;

extern Plugin* pluginInstance;
extern Model* modelBridge;
// Dal 2.22.0, issue 15: l'audio di un programma di Windows, in sorgente.cpp.
extern Model* modelSorgenteApp;
// Dal 2.25.0, issue 17: la playlist di file audio, in player.cpp.
extern Model* modelPlayer;
json_t* playerStato(engine::Module* m, json_t* vai, bool mescola);
// Dal 2.27.0: le funzioni grafiche che senza finestra mancano, in grafica.cpp.
void graficaInit();

// jansson rifiuta i numeri non finiti e i testi che non sono UTF-8: json_real e json_string
// restituiscono NULL, e json_object_set_new con NULL non mette la chiave. Chi legge la risposta
// si troverebbe senza il campo. Ogni numero e ogni testo delle risposte passa da qui.
// Un numero non finito diventa null: un'uscita che manda NaN, o un limite che non c'è.
inline json_t* reale(double v) {
	return std::isfinite(v) ? json_real(v) : json_null();
}


// Per i campi che devono essere sempre un numero: il valore se è finito, se no la riserva.
inline json_t* realeSicuro(double v, double riserva) {
	return json_real(std::isfinite(v) ? v : (std::isfinite(riserva) ? riserva : 0.0));
}


// Un testo che non è UTF-8 arriva di solito da Windows, nella pagina di codice dell'utente, come
// i messaggi d'errore con le lettere accentate: i byte oltre il 127 si leggono come Latin-1.
inline json_t* testoSano(const char* testo) {
	if (!testo)
		return json_string("");
	json_t* j = json_string(testo);
	if (j)
		return j;
	std::string pulito;
	for (const unsigned char* c = (const unsigned char*) testo; *c; c++) {
		if (*c < 0x80)
			pulito += (char) *c;
		else {
			pulito += (char) (0xC0 | (*c >> 6));
			pulito += (char) (0x80 | (*c & 0x3F));
		}
	}
	j = json_string(pulito.c_str());
	return j ? j : json_string("");
}

// tastiera.cpp: il driver MIDI della tastiera virtuale, e le sue note.
void tastieraInit();
void tastieraNota(int nota, int velocita, int canale);
void tastieraMessaggio(const std::vector<uint8_t>& byte);
json_t* tastieraInoltro(json_t* driverJ, json_t* dispositivoJ, bool ricorda = false);
void tastieraChiudi();
void tastieraAscolta(bool acceso);
json_t* tastieraAscoltato();
json_t* controllerAggiorna(json_t* esclusi, bool ancheIlLoopback);

// ponte.cpp
void ponteInit();
// Le porte MIDI d'ingresso dei moduli della patch, quelle che si trovano dal pannello.
std::vector<midi::Input*> ingressiMidiDeiModuli();
// Il modulo Bridge si annuncia quando nasce e quando muore: il ponte prende da lui il contesto
// di Rack, che vale solo nel filo che lo ha impostato e che i plugin, inizializzati prima
// del contesto, non possono prendere da soli.
void ponteRegistra();
void ponteRevoca();
// Chiamata dal modulo Bridge a ogni campione, nel filo dell'audio: scrive nel nastro le prese del modulo
// osservato, per i comandi letture e segnali.
void ponteCampiona(float frequenzaCampionamento);
