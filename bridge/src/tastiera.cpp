// La tastiera virtuale di SoundClay: un driver MIDI di Rack, "SoundClay", con un solo dispositivo
// d'ingresso, "SoundClay keyboard". Il ponte gli passa le note col comando nota, e i moduli MIDI che
// lo scelgono, come MIDI-CV, le ricevono come da una tastiera vera. Rack senza finestra non ha la
// tastiera del computer, che vive negli eventi della finestra: questo driver la sostituisce.
// Dal ponte 2.9.0 SoundClay keyboard raccoglie anche una tastiera MIDI vera: l'inoltro è una porta
// d'ingresso del ponte, aperta sul dispositivo scelto, che passa ogni messaggio al dispositivo
// SoundClay keyboard. Così i moduli ascoltano sempre lui, e suonano le due tastiere insieme.
// Dal ponte 2.16.0 SoundClay keyboard sa anche ascoltare: il primo CC e la prima nota che le
// passano, per imparare una mappatura di MIDI-Map o una cella di MIDI-CC.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
#include <mutex>
#include "plugin.hpp"


namespace {

// Un numero lontano da quelli di Rack: le API di RtMidi contano da 0, la tastiera è -11, il
// gamepad -12, il Loopback -13.
const int ID_DRIVER = 5371;
// La tastiera del computer di Rack vive negli eventi della finestra, che senza finestra non c'è.
const int ID_TASTIERA_COMPUTER = -11;


struct Dispositivo : midi::InputDevice {
	std::string getName() override {
		return "SoundClay keyboard";
	}
};


struct DriverTastiera : midi::Driver {
	Dispositivo dispositivo;
	// Gli iscritti di SoundClay keyboard li cambia un modulo MIDI che la sceglie o la lascia, dal
	// filo di rete o da quello di Rack, e li scorre chi consegna un messaggio: la tastiera
	// virtuale dal filo di rete, la tastiera vera dal filo del suo driver. Rack non li protegge:
	// lo fa questo lucchetto, che chi consegna e chi cambia prendono uno alla volta.
	std::recursive_mutex iscritti;
	// Dal ponte 2.16.0 l'ascolto, per imparare una mappatura o una cella: da quando SoundClay lo
	// accende, il primo CC e la prima nota suonata che passano di qui. -1 se non ne è passato
	// nessuno. Stanno sotto lo stesso lucchetto degli iscritti.
	bool inAscolto = false;
	int ccSentito = -1;
	int notaSentita = -1;

	void consegna(const midi::Message& messaggio) {
		std::lock_guard<std::recursive_mutex> chiuso(iscritti);
		if (inAscolto && messaggio.bytes.size() >= 3) {
			uint8_t stato = messaggio.getStatus();
			if (stato == 0xb && ccSentito < 0)
				ccSentito = messaggio.getNote();
			else if (stato == 0x9 && messaggio.getValue() > 0 && notaSentita < 0)
				notaSentita = messaggio.getNote();
		}
		dispositivo.onMessage(messaggio);
	}
	std::string getName() override {
		return "SoundClay";
	}
	std::vector<int> getInputDeviceIds() override {
		return {0};
	}
	int getDefaultInputDeviceId() override {
		return 0;
	}
	std::string getInputDeviceName(int id) override {
		return id == 0 ? dispositivo.getName() : "";
	}
	midi::InputDevice* subscribeInput(int id, midi::Input* input) override {
		if (id != 0)
			return NULL;
		std::lock_guard<std::recursive_mutex> chiuso(iscritti);
		dispositivo.subscribe(input);
		return &dispositivo;
	}
	void unsubscribeInput(int id, midi::Input* input) override {
		if (id != 0)
			return;
		std::lock_guard<std::recursive_mutex> chiuso(iscritti);
		dispositivo.unsubscribe(input);
	}
};


// Il driver SoundClay: nelle porte di Rack driver è già un membro, e qui serve un nome suo.
DriverTastiera* nostro = NULL;


// L'inoltro: riceve dalla tastiera vera, in qualunque filo la chiami il suo driver, e passa a
// SoundClay keyboard. Il canale resta quello della tastiera.
struct Inoltro : midi::Input {
	void onMessage(const midi::Message& message) override {
		if (nostro)
			nostro->consegna(message);
	}
};


Inoltro* inoltro = NULL;


json_t* descriviInoltro() {
	json_t* r = json_object();
	int d = inoltro ? inoltro->getDriverId() : -1;
	int dev = inoltro ? inoltro->getDeviceId() : -1;
	midi::Driver* drv = dev >= 0 ? midi::getDriver(d) : NULL;
	json_object_set_new(r, "driver", json_integer(dev >= 0 ? d : -1));
	json_object_set_new(r, "nome_driver", testoSano(drv ? drv->getName().c_str() : ""));
	json_object_set_new(r, "dispositivo", json_integer(dev));
	std::string nomeDispositivo;
	try {
		if (dev >= 0)
			nomeDispositivo = inoltro->getDeviceName(dev);
	}
	catch (std::exception& e) {
		WARN("SoundClay: il driver MIDI della tastiera non dice il nome del dispositivo: %s", e.what());
	}
	json_object_set_new(r, "nome_dispositivo", testoSano(nomeDispositivo.c_str()));
	json_t* elenco = json_array();
	for (int id : midi::getDriverIds()) {
		if (id == ID_DRIVER || id == ID_TASTIERA_COMPUTER)
			continue;
		midi::Driver* candidato = midi::getDriver(id);
		if (!candidato)
			continue;
		try {
			for (int i : candidato->getInputDeviceIds()) {
				json_t* v = json_object();
				json_object_set_new(v, "driver", json_integer(id));
				json_object_set_new(v, "nome_driver", testoSano(candidato->getName().c_str()));
				json_object_set_new(v, "dispositivo", json_integer(i));
				json_object_set_new(v, "nome_dispositivo", testoSano(candidato->getInputDeviceName(i).c_str()));
				json_array_append_new(elenco, v);
			}
		}
		catch (std::exception& e) {
			WARN("SoundClay: il driver MIDI %s non elenca i dispositivi: %s", candidato->getName().c_str(), e.what());
		}
	}
	json_object_set_new(r, "dispositivi", elenco);
	return r;
}

} // namespace


