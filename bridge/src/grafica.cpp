// La grafica che non c'è, dal ponte 2.27.0.
// Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
//
// SoundClay fa girare Rack senza finestra, e senza finestra Rack non prepara GLEW, la libreria con cui i moduli
// trovano le funzioni di OpenGL: i puntatori alle funzioni restano a zero. Un modulo che appena nasce prepara la sua
// grafica, come Spectre e UNNYSTHIPLEASURESGRAPHER di NYSTHI, salta all'indirizzo zero e fa cadere Rack. Qui al posto
// di ogni funzione che manca se ne mette una che non fa niente: nessuno guarda, e il modulo vive lo stesso.
#include "plugin.hpp"
#include <windows.h>
#include <cstring>


namespace {

// Con le chiamate di Windows a 64 bit una funzione può ignorare gli argomenti che riceve, qualunque siano.
size_t niente() {
	return 0;
}

// A chi chiede com'è andata si risponde che è andata bene, o qualcuno riproverebbe, o si fermerebbe.
void riuscito(unsigned, unsigned, int* esito) {
	if (esito)
		*esito = 1;
}

void messaggioVuoto(unsigned, int posto, int* lungo, char* testo) {
	if (lungo)
		*lungo = 0;
	if (testo && posto > 0)
		testo[0] = 0;
}

size_t completo() {
	return 0x8CD5;  // GL_FRAMEBUFFER_COMPLETE
}

void* segnaposto(const char* nome) {
	if (!strcmp(nome, "__glewGetShaderiv") || !strcmp(nome, "__glewGetProgramiv"))
		return reinterpret_cast<void*>(riuscito);
	if (!strcmp(nome, "__glewGetShaderInfoLog") || !strcmp(nome, "__glewGetProgramInfoLog"))
		return reinterpret_cast<void*>(messaggioVuoto);
	if (!strncmp(nome, "__glewCheck", 11))
		return reinterpret_cast<void*>(completo);
	return reinterpret_cast<void*>(niente);
}

}  // namespace


// I puntatori sono variabili che libRack.dll esporta, tutte col nome che comincia per __glew: si leggono dal suo
// elenco, così valgono anche quelli che le versioni nuove di Rack aggiungeranno.
void graficaInit() {
	if (!settings::headless)
		return;
	HMODULE rack = GetModuleHandleW(L"libRack.dll");
	if (!rack)
		return;
	const unsigned char* base = reinterpret_cast<const unsigned char*>(rack);
	const IMAGE_DOS_HEADER* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
	const IMAGE_NT_HEADERS* nt = reinterpret_cast<const IMAGE_NT_HEADERS*>(base + dos->e_lfanew);
	const IMAGE_DATA_DIRECTORY& dove = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_EXPORT];
	if (!dove.VirtualAddress)
		return;
	const IMAGE_EXPORT_DIRECTORY* esportate = reinterpret_cast<const IMAGE_EXPORT_DIRECTORY*>(base + dove.VirtualAddress);
	const DWORD* nomi = reinterpret_cast<const DWORD*>(base + esportate->AddressOfNames);
	int messi = 0;
	for (DWORD i = 0; i < esportate->NumberOfNames; i++) {
		const char* nome = reinterpret_cast<const char*>(base + nomi[i]);
		if (strncmp(nome, "__glew", 6) != 0)
			continue;
		void** funzione = reinterpret_cast<void**>(GetProcAddress(rack, nome));
		if (funzione && !*funzione) {
			*funzione = segnaposto(nome);
			messi++;
		}
	}
	INFO("SoundClay: senza finestra, %d funzioni grafiche a vuoto", messi);
}
