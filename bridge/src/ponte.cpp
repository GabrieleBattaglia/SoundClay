// Il ponte: esegue i comandi di SoundClay su Rack.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
// Protocollo: una richiesta per riga, un oggetto JSON con "cmd" e i suoi argomenti, e una
// risposta per riga, un oggetto JSON con "ok" vero o falso; se è falso c'è "errore". Se la
// richiesta porta "n", la risposta lo ripete, così chi chiama accoppia domande e risposte.
// Il canale si apre soltanto se Rack è stato lanciato con le variabili d'ambiente
// SOUNDCLAY_PORTA e SOUNDCLAY_CHIAVE, cioè da SoundClay: un Rack aperto a mano non ascolta
// niente. La chiave è un testo casuale, nuovo a ogni avvio, che il cliente manda per prima riga:
// ferma gli altri programmi della macchina che provassero la porta.
// Tutti i comandi passano per un solo lucchetto. Senza finestra il filo principale di Rack
// resta fermo in attesa dello stdin, e scena e motore li tocca solo il ponte; il motore ha
// comunque i suoi lucchetti contro il filo dell'audio.
#include "plugin.hpp"
#include "rete.hpp"
#include "misure.hpp"
#include "led.hpp"
#include <tag.hpp>
#include <patch.hpp>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <atomic>
#include <chrono>
#include <cstring>
#include <iterator>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>


