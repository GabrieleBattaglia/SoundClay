// La tastiera virtuale di SoundClay: un driver MIDI di Rack, "SoundClay", con un solo dispositivo
// d'ingresso, "SoundClay keyboard". Il ponte gli passa le note col comando nota, e i moduli MIDI che
// lo scelgono, come MIDI-CV, le ricevono come da una tastiera vera. Rack senza finestra non ha la
// tastiera del computer, che vive negli eventi della finestra: questo driver la sostituisce.
// Dal ponte 2.9.0 SoundClay keyboard raccoglie anche una tastiera MIDI vera: l'inoltro è una porta
// d'ingresso del ponte, aperta sul dispositivo scelto, che passa ogni messaggio al dispositivo
// SoundClay keyboard. Così i moduli ascoltano sempre lui, e suonano le due tastiere insieme.
// Dal ponte 2.16.0 SoundClay keyboard sa anche ascoltare: il primo CC e la prima nota che le
// passano, per imparare una mappatura di MIDI-Map o una cella di MIDI-CC.
// Dal ponte 2.23.0, issue 20, i dispositivi sono due. Accanto a SoundClay keyboard, che si suona, c'è
// SoundClay controller, per i mappatori e le celle: raccoglie i messaggi di tutti gli apparecchi MIDI
// collegati, senza sceglierne uno, più quelli della tastiera virtuale. Sono separati perché i cursori e i
// tasti di molti controller mandano gli stessi CC della rotella di modulazione e del pedale: insieme,
// muovendo un cursore cambierebbe anche il suono che si sta suonando.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5 e 5.6, modalità auto).
// CM_Register_Notification c'è da Windows 8, e gli header di Rack chiedono Windows 7.
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#include <atomic>
#include <chrono>
#include <map>
#include <mutex>
#include <set>
#include <thread>
#include "plugin.hpp"
// Dopo gli header di Rack, che definiscono da sé parole come ERROR.
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <mmsystem.h>
#include <initguid.h>
#include <cfgmgr32.h>
#undef ERROR
#undef near
#undef far


namespace {

// Un numero lontano da quelli di Rack: le API di RtMidi contano da 0, la tastiera è -11, il
// gamepad -10, il Loopback -12.
const int ID_DRIVER = 5371;
// La tastiera del computer di Rack vive negli eventi della finestra, che senza finestra non c'è.
const int ID_TASTIERA_COMPUTER = -11;
// Il Loopback riporta dentro Rack quello che i suoi moduli mandano fuori: fra gli apparecchi non conta.
const int ID_LOOPBACK = -12;
// RtMidi con le funzioni MIDI di Windows, dove il numero di un apparecchio è quello di midiInOpen.
const int ID_WINDOWS_MIDI = 4;
const int DISPOSITIVO_TASTIERA = 0;
const int DISPOSITIVO_CONTROLLER = 1;


struct Dispositivo : midi::InputDevice {
	std::string getName() override {
		return "SoundClay keyboard";
	}
};


struct DispositivoController : midi::InputDevice {
	std::string getName() override {
		return "SoundClay controller";
	}
};


struct DriverTastiera : midi::Driver {
	Dispositivo dispositivo;
	DispositivoController controller;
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

