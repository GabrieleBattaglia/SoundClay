# Il ponte di SoundClay, plugin di VCV Rack 2.
# Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
# Si compila dalla shell MINGW64 di MSYS2, contro l'SDK ufficiale di Rack:
#   make           compila plugin.dll
#   make dist      prepara dist/SoundClay e il pacchetto .vcvplugin
# RACK_DIR punta all'SDK; si può cambiare dalla riga di comando.
RACK_DIR ?= /e/git/Others/Rack-SDK-2.6.4/Rack-SDK

SOURCES += $(wildcard src/*.cpp)

# winsock, per il canale TCP su localhost; ole32 e version, per la Sorgente app
LDFLAGS += -lws2_32 -lole32 -lversion -lwinmm -lcfgmgr32

include $(RACK_DIR)/plugin.mk