namespace {

void* lucchetto = NULL;
Context* contesto = NULL;
int istanze = 0;
bool avviato = false;


void registra(const std::string& messaggio) {
	INFO("%s", messaggio.c_str());
}


json_t* errore(const std::string& testo) {
	json_t* r = json_object();
	json_object_set_new(r, "ok", json_false());
	json_object_set_new(r, "errore", testoSano(testo.c_str()));
	return r;
}


json_t* riuscito() {
	json_t* r = json_object();
	json_object_set_new(r, "ok", json_true());
	return r;
}


struct Mancante {
	std::string testo;
	explicit Mancante(const std::string& t) : testo(t) {}
};


json_t* argomento(json_t* richiesta, const char* nome) {
	json_t* valore = json_object_get(richiesta, nome);
	if (!valore)
		throw Mancante(std::string("manca l'argomento ") + nome);
	return valore;
}


int64_t intero(json_t* richiesta, const char* nome) {
	json_t* valore = argomento(richiesta, nome);
	if (!json_is_integer(valore))
		throw Mancante(std::string("l'argomento ") + nome + " deve essere un intero");
	return json_integer_value(valore);
}


double numero(json_t* richiesta, const char* nome) {
	json_t* valore = argomento(richiesta, nome);
	if (!json_is_number(valore))
		throw Mancante(std::string("l'argomento ") + nome + " deve essere un numero");
	return json_number_value(valore);
}


std::string testo(json_t* richiesta, const char* nome) {
	json_t* valore = argomento(richiesta, nome);
	if (!json_is_string(valore))
		throw Mancante(std::string("l'argomento ") + nome + " deve essere un testo");
	return json_string_value(valore);
}


engine::Module* modulo(json_t* richiesta, const char* nome) {
	int64_t id = intero(richiesta, nome);
	engine::Module* m = APP->engine->getModule(id);
	if (!m)
		throw Mancante("nessun modulo con id " + std::to_string(id));
	return m;
}


bool eIlPonte(engine::Module* m) {
	return m && m->model == modelBridge;
}


// Dalla 2.24.0, issue 19: il filo dell'audio scrive soltanto, in un nastro ad anello, le tensioni delle prese
// del modulo osservato, ingressi e uscite, tutti i canali; le conta chi le chiede, nel filo della rete, con
// analizza di misure.hpp. Così una misura parla sempre dell'ultimo mezzo secondo, e mai di prima.
struct CanaleRegistrato {
	bool ingresso;
	int porta;
	int canale;
	bool operator==(const CanaleRegistrato& altro) const {
		return ingresso == altro.ingresso && porta == altro.porta && canale == altro.canale;
	}
};


struct Nastro {
	engine::Module* modulo = NULL;
	std::vector<CanaleRegistrato> canali;
	// Una riga per campione, coi canali di seguito.
	std::vector<float> campioni;
	size_t righe = 0;
	// Quante righe se ne leggono: meno di quelle che ci stanno, perché il filo dell'audio continua a scrivere.
	size_t finestra = 0;
	std::atomic<int64_t> scritte{0};
	std::atomic<float> frequenza{48000.f};
	// La frequenza per cui è stato fatto: se il motore la cambia, le righe non valgono più lo stesso tempo.
	double campionamento = 0.0;
};


// Il filo dell'audio non aspetta mai: se il ponte sta cambiando il nastro, quel campione si salta. Il modulo
// osservato si dimentica prima di toglierlo.
// Dalla 2.28.0, chiesto da Gabriele per F9: le luci di un modulo, a passi di cinque millesimi. Un LED si guarda per
// più tempo di un segnale, perché un lampeggio al secondo si riconosce solo se se ne vedono due.
struct NastroLuci {
	engine::Module* modulo = NULL;
	size_t larga = 0;
	std::vector<float> campioni;
	size_t righe = 0;
	size_t finestra = 0;
	// Ogni quanti campioni dell'audio si scrive una riga, e quanti ne mancano alla prossima. Dentro il suo passo ogni
	// riga si legge a un momento a caso: a momenti fissi una luce comandata da un suono sembrerebbe lampeggiare piano.
	int passo = 1;
	int manca = 0;
	int scarto = 0;
	uint32_t caso = 1;
	std::atomic<int64_t> scritte{0};
	double campionamento = 0.0;
	// Quante righe c'erano quando SoundClay ha cambiato l'ultima volta un parametro o un cavo: chi lampeggia si misura
	// da lì, o dopo aver cambiato il tempo si direbbe un ritmo che mescola prima e dopo.
	int64_t cambio = 0;
};


struct Osservatore {
	std::mutex mutex;
	std::shared_ptr<Nastro> nastro;
	std::shared_ptr<NastroLuci> luci;
};
Osservatore osservatore;
// La finestra di una misura, in secondi, e quanto nastro in più, perché chi legge non sia raggiunto.
const double FINESTRA = 0.5;
const double MARGINE = 0.25;
// Un nastro non passa i 32 MB: con tanti canali la finestra si accorcia.
const size_t CAMPIONI_AL_MASSIMO = 8000000;
// Le luci: quante righe al secondo, quanti secondi se ne guardano, e quanti bastano quando niente lampeggia piano.
const double RIGHE_AL_SECONDO = 200.0;
const double FINESTRA_LUCI = 4.2;
const double LUCI_BASTANO = 2.2;


// Dal ponte 2.18.0, voce 13 del piano preso da RackAccess: il carico del motore. Rack lo misura a
// finestre di un secondo, medio e di picco, come frazione del tempo che ha per ogni blocco; il
// ponte, dal filo dell'audio, si accorge di ogni finestra nuova e tiene i conti dall'avvio: il
// picco più alto e le finestre col picco sopra il 100%, quando l'audio gracchia. Due finestre
// di fila con media e picco identici, fino all'ultima cifra, non capitano.
struct Carico {
	int contatore = 0;
	double ultimaMedia = 0.0;
	double ultimoPicco = 0.0;
	std::atomic<double> piccoMassimo{0.0};
	std::atomic<int64_t> finestre{0};
	std::atomic<int64_t> sopra{0};
};
Carico carico;
// Ogni quanti campioni il filo dell'audio guarda il carico: a 48 kHz, quasi 200 volte al secondo.
const int OGNI_QUANTI_CAMPIONI = 256;


void misuraIlCarico() {
	if (++carico.contatore < OGNI_QUANTI_CAMPIONI)
		return;
	carico.contatore = 0;
	Context* c = contesto;
	if (!c || !c->engine)
		return;
	double media = c->engine->getMeterAverage();
	double picco = c->engine->getMeterMax();
	if (media == carico.ultimaMedia && picco == carico.ultimoPicco)
		return;
	carico.ultimaMedia = media;
	carico.ultimoPicco = picco;
	carico.finestre++;
	if (picco > carico.piccoMassimo.load())
		carico.piccoMassimo = picco;
	if (picco > 1.0)
		carico.sopra++;
}


engine::Module* osservato() {
	return osservatore.nastro ? osservatore.nastro->modulo : NULL;
}


// Un cavo del solo motore, da un'uscita che non ne ha all'ingresso nascosto del modulo Bridge: tanti moduli
// non calcolano un'uscita senza cavo, e per misurarla davvero bisogna attaccarcene uno. Dura il tempo della
// misura: qualunque altro comando che guardi o cambi la patch lo toglie prima di cominciare.
struct CavoDiProva {
	int64_t id = -1;
	engine::Module* modulo = NULL;
	int uscita = -1;
	bool sta(engine::Module* m, bool ingresso, int porta) const {
		return !ingresso && id >= 0 && modulo == m && uscita == porta;
	}
};
CavoDiProva cavoDiProva;


// I canali da registrare: tutti quelli delle prese collegate, e il primo delle uscite senza cavo. Dell'uscita col
// cavo di prova tutti e sedici: quando lo si attacca, il modulo non ha ancora detto quanti ne usa.
std::vector<CanaleRegistrato> canaliDelModulo(engine::Module* m) {
	std::vector<CanaleRegistrato> canali;
	for (size_t i = 0; i < m->inputs.size(); i++) {
		for (int c = 0; m->inputs[i].isConnected() && c < std::max(1, m->inputs[i].getChannels()); c++)
			canali.push_back({true, (int) i, c});
	}
	for (size_t i = 0; i < m->outputs.size(); i++) {
		int quanti = cavoDiProva.sta(m, false, (int) i) ? PORT_MAX_CHANNELS : std::max(1, m->outputs[i].getChannels());
		for (int c = 0; c < quanti; c++)
			canali.push_back({false, (int) i, c});
	}
	return canali;
}


// Registra il modulo, o niente con NULL. Se lo sta già facendo, e le prese sono le stesse, il nastro resta; se
// un cavo, un canale o la frequenza del motore sono cambiati, ne comincia uno nuovo.
void osserva(engine::Module* m) {
	std::shared_ptr<Nastro> nuovo;
	if (m) {
		std::vector<CanaleRegistrato> canali = canaliDelModulo(m);
		double frequenza = APP->engine->getSampleRate();
		if (osservato() == m && osservatore.nastro->canali == canali && osservatore.nastro->campionamento == frequenza)
			return;
		nuovo = std::make_shared<Nastro>();
		nuovo->modulo = m;
		nuovo->canali = canali;
		nuovo->frequenza = (float) frequenza;
		nuovo->campionamento = frequenza;
		size_t righe = (size_t) (frequenza * (FINESTRA + MARGINE)) + 1;
		if (!canali.empty())
			righe = std::min(righe, CAMPIONI_AL_MASSIMO / canali.size());
		nuovo->righe = righe;
		nuovo->finestra = (size_t) (righe * FINESTRA / (FINESTRA + MARGINE));
		nuovo->campioni.assign(righe * canali.size(), 0.f);
	}
	// Quello di prima se ne va da qui, fuori dal lucchetto, e mai nel filo dell'audio.
	{
		std::lock_guard<std::mutex> chiuso(osservatore.mutex);
		osservatore.nastro.swap(nuovo);
	}
}


// Come osserva, per le luci: sono due nastri, perché F8 guarda le prese di un modulo senza disturbare i LED.
void osservaLuci(engine::Module* m) {
	std::shared_ptr<NastroLuci> nuovo;
	if (m && !m->lights.empty()) {
		double frequenza = APP->engine->getSampleRate();
		const std::shared_ptr<NastroLuci>& ora = osservatore.luci;
		if (ora && ora->modulo == m && ora->campionamento == frequenza && ora->larga == m->lights.size())
			return;
		nuovo = std::make_shared<NastroLuci>();
		nuovo->modulo = m;
		nuovo->larga = m->lights.size();
		nuovo->campionamento = frequenza;
		nuovo->passo = std::max(1, (int) std::lround(frequenza / RIGHE_AL_SECONDO));
		double alSecondo = frequenza / nuovo->passo;
		nuovo->finestra = (size_t) (alSecondo * FINESTRA_LUCI);
		nuovo->righe = nuovo->finestra + (size_t) alSecondo;
		nuovo->campioni.assign(nuovo->righe * nuovo->larga, 0.f);
	}
	else if (!osservatore.luci)
		return;
	{
		std::lock_guard<std::mutex> chiuso(osservatore.mutex);
		osservatore.luci.swap(nuovo);
	}
}


void staccaIlCavoDiProva() {
	if (cavoDiProva.id < 0)
		return;
	engine::Cable* cavo = APP->engine->getCable(cavoDiProva.id);
	cavoDiProva = CavoDiProva();
	if (cavo) {
		APP->engine->removeCable(cavo);
		delete cavo;
	}
}


bool attaccaIlCavoDiProva(engine::Module* m, int uscita) {
	engine::Module* ponte = NULL;
	for (int64_t id : APP->engine->getModuleIds()) {
		engine::Module* altro = APP->engine->getModule(id);
		if (eIlPonte(altro))
			ponte = altro;
	}
	if (!ponte || ponte->inputs.empty())
		return false;
	engine::Cable* cavo = new engine::Cable;
	cavo->outputModule = m;
	cavo->outputId = uscita;
	cavo->inputModule = ponte;
	cavo->inputId = 0;
	APP->engine->addCable(cavo);
	cavoDiProva.id = cavo->id;
	cavoDiProva.modulo = m;
	cavoDiProva.uscita = uscita;
	// Il modulo può essere già osservato, dal Fronte: quello che c'è nel nastro è di prima del cavo.
	osserva(NULL);
	return true;
}


// Dopo un comando che può cambiare quello che fanno i LED, un parametro o un cavo.
void segnaIlCambio(engine::Module* m) {
	std::shared_ptr<NastroLuci>& luci = osservatore.luci;
	if (luci && luci->modulo == m)
		luci->cambio = luci->scritte.load(std::memory_order_acquire);
}


// Un cavo attaccato o staccato cambia quello che si sente: la misura deve parlare solo di dopo, anche su una presa
// che un cavo ce l'aveva già.
json_t* dopoUnCavo(json_t* risposta) {
	if (osservatore.luci)
		segnaIlCambio(osservatore.luci->modulo);
	engine::Module* m = osservato();
	if (m) {
		osserva(NULL);
		osserva(m);
	}
	return risposta;
}


// Quanti secondi di un nastro bastano per una misura.
const double MISURA_BUONA = 0.3;


// Le prese del modulo, ognuna con le misure dei suoi canali. Senza tutte, solo quelle collegate. durata dice
// quanti secondi ne sono stati registrati: zero, e nessuna misura, se il nastro è appena cominciato. completa
// dice se bastano; un nastro accorciato, perché i canali sono tanti e la frequenza alta, basta quando è pieno.
json_t* descriviSegnali(engine::Module* m, bool tutte, double& durata, bool& completa) {
	json_t* prese = json_array();
	durata = 0.0;
	std::shared_ptr<Nastro> nastro = osservatore.nastro;
	if (!nastro || nastro->modulo != m || nastro->campionamento != APP->engine->getSampleRate())
		nastro = std::make_shared<Nastro>();
	// Un canale di adesso che nel nastro non c'è: si dicono gli altri, ma la misura non è completa.
	bool tutti = true;
	for (const CanaleRegistrato& canale : canaliDelModulo(m))
		tutti = tutti && std::find(nastro->canali.begin(), nastro->canali.end(), canale) != nastro->canali.end();
	double frequenza = nastro->frequenza;
	size_t larga = nastro->canali.size();
	int64_t scritte = nastro->scritte.load(std::memory_order_acquire);
	int64_t quante = std::min<int64_t>(scritte, nastro->finestra);
	// L'inizio del nastro si salta: staccato un cavo, per un campione la presa tiene ancora la somma di prima, e col
	// cavo di prova i primi centesimi sono di un modulo che ha appena cominciato a calcolare.
	double inizio = cavoDiProva.modulo == m ? 0.03 : 0.005;
	quante = std::max<int64_t>(0, std::min<int64_t>(quante, scritte - (int64_t) (frequenza * inizio)));
	durata = quante / frequenza;
	completa = tutti && (durata >= MISURA_BUONA || (quante > 0 && quante >= (int64_t) nastro->finestra));
	std::vector<float> canale(quante);
	auto presa = [&](bool ingresso, size_t indice, engine::Port& porta, engine::PortInfo* info) {
		bool diProva = cavoDiProva.sta(m, ingresso, (int) indice);
		bool collegata = porta.isConnected() && !diProva;
		if (!collegata && !tutte && !diProva)
			return;
		json_t* o = json_object();
		json_object_set_new(o, "tipo", json_string(ingresso ? "ingresso" : "uscita"));
		json_object_set_new(o, "indice", json_integer((json_int_t) indice));
		json_object_set_new(o, "nome", testoSano(info ? info->getName().c_str() : ""));
		json_object_set_new(o, "collegato", json_boolean(collegata));
		json_object_set_new(o, "attaccato", json_boolean(diProva));
		json_object_set_new(o, "canali", json_integer(porta.getChannels()));
		json_t* misure = json_array();
		for (size_t c = 0; c < larga && quante > 0; c++) {
			const CanaleRegistrato& quale = nastro->canali[c];
			if (quale.ingresso != ingresso || quale.porta != (int) indice || quale.canale >= std::max(1, porta.getChannels()))
				continue;
			for (int64_t i = 0; i < quante; i++)
				canale[i] = nastro->campioni[((scritte - quante + i) % nastro->righe) * larga + c];
			Analisi a = analizza(canale.data(), quante, frequenza);
			json_t* s = json_object();
			json_object_set_new(s, "adesso", a.valida ? reale(a.adesso) : json_null());
			json_object_set_new(s, "min", a.valida ? reale(a.minimo) : json_null());
			json_object_set_new(s, "max", a.valida ? reale(a.massimo) : json_null());
			json_object_set_new(s, "media", a.valida ? reale(a.media) : json_null());
			json_object_set_new(s, "salite", json_integer(a.salite));
			json_object_set_new(s, "frequenza", a.frequenza > 0.0 ? reale(a.frequenza) : json_null());
			json_object_set_new(s, "due_livelli", json_boolean(a.dueLivelli));
			json_array_append_new(misure, s);
		}
		json_object_set_new(o, "misure", misure);
		json_array_append_new(prese, o);
	};
	for (size_t i = 0; i < m->inputs.size(); i++)
		presa(true, i, m->inputs[i], i < m->inputInfos.size() ? m->inputInfos[i] : NULL);
	for (size_t i = 0; i < m->outputs.size(); i++)
		presa(false, i, m->outputs[i], i < m->outputInfos.size() ? m->outputInfos[i] : NULL);
	return prese;
}


// Dentro la scena le coordinate partono da RACK_OFFSET, 2000 HP e 100 file; nelle patch, e
// per SoundClay, la posizione è in HP e file a partire da zero.
Vec posizioneInScena(double hp, double riga) {
	return RACK_OFFSET.plus(Vec(hp * RACK_GRID_WIDTH, riga * RACK_GRID_HEIGHT));
}


Vec posizioneInGriglia(app::ModuleWidget* mw) {
	Vec p = mw->box.pos.minus(RACK_OFFSET);
	return Vec(std::round(p.x / RACK_GRID_WIDTH), std::round(p.y / RACK_GRID_HEIGHT));
}


json_t* descriviModulo(app::ModuleWidget* mw) {
	engine::Module* m = mw->getModule();
	plugin::Model* model = mw->getModel();
	json_t* o = json_object();
	json_object_set_new(o, "id", json_integer(m->id));
	json_object_set_new(o, "plugin", testoSano(model->plugin->slug.c_str()));
	json_object_set_new(o, "modello", testoSano(model->slug.c_str()));
	json_object_set_new(o, "nome", testoSano(model->name.c_str()));
	Vec posizione = posizioneInGriglia(mw);
	json_object_set_new(o, "hp", json_integer((json_int_t) posizione.x));
	json_object_set_new(o, "riga", json_integer((json_int_t) posizione.y));
	json_object_set_new(o, "larghezza", json_integer((json_int_t) std::round(mw->box.size.x / RACK_GRID_WIDTH)));
	json_object_set_new(o, "bypass", json_boolean(m->isBypassed()));
	json_object_set_new(o, "ponte", json_boolean(eIlPonte(m)));
	return o;
}


// Il colore sta nell'interfaccia del cavo, non nel motore: dalla 2.12.0 il ponte lo dice come
// lo scrive Rack nelle patch, "#f3374b".
json_t* descriviCavo(engine::Cable* c) {
	json_t* o = json_object();
	json_object_set_new(o, "id", json_integer(c->id));
	json_object_set_new(o, "da", json_integer(c->outputModule->id));
	json_object_set_new(o, "uscita", json_integer(c->outputId));
	json_object_set_new(o, "a", json_integer(c->inputModule->id));
	json_object_set_new(o, "ingresso", json_integer(c->inputId));
	app::CableWidget* cw = APP->scene->rack->getCable(c->id);
	if (cw)
		json_object_set_new(o, "colore", json_string(color::toHexString(cw->color).c_str()));
	return o;
}


// Un colore come lo scrive Rack: un cancelletto e sei cifre esadecimali, o otto con la
// trasparenza. Il colore lo sceglie SoundClay, che tiene la tavolozza e i nomi.
bool coloreValido(const std::string& s) {
	if ((s.size() != 7 && s.size() != 9) || s[0] != '#')
		return false;
	for (size_t i = 1; i < s.size(); i++) {
		if (!std::isxdigit((unsigned char) s[i]))
			return false;
	}
	return true;
}


// Con l'interfaccia del modulo si sa anche se il parametro ha un controllo sul pannello, e se
// quel controllo è un pulsante che torna su da solo, come un tasto: i parametri senza controllo
// sono di solito residui di versioni vecchie, tenuti per aprire le patch antiche.
json_t* descriviParametro(engine::ParamQuantity* pq, app::ModuleWidget* mw = NULL) {
	json_t* o = json_object();
	if (mw) {
		app::ParamWidget* pw = mw->getParam(pq->paramId);
		app::Switch* sw = dynamic_cast<app::Switch*>(pw);
		json_object_set_new(o, "sul_pannello", json_boolean(pw != NULL));
		json_object_set_new(o, "pulsante", json_boolean(sw && sw->momentary));
	}
	json_object_set_new(o, "indice", json_integer(pq->paramId));
	json_object_set_new(o, "nome", testoSano(pq->getLabel().c_str()));
	// Minimo e massimo sono null nelle manopole senza fine corsa, che Rack lascia senza limiti;
	// il valore e il predefinito sono sempre numeri.
	double minimo = pq->getMinValue();
	double predefinito = pq->getDefaultValue();
	if (!std::isfinite(predefinito))
		predefinito = std::isfinite(minimo) ? minimo : 0.0;
	json_object_set_new(o, "valore", realeSicuro(pq->getValue(), predefinito));
	json_object_set_new(o, "min", reale(minimo));
	json_object_set_new(o, "max", reale(pq->getMaxValue()));
	json_object_set_new(o, "predefinito", realeSicuro(predefinito, 0.0));
	json_object_set_new(o, "testo", testoSano(pq->getDisplayValueString().c_str()));
	json_object_set_new(o, "unita", testoSano(pq->getUnit().c_str()));
	json_object_set_new(o, "descrizione", testoSano(pq->getDescription().c_str()));
	json_object_set_new(o, "scatti", json_boolean(pq->snapEnabled));
	// Come Rack passa dal valore al numero mostrato: base, moltiplicatore, scarto e cifre.
	json_object_set_new(o, "base", realeSicuro(pq->displayBase, 0.0));
	json_object_set_new(o, "moltiplicatore", realeSicuro(pq->displayMultiplier, 1.0));
	json_object_set_new(o, "scarto", realeSicuro(pq->displayOffset, 0.0));
	json_object_set_new(o, "precisione", json_integer(pq->displayPrecision));
	engine::SwitchQuantity* sq = dynamic_cast<engine::SwitchQuantity*>(pq);
	if (sq) {
		json_t* posizioni = json_array();
		for (const std::string& etichetta : sq->labels)
			json_array_append_new(posizioni, testoSano(etichetta.c_str()));
		json_object_set_new(o, "posizioni", posizioni);
	}
	return o;
}


json_t* descriviInfoPorta(engine::PortInfo* info) {
	json_t* o = json_object();
	json_object_set_new(o, "indice", json_integer(info->portId));
	json_object_set_new(o, "nome", testoSano(info->getName().c_str()));
	json_object_set_new(o, "descrizione", testoSano(info->getDescription().c_str()));
	return o;
}


json_t* descriviPorta(engine::PortInfo* info, engine::Port& porta) {
	json_t* o = descriviInfoPorta(info);
	json_object_set_new(o, "collegato", json_boolean(porta.isConnected()));
	json_object_set_new(o, "canali", json_integer(porta.getChannels()));
	json_object_set_new(o, "tensione", reale(porta.getVoltage()));
	return o;
}


// I comandi.

json_t* cmdPing(json_t*) {
	json_t* r = riuscito();
	json_object_set_new(r, "ponte", testoSano(pluginInstance->version.c_str()));
	json_object_set_new(r, "rack", testoSano((APP_NAME + " " + APP_VERSION).c_str()));
	json_object_set_new(r, "headless", json_boolean(settings::headless));
	return r;
}


json_t* cmdStato(json_t*) {
	json_t* r = riuscito();
	json_object_set_new(r, "frame", json_integer(APP->engine->getFrame()));
	json_object_set_new(r, "frequenza", reale(APP->engine->getSampleRate()));
	json_object_set_new(r, "moduli", json_integer((json_int_t) APP->engine->getNumModules()));
	json_object_set_new(r, "cavi", json_integer((json_int_t) APP->engine->getNumCables()));
	engine::Module* principale = APP->engine->getMasterModule();
	json_object_set_new(r, "principale", principale ? json_integer(principale->id) : json_null());
	return r;
}


// Dal ponte 2.18.0: il carico dell'ultimo secondo, medio e di picco, e i conti dall'avvio.
// Sono frazioni: 1 vuol dire che il motore ha usato tutto il tempo che aveva.
json_t* cmdCarico(json_t*) {
	json_t* r = riuscito();
	json_object_set_new(r, "medio", reale(APP->engine->getMeterAverage()));
	json_object_set_new(r, "picco", reale(APP->engine->getMeterMax()));
	json_object_set_new(r, "picco_massimo", reale(carico.piccoMassimo.load()));
	json_object_set_new(r, "finestre", json_integer((json_int_t) carico.finestre.load()));
	json_object_set_new(r, "sopra", json_integer((json_int_t) carico.sopra.load()));
	return r;
}


// Dal ponte 2.19.0, voce 14 del piano preso da RackAccess: le impostazioni del menu Engine di
// Rack, la frequenza del motore, 0 per Automatica, e i fili di calcolo. Rack senza finestra le
// legge all'avvio ma non le salva: SoundClay le tiene e le rimanda a ogni avvio. Una frequenza
// fissa vale subito; Automatica la rimette l'Audio principale al blocco seguente, con quella
// della scheda, e senza Audio principale vale quella di riserva di Rack, 44.1 kHz. I fili
// cambiano al blocco seguente: il motore li rilancia da sé.
json_t* cmdMotore(json_t* richiesta) {
	json_t* frequenzaJ = json_object_get(richiesta, "frequenza");
	json_t* filiJ = json_object_get(richiesta, "fili");
	int massimo = std::max(1, system::getLogicalCoreCount());
	if (frequenzaJ && (!json_is_number(frequenzaJ) || !(json_number_value(frequenzaJ) == 0.0
			|| (json_number_value(frequenzaJ) >= 1000.0 && json_number_value(frequenzaJ) <= 1000000.0))))
		return errore("frequenza del motore non valida");
	if (filiJ && (!json_is_integer(filiJ) || json_integer_value(filiJ) < 1 || json_integer_value(filiJ) > massimo))
		return errore("numero di fili non valido");
	if (frequenzaJ) {
		settings::sampleRate = (float) json_number_value(frequenzaJ);
		if (settings::sampleRate > 0.f || !APP->engine->getMasterModule())
			APP->engine->setSuggestedSampleRate(0.f);
	}
	if (filiJ)
		settings::threadCount = (int) json_integer_value(filiJ);
	json_t* r = riuscito();
	json_object_set_new(r, "frequenza", reale(settings::sampleRate));
	json_object_set_new(r, "fili", json_integer(settings::threadCount));
	json_object_set_new(r, "frequenza_motore", reale(APP->engine->getSampleRate()));
	json_object_set_new(r, "massimo_fili", json_integer(massimo));
	return r;
}


json_t* cmdCatalogo(json_t*) {
	json_t* elenco = json_array();
	for (plugin::Plugin* p : rack::plugin::plugins) {
		json_t* pj = json_object();
		json_object_set_new(pj, "slug", testoSano(p->slug.c_str()));
		json_object_set_new(pj, "nome", testoSano(p->name.c_str()));
		json_object_set_new(pj, "marca", testoSano(p->brand.c_str()));
		json_object_set_new(pj, "versione", testoSano(p->version.c_str()));
		json_t* modelli = json_array();
		for (plugin::Model* m : p->models) {
			json_t* mj = json_object();
			json_object_set_new(mj, "slug", testoSano(m->slug.c_str()));
			json_object_set_new(mj, "nome", testoSano(m->name.c_str()));
			json_object_set_new(mj, "descrizione", testoSano(m->description.c_str()));
			json_object_set_new(mj, "nascosto", json_boolean(m->hidden));
			json_t* etichette = json_array();
			for (int t : m->tagIds)
				json_array_append_new(etichette, testoSano(tag::getTag(t).c_str()));
			json_object_set_new(mj, "etichette", etichette);
			json_array_append_new(modelli, mj);
		}
		json_object_set_new(pj, "modelli", modelli);
		json_array_append_new(elenco, pj);
	}
	json_t* r = riuscito();
	json_object_set_new(r, "plugin", elenco);
	return r;
}


// Vero se nel pannello c'è un testo, o un posto per scriverlo, che SoundClay sa leggere.
bool haTesti(widget::Widget* w) {
	if (dynamic_cast<app::LedDisplayChoice*>(w) || dynamic_cast<ui::TextField*>(w) || dynamic_cast<ui::Label*>(w))
		return true;
	for (widget::Widget* figlio : w->children) {
		if (haTesti(figlio))
			return true;
	}
	return false;
}


// Vero se nei dati c'è un testo, anche vuoto.
bool ricordaTesti(json_t* dati) {
	if (json_is_string(dati))
		return true;
	const char* chiave;
	size_t i;
	json_t* voce;
	json_object_foreach(dati, chiave, voce) {
		if (ricordaTesti(voce))
			return true;
	}
	json_array_foreach(dati, i, voce) {
		if (ricordaTesti(voce))
			return true;
	}
	return false;
}


// Dal 2.27.0, chiesto da Gabriele: un modulo fatto solo per gli occhi, come uno spettrogramma o un pannello vuoto, che
// la libreria di SoundClay non mostra. Non ce ne devono finire di utili, quindi nel dubbio la risposta è no: niente
// uscite, nessuna etichetta oltre a Visual e Blank, che è il pannello vuoto, e niente che SoundClay sappia leggere, né
// testi né luci con un nome. Polyphonic non dice a che cosa serve un modulo. Un pannello vuoto con dei parametri
// qualcosa fa, e resta; e resta chi ricorda un testo nei suoi dati, perché può essere un'etichetta che si scrive da un
// menu. Senza interfaccia non si può sapere.
// Più avanti, coi LED di F9: se ce n'è almeno uno che non sta su un pulsante.
bool haLed(engine::Module* m, app::ModuleWidget* mw);


bool soloDaGuardare(plugin::Model* model, engine::Module* m, app::ModuleWidget* mw) {
	if (!mw || !m->outputs.empty())
		return false;
	bool visivo = false, vuoto = false;
	for (int t : model->tagIds) {
		std::string etichetta = tag::getTag(t);
		if (etichetta == "Visual")
			visivo = true;
		else if (etichetta == "Blank")
			vuoto = true;
		else if (etichetta != "Polyphonic")
			return false;
	}
	if (!visivo && (!vuoto || !m->params.empty()))
		return false;
	for (engine::LightInfo* luce : m->lightInfos) {
		if (luce && !luce->name.empty())
			return false;
	}
	json_t* dati = m->dataToJson();
	bool testi = ricordaTesti(dati);
	if (dati)
		json_decref(dati);
	// Dalla 2.28.0 i LED si leggono: chi ne ha, e non solo su un pulsante, qualcosa dice, come Viz coi canali di un cavo.
	return !testi && !haTesti(mw) && !haLed(m, mw);
}


// Descrive un modello senza metterlo nella patch: il modulo nasce, si legge e si cancella,
// senza passare dal motore. Serve alla cache dei nomi. Il costruttore di un modulo può fare
// di tutto, anche far cadere Rack: per questo si descrive un modello per richiesta, e chi
// chiama sa quale stava descrivendo se il canale si chiude.
json_t* cmdDescrivi(json_t* richiesta) {
	std::string pluginSlug = testo(richiesta, "plugin");
	std::string modelloSlug = testo(richiesta, "modello");
	plugin::Model* model = plugin::getModel(pluginSlug, modelloSlug);
	if (!model)
		return errore("modulo non installato: " + pluginSlug + " " + modelloSlug);
	engine::Module* m = model->createModule();
	// L'interfaccia si crea per sapere quali parametri hanno un controllo. Il modulo entra prima
	// nel motore, come quando lo si posa: l'interfaccia, distruggendosi, lo toglie da lì e lo
	// cancella, e fuori dal motore quella rimozione farebbe cadere Rack. Senza modulo, come nel
	// catalogo di Rack, qualche interfaccia non crea tutti i suoi controlli.
	// Con "pannello": false si salta l'interfaccia, e il modulo resta fuori dal motore.
	json_t* pannelloJ = json_object_get(richiesta, "pannello");
	app::ModuleWidget* mw = NULL;
	if (!pannelloJ || json_is_true(pannelloJ)) {
		APP->engine->addModule(m);
		try {
			mw = model->createModuleWidget(m);
		}
		catch (std::exception&) {
			// Un'interfaccia nata a metà: se aveva già preso il modulo, distruggendosi lo ha
			// tolto dal motore e cancellato, e ne serve uno nuovo da descrivere; altrimenti il
			// modulo è ancora nel motore, e lo si toglie.
			mw = NULL;
			if (APP->engine->hasModule(m))
				APP->engine->removeModule(m);
			else
				m = model->createModule();
		}
	}
	json_t* parametri = json_array();
	for (engine::ParamQuantity* pq : m->paramQuantities)
		json_array_append_new(parametri, descriviParametro(pq, mw));
	json_t* ingressi = json_array();
	for (engine::PortInfo* info : m->inputInfos)
		json_array_append_new(ingressi, descriviInfoPorta(info));
	json_t* uscite = json_array();
	for (engine::PortInfo* info : m->outputInfos)
		json_array_append_new(uscite, descriviInfoPorta(info));
	bool daGuardare = soloDaGuardare(model, m, mw);
	// L'interfaccia, se c'è, porta con sé il modulo: lo toglie dal motore e lo cancella.
	if (mw)
		delete mw;
	else
		delete m;
	json_t* etichette = json_array();
	for (int t : model->tagIds)
		json_array_append_new(etichette, testoSano(tag::getTag(t).c_str()));
	json_t* r = riuscito();
	json_object_set_new(r, "plugin", testoSano(model->plugin->slug.c_str()));
	json_object_set_new(r, "modello", testoSano(model->slug.c_str()));
	json_object_set_new(r, "nome", testoSano(model->name.c_str()));
	json_object_set_new(r, "descrizione", testoSano(model->description.c_str()));
	json_object_set_new(r, "etichette", etichette);
	json_object_set_new(r, "nascosto", json_boolean(model->hidden));
	json_object_set_new(r, "da_guardare", json_boolean(daGuardare));
	json_object_set_new(r, "parametri", parametri);
	json_object_set_new(r, "ingressi", ingressi);
	json_object_set_new(r, "uscite", uscite);
	return r;
}


json_t* cmdModuli(json_t*) {
	json_t* elenco = json_array();
	for (app::ModuleWidget* mw : APP->scene->rack->getModules()) {
		if (mw->getModule())
			json_array_append_new(elenco, descriviModulo(mw));
	}
	json_t* r = riuscito();
	json_object_set_new(r, "moduli", elenco);
	return r;
}


json_t* cmdCavi(json_t*) {
	json_t* elenco = json_array();
	for (app::CableWidget* cw : APP->scene->rack->getCompleteCables()) {
		if (cw->getCable())
			json_array_append_new(elenco, descriviCavo(cw->getCable()));
	}
	json_t* r = riuscito();
	json_object_set_new(r, "cavi", elenco);
	return r;
}


json_t* cmdInfo(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	app::ModuleWidget* mw = APP->scene->rack->getModule(m->id);
	json_t* parametri = json_array();
	for (engine::ParamQuantity* pq : m->paramQuantities)
		json_array_append_new(parametri, descriviParametro(pq, mw));
	json_t* ingressi = json_array();
	for (size_t i = 0; i < m->inputInfos.size(); i++)
		json_array_append_new(ingressi, descriviPorta(m->inputInfos[i], m->inputs[i]));
	json_t* uscite = json_array();
	for (size_t i = 0; i < m->outputInfos.size(); i++)
		json_array_append_new(uscite, descriviPorta(m->outputInfos[i], m->outputs[i]));
	json_t* r = riuscito();
	json_object_set_new(r, "id", json_integer(m->id));
	json_object_set_new(r, "plugin", testoSano(m->model->plugin->slug.c_str()));
	json_object_set_new(r, "modello", testoSano(m->model->slug.c_str()));
	json_object_set_new(r, "nome", testoSano(m->model->name.c_str()));
	json_object_set_new(r, "parametri", parametri);
	json_object_set_new(r, "ingressi", ingressi);
	json_object_set_new(r, "uscite", uscite);
	json_t* dati = m->dataToJson();
	json_object_set_new(r, "dati", dati ? dati : json_null());
	return r;
}


json_t* cmdAggiungi(json_t* richiesta) {
	std::string pluginSlug = testo(richiesta, "plugin");
	std::string modelloSlug = testo(richiesta, "modello");
	plugin::Model* model = plugin::getModel(pluginSlug, modelloSlug);
	if (!model)
		return errore("modulo non installato: " + pluginSlug + " " + modelloSlug);
	// Il Bridge sta nella patch una volta sola, da quando Rack parte: un secondo confonderebbe
	// il conto delle istanze e la griglia di SoundClay.
	if (model == modelBridge)
		return errore("il ponte c'è già: non si aggiunge");
	// Un modulo nella scena ha sempre il suo pannello: "pannello": false vale solo per descrivi,
	// che il modulo lo crea e lo butta. Qui si rifiuta, prima di creare qualunque cosa.
	json_t* pannelloJ = json_object_get(richiesta, "pannello");
	if (pannelloJ && !json_is_true(pannelloJ))
		return errore("un modulo si aggiunge sempre col suo pannello");
	json_t* hpJ = json_object_get(richiesta, "hp");
	json_t* rigaJ = json_object_get(richiesta, "riga");
	double hp = json_is_number(hpJ) ? json_number_value(hpJ) : 0.0;
	double riga = json_is_number(rigaJ) ? json_number_value(rigaJ) : 0.0;
	engine::Module* m = model->createModule();
	// Dalla 2.21.0, con "id" il modulo tiene quello che aveva nella patch, o prima che si togliesse:
	// altri moduli, come PatchMaster, lo nominano così nei loro dati. Se è preso, o senza "id", lo
	// sceglie il motore. Si mette prima dei dati, come fa Rack aprendo una patch.
	json_t* idJ = json_object_get(richiesta, "id");
	if (json_is_integer(idJ) && json_integer_value(idJ) >= 0 && !APP->engine->getModule(json_integer_value(idJ)))
		m->id = json_integer_value(idJ);
	// Con "json", il modulo riprende lo stato salvato in un preset: parametri, dati, bypass. L'id
	// e i vicini scritti lì dentro non valgono: in una copia, sono quelli dell'originale.
	json_t* salvatoJ = json_object_get(richiesta, "json");
	if (json_is_object(salvatoJ)) {
		json_t* copia = json_deep_copy(salvatoJ);
		json_object_del(copia, "id");
		json_object_del(copia, "leftModuleId");
		json_object_del(copia, "rightModuleId");
		try {
			m->fromJson(copia);
		}
		catch (std::exception& e) {
			json_decref(copia);
			delete m;
			return errore(std::string("stato del modulo non ripreso: ") + e.what());
		}
		json_decref(copia);
	}
	APP->engine->addModule(m);
	app::ModuleWidget* mw = NULL;
	try {
		mw = model->createModuleWidget(m);
	}
	catch (std::exception& e) {
		// Quasi ogni interfaccia prende il modulo per prima cosa, con setModule: se la sua
		// costruzione lancia dopo, distruggendosi lo ha già tolto dal motore e cancellato, e
		// toglierlo di nuovo farebbe cadere Rack. Si tocca solo se il motore lo ha ancora.
		if (APP->engine->hasModule(m)) {
			APP->engine->removeModule(m);
			delete m;
		}
		return errore(std::string("interfaccia del modulo non creata: ") + e.what());
	}
	APP->scene->rack->setModulePosNearest(mw, posizioneInScena(hp, riga));
	APP->scene->rack->addModule(mw);
	json_t* r = riuscito();
	json_object_set_new(r, "modulo", descriviModulo(mw));
	return r;
}


json_t* cmdTogli(json_t* richiesta) {
	int64_t id = intero(richiesta, "id");
	app::ModuleWidget* mw = APP->scene->rack->getModule(id);
	if (!mw)
		return errore("nessun modulo con id " + std::to_string(id));
	if (eIlPonte(mw->getModule()))
		return errore("il ponte non si toglie");
	if (osservato() == mw->getModule())
		osserva(NULL);
	if (osservatore.luci && osservatore.luci->modulo == mw->getModule())
		osservaLuci(NULL);
	// removeModule scollega i cavi; cancellando l'interfaccia il modulo esce dal motore.
	APP->scene->rack->removeModule(mw);
	delete mw;
	// Un modulo può tenere dei file in una cartella col suo id. Rack li lascia, perché annullando il
	// modulo li ritrovi; dalla 2.21.0, con "dimentica", cioè aprendo un'altra patch, si tolgono, come
	// fa Rack, o un modulo nuovo con lo stesso id li prenderebbe per suoi.
	std::string cartella = system::join(APP->patch->autosavePath, "modules", std::to_string(id));
	if (json_is_true(json_object_get(richiesta, "dimentica")) && system::isDirectory(cartella))
		system::removeRecursively(cartella);
	return riuscito();
}


json_t* cmdSposta(json_t* richiesta) {
	int64_t id = intero(richiesta, "id");
	app::ModuleWidget* mw = APP->scene->rack->getModule(id);
	if (!mw)
		return errore("nessun modulo con id " + std::to_string(id));
	double hp = numero(richiesta, "hp");
	double riga = numero(richiesta, "riga");
	APP->scene->rack->setModulePosNearest(mw, posizioneInScena(hp, riga));
	json_t* r = riuscito();
	json_object_set_new(r, "modulo", descriviModulo(mw));
	return r;
}


// Dalla 2.21.0: Transit di PackOne rifà i legami coi suoi parametri non quando riceve i dati, ma
// nel passo del pannello, che Rack senza finestra non fa mai: resterebbe slegato, e salvando la
// patch i legami si perderebbero. Solo per lui: altri pannelli, nel loro passo, usano la finestra.
void passoDiTransit(app::ModuleWidget* mw) {
	engine::Module* m = mw ? mw->getModule() : NULL;
	if (m && m->model && m->model->plugin && m->model->plugin->slug == "Stoermelder-P1" && m->model->slug == "Transit")
		mw->step();
}


// Dispone tutti i moduli elencati in un colpo solo, senza cercare il posto libero più vicino:
// SoundClay calcola una disposizione senza sovrapposizioni, colonna per colonna, e spostare
// un modulo alla volta con setModulePosNearest lo farebbe scivolare dove c'è ancora quello di
// prima. Prima si controllano tutti gli id, poi si sposta: o tutti o nessuno.
json_t* cmdDisponi(json_t* richiesta) {
	json_t* elenco = argomento(richiesta, "moduli");
	if (!json_is_array(elenco))
		return errore("l'argomento moduli deve essere un elenco");
	std::vector<std::pair<app::ModuleWidget*, Vec>> posti;
	size_t i;
	json_t* voce;
	json_array_foreach(elenco, i, voce) {
		int64_t id = intero(voce, "id");
		app::ModuleWidget* mw = APP->scene->rack->getModule(id);
		if (!mw)
			return errore("nessun modulo con id " + std::to_string(id));
		posti.push_back(std::make_pair(mw, posizioneInScena(numero(voce, "hp"), numero(voce, "riga"))));
	}
	for (auto& posto : posti)
		posto.first->box.pos = posto.second;
	// Scrivere box.pos non fa ricalcolare i vicini, che servono ai moduli con le espansioni: Rack
	// li ricalcola in updateExpanders, privata, e la chiama requestModulePos quando accetta una
	// posizione. Gliela si chiede per un modulo, con la posizione che ha già: la accetta se non
	// si sovrappone a nessuno, e il ricalcolo vale per tutti.
	for (auto& posto : posti)
		if (APP->scene->rack->requestModulePos(posto.first, posto.second))
			break;
	// SoundClay dispone dopo aver creato i moduli: ora Transit trova tutti quelli che nomina.
	for (app::ModuleWidget* mw : APP->scene->rack->getModules())
		passoDiTransit(mw);
	json_t* r = riuscito();
	json_object_set_new(r, "disposti", json_integer((json_int_t) posti.size()));
	return r;
}


json_t* cmdParam(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	int64_t indice = intero(richiesta, "indice");
	if (indice < 0 || indice >= (int64_t) m->paramQuantities.size())
		return errore("parametro " + std::to_string(indice) + " inesistente");
	engine::ParamQuantity* pq = m->paramQuantities[indice];
	json_t* testoJ = json_object_get(richiesta, "testo");
	if (json_is_string(testoJ))
		pq->setDisplayValueString(json_string_value(testoJ));
	else {
		std::string prima = pq->getDisplayValueString();
		pq->setValue((float) numero(richiesta, "valore"));
		// Con "cerca", il passo va avanti finché il testo cambia: tanti parametri scelgono fra
		// voci sparse su un intervallo continuo, come la forma d'onda dell'LFO di Surge XT, da 0 a
		// 0.775, e un passo dell'1% resterebbe dentro la stessa voce.
		json_t* cercaJ = json_object_get(richiesta, "cerca");
		float passo = json_is_number(cercaJ) ? (float) json_number_value(cercaJ) : 0.f;
		for (int i = 0; i < 2000 && passo != 0.f && pq->getDisplayValueString() == prima; i++) {
			float prossimo = clamp(pq->getValue() + passo, pq->getMinValue(), pq->getMaxValue());
			if (prossimo == pq->getValue())
				break;
			pq->setValue(prossimo);
		}
	}
	segnaIlCambio(m);
	json_t* r = riuscito();
	json_object_set_new(r, "parametro", descriviParametro(pq, APP->scene->rack->getModule(m->id)));
	return r;
}


json_t* cmdCollega(json_t* richiesta) {
	engine::Module* uscitaM = modulo(richiesta, "da");
	engine::Module* ingressoM = modulo(richiesta, "a");
	int64_t uscita = intero(richiesta, "uscita");
	int64_t ingresso = intero(richiesta, "ingresso");
	if (uscita < 0 || uscita >= (int64_t) uscitaM->outputs.size())
		return errore("uscita " + std::to_string(uscita) + " inesistente");
	if (ingresso < 0 || ingresso >= (int64_t) ingressoM->inputs.size())
		return errore("ingresso " + std::to_string(ingresso) + " inesistente");
	// Un cavo vuole le due prese sui pannelli: se una manca, Rack non lo crea.
	app::ModuleWidget* uscitaMw = APP->scene->rack->getModule(uscitaM->id);
	app::ModuleWidget* ingressoMw = APP->scene->rack->getModule(ingressoM->id);
	if (!uscitaMw || !uscitaMw->getOutput((int) uscita))
		return errore("l'uscita " + std::to_string(uscita) + " non ha una presa sul pannello");
	if (!ingressoMw || !ingressoMw->getInput((int) ingresso))
		return errore("l'ingresso " + std::to_string(ingresso) + " non ha una presa sul pannello");
	// Dalla 2.20.0 un ingresso accetta più cavi, e Rack ne somma le tensioni, come fa dalla 2.5.0:
	// quelli che c'erano restano. Due cavi uguali invece no: la stessa uscita sullo stesso ingresso
	// conterebbe doppio, e si rende il cavo che c'è già. Un Rack più vecchio della 2.5.0, con un
	// secondo cavo sullo stesso ingresso, si chiuderebbe: lì è un errore.
	bool occupato = false;
	for (app::CableWidget* cw : APP->scene->rack->getCompleteCables()) {
		engine::Cable* c = cw->getCable();
		if (!c || c->inputModule != ingressoM || c->inputId != ingresso)
			continue;
		if (c->outputModule == uscitaM && c->outputId == uscita) {
			json_t* r = riuscito();
			json_object_set_new(r, "cavo", descriviCavo(c));
			json_object_set_new(r, "c_era", json_true());
			return r;
		}
		occupato = true;
	}
	if (occupato && string::Version(APP_VERSION) < string::Version("2.5.0"))
		return errore("in " + APP_NAME + " " + APP_VERSION + " un ingresso accetta un cavo solo: per sommarne di più serve Rack 2.5.0 o più nuovo");
	engine::Cable* cavo = new engine::Cable;
	cavo->outputModule = uscitaM;
	cavo->outputId = (int) uscita;
	cavo->inputModule = ingressoM;
	cavo->inputId = (int) ingresso;
	APP->engine->addCable(cavo);
	app::CableWidget* cw = new app::CableWidget;
	try {
		cw->setCable(cavo);
	}
	catch (std::exception& e) {
		delete cw;
		APP->engine->removeCable(cavo);
		delete cavo;
		return errore(std::string("cavo non creato: ") + e.what());
	}
	// Il colore lo manda SoundClay; senza, si fa come Rack, col colore successivo del suo giro.
	json_t* coloreJ = json_object_get(richiesta, "colore");
	if (json_is_string(coloreJ) && coloreValido(json_string_value(coloreJ)))
		cw->color = color::fromHexString(json_string_value(coloreJ));
	else
		cw->color = APP->scene->rack->getNextCableColor();
	APP->scene->rack->addCable(cw);
	json_t* r = riuscito();
	json_object_set_new(r, "cavo", descriviCavo(cavo));
	json_object_set_new(r, "c_era", json_false());
	return r;
}


json_t* cmdScollega(json_t* richiesta) {
	int64_t id = intero(richiesta, "id");
	app::CableWidget* cw = APP->scene->rack->getCable(id);
	if (!cw)
		return errore("nessun cavo con id " + std::to_string(id));
	APP->scene->rack->removeCable(cw);
	// L'interfaccia del cavo, morendo, toglie il cavo dal motore.
	delete cw;
	return riuscito();
}


json_t* cmdColora(json_t* richiesta) {
	int64_t id = intero(richiesta, "id");
	std::string colore = testo(richiesta, "colore");
	if (!coloreValido(colore))
		return errore("colore non valido: " + colore);
	app::CableWidget* cw = APP->scene->rack->getCable(id);
	if (!cw)
		return errore("nessun cavo con id " + std::to_string(id));
	cw->color = color::fromHexString(colore);
	json_t* r = riuscito();
	json_object_set_new(r, "cavo", descriviCavo(cw->getCable()));
	return r;
}


json_t* cmdDati(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	json_t* dati = argomento(richiesta, "dati");
	// Come fa Rack: i dati si scrivono col blocco esclusivo del motore, perché intanto process()
	// dello stesso modulo non giri nel filo dell'audio. moduleFromJson vuole plugin e model, e
	// tocca solo le chiavi presenti: qui, i dati.
	json_t* involucro = json_object();
	json_object_set_new(involucro, "plugin", testoSano(m->model->plugin->slug.c_str()));
	json_object_set_new(involucro, "model", testoSano(m->model->slug.c_str()));
	json_object_set(involucro, "data", dati);
	try {
		APP->engine->moduleFromJson(m, involucro);
	}
	catch (std::exception& e) {
		json_decref(involucro);
		return errore(std::string("dati non accettati: ") + e.what());
	}
	json_decref(involucro);
	passoDiTransit(APP->scene->rack->getModule(m->id));
	json_t* r = riuscito();
	json_t* nuovi = m->dataToJson();
	json_object_set_new(r, "dati", nuovi ? nuovi : json_null());
	return r;
}


json_t* cmdAudio(json_t*) {
	json_t* driver = json_array();
	for (int d : audio::getDriverIds()) {
		audio::Driver* drv = audio::getDriver(d);
		if (!drv)
			continue;
		json_t* dj = json_object();
		json_object_set_new(dj, "id", json_integer(d));
		json_object_set_new(dj, "nome", testoSano(drv->getName().c_str()));
		json_object_set_new(dj, "predefinito", json_integer(-1));
		json_t* dispositivi = json_array();
		// Un driver che inciampa elencando le sue schede resta nell'elenco, con quelle che ha dato.
		try {
			json_object_set_new(dj, "predefinito", json_integer(drv->getDefaultDeviceId()));
			for (int dev : drv->getDeviceIds()) {
				json_t* vj = json_object();
				json_array_append_new(dispositivi, vj);
				json_object_set_new(vj, "id", json_integer(dev));
				json_object_set_new(vj, "nome", testoSano(""));
				json_object_set_new(vj, "ingressi", json_integer(0));
				json_object_set_new(vj, "uscite", json_integer(0));
				json_object_set_new(vj, "nome", testoSano(drv->getDeviceName(dev).c_str()));
				json_object_set_new(vj, "ingressi", json_integer(drv->getDeviceNumInputs(dev)));
				json_object_set_new(vj, "uscite", json_integer(drv->getDeviceNumOutputs(dev)));
			}
		}
		catch (std::exception& e) {
			WARN("SoundClay: il driver audio %s non elenca i dispositivi: %s", drv->getName().c_str(), e.what());
		}
		json_object_set_new(dj, "dispositivi", dispositivi);
		json_array_append_new(driver, dj);
	}
	json_t* r = riuscito();
	json_object_set_new(r, "driver", driver);
	return r;
}


json_t* cmdMidi(json_t*) {
	json_t* driver = json_array();
	for (int d : midi::getDriverIds()) {
		midi::Driver* drv = midi::getDriver(d);
		if (!drv)
			continue;
		json_t* dj = json_object();
		json_object_set_new(dj, "id", json_integer(d));
		json_object_set_new(dj, "nome", testoSano(drv->getName().c_str()));
		json_t* ingressi = json_array();
		try {
			for (int dev : drv->getInputDeviceIds()) {
				json_t* vj = json_object();
				json_array_append_new(ingressi, vj);
				json_object_set_new(vj, "id", json_integer(dev));
				json_object_set_new(vj, "nome", testoSano(""));
				json_object_set_new(vj, "nome", testoSano(drv->getInputDeviceName(dev).c_str()));
			}
		}
		catch (std::exception& e) {
			WARN("SoundClay: il driver MIDI %s non elenca i dispositivi: %s", drv->getName().c_str(), e.what());
		}
		json_object_set_new(dj, "ingressi", ingressi);
		json_array_append_new(driver, dj);
	}
	json_t* r = riuscito();
	json_object_set_new(r, "driver", driver);
	return r;
}


// Le porte audio e MIDI di un modulo, come i Core Audio e MIDI-CV: le trovano i display del
// pannello e i pulsanti che aprono il loro menu, ognuno col puntatore alla sua porta. Una porta
// compare una volta sola, nell'ordine del pannello.
struct Periferica {
	audio::Port* audio = NULL;
	midi::Port* midi = NULL;
};


void raccogliPorte(widget::Widget* w, std::vector<Periferica>& porte) {
	audio::Port* a = NULL;
	midi::Port* m = NULL;
	if (auto* c = dynamic_cast<app::AudioDriverChoice*>(w))
		a = c->port;
	else if (auto* c = dynamic_cast<app::AudioDeviceChoice*>(w))
		a = c->port;
	else if (auto* b = dynamic_cast<app::AudioButton*>(w))
		a = b->port;
	else if (auto* c = dynamic_cast<app::MidiDriverChoice*>(w))
		m = c->port;
	else if (auto* c = dynamic_cast<app::MidiDeviceChoice*>(w))
		m = c->port;
	else if (auto* b = dynamic_cast<app::MidiButton*>(w))
		m = b->port;
	if (a || m) {
		bool gia = false;
		for (Periferica& p : porte)
			gia = gia || (a && p.audio == a) || (m && p.midi == m);
		if (!gia) {
			Periferica p;
			p.audio = a;
			p.midi = m;
			porte.push_back(p);
		}
	}
	for (widget::Widget* figlio : w->children)
		raccogliPorte(figlio, porte);
}


std::vector<Periferica> portePeriferiche(engine::Module* m) {
	std::vector<Periferica> porte;
	app::ModuleWidget* mw = APP->scene->rack->getModule(m->id);
	if (mw)
		raccogliPorte(mw, porte);
	return porte;
}


json_t* voce(int id, const std::string& nome) {
	json_t* v = json_object();
	json_object_set_new(v, "id", json_integer(id));
	json_object_set_new(v, "nome", testoSano(nome.c_str()));
	return v;
}


json_t* descriviPortaAudio(audio::Port* p) {
	json_t* o = json_object();
	json_object_set_new(o, "tipo", testoSano("audio"));
	json_object_set_new(o, "driver", json_integer(p->getDriverId()));
	json_object_set_new(o, "nome_driver", testoSano(p->getDriverName().c_str()));
	int dispositivo = p->getDeviceId();
	json_object_set_new(o, "dispositivo", json_integer(dispositivo));
	json_t* driver = json_array();
	for (int d : audio::getDriverIds()) {
		audio::Driver* drv = audio::getDriver(d);
		if (drv)
			json_array_append_new(driver, voce(d, drv->getName()));
	}
	json_object_set_new(o, "drivers", driver);
	json_t* dispositivi = json_array();
	json_t* frequenze = json_array();
	json_t* blocchi = json_array();
	// Un driver che non risponde lancia un'eccezione: la porta si descrive lo stesso.
	try {
		json_object_set_new(o, "nome_dispositivo", testoSano(dispositivo >= 0 ? p->getDeviceName(dispositivo).c_str() : ""));
		for (int dev : p->getDeviceIds()) {
			json_t* v = voce(dev, p->getDeviceName(dev));
			json_object_set_new(v, "ingressi", json_integer(p->getDeviceNumInputs(dev)));
			json_object_set_new(v, "uscite", json_integer(p->getDeviceNumOutputs(dev)));
			json_array_append_new(dispositivi, v);
		}
		for (float f : p->getSampleRates())
			json_array_append_new(frequenze, reale(f));
		for (int b : p->getBlockSizes())
			json_array_append_new(blocchi, json_integer(b));
		json_object_set_new(o, "frequenza", reale(p->getSampleRate()));
		json_object_set_new(o, "blocco", json_integer(p->getBlockSize()));
	}
	catch (std::exception& e) {
		json_object_set_new(o, "problema", testoSano(e.what()));
	}
	json_object_set_new(o, "dispositivi", dispositivi);
	json_object_set_new(o, "frequenze", frequenze);
	json_object_set_new(o, "blocchi", blocchi);
	return o;
}


json_t* descriviPortaMidi(midi::Port* p) {
	json_t* o = json_object();
	json_object_set_new(o, "tipo", testoSano("midi"));
	json_object_set_new(o, "ingresso", json_boolean(dynamic_cast<midi::Input*>(p) != NULL));
	json_object_set_new(o, "driver", json_integer(p->getDriverId()));
	midi::Driver* attuale = p->getDriver();
	json_object_set_new(o, "nome_driver", testoSano(attuale ? attuale->getName().c_str() : ""));
	int dispositivo = p->getDeviceId();
	json_object_set_new(o, "dispositivo", json_integer(dispositivo));
	json_t* driver = json_array();
	for (int d : midi::getDriverIds()) {
		midi::Driver* drv = midi::getDriver(d);
		if (drv)
			json_array_append_new(driver, voce(d, drv->getName()));
	}
	json_object_set_new(o, "drivers", driver);
	json_t* dispositivi = json_array();
	json_t* canali = json_array();
	try {
		json_object_set_new(o, "nome_dispositivo", testoSano(dispositivo >= 0 ? p->getDeviceName(dispositivo).c_str() : ""));
		for (int dev : p->getDeviceIds())
			json_array_append_new(dispositivi, voce(dev, p->getDeviceName(dev)));
		for (int c : p->getChannels())
			json_array_append_new(canali, voce(c, p->getChannelName(c)));
		json_object_set_new(o, "canale", json_integer(p->getChannel()));
		json_object_set_new(o, "nome_canale", testoSano(p->getChannelName(p->getChannel()).c_str()));
	}
	catch (std::exception& e) {
		json_object_set_new(o, "problema", testoSano(e.what()));
	}
	json_object_set_new(o, "dispositivi", dispositivi);
	json_object_set_new(o, "canali", canali);
	return o;
}


json_t* descriviPeriferica(const Periferica& p, size_t indice) {
	json_t* o = p.audio ? descriviPortaAudio(p.audio) : descriviPortaMidi(p.midi);
	json_object_set_new(o, "indice", json_integer((json_int_t) indice));
	return o;
}


json_t* cmdPeriferiche(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	std::vector<Periferica> porte = portePeriferiche(m);
	json_t* elenco = json_array();
	for (size_t i = 0; i < porte.size(); i++)
		json_array_append_new(elenco, descriviPeriferica(porte[i], i));
	json_t* r = riuscito();
	json_object_set_new(r, "porte", elenco);
	return r;
}


// Cambia driver, dispositivo e, per l'audio, frequenza e blocco, per il MIDI il canale: solo
// quelli presenti nella richiesta, in quest'ordine, perché il driver nuovo cambia i dispositivi.
json_t* cmdPeriferica(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	int64_t indice = intero(richiesta, "indice");
	std::vector<Periferica> porte = portePeriferiche(m);
	if (indice < 0 || indice >= (int64_t) porte.size())
		return errore("porta audio o MIDI " + std::to_string(indice) + " inesistente");
	Periferica& p = porte[indice];
	json_t* driverJ = json_object_get(richiesta, "driver");
	json_t* dispositivoJ = json_object_get(richiesta, "dispositivo");
	// Le porte di Rack prendono da sole gli errori dei driver e li scrivono nel registro, senza
	// rilanciarli: un driver che non c'è lascia il primo dell'elenco, una scheda che non si apre
	// lascia la porta senza dispositivo. Che la scelta sia riuscita lo dice solo il confronto.
	bool driverMancato = false;
	bool dispositivoMancato = false;
	std::string nomeChiesto;
	int driverPrima = p.audio ? p.audio->getDriverId() : p.midi->getDriverId();
	int dispositivoPrima = p.audio ? p.audio->getDeviceId() : p.midi->getDeviceId();
	float frequenzaPrima = p.audio && dispositivoPrima >= 0 ? p.audio->getSampleRate() : 0.f;
	int bloccoPrima = p.audio && dispositivoPrima >= 0 ? p.audio->getBlockSize() : 0;
	try {
		if (p.audio) {
			json_t* frequenzaJ = json_object_get(richiesta, "frequenza");
			json_t* bloccoJ = json_object_get(richiesta, "blocco");
			if (json_is_integer(driverJ)) {
				p.audio->setDriverId((int) json_integer_value(driverJ));
				driverMancato = p.audio->getDriverId() != (int) json_integer_value(driverJ);
			}
			if (json_is_integer(dispositivoJ) && !driverMancato) {
				p.audio->setDeviceId((int) json_integer_value(dispositivoJ));
				dispositivoMancato = p.audio->getDeviceId() != (int) json_integer_value(dispositivoJ);
				if (dispositivoMancato)
					nomeChiesto = p.audio->getDeviceName((int) json_integer_value(dispositivoJ));
			}
			if (json_is_number(frequenzaJ) && !driverMancato && !dispositivoMancato)
				p.audio->setSampleRate((float) json_number_value(frequenzaJ));
			if (json_is_integer(bloccoJ) && !driverMancato && !dispositivoMancato)
				p.audio->setBlockSize((int) json_integer_value(bloccoJ));
		}
		else {
			json_t* canaleJ = json_object_get(richiesta, "canale");
			if (json_is_integer(driverJ)) {
				p.midi->setDriverId((int) json_integer_value(driverJ));
				driverMancato = p.midi->getDriverId() != (int) json_integer_value(driverJ);
			}
			if (json_is_integer(dispositivoJ) && !driverMancato) {
				p.midi->setDeviceId((int) json_integer_value(dispositivoJ));
				dispositivoMancato = p.midi->getDeviceId() != (int) json_integer_value(dispositivoJ);
				if (dispositivoMancato)
					nomeChiesto = p.midi->getDeviceName((int) json_integer_value(dispositivoJ));
			}
			if (json_is_integer(canaleJ))
				p.midi->setChannel((int) json_integer_value(canaleJ));
		}
	}
	catch (std::exception& e) {
		return errore(std::string("la periferica non accetta: ") + e.what());
	}
	if (driverMancato || dispositivoMancato) {
		// La porta torna com'era, così la scheda di prima continua a suonare; la risposta porta
		// lo stato di adesso, se mai il ritorno non riuscisse.
		try {
			if (p.audio) {
				if (p.audio->getDriverId() != driverPrima)
					p.audio->setDriverId(driverPrima);
				if (p.audio->getDeviceId() != dispositivoPrima)
					p.audio->setDeviceId(dispositivoPrima);
				if (dispositivoPrima >= 0 && p.audio->getDeviceId() == dispositivoPrima) {
					p.audio->setSampleRate(frequenzaPrima);
					p.audio->setBlockSize(bloccoPrima);
				}
			}
			else {
				if (p.midi->getDriverId() != driverPrima)
					p.midi->setDriverId(driverPrima);
				if (p.midi->getDeviceId() != dispositivoPrima)
					p.midi->setDeviceId(dispositivoPrima);
			}
		}
		catch (std::exception&) {
		}
		json_t* r = errore(driverMancato ? "il driver scelto non c'è" : p.audio ? "la scheda audio non si apre: forse è occupata o scollegata" : "la porta MIDI non si apre: forse è occupata o scollegata");
		json_object_set_new(r, "chiesto", testoSano(nomeChiesto.c_str()));
		json_object_set_new(r, "porta", descriviPeriferica(p, (size_t) indice));
		return r;
	}
	json_t* r = riuscito();
	json_object_set_new(r, "porta", descriviPeriferica(p, (size_t) indice));
	return r;
}


// I campi di testo del pannello, come quello del modulo Notes, dalla 2.17.0. Idea e strada da
// RackAccess (GPL 3): i campi si cercano nel pannello in profondità, senza scendere dentro un
// campo, e un campo si ritrova con la sua posizione nell'elenco e col suo segnaposto, che deve
// essere ancora quello. Un campo come quello di Notes prende il testo dal modulo nel suo step,
// che senza finestra nessuno chiama: lo chiama il ponte, prima di leggerlo o di scriverlo.
void trovaCampi(widget::Widget* w, std::vector<ui::TextField*>& campi) {
	for (widget::Widget* figlio : w->children) {
		if (ui::TextField* campo = dynamic_cast<ui::TextField*>(figlio))
			campi.push_back(campo);
		else
			trovaCampi(figlio, campi);
	}
}


std::vector<ui::TextField*> campiDelModulo(engine::Module* m) {
	std::vector<ui::TextField*> campi;
	app::ModuleWidget* mw = APP->scene->rack->getModule(m->id);
	if (mw)
		trovaCampi(mw, campi);
	for (ui::TextField* campo : campi)
		campo->step();
	return campi;
}


// Il testo di un campo password non esce mai dal ponte.
json_t* descriviCampo(ui::TextField* campo, size_t indice) {
	json_t* o = json_object();
	json_object_set_new(o, "indice", json_integer((json_int_t) indice));
	json_object_set_new(o, "etichetta", testoSano(campo->placeholder.c_str()));
	json_object_set_new(o, "multiriga", json_boolean(campo->multiline));
	json_object_set_new(o, "password", json_boolean(campo->password));
	json_object_set_new(o, "testo", testoSano(campo->password ? "" : campo->text.c_str()));
	return o;
}


json_t* cmdCampi(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	std::vector<ui::TextField*> campi = campiDelModulo(m);
	json_t* elenco = json_array();
	for (size_t i = 0; i < campi.size(); i++)
		json_array_append_new(elenco, descriviCampo(campi[i], i));
	json_t* r = riuscito();
	json_object_set_new(r, "campi", elenco);
	return r;
}


// Scrive il testo nel campo come chi lo clicca, scrive e conferma: il campo prende il fuoco,
// riceve il testo con setText, che manda a Rack il cambio, e un passo di step; un campo a una
// riga riceve anche l'azione, come quando si preme Invio; poi perde il fuoco, e fa un altro
// passo. Serve ai campi che passano il testo al modulo solo nello step e solo col fuoco, come
// quelli di stoermelder. La risposta porta il modulo prima e dopo, come la scelta di una voce
// del menu, perché SoundClay ricordi il cambio.
json_t* cmdScriviCampo(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	int64_t indice = intero(richiesta, "indice");
	std::string atteso = testo(richiesta, "etichetta");
	std::string nuovo = testo(richiesta, "testo");
	std::vector<ui::TextField*> campi = campiDelModulo(m);
	if (indice < 0 || (size_t) indice >= campi.size() || campi[(size_t) indice]->placeholder != atteso)
		return errore("il pannello è cambiato: il campo non c'è più");
	ui::TextField* campo = campi[(size_t) indice];
	json_t* prima = m->toJson();
	if (APP->event)
		APP->event->setSelectedWidget(campo);
	campo->setText(nuovo);
	campo->step();
	if (!campo->multiline) {
		widget::EventContext contestoAzione;
		widget::Widget::ActionEvent azione;
		azione.context = &contestoAzione;
		campo->onAction(azione);
	}
	if (APP->event && APP->event->getSelectedWidget() == campo)
		APP->event->setSelectedWidget(NULL);
	campo->step();
	json_t* r = riuscito();
	json_object_set_new(r, "campo", descriviCampo(campo, (size_t) indice));
	json_object_set_new(r, "prima", prima);
	json_object_set_new(r, "modulo", m->toJson());
	return r;
}


// I testi del pannello: caselle dei display, campi di testo ed etichette. Le caselle prendono
// il testo nel loro step, che senza finestra nessuno chiama: lo chiama il ponte, solo su di loro.
// Dalla 2.17.0 anche sui campi di testo, come quello di Notes, e un campo password non si legge.
void raccogliTesti(widget::Widget* w, json_t* elenco) {
	std::string scritto;
	bool trovato = false;
	if (auto* scelta = dynamic_cast<app::LedDisplayChoice*>(w)) {
		scelta->step();
		scritto = scelta->text;
		trovato = true;
	}
	else if (auto* campo = dynamic_cast<ui::TextField*>(w)) {
		campo->step();
		if (!campo->password)
			scritto = campo->text;
		trovato = true;
	}
	else if (auto* etichetta = dynamic_cast<ui::Label*>(w)) {
		scritto = etichetta->text;
		trovato = true;
	}
	if (trovato) {
		if (!scritto.empty())
			json_array_append_new(elenco, testoSano(scritto.c_str()));
		return;
	}
	for (widget::Widget* figlio : w->children)
		raccogliTesti(figlio, elenco);
}


json_t* cmdOsserva(json_t* richiesta) {
	json_t* id = json_object_get(richiesta, "id");
	engine::Module* m = id && json_is_integer(id) ? modulo(richiesta, "id") : NULL;
	osserva(m);
	osservaLuci(m);
	return riuscito();
}


// Il menu del modulo: le voci che lo sviluppatore aggiunge al menu del tasto destro, con
// appendContextMenu, senza quelle che Rack mette a tutti i moduli. Idea e strada da RackAccess
// (GPL 3), che lo legge per qualunque modulo. Il menu si ricostruisce a ogni richiesta, e una
// voce si sceglie col percorso di posizioni, dal menu ai sottomenu, e col suo testo, che deve
// essere ancora quello: se il menu è cambiato, si rifiuta.

// Le voci si misurano in step(), che legge APP->window->vg: senza finestra APP->window è nullo.
// Una finestra finta, tutta a zero, basta: Blendish misura il testo solo se ha un carattere
// caricato, e senza finestra non ne ha mai caricato uno, quindi vg non si usa mai. Si mette solo
// per il tempo della lettura, e si toglie.
// Dalla 2.22.1 anche win punta a qualcosa: i moduli di Sapphire, costruendo il menu, chiedono con
// glfwGetKey se si tiene premuto Shift o Ctrl, e GLFW con una finestra nulla chiude Rack. GLFW, senza
// finestra, non è avviata, e risponde "non premuto" senza guardare; se lo fosse, leggerebbe i tasti da
// questa memoria, tutta a zero, che vuol dire lo stesso.
struct FinestraProvvisoria {
	bool messa = false;
	FinestraProvvisoria() {
		alignas(window::Window) static unsigned char memoria[sizeof(window::Window)];
		alignas(16) static unsigned char finestraGlfw[1 << 16];
		if (!APP->window) {
			std::memset(memoria, 0, sizeof(memoria));
			std::memset(finestraGlfw, 0, sizeof(finestraGlfw));
			APP->window = reinterpret_cast<window::Window*>(memoria);
			APP->window->win = reinterpret_cast<GLFWwindow*>(finestraGlfw);
			messa = true;
		}
	}
	~FinestraProvvisoria() {
		if (messa)
			APP->window = NULL;
	}
};


// I menu costruiti per la lettura, da distruggere alla fine.
struct MenuCostruiti {
	std::vector<ui::Menu*> menu;
	ui::Menu* nuovo(ui::Menu* m) {
		menu.push_back(m);
		return m;
	}
	~MenuCostruiti() {
		for (ui::Menu* m : menu)
			delete m;
	}
};


std::string togli(std::string s, const std::string& pezzo) {
	size_t dove;
	while (!pezzo.empty() && (dove = s.find(pezzo)) != std::string::npos)
		s.erase(dove, pezzo.size());
	return s;
}


std::string ripulito(const std::string& s) {
	size_t inizio = s.find_first_not_of(" \t");
	if (inizio == std::string::npos)
		return "";
	size_t fine = s.find_last_not_of(" \t");
	return s.substr(inizio, fine - inizio + 1);
}


std::string testoDellaVoce(ui::MenuItem* mi) {
	return ripulito(togli(mi->text, "└"));
}


ui::Menu* menuDelModulo(app::ModuleWidget* mw, MenuCostruiti& costruiti) {
	ui::Menu* menu = costruiti.nuovo(new ui::Menu);
	mw->appendContextMenu(menu);
	return menu;
}


// Dalla 2.24.0, seconda parte della issue 21: le voci che lo sviluppatore aggiunge al menu di una manopola o
// di una presa, come Low sensitivity di Sapphire. In Rack, quando arriva a loro, il menu ha già le voci
// comuni, e le manopole di Surge XT cancellano la prima: se ne mette una finta, un'etichetta senza testo, che
// nella lettura si salta. Le voci delle prese di Surge XT invece creano e tolgono cavi di nascosto alla
// griglia, e non si leggono.
ui::Menu* menuDelControllo(app::ModuleWidget* mw, const std::string& tipo, int indice, MenuCostruiti& costruiti) {
	ui::Menu* menu = costruiti.nuovo(new ui::Menu);
	menu->addChild(new ui::MenuLabel);
	if (tipo == "parametro") {
		if (app::ParamWidget* pw = mw->getParam(indice))
			pw->appendContextMenu(menu);
	}
	else if (tipo == "ingresso" || tipo == "uscita") {
		app::PortWidget* presa = tipo == "ingresso" ? mw->getInput(indice) : mw->getOutput(indice);
		if (presa && mw->getModel()->plugin->slug != "SurgeXTRack")
			presa->appendContextMenu(menu);
	}
	else {
		throw Mancante("tipo di controllo sconosciuto: " + tipo);
	}
	return menu;
}


// Il menu chiesto: quello del modulo, o con "controllo", {"tipo", "indice"}, quello di una manopola o di una presa.
ui::Menu* menuRichiesto(app::ModuleWidget* mw, json_t* richiesta, MenuCostruiti& costruiti) {
	json_t* controllo = json_object_get(richiesta, "controllo");
	if (!json_is_object(controllo))
		return menuDelModulo(mw, costruiti);
	return menuDelControllo(mw, testo(controllo, "tipo"), (int) intero(controllo, "indice"), costruiti);
}


json_t* descriviMenu(ui::Menu* menu, MenuCostruiti& costruiti, int profondita);


json_t* descriviVoceDelMenu(widget::Widget* w, MenuCostruiti& costruiti, int profondita) {
	json_t* o = json_object();
	if (dynamic_cast<ui::MenuSeparator*>(w)) {
		json_object_set_new(o, "tipo", json_string("separatore"));
		return o;
	}
	if (ui::MenuLabel* etichetta = dynamic_cast<ui::MenuLabel*>(w)) {
		if (etichetta->text.empty()) {
			json_decref(o);
			return NULL;
		}
		json_object_set_new(o, "tipo", json_string("etichetta"));
		json_object_set_new(o, "testo", testoSano(etichetta->text.c_str()));
		return o;
	}
	if (ui::MenuItem* mi = dynamic_cast<ui::MenuItem*>(w)) {
		// Alcune voci calcolano il segno di spunta in step().
		mi->step();
		std::string testo = testoDellaVoce(mi);
		std::string destra = mi->rightText;
		bool spuntata = destra.find(CHECKMARK_STRING) != std::string::npos;
		destra = ripulito(togli(togli(destra, CHECKMARK_STRING), RIGHT_ARROW));
		ui::Menu* figlio = profondita < 4 ? mi->createChildMenu() : NULL;
		if (figlio)
			costruiti.nuovo(figlio);
		// Alcuni menu hanno voci senza testo, solo decorazione.
		if (testo.empty() && !figlio) {
			json_decref(o);
			return NULL;
		}
		json_object_set_new(o, "tipo", json_string(figlio ? "sottomenu" : "voce"));
		json_object_set_new(o, "testo", testoSano(testo.c_str()));
		if (!destra.empty())
			json_object_set_new(o, "destra", testoSano(destra.c_str()));
		if (spuntata)
			json_object_set_new(o, "spuntata", json_true());
		if (mi->disabled)
			json_object_set_new(o, "disabilitata", json_true());
		if (figlio)
			json_object_set_new(o, "voci", descriviMenu(figlio, costruiti, profondita + 1));
		return o;
	}
	if (ui::Slider* cursore = dynamic_cast<ui::Slider*>(w)) {
		Quantity* q = cursore->quantity;
		if (!q) {
			json_decref(o);
			return NULL;
		}
		json_object_set_new(o, "tipo", json_string("cursore"));
		json_object_set_new(o, "testo", testoSano(q->getLabel().c_str()));
		json_object_set_new(o, "valore", testoSano(q->getDisplayValueString().c_str()));
		json_object_set_new(o, "unita", testoSano(q->getUnit().c_str()));
		json_object_set_new(o, "completo", testoSano(q->getString().c_str()));
		return o;
	}
	if (ui::TextField* campo = dynamic_cast<ui::TextField*>(w)) {
		json_object_set_new(o, "tipo", json_string("campo"));
		json_object_set_new(o, "testo", testoSano(campo->placeholder.c_str()));
		json_object_set_new(o, "valore", testoSano(campo->password ? "" : campo->text.c_str()));
		return o;
	}
	json_decref(o);
	return NULL;
}


json_t* descriviMenu(ui::Menu* menu, MenuCostruiti& costruiti, int profondita) {
	json_t* voci = json_array();
	int posto = 0;
	for (widget::Widget* w : menu->children) {
		json_t* v = descriviVoceDelMenu(w, costruiti, profondita);
		if (v) {
			json_object_set_new(v, "posto", json_integer(posto));
			json_array_append_new(voci, v);
		}
		posto++;
	}
	return voci;
}


app::ModuleWidget* pannello(engine::Module* m) {
	app::ModuleWidget* mw = APP->scene->rack->getModule(m->id);
	if (!mw)
		throw Mancante("il modulo " + std::to_string(m->id) + " non ha un pannello");
	return mw;
}


json_t* cmdMenu(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	app::ModuleWidget* mw = pannello(m);
	FinestraProvvisoria finestra;
	MenuCostruiti costruiti;
	ui::Menu* menu = menuRichiesto(mw, richiesta, costruiti);
	json_t* r = riuscito();
	json_object_set_new(r, "voci", descriviMenu(menu, costruiti, 0));
	return r;
}


// Dalla 2.24.0: quali manopole e quali prese hanno voci loro, chiesto una volta quando si apre il Fronte.
json_t* cmdMenuDeiControlli(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	app::ModuleWidget* mw = pannello(m);
	FinestraProvvisoria finestra;
	json_t* controlli = json_array();
	auto guarda = [&](const char* tipo, size_t quanti) {
		for (size_t i = 0; i < quanti; i++) {
			MenuCostruiti costruiti;
			json_t* voci = descriviMenu(menuDelControllo(mw, tipo, (int) i, costruiti), costruiti, 0);
			bool sue = false;
			size_t posto;
			json_t* voce;
			json_array_foreach(voci, posto, voce) {
				const char* che = json_string_value(json_object_get(voce, "tipo"));
				sue = sue || (che && std::strcmp(che, "separatore") != 0 && std::strcmp(che, "etichetta") != 0);
			}
			json_decref(voci);
			if (!sue)
				continue;
			json_t* o = json_object();
			json_object_set_new(o, "tipo", json_string(tipo));
			json_object_set_new(o, "indice", json_integer((json_int_t) i));
			json_array_append_new(controlli, o);
		}
	};
	guarda("parametro", m->params.size());
	guarda("ingresso", m->inputs.size());
	guarda("uscita", m->outputs.size());
	json_t* r = riuscito();
	json_object_set_new(r, "controlli", controlli);
	return r;
}


widget::Widget* figlioAlPosto(ui::Menu* menu, int posto) {
	if (posto < 0 || posto >= (int) menu->children.size())
		return NULL;
	auto it = menu->children.begin();
	std::advance(it, posto);
	return *it;
}


// Sceglie una voce: percorso è la lista dei posti, dal menu del modulo fino alla voce; testo è
// il testo che la voce deve avere. Per un cursore o un campo c'è anche valore, il testo da
// scrivere. Risponde col modulo, come Rack lo scrive nella patch, e col menu di nuovo.
// Dalla 2.14.0: Initialize e Randomize del menu di Rack, che chiamano il motore come qui. La
// risposta porta il modulo prima e dopo, come scegli_menu: SoundClay ricorda quello che è
// cambiato, e annullando lo rimette.
json_t* cmdInizializza(json_t* richiesta, bool casuali) {
	engine::Module* m = modulo(richiesta, "id");
	if (eIlPonte(m))
		return errore("il ponte non si inizializza");
	json_t* prima = m->toJson();
	if (casuali)
		APP->engine->randomizeModule(m);
	else
		APP->engine->resetModule(m);
	passoDiTransit(APP->scene->rack->getModule(m->id));
	json_t* r = riuscito();
	json_object_set_new(r, "prima", prima);
	json_object_set_new(r, "modulo", m->toJson());
	return r;
}


// Dalla 2.14.0: spegne il modulo senza toglierlo, il bypass di Rack, o lo riaccende con
// "spento": false. Spento, il modulo non calcola, e le uscite che il suo sviluppatore ha
// legato a un ingresso ripetono quell'ingresso.
json_t* cmdSpegni(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	if (eIlPonte(m))
		return errore("il ponte non si spegne");
	json_t* spento = json_object_get(richiesta, "spento");
	APP->engine->bypassModule(m, !spento || json_is_true(spento));
	json_t* r = riuscito();
	json_object_set_new(r, "spento", json_boolean(m->isBypassed()));
	return r;
}


// Dalla 2.15.0: incolla sul modulo lo stato di un altro dello stesso tipo, come Paste di Rack
// sul modulo: parametri e dati. SoundClay manda il modulo senza le porte audio e MIDI, che
// restano quelle del modulo d'arrivo; l'id, i vicini, la posizione e il bypass non si toccano.
// La risposta porta il modulo prima e dopo, come scegli_menu.
json_t* cmdIncolla(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	if (eIlPonte(m))
		return errore("sul ponte non si incolla");
	json_t* statoJ = argomento(richiesta, "json");
	if (!json_is_object(statoJ))
		return errore("json deve essere il modulo da incollare");
	std::string pluginSlug = testo(statoJ, "plugin");
	std::string modelloSlug = testo(statoJ, "model");
	if (pluginSlug != m->model->plugin->slug || modelloSlug != m->model->slug)
		return errore("il modulo è diverso: " + pluginSlug + " " + modelloSlug);
	json_t* copia = json_deep_copy(statoJ);
	for (const char* chiave : {"id", "leftModuleId", "rightModuleId", "pos", "bypass"})
		json_object_del(copia, chiave);
	json_t* prima = m->toJson();
	try {
		APP->engine->moduleFromJson(m, copia);
	}
	catch (std::exception& e) {
		json_decref(copia);
		json_decref(prima);
		return errore(std::string("stato non incollato: ") + e.what());
	}
	json_decref(copia);
	passoDiTransit(APP->scene->rack->getModule(m->id));
	json_t* r = riuscito();
	json_object_set_new(r, "prima", prima);
	json_object_set_new(r, "modulo", m->toJson());
	return r;
}


// Dal 2.22.0: la voce con quel testo, se nel menu ce n'è una sola. Nei menu che cambiano da soli, come i
// programmi della Sorgente app, fra la lettura e la scelta una voce può scorrere di posto.
ui::MenuItem* voceColTesto(ui::Menu* menu, const std::string& atteso) {
	ui::MenuItem* trovata = NULL;
	for (widget::Widget* figlio : menu->children) {
		ui::MenuItem* mi = dynamic_cast<ui::MenuItem*>(figlio);
		if (!mi)
			continue;
		mi->step();
		if (testoDellaVoce(mi) != atteso)
			continue;
		if (trovata)
			return NULL;
		trovata = mi;
	}
	return trovata;
}


// Il modulo com'è dopo una scelta. Tanti la eseguono subito, ma qualcuno, come Groovebox di voxglitch, la segna
// e la fa al campione dopo, nel filo dell'audio: se è ancora uguale a prima si aspetta che il motore sia andato
// avanti di due blocchi, un decimo di secondo al massimo, e si guarda di nuovo.
json_t* moduloDopo(engine::Module* m, json_t* prima) {
	json_t* dopo = m->toJson();
	if (!json_equal(prima, dopo))
		return dopo;
	int64_t blocco = APP->engine->getBlock();
	for (int volte = 0; volte < 20 && APP->engine->getBlock() < blocco + 2; volte++)
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	json_decref(dopo);
	return m->toJson();
}


json_t* cmdScegliMenu(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	app::ModuleWidget* mw = pannello(m);
	json_t* percorso = argomento(richiesta, "percorso");
	std::string atteso = testo(richiesta, "testo");
	if (!json_is_array(percorso) || json_array_size(percorso) == 0)
		return errore("percorso deve essere una lista di posti");
	FinestraProvvisoria finestra;
	// Il modulo prima della scelta: SoundClay confronta e ricorda solo quello che è cambiato. Si
	// prende al momento della scelta, quando i controlli sono passati.
	json_t* prima = NULL;
	{
		MenuCostruiti costruiti;
		ui::Menu* menu = menuRichiesto(mw, richiesta, costruiti);
		size_t quanti = json_array_size(percorso);
		widget::Widget* w = NULL;
		for (size_t i = 0; i < quanti; i++) {
			json_t* p = json_array_get(percorso, i);
			if (!json_is_integer(p))
				return errore("percorso deve essere una lista di posti");
			w = figlioAlPosto(menu, (int) json_integer_value(p));
			if (i + 1 == quanti) {
				ui::MenuItem* mi = dynamic_cast<ui::MenuItem*>(w);
				if (mi)
					mi->step();
				if (!w || (mi && testoDellaVoce(mi) != atteso)) {
					if (ui::MenuItem* spostata = voceColTesto(menu, atteso))
						w = spostata;
				}
			}
			if (!w)
				return errore("il menu è cambiato: la voce non c'è più");
			if (i + 1 < quanti) {
				ui::MenuItem* mi = dynamic_cast<ui::MenuItem*>(w);
				ui::Menu* figlio = mi ? mi->createChildMenu() : NULL;
				if (!figlio)
					return errore("il menu è cambiato: il sottomenu non c'è più");
				menu = costruiti.nuovo(figlio);
			}
		}
		if (ui::MenuItem* mi = dynamic_cast<ui::MenuItem*>(w)) {
			mi->step();
			if (testoDellaVoce(mi) != atteso)
				return errore("il menu è cambiato: al posto di " + atteso + " c'è " + testoDellaVoce(mi));
			if (mi->disabled)
				return errore("la voce " + atteso + " non è disponibile");
			prima = m->toJson();
			mi->doAction();
		}
		else if (ui::Slider* cursore = dynamic_cast<ui::Slider*>(w)) {
			if (!cursore->quantity || cursore->quantity->getLabel() != atteso)
				return errore("il menu è cambiato: il cursore " + atteso + " non c'è più");
			std::string valore = testo(richiesta, "valore");
			prima = m->toJson();
			cursore->quantity->setDisplayValueString(valore);
		}
		else if (ui::TextField* campo = dynamic_cast<ui::TextField*>(w)) {
			if (campo->placeholder != atteso)
				return errore("il menu è cambiato: il campo " + atteso + " non c'è più");
			std::string valore = testo(richiesta, "valore");
			prima = m->toJson();
			campo->setText(valore);
			widget::EventContext contestoAzione;
			widget::Widget::ActionEvent azione;
			azione.context = &contestoAzione;
			campo->onAction(azione);
		}
		else {
			return errore("al posto indicato non c'è una voce da scegliere");
		}
	}
	json_t* r = riuscito();
	json_object_set_new(r, "prima", prima);
	json_object_set_new(r, "modulo", moduloDopo(m, prima));
	MenuCostruiti costruiti;
	json_object_set_new(r, "voci", descriviMenu(menuRichiesto(mw, richiesta, costruiti), costruiti, 0));
	return r;
}


// Dalla 2.24.0: i segnali delle prese di un modulo. Con "comincia" è una misura nuova: se il modulo non era già
// osservato, per esempio dal Fronte aperto, completa è falso, e chi chiama aspetta qualche decimo di secondo e
// richiede. Chi ha finito dice con osserva quale modulo guardare, o nessuno, e il filo dell'audio smette. Con
// "attacca", l'indice di un'uscita senza cavo, la misura si fa col cavo di prova, che resta fino alla prima
// lettura completa, o a quella con "ultima".
json_t* cmdSegnali(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	json_t* attacca = json_object_get(richiesta, "attacca");
	if (json_is_true(json_object_get(richiesta, "comincia")))
		staccaIlCavoDiProva();
	if (json_is_integer(attacca)) {
		staccaIlCavoDiProva();
		int64_t uscita = json_integer_value(attacca);
		if (uscita < 0 || uscita >= (int64_t) m->outputs.size())
			return errore("uscita " + std::to_string(uscita) + " inesistente");
		if (!m->outputs[uscita].isConnected() && !eIlPonte(m))
			attaccaIlCavoDiProva(m, (int) uscita);
	}
	double durata = 0.0;
	bool completa = false;
	json_t* prese = descriviSegnali(m, json_is_true(json_object_get(richiesta, "tutte")), durata, completa);
	if (completa || json_is_true(json_object_get(richiesta, "ultima")))
		staccaIlCavoDiProva();
	osserva(m);
	json_t* r = riuscito();
	json_object_set_new(r, "prese", prese);
	json_object_set_new(r, "durata", reale(durata));
	json_object_set_new(r, "completa", json_boolean(completa));
	return r;
}


// Dalla 2.25.0: la playlist di un Player, con le durate e i brani che non si leggono; con "vai", l'id di un brano,
// lo fa partire.
json_t* cmdPlayer(json_t* richiesta) {
	json_t* stato = playerStato(modulo(richiesta, "id"), json_object_get(richiesta, "vai"), json_is_true(json_object_get(richiesta, "mescola")));
	if (!stato)
		return errore("il modulo non è un Player");
	json_t* r = riuscito();
	json_object_set_new(r, "player", stato);
	return r;
}


struct LedDelPannello {
	// Le luci del motore, una per colore, e i loro colori: due LED disegnati nello stesso punto sono uno solo.
	std::vector<int> luci;
	std::vector<ColoreLed> basi;
	math::Vec centro;
	std::string nome;
	app::ParamWidget* parametro = NULL;
	app::PortWidget* presa = NULL;
};


void trovaLed(widget::Widget* w, math::Vec origine, app::ParamWidget* parametro, app::PortWidget* presa, engine::Module* m, std::vector<LedDelPannello>& trovati) {
	if (!w->visible)
		return;
	if (auto* p = dynamic_cast<app::ParamWidget*>(w))
		parametro = p;
	if (auto* p = dynamic_cast<app::PortWidget*>(w))
		presa = p;
	math::Vec qui = origine.plus(w->box.pos);
	auto* luce = dynamic_cast<app::ModuleLightWidget*>(w);
	int prima = luce ? luce->firstLightId : -1;
	if (luce && luce->module == m && prima >= 0 && luce->getNumColors() > 0 && prima + luce->getNumColors() <= (int) m->lights.size()) {
		LedDelPannello led;
		for (int c = 0; c < luce->getNumColors(); c++) {
			led.luci.push_back(prima + c);
			led.basi.push_back(ColoreLed(luce->baseColors[c].r, luce->baseColors[c].g, luce->baseColors[c].b));
		}
		led.centro = qui.plus(w->box.size.div(2.f));
		led.parametro = parametro;
		led.presa = presa;
		if (prima < (int) m->lightInfos.size() && m->lightInfos[prima])
			led.nome = m->lightInfos[prima]->name;
		LedDelPannello* uguale = NULL;
		for (LedDelPannello& altro : trovati) {
			// La stessa luce, disegnata due volte, o due luci una sull'altra.
			if (std::find(altro.luci.begin(), altro.luci.end(), prima) != altro.luci.end() || altro.centro.minus(led.centro).norm() < 1.5f)
				uguale = &altro;
		}
		if (uguale) {
			for (size_t c = 0; c < led.luci.size(); c++) {
				if (std::find(uguale->luci.begin(), uguale->luci.end(), led.luci[c]) != uguale->luci.end())
					continue;
				uguale->luci.push_back(led.luci[c]);
				uguale->basi.push_back(led.basi[c]);
			}
			if (uguale->nome.empty())
				uguale->nome = led.nome;
			if (!uguale->parametro)
				uguale->parametro = led.parametro;
			if (!uguale->presa)
				uguale->presa = led.presa;
		}
		else
			trovati.push_back(led);
	}
	for (widget::Widget* figlio : w->children)
		trovaLed(figlio, qui, parametro, presa, m, trovati);
}


// Il rettangolo di un controllo o di una presa sul pannello, anche se sta dentro un altro contenitore.
math::Rect sulPannello(widget::Widget* w, app::ModuleWidget* mw) {
	return math::Rect(w->getRelativeOffset(math::Vec(), mw), w->box.size);
}


// Il controllo su cui il LED è disegnato, anche se non ne è figlio: il LED di un pulsante spesso gli sta solo sopra.
app::ParamWidget* sottoIlLed(const LedDelPannello& led, app::ModuleWidget* mw) {
	if (led.parametro || led.presa)
		return led.parametro;
	for (app::ParamWidget* p : mw->getParams())
		if (p->visible && sulPannello(p, mw).contains(led.centro))
			return p;
	return NULL;
}


bool haLed(engine::Module* m, app::ModuleWidget* mw) {
	std::vector<LedDelPannello> led;
	for (widget::Widget* figlio : mw->children)
		trovaLed(figlio, math::Vec(), NULL, NULL, m, led);
	for (const LedDelPannello& l : led)
		if (!sottoIlLed(l, mw))
			return true;
	return false;
}


json_t* testoColore(const ColoreLed& c) {
	return json_string(string::f("#%02x%02x%02x", (int) std::lround(luceValida(c.r) * 255), (int) std::lround(luceValida(c.g) * 255),
		(int) std::lround(luceValida(c.b) * 255)).c_str());
}


// Un controllo o una presa del pannello, come li dice SoundClay: tipo, indice e nome di Rack.
json_t* descriviVicino(engine::Module* m, app::ParamWidget* parametro, app::PortWidget* presa) {
	json_t* o = json_object();
	int indice = parametro ? parametro->paramId : presa->portId;
	std::string nome;
	const char* tipo = "parametro";
	if (parametro) {
		if (indice >= 0 && indice < (int) m->paramQuantities.size() && m->paramQuantities[indice])
			nome = m->paramQuantities[indice]->getLabel();
	}
	else {
		bool ingresso = presa->type == engine::Port::INPUT;
		std::vector<engine::PortInfo*>& nomi = ingresso ? m->inputInfos : m->outputInfos;
		tipo = ingresso ? "ingresso" : "uscita";
		if (indice >= 0 && indice < (int) nomi.size() && nomi[indice])
			nome = nomi[indice]->getName();
	}
	json_object_set_new(o, "tipo", json_string(tipo));
	json_object_set_new(o, "indice", json_integer(indice));
	json_object_set_new(o, "nome", testoSano(nome.c_str()));
	return o;
}


// I LED del pannello, ognuno col suo posto, il controllo su cui sta e quello che ha fatto negli ultimi secondi. Di
// un LED senza nome si dice il controllo più vicino solo se è vicino davvero, e nessun altro lo è altrettanto. In
// fondo le luci col nome che sul pannello non sono LED di Rack, senza posto e senza colore. completi dice se la
// misura basta: se un LED ha cominciato a cambiare si aspetta di vedere tre lampi, finché c'è nastro. Se però a
// cambiare una volta sola sono in tanti, e uno alla volta come i passi di un sequencer, non si aspetta che ognuno torni.
json_t* descriviLed(engine::Module* m, app::ModuleWidget* mw, bool& completi) {
	std::vector<LedDelPannello> led;
	if (mw)
		for (widget::Widget* figlio : mw->children)
			trovaLed(figlio, math::Vec(), NULL, NULL, m, led);
	size_t disegnati = led.size();
	std::vector<bool> viste(m->lights.size(), false);
	for (const LedDelPannello& l : led)
		for (int luce : l.luci)
			viste[luce] = true;
	for (size_t i = 0; i < m->lightInfos.size() && i < m->lights.size(); i++) {
		if (viste[i] || !m->lightInfos[i] || m->lightInfos[i]->name.empty())
			continue;
		LedDelPannello l;
		l.nome = m->lightInfos[i]->name;
		// Una luce a colori ne occupa più di una, e il nome ce l'ha la prima.
		for (size_t j = i; j < m->lights.size() && j < i + 3 && !viste[j] && (j == i || j >= m->lightInfos.size() || !m->lightInfos[j]); j++) {
			l.luci.push_back((int) j);
			l.basi.push_back(ColoreLed(1.f, 1.f, 1.f));
		}
		led.push_back(l);
	}

	std::shared_ptr<NastroLuci> nastro = osservatore.luci;
	if (nastro && (nastro->modulo != m || nastro->larga != m->lights.size()))
		nastro.reset();
	int64_t scritte = nastro ? nastro->scritte.load(std::memory_order_acquire) : 0;
	int64_t quante = nastro ? std::min<int64_t>(scritte, nastro->finestra) : 0;
	double alSecondo = nastro ? nastro->campionamento / nastro->passo : RIGHE_AL_SECONDO;
	double durata = quante / alSecondo;
	int64_t dopo = nastro ? std::min(quante, scritte - nastro->cambio) : 0;
	int lenti = 0, corrono = 0;
	bool basta = durata >= LUCI_BASTANO;
	std::vector<std::pair<double, double>> passi;
	json_t* elenco = json_array();
	for (size_t n = 0; n < led.size(); n++) {
		const LedDelPannello& l = led[n];
		size_t larga = l.luci.size();
		std::vector<float> campioni;
		campioni.reserve(std::max<int64_t>(1, quante) * larga);
		for (int64_t i = 0; i < quante; i++)
			for (int luce : l.luci)
				campioni.push_back(nastro->campioni[((scritte - quante + i) % nastro->righe) * nastro->larga + luce]);
		// Senza nastro si dice solo com'è adesso.
		if (quante == 0)
			for (int luce : l.luci)
				campioni.push_back(m->isBypassed() ? 0.f : m->lights[luce].getBrightness());
		size_t righe = campioni.size() / larga;
		AnalisiLed a = analizzaLed(campioni.data(), righe, l.basi, alSecondo);
		double guardato = durata;
		if (dopo < quante && a.salite + a.discese >= 2) {
			size_t sue = std::max<int64_t>(1, dopo);
			a = analizzaLed(campioni.data() + (righe - sue) * larga, sue, l.basi, alSecondo);
			guardato = dopo / alSecondo;
		}
		basta = basta && guardato >= LUCI_BASTANO;
		if (a.massimo - a.minimo >= LED_CAMBIA && a.salite < 3 && a.discese < 3 && guardato < FINESTRA_LUCI - 0.05) {
			lenti++;
			if (a.salite < 2 && a.discese < 2) {
				corrono++;
				passi.insert(passi.end(), a.accensioni.begin(), a.accensioni.end());
			}
		}
		json_t* o = json_object();
		json_object_set_new(o, "nome", testoSano(l.nome.c_str()));
		json_t* basi = json_array();
		for (size_t c = 0; c < larga && n < disegnati; c++)
			json_array_append_new(basi, testoColore(l.basi[c]));
		json_object_set_new(o, "basi", basi);
		json_object_set_new(o, "adesso", reale(a.adesso));
		json_object_set_new(o, "min", reale(a.minimo));
		json_object_set_new(o, "max", reale(a.massimo));
		json_object_set_new(o, "mosso", reale(a.mosso));
		json_object_set_new(o, "min_ora", reale(a.minimoOra));
		json_object_set_new(o, "max_ora", reale(a.massimoOra));
		json_object_set_new(o, "intervalli", json_integer(a.intervalli));
		json_object_set_new(o, "frequenza", a.frequenza > 0.0 ? reale(a.frequenza) : json_null());
		json_object_set_new(o, "regolare", json_boolean(a.regolare));
		json_object_set_new(o, "cambiato_da", a.cambiatoDa >= 0.0 ? reale(a.cambiatoDa) : json_null());
		// Quando è stato acceso serve a riconoscere una luce che corre lungo una fila: di chi lampeggia fitto non serve.
		json_t* accensioni = json_array();
		for (size_t k = 0; k < a.accensioni.size() && a.accensioni.size() <= 40; k++) {
			json_t* tratto = json_array();
			json_array_append_new(tratto, reale(a.accensioni[k].first));
			json_array_append_new(tratto, reale(a.accensioni[k].second));
			json_array_append_new(accensioni, tratto);
		}
		json_object_set_new(o, "accensioni", accensioni);
		json_t* colori = json_array();
		for (size_t k = 0; k < a.colori.size() && n < disegnati; k++)
			json_array_append_new(colori, testoColore(a.colori[k].colore));
		json_object_set_new(o, "colori", colori);
		json_object_set_new(o, "cambi_di_colore", json_integer(a.cambiDiColore));
		json_object_set_new(o, "colore_da", a.coloreDa >= 0.0 ? reale(a.coloreDa) : json_null());
		json_object_set_new(o, "colore", a.acceso && n < disegnati ? testoColore(a.colore) : json_null());
		app::ParamWidget* parametro = l.parametro;
		app::ParamWidget* vicinoParametro = NULL;
		app::PortWidget* vicinaPresa = NULL;
		if (n < disegnati && mw) {
			json_object_set_new(o, "x", reale(l.centro.x));
			json_object_set_new(o, "y", reale(l.centro.y));
			float prima = INFINITY, seconda = INFINITY;
			auto misura = [&](widget::Widget* w, app::ParamWidget* p, app::PortWidget* presa) {
				float quanto = sulPannello(w, mw).getCenter().minus(l.centro).norm();
				if (quanto < prima) {
					seconda = prima;
					prima = quanto;
					vicinoParametro = p;
					vicinaPresa = presa;
				}
				else
					seconda = std::min(seconda, quanto);
			};
			parametro = sottoIlLed(l, mw);
			for (app::ParamWidget* p : mw->getParams())
				if (p->visible)
					misura(p, p, NULL);
			for (app::PortWidget* p : mw->getPorts())
				if (p->visible)
					misura(p, NULL, p);
			if (prima > 30.f || seconda < prima * 1.3f) {
				vicinoParametro = NULL;
				vicinaPresa = NULL;
			}
		}
		json_object_set_new(o, "controllo", parametro || l.presa ? descriviVicino(m, parametro, l.presa) : json_null());
		json_object_set_new(o, "vicino", vicinoParametro || vicinaPresa ? descriviVicino(m, vicinoParametro, vicinaPresa) : json_null());
		json_array_append_new(elenco, o);
	}
	std::sort(passi.rbegin(), passi.rend());
	bool unoAllaVolta = corrono > 2;
	for (size_t i = 1; i < passi.size(); i++)
		unoAllaVolta = unoAllaVolta && passi[i].first <= passi[i - 1].second + 0.08;
	completi = led.empty() || (basta && (lenti == 0 || unoAllaVolta));
	return elenco;
}


json_t* cmdLetture(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	json_t* scelta = json_object_get(richiesta, "osserva");
	double durata = 0.0;
	bool completa = false;
	json_t* prese = descriviSegnali(m, false, durata, completa);
	bool osservaTutto = !scelta || json_is_true(scelta);
	if (osservaTutto)
		osserva(m);
	json_t* testi = json_array();
	app::ModuleWidget* mw = APP->scene->rack->getModule(m->id);
	bool completi = false;
	json_t* led = descriviLed(m, mw, completi);
	if (osservaTutto || json_is_true(json_object_get(richiesta, "led")))
		osservaLuci(m);
	if (mw)
		for (widget::Widget* figlio : mw->children)
			raccogliTesti(figlio, testi);
	json_t* r = riuscito();
	json_object_set_new(r, "testi", testi);
	json_object_set_new(r, "led", led);
	json_object_set_new(r, "led_completi", json_boolean(completi));
	json_object_set_new(r, "largo", reale(mw ? mw->box.size.x : 0.0));
	json_object_set_new(r, "alto", reale(mw ? mw->box.size.y : 0.0));
	json_object_set_new(r, "prese", prese);
	json_object_set_new(r, "completa", json_boolean(completa));
	return r;
}


// La patch intera, come Rack la scriverebbe in patch.json: moduli col loro stato, posizioni e cavi.
// SoundClay ne fa i suoi preset, togliendo il ponte.
json_t* cmdEsporta(json_t*) {
	// Come fa Rack prima di salvare: ogni modulo riceve l'evento Save, e mette in ordine quello
	// che scrive nella patch.
	APP->engine->prepareSave();
	json_t* r = riuscito();
	json_object_set_new(r, "patch", APP->patch->toJson());
	return r;
}


// Una nota della tastiera virtuale, al driver SoundClay: nota da 0 a 127, velocita da 0 a 127,
// dove 0 la spegne, canale da 0 a 15, se manca 0.
json_t* cmdNota(json_t* richiesta) {
	int64_t nota = intero(richiesta, "nota");
	int64_t velocita = intero(richiesta, "velocita");
	json_t* canaleJ = json_object_get(richiesta, "canale");
	int64_t canale = json_is_integer(canaleJ) ? json_integer_value(canaleJ) : 0;
	if (nota < 0 || nota > 127 || velocita < 0 || velocita > 127 || canale < 0 || canale > 15)
		return errore("nota, velocita o canale fuori dai limiti");
	tastieraNota((int) nota, (int) velocita, (int) canale);
	return riuscito();
}


// Un messaggio MIDI per SoundClay keyboard: byte è un elenco da uno a tre numeri da 0 a 255, il
// primo uno stato, come [224, 0, 64] per il pitch bend al centro sul canale 1.
json_t* cmdMessaggio(json_t* richiesta) {
	json_t* byteJ = json_object_get(richiesta, "byte");
	if (!json_is_array(byteJ) || json_array_size(byteJ) < 1 || json_array_size(byteJ) > 3)
		return errore("byte deve essere un elenco da uno a tre numeri");
	std::vector<uint8_t> byte;
	for (size_t i = 0; i < json_array_size(byteJ); i++) {
		json_t* b = json_array_get(byteJ, i);
		if (!json_is_integer(b) || json_integer_value(b) < 0 || json_integer_value(b) > 255)
			return errore("byte fuori dai limiti");
		byte.push_back((uint8_t) json_integer_value(b));
	}
	if (byte[0] < 0x80)
		return errore("il primo byte deve essere uno stato");
	// Dopo lo stato vengono i dati, che hanno sette bit: un numero più alto sarebbe un altro stato.
	for (size_t i = 1; i < byte.size(); i++)
		if (byte[i] > 0x7f)
			return errore("i byte di dati vanno da 0 a 127");
	tastieraMessaggio(byte);
	return riuscito();
}


// Il pulsante Record del VCV Recorder, dal ponte 2.11.0. Il Recorder non legge il suo parametro
// Record: accende e spegne soltanto al clic del mouse sul pulsante, in onDragStart, che prima
// apre il dialogo del file se il file non c'è o la sua cartella manca. Senza finestra quel
// dialogo bloccherebbe Rack, perciò il ponte controlla il file prima, e poi simula il clic col
// tasto sinistro, come la mano sul pannello. Il Recorder cambia stato al passo seguente del
// motore: la risposta dice se registrava prima del clic, con la luce rossa del pulsante.
const int LUCE_DEL_RECORDER = 12;


bool eIlRecorder(engine::Module* m) {
	return m && m->model && m->model->plugin && m->model->plugin->slug == "VCV-Recorder" && m->model->slug == "Recorder";
}


bool registraGia(engine::Module* m) {
	return (int) m->lights.size() > LUCE_DEL_RECORDER && m->lights[LUCE_DEL_RECORDER].getBrightness() > 0.5f;
}


json_t* cmdRegistra(json_t* richiesta) {
	engine::Module* m = modulo(richiesta, "id");
	if (!eIlRecorder(m))
		return errore("il modulo non è un VCV Recorder");
	bool registrava = registraGia(m);
	json_t* premi = json_object_get(richiesta, "premi");
	if (!premi || json_is_true(premi)) {
		// Dal sorgente del Recorder: col Gate collegato il pulsante non conta più niente.
		if (m->inputs.size() > 0 && m->inputs[0].isConnected())
			return errore("lo comanda il cavo nel suo Gate");
		std::string file;
		json_t* dati = m->dataToJson();
		json_t* pathJ = dati ? json_object_get(dati, "path") : NULL;
		if (json_is_string(pathJ))
			file = json_string_value(pathJ);
		if (dati)
			json_decref(dati);
		if (!registrava && (file.empty() || system::getFilename(file).empty() || !system::isDirectory(system::getDirectory(file))))
			return errore("il Recorder non ha un file in una cartella che esiste");
		app::ModuleWidget* mw = APP->scene->rack->getModule(m->id);
		app::ParamWidget* pw = mw ? mw->getParam(1) : NULL;
		if (!pw)
			return errore("il Recorder non ha il pulsante Record");
		widget::Widget::DragStartEvent inizio;
		inizio.button = GLFW_MOUSE_BUTTON_LEFT;
		pw->onDragStart(inizio);
		widget::Widget::DragEndEvent fine;
		fine.button = GLFW_MOUSE_BUTTON_LEFT;
		pw->onDragEnd(fine);
	}
	json_t* r = riuscito();
	json_object_set_new(r, "registrava", json_boolean(registrava));
	json_object_set_new(r, "dal_gate", json_boolean(m->inputs.size() > 0 && m->inputs[0].isConnected()));
	return r;
}


// La tastiera MIDI vera che SoundClay keyboard raccoglie: driver e dispositivo la scelgono,
// dispositivo -1 la lascia, senza argomenti si legge soltanto. Risponde con la tastiera in uso e
// con i dispositivi d'ingresso che si possono scegliere.
json_t* cmdTastiera(json_t* richiesta) {
	json_t* stato = tastieraInoltro(json_object_get(richiesta, "driver"), json_object_get(richiesta, "dispositivo"),
		json_is_true(json_object_get(richiesta, "ricorda")));
	json_t* r = riuscito();
	json_object_set_new(r, "tastiera", stato);
	return r;
}


// Dalla 2.16.0: l'ascolto per imparare una mappatura o una cella. ascolta con "acceso" vero
// comincia, dimenticando quello che aveva sentito; con falso smette. ascoltato dice il primo CC
// e la prima nota suonata passati da SoundClay keyboard, dalla tastiera virtuale o dalla vera, e dalla
// 2.23.0 da qualunque apparecchio collegato: controller li apre appena si comincia ad ascoltare.
json_t* cmdAscolta(json_t* richiesta) {
	json_t* accesoJ = json_object_get(richiesta, "acceso");
	tastieraAscolta(!accesoJ || json_is_true(accesoJ));
	json_t* r = riuscito();
	json_object_set_new(r, "ascoltato", tastieraAscoltato());
	return r;
}


json_t* cmdAscoltato(json_t*) {
	json_t* r = riuscito();
	json_object_set_new(r, "ascoltato", tastieraAscoltato());
	return r;
}


// Dalla 2.23.0: gli apparecchi MIDI collegati, per SoundClay controller. esclusi sono i nomi di quelli da non
// aprire; loopback, per le prove, conta anche quelli di Rack.
json_t* cmdController(json_t* richiesta) {
	json_t* r = riuscito();
	json_object_set_new(r, "controller", controllerAggiorna(json_object_get(richiesta, "esclusi"), json_is_true(json_object_get(richiesta, "loopback"))));
	return r;
}


json_t* comando(json_t* richiesta) {
	json_t* cmdJ = json_object_get(richiesta, "cmd");
	if (!json_is_string(cmdJ))
		return errore("manca cmd");
	std::string cmd = json_string_value(cmdJ);
	// Il cavo di prova vive solo fra due comandi segnali: le note e i messaggi che non guardano la patch lo
	// lasciano, tutti gli altri lo tolgono prima.
	if (cavoDiProva.id >= 0) {
		bool resta = false;
		for (const char* lascia : {"segnali", "nota", "messaggio", "carico", "ping", "tastiera", "ascolta", "ascoltato", "controller"})
			resta = resta || cmd == lascia;
		if (!resta)
			staccaIlCavoDiProva();
	}
	if (cmd == "ping") return cmdPing(richiesta);
	if (cmd == "stato") return cmdStato(richiesta);
	if (cmd == "carico") return cmdCarico(richiesta);
	if (cmd == "motore") return cmdMotore(richiesta);
	if (cmd == "catalogo") return cmdCatalogo(richiesta);
	if (cmd == "descrivi") return cmdDescrivi(richiesta);
	if (cmd == "moduli") return cmdModuli(richiesta);
	if (cmd == "cavi") return cmdCavi(richiesta);
	if (cmd == "info") return cmdInfo(richiesta);
	if (cmd == "aggiungi") return cmdAggiungi(richiesta);
	if (cmd == "togli") return cmdTogli(richiesta);
	if (cmd == "sposta") return cmdSposta(richiesta);
	if (cmd == "disponi") return cmdDisponi(richiesta);
	if (cmd == "param") return cmdParam(richiesta);
	if (cmd == "collega") return dopoUnCavo(cmdCollega(richiesta));
	if (cmd == "scollega") return dopoUnCavo(cmdScollega(richiesta));
	if (cmd == "colora") return cmdColora(richiesta);
	if (cmd == "menu") return cmdMenu(richiesta);
	if (cmd == "scegli_menu") return cmdScegliMenu(richiesta);
	if (cmd == "inizializza") return cmdInizializza(richiesta, false);
	if (cmd == "casuali") return cmdInizializza(richiesta, true);
	if (cmd == "spegni") return cmdSpegni(richiesta);
	if (cmd == "incolla") return cmdIncolla(richiesta);
	if (cmd == "dati") return cmdDati(richiesta);
	if (cmd == "audio") return cmdAudio(richiesta);
	if (cmd == "midi") return cmdMidi(richiesta);
	if (cmd == "esporta") return cmdEsporta(richiesta);
	if (cmd == "periferiche") return cmdPeriferiche(richiesta);
	if (cmd == "periferica") return cmdPeriferica(richiesta);
	if (cmd == "nota") return cmdNota(richiesta);
	if (cmd == "messaggio") return cmdMessaggio(richiesta);
	if (cmd == "tastiera") return cmdTastiera(richiesta);
	if (cmd == "ascolta") return cmdAscolta(richiesta);
	if (cmd == "ascoltato") return cmdAscoltato(richiesta);
	if (cmd == "controller") return cmdController(richiesta);
	if (cmd == "registra") return cmdRegistra(richiesta);
	if (cmd == "letture") return cmdLetture(richiesta);
	if (cmd == "player") return cmdPlayer(richiesta);
	if (cmd == "segnali") return cmdSegnali(richiesta);
	if (cmd == "menu_dei_controlli") return cmdMenuDeiControlli(richiesta);
	if (cmd == "osserva") return cmdOsserva(richiesta);
	if (cmd == "campi") return cmdCampi(richiesta);
	if (cmd == "scrivi_campo") return cmdScriviCampo(richiesta);
	return errore("comando sconosciuto: " + cmd);
}


std::string esegui(const std::string& riga) {
	json_error_t problema;
	json_t* richiesta = json_loads(riga.c_str(), 0, &problema);
	json_t* risposta;
	if (!richiesta || !json_is_object(richiesta)) {
		risposta = errore(std::string("richiesta non valida: ") + problema.text);
	}
	else {
		lucchettoPrendi(lucchetto);
		if (!contesto) {
			risposta = errore("nessun contesto: nella patch manca il modulo Bridge");
		}
		else {
			contextSet(contesto);
			try {
				risposta = comando(richiesta);
			}
			catch (Mancante& m) {
				risposta = errore(m.testo);
			}
			catch (std::exception& e) {
				risposta = errore(e.what());
			}
			// Un plugin può lanciare qualunque cosa: se uscisse da qui, il filo di rete morirebbe
			// col lucchetto preso, e Rack con lui.
			catch (...) {
				risposta = errore("errore sconosciuto in un modulo di Rack");
			}
		}
		lucchettoLascia(lucchetto);
		json_t* n = json_object_get(richiesta, "n");
		if (n)
			json_object_set(risposta, "n", n);
	}
	if (richiesta)
		json_decref(richiesta);
	char* scritto = json_dumps(risposta, JSON_COMPACT);
	std::string uscita = scritto ? scritto : "{\"ok\":false,\"errore\":\"risposta non serializzabile\"}";
	free(scritto);
	json_decref(risposta);
	return uscita;
}

} // namespace