	// Un messaggio a SoundClay keyboard, a SoundClay controller o a tutti e due.
	void consegna(const midi::Message& messaggio, bool allaTastiera, bool alController) {
		std::lock_guard<std::recursive_mutex> chiuso(iscritti);
		if (inAscolto && messaggio.bytes.size() >= 3) {
			uint8_t stato = messaggio.getStatus();
			if (stato == 0xb && ccSentito < 0)
				ccSentito = messaggio.getNote();
			else if (stato == 0x9 && messaggio.getValue() > 0 && notaSentita < 0)
				notaSentita = messaggio.getNote();
		}
		if (allaTastiera)
			dispositivo.onMessage(messaggio);
		if (alController)
			controller.onMessage(messaggio);
	}
	midi::InputDevice* quale(int id) {
		if (id == DISPOSITIVO_TASTIERA)
			return &dispositivo;
		return id == DISPOSITIVO_CONTROLLER ? (midi::InputDevice*) &controller : NULL;
	}
	// Gli apparecchi si tengono aperti solo quando servono: un modulo ascolta SoundClay controller, o si sta
	// imparando. Windows ne dà uno a un programma per volta, e altrimenti si lasciano agli altri.
	bool serveIlController() {
		std::lock_guard<std::recursive_mutex> chiuso(iscritti);
		return inAscolto || !controller.subscribed.empty();
	}
	std::string getName() override {
		return "SoundClay";
	}
	std::vector<int> getInputDeviceIds() override {
		return {DISPOSITIVO_TASTIERA, DISPOSITIVO_CONTROLLER};
	}
	int getDefaultInputDeviceId() override {
		return DISPOSITIVO_TASTIERA;
	}
	std::string getInputDeviceName(int id) override {
		midi::InputDevice* d = quale(id);
		return d ? d->getName() : "";
	}
	midi::InputDevice* subscribeInput(int id, midi::Input* input) override {
		midi::InputDevice* d = quale(id);
		if (!d)
			return NULL;
		std::lock_guard<std::recursive_mutex> chiuso(iscritti);
		d->subscribe(input);
		return d;
	}
	void unsubscribeInput(int id, midi::Input* input) override {
		midi::InputDevice* d = quale(id);
		if (!d)
			return;
		std::lock_guard<std::recursive_mutex> chiuso(iscritti);
		d->unsubscribe(input);
	}
};


// Il driver SoundClay: nelle porte di Rack driver è già un membro, e qui serve un nome suo.
DriverTastiera* nostro = NULL;


int64_t adessoMs() {
	return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}


// Una porta su un apparecchio vero. Quella della tastiera scelta passa i messaggi a SoundClay keyboard e a
// SoundClay controller, in qualunque filo la chiami il suo driver; quelle degli altri apparecchi solo a
// SoundClay controller. Il canale resta quello dell'apparecchio.
struct Porta : midi::Input {
	bool allaTastiera = false;
	// Quando è passato l'ultimo messaggio, e l'ultimo che dice qualcosa: molte tastiere mandano di continuo
	// Active Sensing, e i sequencer il clock.
	std::atomic<int64_t> ultimo{0}, ultimoSuonato{0};
	// Le note e il pedale tenuti, per canale: se la porta si chiude, il loro rilascio non arriverebbe più.
	bool accese[16][128] = {};
	bool pedale[16] = {};
	void onMessage(const midi::Message& message) override {
		ultimo = adessoMs();
		if (message.getStatus() != 0xf)
			ultimoSuonato = ultimo.load();
		if (message.bytes.size() >= 3) {
			int canale = message.getChannel() & 15, dato = message.getNote() & 127;
			if (message.getStatus() == 0x9)
				accese[canale][dato] = message.getValue() > 0;
			else if (message.getStatus() == 0x8)
				accese[canale][dato] = false;
			else if (message.getStatus() == 0xb && dato == 64)
				pedale[canale] = message.getValue() >= 64;
		}
		if (nostro)
			nostro->consegna(message, allaTastiera, true);
	}
	// Rack, togliendo una porta da un dispositivo, cambia l'insieme che il filo del driver sta scorrendo per
	// consegnare, senza un lucchetto: se in quel momento passa un messaggio può cadere. Si chiude quindi nel
	// primo silenzio, aspettando poco: chi gira una manopola non si ferma apposta.
	void chiudi() {
		if (getDeviceId() < 0)
			return;
		int64_t limite = adessoMs() + 400;
		while (adessoMs() - ultimo.load() < 30 && adessoMs() < limite)
			std::this_thread::sleep_for(std::chrono::milliseconds(3));
		setDeviceId(-1);
	}
	bool tieneQualcosa() const {
		for (int c = 0; c < 16; c++) {
			if (pedale[c])
				return true;
			for (int n = 0; n < 128; n++) {
				if (accese[c][n])
					return true;
			}
		}
		return false;
	}
	// Chiude la porta e rilascia quello che era tenuto.
	void lascia() {
		chiudi();
		for (int c = 0; c < 16; c++) {
			for (int n = 0; n < 128; n++) {
				if (accese[c][n])
					manda(0x8, c, n, 64);
				accese[c][n] = false;
			}
			if (pedale[c])
				manda(0xb, c, 64, 0);
			pedale[c] = false;
		}
	}
	void manda(uint8_t stato, int canale, int nota, int valore) {
		midi::Message m;
		m.setStatus(stato);
		m.setChannel((uint8_t) canale);
		m.setNote((uint8_t) nota);
		m.setValue((uint8_t) valore);
		if (nostro)
			nostro->consegna(m, allaTastiera, true);
	}
};


// La porta sulla tastiera scelta con Ctrl+Shift+K, o senza dispositivo.
Porta* inoltro = NULL;
// Il driver e il nome della tastiera scelta, con in fondo il numero di porta: scollegata e ricollegata, o
// liberata da un altro programma, si ritrova per nome. Il nome è vuoto se non ce n'è una.
int driverTastiera = -1;
std::string nomeTastiera;


// Windows scrive in fondo al nome il numero della porta, "microKEY2 Air 0", che cambia se cambiano gli
// apparecchi collegati: per riconoscerne uno conta il nome senza.
std::string senzaNumero(const std::string& nome) {
	size_t fine = nome.find_last_not_of("0123456789");
	if (fine == std::string::npos || fine + 1 == nome.size() || nome[fine] != ' ')
		return nome;
	return nome.substr(0, fine);
}


// Un apparecchio MIDI d'ingresso che si vede adesso.
struct Apparecchio {
	int driver;
	std::string nomeDriver;
	int dispositivo;
	std::string nome;
	bool operator==(const Apparecchio& altro) const {
		return driver == altro.driver && dispositivo == altro.dispositivo && nome == altro.nome;
	}
};


// Gli apparecchi visti l'ultima volta e, allo stesso posto, la porta aperta su ognuno, o NULL. Li tocca
// solo chi esegue i comandi, uno alla volta. Aprendo e chiudendo una porta non si tiene mai il lucchetto
// degli iscritti: il driver può aspettare la fine di una consegna, che lo vuole.
std::vector<Apparecchio> apparecchi;
std::vector<Porta*> raccolte;
// Le porte chiuse, da riusare: distruggendone una Rack la rimette sul driver di partenza.
std::vector<Porta*> riposo;


std::vector<Apparecchio> cercaGliApparecchi(bool ancheIlLoopback) {
	std::vector<Apparecchio> trovati;
	for (int id : midi::getDriverIds()) {
		if (id == ID_DRIVER || id == ID_TASTIERA_COMPUTER || (id == ID_LOOPBACK && !ancheIlLoopback))
			continue;
		midi::Driver* driver = midi::getDriver(id);
		if (!driver)
			continue;
		try {
			for (int i : driver->getInputDeviceIds()) {
				// Uno che si stacca proprio adesso non ha più il nome: al prossimo giro non c'è più.
				std::string nome = driver->getInputDeviceName(i);
				if (!senzaNumero(nome).empty())
					trovati.push_back({id, driver->getName(), i, nome});
			}
		}
		catch (std::exception& e) {
			WARN("SoundClay: il driver MIDI %s non elenca gli apparecchi: %s", driver->getName().c_str(), e.what());
		}
	}
	return trovati;
}


void chiudiLaRaccolta(size_t i) {
	if (!raccolte[i])
		return;
	raccolte[i]->lascia();
	riposo.push_back(raccolte[i]);
	raccolte[i] = NULL;
}


// Vero se Windows dà l'apparecchio con quel numero: allora non lo tiene nessuno, nemmeno Rack.
bool windowsLoDa(int numero) {
	HMIDIIN prova = NULL;
	if (midiInOpen(&prova, (UINT) numero, 0, 0, CALLBACK_NULL) != MMSYSERR_NOERROR)
		return false;
	midiInClose(prova);
	return true;
}


// Le porte dei moduli che ascoltano da sé un apparecchio di Windows, scelto nel loro Fronte o in un preset.
std::vector<midi::Input*> moduliInAscolto() {
	std::vector<midi::Input*> porte;
	for (midi::Input* p : ingressiMidiDeiModuli()) {
		if (p->getDriverId() == ID_WINDOWS_MIDI)
			porte.push_back(p);
	}
	return porte;
}


std::vector<midi::Input*> moduliSu(int numero) {
	std::vector<midi::Input*> porte;
	for (midi::Input* p : moduliInAscolto()) {
		if (p->getDeviceId() == numero)
			porte.push_back(p);
	}
	return porte;
}


// Fra gli apparecchi che un modulo ascolta da sé: quelli che Rack tiene davvero, e quelli che Windows gli ha
// negato, perché li ha un altro programma. Valgono finché non cambia l'elenco o il modulo.
std::set<int> tenutiDaRack, negati;


bool colNomeGiusto(Porta* porta, const Apparecchio& a) {
	porta->setDriverId(a.driver);
	porta->setDeviceId(a.dispositivo);
	if (porta->getDeviceId() == a.dispositivo && porta->inputDevice && porta->inputDevice->getName() == a.nome)
		return true;
	porta->setDeviceId(-1);
	return false;
}


// Apre la porta sull'apparecchio, e dice se si è aperto davvero. RtMidi, dentro Rack, se Windows rifiuta un
// apparecchio perché lo tiene un altro programma non lo dice: la porta sembra aperta e resta sorda. Prima lo
// si chiede quindi a Windows. Se un modulo ascolta lo stesso apparecchio da sé, il dispositivo di Rack è uno
// solo, e può essere sordo anche lui: si staccano i moduli, così Rack lo butta, lo si richiede a Windows, e i
// moduli tornano al loro posto. Il nome si confronta perché sotto quel numero potrebbe essercene un altro.
bool apriDavvero(Porta* porta, const Apparecchio& a) {
	if (a.driver != ID_WINDOWS_MIDI)
		return colNomeGiusto(porta, a);
	bool libero = windowsLoDa(a.dispositivo);
	std::vector<midi::Input*> moduli = moduliSu(a.dispositivo);
	if (moduli.empty()) {
		if (!colNomeGiusto(porta, a))
			return false;
		// Occupato: va bene solo se lo tiene già Rack, per un modulo che il ponte non sa trovare.
		if (libero || porta->inputDevice->subscribed.size() > 1)
			return true;
		porta->setDeviceId(-1);
		return false;
	}
	if (!libero && tenutiDaRack.count(a.dispositivo))
		return colNomeGiusto(porta, a);
	if (!libero && negati.count(a.dispositivo))
		return false;
	for (midi::Input* m : moduli)
		m->setDeviceId(-1);
	libero = windowsLoDa(a.dispositivo);
	(libero ? tenutiDaRack : negati).insert(a.dispositivo);
	(libero ? negati : tenutiDaRack).erase(a.dispositivo);
	bool aperta = libero && colNomeGiusto(porta, a);
	for (midi::Input* m : moduli)
		m->setDeviceId(a.dispositivo);
	return aperta;
}


bool apriLaRaccolta(size_t i) {
	Porta* porta;
	if (riposo.empty())
		porta = new Porta;
	else {
		porta = riposo.back();
		riposo.pop_back();
	}
	if (apriDavvero(porta, apparecchi[i])) {
		raccolte[i] = porta;
		return true;
	}
	riposo.push_back(porta);
	return false;
}


// Windows avvisa quando un apparecchio audio o MIDI si attacca o si stacca. Serve per quelli che vanno e
// tornano fra una ricerca e l'altra: l'elenco è lo stesso, ma le porte aperte prima non ricevono più niente.
DEFINE_GUID(CATEGORIA_AUDIO, 0x6994AD04, 0x93EF, 0x11D0, 0xA3, 0xCC, 0x00, 0xA0, 0xC9, 0x22, 0x31, 0x96);
std::atomic<bool> qualcunoSiEMosso{false};
HCMNOTIFICATION avviso = NULL;


DWORD CALLBACK siEMosso(HCMNOTIFICATION, PVOID, CM_NOTIFY_ACTION azione, PCM_NOTIFY_EVENT_DATA, DWORD) {
	if (azione == CM_NOTIFY_ACTION_DEVICEINTERFACEARRIVAL || azione == CM_NOTIFY_ACTION_DEVICEINTERFACEREMOVAL)
		qualcunoSiEMosso = true;
	return ERROR_SUCCESS;
}


bool avvisiChiesti = false;


void ascoltaGliAvvisi() {
	if (avvisiChiesti)
		return;
	avvisiChiesti = true;
	CM_NOTIFY_FILTER filtro = {};
	filtro.cbSize = sizeof(filtro);
	filtro.FilterType = CM_NOTIFY_FILTER_TYPE_DEVICEINTERFACE;
	filtro.u.DeviceInterface.ClassGuid = CATEGORIA_AUDIO;
	if (CM_Register_Notification(&filtro, NULL, siEMosso, &avviso) != CR_SUCCESS)
		WARN("SoundClay: Windows non avvisa quando un apparecchio MIDI si stacca e si riattacca");
}


// I moduli che ascoltavano da sé un apparecchio staccato, col suo nome: quando torna ci si riagganciano.
std::map<midi::Input*, std::string> orfani;


// Dov'è adesso, fra gli apparecchi, quello che una porta aveva aperto con quel nome e quel numero: il numero, o
// -1 se non c'è più. Con due uguali è quello che Windows non dà, se è uno solo, perché lo tiene la porta.
int doveSta(const std::string& nome, int numero, int driver) {
	std::vector<const Apparecchio*> uguali;
	for (const Apparecchio& a : apparecchi) {
		if (a.driver == driver && senzaNumero(a.nome) == senzaNumero(nome))
			uguali.push_back(&a);
	}
	if (uguali.empty())
		return -1;
	if (uguali.size() > 1 && driver == ID_WINDOWS_MIDI) {
		std::vector<const Apparecchio*> tenuti;
		for (const Apparecchio* a : uguali) {
			if (!windowsLoDa(a->dispositivo))
				tenuti.push_back(a);
		}
		if (tenuti.size() == 1)
			return tenuti[0]->dispositivo;
	}
	for (const Apparecchio* a : uguali) {
		if (a->dispositivo == numero)
			return numero;
	}
	return uguali[0]->dispositivo;
}


bool ceNeDueUguali(const std::vector<Apparecchio>& elenco, const std::string& nome, int driver) {
	int quanti = 0;
	for (const Apparecchio& a : elenco)
		quanti += a.driver == driver && senzaNumero(a.nome) == senzaNumero(nome);
	return quanti > 1;
}


std::string nomeIntero(int driver, int numero) {
	for (const Apparecchio& a : apparecchi) {
		if (a.driver == driver && a.dispositivo == numero)
			return a.nome;
	}
	return "";
}


// Cerca gli apparecchi e, se qualcosa si è mosso, rimette a posto le porte. Rack tiene i dispositivi aperti per
// numero, ma i numeri di Windows scalano quando uno si attacca o si stacca, e uno andato e tornato lascia una
// porta che non riceve più niente. Ogni porta aperta, del ponte o di un modulo, si guarda per nome: se il suo
// apparecchio sta ancora allo stesso numero e Windows non lo dà a nessun altro è viva, e non la si tocca. Le
// altre si staccano tutte insieme, così Rack butta i dispositivi vecchi, e poi tornano ognuna al suo posto. Le
// porte del ponte su cui non si tiene nessuna nota si riaprono comunque: Windows non dice se a tenere un
// apparecchio andato e tornato siamo noi o un programma che se l'è preso intanto, e a chi suona non toglie niente.
// ancheIlLoopback, per le prove, vale finché non si dice il contrario.
void cercaERiordina(bool ancheIlLoopback) {
	ascoltaGliAvvisi();
	bool mosso = qualcunoSiEMosso.exchange(false);
	std::vector<Apparecchio> prima = apparecchi, adesso = cercaGliApparecchi(ancheIlLoopback);
	std::vector<midi::Input*> moduli = moduliInAscolto();
	if (mosso || !(adesso == prima)) {
		apparecchi = adesso;
		tenutiDaRack.clear();
		negati.clear();
		auto viva = [&](midi::Input* porta, int nuovo) {
			int driver = porta->getDriverId(), numero = porta->getDeviceId();
			if (nuovo != numero)
				return false;
			if (driver != ID_WINDOWS_MIDI)
				return true;
			std::string nome = porta->inputDevice ? porta->inputDevice->getName() : "";
			return !ceNeDueUguali(prima, nome, driver) && !ceNeDueUguali(apparecchi, nome, driver) && !windowsLoDa(numero);
		};
		auto nuovoNumero = [&](midi::Input* porta) {
			return doveSta(porta->inputDevice ? porta->inputDevice->getName() : "", porta->getDeviceId(), porta->getDriverId());
		};
		// Prima si decide per tutte, con le porte ancora aperte; poi si stacca.
		std::vector<Porta*> tenute(apparecchi.size(), NULL);
		std::vector<size_t> daChiudere;
		for (size_t i = 0; i < raccolte.size(); i++) {
			if (!raccolte[i])
				continue;
			int nuovo = nuovoNumero(raccolte[i]);
			bool resta = viva(raccolte[i], nuovo) && (raccolte[i]->tieneQualcosa() || raccolte[i]->getDriverId() != ID_WINDOWS_MIDI);
			for (size_t j = 0; j < apparecchi.size() && resta; j++) {
				if (apparecchi[j].driver == raccolte[i]->getDriverId() && apparecchi[j].dispositivo == nuovo)
					tenute[j] = raccolte[i];
			}
			if (!resta)
				daChiudere.push_back(i);
		}
		bool lasciaLaTastiera = false;
		if (inoltro && inoltro->getDeviceId() >= 0) {
			int nuovo = nuovoNumero(inoltro);
			lasciaLaTastiera = !viva(inoltro, nuovo) || (!inoltro->tieneQualcosa() && inoltro->getDriverId() == ID_WINDOWS_MIDI);
			if (nuovo >= 0)
				nomeTastiera = nomeIntero(inoltro->getDriverId(), nuovo);
		}
		std::vector<std::pair<midi::Input*, int>> daRimettere;
		for (midi::Input* m : moduli) {
			if (m->getDeviceId() < 0 || !m->inputDevice)
				continue;
			int nuovo = nuovoNumero(m);
			if (viva(m, nuovo))
				continue;
			daRimettere.push_back({m, nuovo});
			if (nuovo < 0)
				orfani[m] = m->inputDevice->getName();
		}
		for (size_t i : daChiudere)
			chiudiLaRaccolta(i);
		raccolte = tenute;
		if (lasciaLaTastiera)
			inoltro->lascia();
		for (auto& m : daRimettere)
			m.first->setDeviceId(-1);
		for (auto& m : daRimettere) {
			if (m.second >= 0)
				m.first->setDeviceId(m.second);
		}
	}
	// Gli orfani: chi intanto è stato tolto, o ha scelto altro, si dimentica; chi ritrova il suo ci torna.
	std::map<midi::Input*, std::string> restano;
	std::set<int> ascoltati;
	for (midi::Input* m : moduli) {
		auto orfano = orfani.find(m);
		if (orfano != orfani.end() && m->getDeviceId() < 0) {
			int numero = doveSta(orfano->second, -1, ID_WINDOWS_MIDI);
			if (numero >= 0)
				m->setDeviceId(numero);
			else
				restano.insert(*orfano);
		}
		ascoltati.insert(m->getDeviceId());
	}
	orfani = restano;
	for (std::set<int>* insieme : {&tenutiDaRack, &negati}) {
		for (auto i = insieme->begin(); i != insieme->end();)
			i = ascoltati.count(*i) ? std::next(i) : insieme->erase(i);
	}
}


bool conLoopback = false;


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
	nostro->consegna(m, true, true);
}


