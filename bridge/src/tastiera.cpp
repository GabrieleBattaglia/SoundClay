// La tastiera virtuale di SoundClay: un driver MIDI di Rack, "SoundClay", con un solo dispositivo
// d'ingresso, "SoundClay keyboard". Il ponte gli passa le note col comando nota, e i moduli MIDI che
// lo scelgono, come MIDI-CV, le ricevono come da una tastiera vera. Rack senza finestra non ha la
// tastiera del computer, che vive negli eventi della finestra: questo driver la sostituisce.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
#include "plugin.hpp"


namespace {

// Un numero lontano da quelli di Rack: le API di RtMidi contano da 0, la tastiera è -11, il
// gamepad -12, il Loopback -13.
const int ID_DRIVER = 5371;


struct Dispositivo : midi::InputDevice {
	std::string getName() override {
		return "SoundClay keyboard";
	}
};


struct DriverTastiera : midi::Driver {
	Dispositivo dispositivo;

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
		dispositivo.subscribe(input);
		return &dispositivo;
	}
	void unsubscribeInput(int id, midi::Input* input) override {
		if (id == 0)
			dispositivo.unsubscribe(input);
	}
};


DriverTastiera* driver = NULL;

} // namespace


void tastieraInit() {
	driver = new DriverTastiera;
	// Rack prende il puntatore e lo cancella alla chiusura.
	midi::addDriver(ID_DRIVER, driver);
}


// Una nota: velocita 0 la spegne. canale da 0 a 15. Il messaggio non ha frame, -1: i moduli lo
// prendono al prossimo campione.
void tastieraNota(int nota, int velocita, int canale) {
	if (!driver)
		return;
	midi::Message m;
	m.setStatus(velocita > 0 ? 0x9 : 0x8);
	m.setChannel((uint8_t) canale);
	m.setNote((uint8_t) nota);
	m.setValue((uint8_t) (velocita > 0 ? velocita : 64));
	driver->dispositivo.onMessage(m);
}