void ponteCampiona(float frequenzaCampionamento) {
	misuraIlCarico();
	std::unique_lock<std::mutex> chiuso(osservatore.mutex, std::try_to_lock);
	if (!chiuso.owns_lock())
		return;
	if (osservatore.luci && --osservatore.luci->manca < 0) {
		NastroLuci& luci = *osservatore.luci;
		luci.caso = luci.caso * 1664525u + 1013904223u;
		int scarto = (int) ((luci.caso >> 16) % (uint32_t) luci.passo);
		luci.manca = luci.passo - luci.scarto + scarto - 1;
		luci.scarto = scarto;
		// Di un modulo spento Rack disegna spenti tutti i LED, anche se le luci restano com'erano.
		bool spento = luci.modulo->isBypassed();
		int64_t scritte = luci.scritte.load(std::memory_order_relaxed);
		float* riga = &luci.campioni[(scritte % luci.righe) * luci.larga];
		for (size_t i = 0; i < luci.larga && i < luci.modulo->lights.size(); i++)
			riga[i] = spento ? 0.f : luci.modulo->lights[i].getBrightness();
		luci.scritte.store(scritte + 1, std::memory_order_release);
	}
	if (!osservatore.nastro)
		return;
	Nastro& nastro = *osservatore.nastro;
	size_t larga = nastro.canali.size();
	if (larga == 0 || nastro.righe == 0)
		return;
	engine::Module* m = nastro.modulo;
	nastro.frequenza.store(frequenzaCampionamento, std::memory_order_relaxed);
	int64_t scritte = nastro.scritte.load(std::memory_order_relaxed);
	float* riga = &nastro.campioni[(scritte % nastro.righe) * larga];
	for (size_t c = 0; c < larga; c++) {
		const CanaleRegistrato& quale = nastro.canali[c];
		riga[c] = quale.ingresso ? m->inputs[quale.porta].getVoltage(quale.canale) : m->outputs[quale.porta].getVoltage(quale.canale);
	}
	nastro.scritte.store(scritte + 1, std::memory_order_release);
}