// Un messaggio MIDI qualunque, da uno a tre byte, come una tastiera vera: dal ponte 2.10.0 la
// tastiera virtuale manda così le rotelle, il pedale del sustain e gli altri controlli.
void tastieraMessaggio(const std::vector<uint8_t>& byte) {
	if (!nostro || byte.empty())
		return;
	midi::Message m;
	m.bytes = byte;
	nostro->consegna(m, true, true);
}


// La tastiera vera che SoundClay keyboard raccoglie: con driver e dispositivo la sceglie, con
// dispositivo -1 la lascia, senza nessuno dei due la descrive soltanto. Va chiamata col contesto
// di Rack impostato. Restituisce lo stato dell'inoltro e i dispositivi d'ingresso che si possono
// scegliere, di ogni driver tranne SoundClay e la tastiera del computer. Con ricorda, una che adesso è
// occupata si riprende da sola quando si libera.
json_t* tastieraInoltro(json_t* driverJ, json_t* dispositivoJ, bool ricorda) {
	if (json_is_integer(dispositivoJ)) {
		int dev = (int) json_integer_value(dispositivoJ);
		cercaERiordina(conLoopback);
		if (dev < 0) {
			nomeTastiera = "";
			if (inoltro)
				inoltro->lascia();
		}
		else {
			if (!json_is_integer(driverJ))
				throw Exception("manca il driver della tastiera");
			int d = (int) json_integer_value(driverJ);
			midi::Driver* driver = d == ID_DRIVER || d == ID_TASTIERA_COMPUTER ? NULL : midi::getDriver(d);
			if (!driver)
				throw Exception("driver MIDI non valido per la tastiera: " + std::to_string(d));
			std::string nome = driver->getInputDeviceName(dev);
			bool eGiaLei = inoltro && inoltro->getDriverId() == d && inoltro->getDeviceId() == dev;
			if (!eGiaLei) {
				// La raccolta di quell'apparecchio, se c'è, lo tiene già aperto: si chiude, e lo riapre la tastiera.
				for (size_t i = 0; i < apparecchi.size(); i++) {
					if (apparecchi[i].driver == d && apparecchi[i].dispositivo == dev)
						chiudiLaRaccolta(i);
				}
				// Prima si apre la nuova: se non si può, resta quella di prima, con le note che tiene.
				Porta* nuova = new Porta;
				nuova->allaTastiera = true;
				if (apriDavvero(nuova, {d, "", dev, nome})) {
					std::swap(inoltro, nuova);
					if (nuova) {
						nuova->lascia();
						nuova->allaTastiera = false;
						riposo.push_back(nuova);
					}
				}
				else {
					nuova->allaTastiera = false;
					riposo.push_back(nuova);
					if (ricorda) {
						// All'avvio: è occupata, e appena si libera la si riprende.
						if (inoltro)
							inoltro->lascia();
						else {
							inoltro = new Porta;
							inoltro->allaTastiera = true;
						}
						driverTastiera = d;
						nomeTastiera = nome;
					}
					throw Exception("la tastiera MIDI non si apre: forse la usa un altro programma");
				}
			}
			driverTastiera = d;
			nomeTastiera = nome;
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


// Dove sta adesso la tastiera scelta, fra gli apparecchi: apparecchi.size() se non c'è. Se è aperta, dov'è
// aperta; altrimenti per nome intero, poi per nome senza il numero, che cambia.
size_t postoDellaTastiera() {
	size_t nessuno = apparecchi.size(), perRadice = nessuno, perNome = nessuno;
	if (!inoltro || nomeTastiera.empty())
		return nessuno;
	for (size_t i = 0; i < apparecchi.size(); i++) {
		const Apparecchio& a = apparecchi[i];
		if (a.driver != driverTastiera || senzaNumero(a.nome) != senzaNumero(nomeTastiera))
			continue;
		if (inoltro->getDeviceId() == a.dispositivo)
			return i;
		if (a.nome == nomeTastiera && perNome == nessuno)
			perNome = i;
		if (perRadice == nessuno)
			perRadice = i;
	}
	return perNome != nessuno ? perNome : perRadice;
}


// Gli apparecchi collegati, per SoundClay controller: li cerca, apre quelli che servono e chiude gli altri.
// esclusi sono i nomi di quelli da lasciare ad altri programmi, senza il numero di porta. SoundClay la chiama
// ogni pochi secondi, così un apparecchio attaccato dopo, o liberato da un altro programma, si trova da solo.
// Va chiamata col contesto di Rack impostato. Restituisce {"servono": vero o falso, "apparecchi": [{"nome",
// "nome_driver", "stato"}]}, con stato aperto, tastiera, che è quella di SoundClay keyboard, escluso, occupato,
// se Windows non lo dà, o chiuso, se adesso non serve.
json_t* controllerAggiorna(json_t* esclusiJ, bool ancheIlLoopback) {
	std::set<std::string> esclusi;
	size_t posto;
	json_t* nomeJ;
	json_array_foreach(esclusiJ, posto, nomeJ) {
		if (json_is_string(nomeJ))
			esclusi.insert(json_string_value(nomeJ));
	}
	conLoopback = ancheIlLoopback;
	cercaERiordina(ancheIlLoopback);
	size_t dellaTastiera = postoDellaTastiera();
	if (dellaTastiera < apparecchi.size()) {
		chiudiLaRaccolta(dellaTastiera);
		if (inoltro->getDeviceId() < 0 && apriDavvero(inoltro, apparecchi[dellaTastiera]))
			nomeTastiera = apparecchi[dellaTastiera].nome;
	}
	bool servono = nostro && nostro->serveIlController();
	json_t* elenco = json_array();
	for (size_t i = 0; i < apparecchi.size(); i++) {
		const Apparecchio& a = apparecchi[i];
		const char* stato;
		if (i == dellaTastiera)
			stato = inoltro->getDeviceId() == a.dispositivo ? "tastiera" : "occupato";
		else if (esclusi.count(senzaNumero(a.nome))) {
			chiudiLaRaccolta(i);
			stato = "escluso";
		}
		else if (servono)
			stato = raccolte[i] || apriLaRaccolta(i) ? "aperto" : "occupato";
		else {
			// Appena imparato un controllo la manopola gira ancora: si chiude quando si è fermata da un po'.
			if (raccolte[i] && adessoMs() - raccolte[i]->ultimoSuonato.load() > 3000)
				chiudiLaRaccolta(i);
			stato = "chiuso";
		}
		json_t* v = json_object();
		json_object_set_new(v, "nome", testoSano(a.nome.c_str()));
		json_object_set_new(v, "nome_driver", testoSano(a.nomeDriver.c_str()));
		json_object_set_new(v, "stato", json_string(stato));
		json_array_append_new(elenco, v);
	}
	json_t* r = json_object();
	json_object_set_new(r, "servono", json_boolean(servono));
	json_object_set_new(r, "apparecchi", elenco);
	return r;
}


// Alla chiusura, prima che Rack distrugga i driver MIDI: la tastiera vera si lascia, così il suo
// driver non chiama più l'inoltro. La porta resta, senza dispositivo: distruggendola, Rack la
// rimetterebbe sul driver di partenza.
void tastieraChiudi() {
	if (avviso)
		CM_Unregister_Notification(avviso);
	avviso = NULL;
	avvisiChiesti = false;
	if (inoltro)
		inoltro->chiudi();
	for (size_t i = 0; i < raccolte.size(); i++)
		chiudiLaRaccolta(i);
}
