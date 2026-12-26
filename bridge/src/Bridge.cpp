// Il modulo Bridge: non suona e non ha prese sul pannello; un ingresso nascosto, dalla 2.24.0, serve al ponte
// per misurare un'uscita senza cavo. Sta in ogni patch lanciata da SoundClay e dà al
// ponte il contesto di Rack. SoundClay non lo mostra nella griglia.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
#include "plugin.hpp"


struct Bridge : Module {
	Bridge() {
		config(0, 1, 0, 0);
		ponteRegistra();
	}

	~Bridge() {
		ponteRevoca();
	}

	void process(const ProcessArgs& args) override {
		ponteCampiona(args.sampleRate);
	}
};


struct BridgeWidget : ModuleWidget {
	BridgeWidget(Bridge* module) {
		setModule(module);
		// Nessun pannello da disegnare: Rack vuole solo l'altezza giusta e almeno 1 HP.
		box.size = Vec(RACK_GRID_WIDTH * 3, RACK_GRID_HEIGHT);
	}
};


Model* modelBridge = createModel<Bridge, BridgeWidget>("Bridge");
