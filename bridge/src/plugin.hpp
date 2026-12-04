// Il ponte di SoundClay, plugin di VCV Rack 2.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
#pragma once
#include <rack.hpp>

using namespace rack;

extern Plugin* pluginInstance;
extern Model* modelBridge;

// tastiera.cpp: il driver MIDI della tastiera virtuale, e le sue note.
void tastieraInit();
void tastieraNota(int nota, int velocita, int canale);
void tastieraMessaggio(const std::vector<uint8_t>& byte);
json_t* tastieraInoltro(json_t* driverJ, json_t* dispositivoJ);
void tastieraChiudi();

// ponte.cpp
void ponteInit();
// Il modulo Bridge si annuncia quando nasce e quando muore: il ponte prende da lui il contesto
// di Rack, che vale solo nel filo che lo ha impostato e che i plugin, inizializzati prima
// del contesto, non possono prendere da soli.
void ponteRegistra();
void ponteRevoca();
// Chiamata dal modulo Bridge a ogni campione, nel filo dell'audio: misura le uscite del modulo
// osservato, per il comando letture.
void ponteCampiona(float frequenzaCampionamento);