void tastieraInit() {
	nostro = new DriverTastiera;
	// Rack prende il puntatore e lo cancella alla chiusura.
	midi::addDriver(ID_DRIVER, nostro);
}


// Una nota: velocita 0 la spegne. canale da 0 a 15. Il messaggio non ha frame, -1: i moduli lo
// prendono al prossimo campione.
void tastieraNota(int nota, int velocita, int canale) {
	if (!nostro)
		return;
	midi::Message m;
	m.setStatus(velocita > 0 ? 0x9 : 0x8);
	m.setChannel((uint8_t) canale);
	m.setNote((uint8_t) nota);
	m.setValue((uint8_t) (velocita > 0 ? velocita : 64));
	nostro->consegna(m);
}


// Un messaggio MIDI qualunque, da uno a tre byte, come una tastiera vera: dal ponte 2.10.0 la
// tastiera virtuale manda così le rotelle, il pedale del sustain e gli altri controlli.
void tastieraMessaggio(const std::vector<uint8_t>& byte) {
	if (!nostro || byte.empty())
		return;
	midi::Message m;
	m.bytes = byte;
	nostro->consegna(m);
}


// La tastiera vera che SoundClay keyboard raccoglie: con driver e dispositivo la sceglie, con
// dispositivo -1 la lascia, senza nessuno dei due la descrive soltanto. Va chiamata col contesto
// di Rack impostato. Restituisce lo stato dell'inoltro e i dispositivi d'ingresso che si possono
// scegliere, di ogni driver tranne SoundClay e la tastiera del computer.
json_t* tastieraInoltro(json_t* driverJ, json_t* dispositivoJ) {
	if (json_is_integer(dispositivoJ)) {
		int dev = (int) json_integer_value(dispositivoJ);
		if (dev < 0) {
			if (inoltro)
				inoltro->setDeviceId(-1);
		}
		else {
			if (!json_is_integer(driverJ))
				throw Exception("manca il driver della tastiera");
			int d = (int) json_integer_value(driverJ);
			if (d == ID_DRIVER || d == ID_TASTIERA_COMPUTER || !midi::getDriver(d))
				throw Exception("driver MIDI non valido per la tastiera: " + std::to_string(d));
			if (!inoltro)
				inoltro = new Inoltro;
			inoltro->setDriverId(d);
			inoltro->setDeviceId(dev);
			if (inoltro->getDeviceId() != dev)
				throw Exception("il dispositivo MIDI " + std::to_string(dev) + " non si apre");
		}
	}
	return descriviInoltro();
}


// L'ascolto dal ponte 2.16.0: acceso, dimentica quello che aveva sentito e aspetta il primo CC e
// la prima nota; spento, smette.
void tastieraAscolta(bool acceso) {
	if (!nostro)
		return;
	std::lock_guard<std::recursive_mutex> chiuso(nostro->iscritti);
	nostro->inAscolto = acceso;
	nostro->ccSentito = -1;
	nostro->notaSentita = -1;
}


// Quello che l'ascolto ha sentito: {"ascolto": vero o falso, "cc": numero o null, "nota": numero o null}.
json_t* tastieraAscoltato() {
	json_t* r = json_object();
	bool acceso = false;
	int cc = -1, nota = -1;
	if (nostro) {
		std::lock_guard<std::recursive_mutex> chiuso(nostro->iscritti);
		acceso = nostro->inAscolto;
		cc = nostro->ccSentito;
		nota = nostro->notaSentita;
	}
	json_object_set_new(r, "ascolto", json_boolean(acceso));
	json_object_set_new(r, "cc", cc >= 0 ? json_integer(cc) : json_null());
	json_object_set_new(r, "nota", nota >= 0 ? json_integer(nota) : json_null());
	return r;
}


// Alla chiusura, prima che Rack distrugga i driver MIDI: la tastiera vera si lascia, così il suo
// driver non chiama più l'inoltro. La porta resta, senza dispositivo: distruggendola, Rack la
// rimetterebbe sul driver di partenza.
void tastieraChiudi() {
	if (inoltro)
		inoltro->setDeviceId(-1);
}