std::vector<midi::Input*> ingressiMidiDeiModuli() {
	std::vector<midi::Input*> porte;
	if (!APP || !APP->engine || !APP->scene || !APP->scene->rack)
		return porte;
	for (int64_t id : APP->engine->getModuleIds()) {
		engine::Module* m = APP->engine->getModule(id);
		if (!m)
			continue;
		for (const Periferica& p : portePeriferiche(m)) {
			if (auto* ingresso = dynamic_cast<midi::Input*>(p.midi))
				porte.push_back(ingresso);
		}
	}
	return porte;
}


void ponteInit() {
	lucchetto = lucchettoCrea();
}


void ponteRegistra() {
	lucchettoPrendi(lucchetto);
	istanze++;
	contesto = contextGet();
	if (!avviato) {
		const char* porta = std::getenv("SOUNDCLAY_PORTA");
		const char* chiave = std::getenv("SOUNDCLAY_CHIAVE");
		if (porta && *porta) {
			int numero = std::atoi(porta);
			if (!chiave || !*chiave)
				WARN("SoundClay: manca SOUNDCLAY_CHIAVE, il ponte resta muto");
			else if (numero > 0 && numero < 65536)
				avviato = reteAvvia(numero, chiave, esegui, registra);
			else
				WARN("SoundClay: SOUNDCLAY_PORTA non valida: %s", porta);
		}
	}
	lucchettoLascia(lucchetto);
}


void ponteRevoca() {
	lucchettoPrendi(lucchetto);
	if (istanze > 0)
		istanze--;
	if (istanze == 0) {
		tastieraChiudi();
		// Coi moduli se ne vanno anche i cavi: qui resta solo da dimenticarli.
		cavoDiProva = CavoDiProva();
		{
			std::lock_guard<std::mutex> chiuso(osservatore.mutex);
			osservatore.nastro.reset();
			osservatore.luci.reset();
		}
		contesto = NULL;
	}
	lucchettoLascia(lucchetto);
}
