// Il ponte di SoundClay, plugin di VCV Rack 2.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
#include "plugin.hpp"


Plugin* pluginInstance;


void init(Plugin* p) {
	pluginInstance = p;
	graficaInit();
	ponteInit();
	tastieraInit();
	p->addModel(modelBridge);
	p->addModel(modelSorgenteApp);
	p->addModel(modelPlayer);
}
