// Il canale TCP del ponte e i lucchetti, scritti con le API di Windows.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
// Stanno in un file a parte perché gli header di Windows definiscono macro (min, max,
// Rectangle, Polygon) che litigano con quelli di Rack: questo header non ne include nessuno.
#pragma once
#include <string>

// Riceve una riga di richiesta, senza il ritorno a capo, e restituisce la riga di risposta.
typedef std::string (*Esecutore)(const std::string& riga);
// Scrive un messaggio nel registro di Rack.
typedef void (*Registro)(const std::string& messaggio);

// Apre il canale su 127.0.0.1:porta in un filo suo. Restituisce false se il filo non parte;
// gli errori di rete successivi finiscono nel registro. Ogni cliente manda per prima riga la
// chiave, e chi la sbaglia trova il canale chiuso.
bool reteAvvia(int porta, const std::string& chiave, Esecutore esegui, Registro registra);

// Un lucchetto rientrante: lo stesso filo può prenderlo più volte.
void* lucchettoCrea();
void lucchettoPrendi(void* lucchetto);
void lucchettoLascia(void* lucchetto);
