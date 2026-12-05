"""SoundClay, utilità: prepara l'archivio della release per l'aggiornamento automatico.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la 1.0.0, sul modello di zip_maker.py di Ciechino. Comprime
dist/SoundClay in SoundClay.zip, coi file alla radice e il manifesto di _internal: il mestiere lo fa
crea_archivio_release di GBUtils (prontuario, fase 7). Qui restano i nomi di SoundClay: la cartella
settings, che tiene il token dell'account VCV e che crea_archivio_release toglie già d'ufficio, ripetuta
per chiarezza. Gli altri dati di SoundClay stanno in %LOCALAPPDATA%\\SoundClay e nei Documenti, fuori
dal pacchetto. Prima di comprimere controlla, con controllo_pacchetto, che dist non sia rimasta
da una compilazione precedente: --lo-stesso la impacchetta com'è.
Si lancia a mano, dopo PyInstaller: importarlo non fa niente.
"""

import sys

import controllo_pacchetto

NOME = "SoundClay"
FUORI = ["settings/", "selected_language.json"]


def main():
    from GBUtils import crea_archivio_release

    try:
        # Una dist rimasta da una compilazione precedente darebbe un archivio vecchio col numero nuovo.
        avviso = controllo_pacchetto.avviso_se_vecchio()
        if avviso and "--lo-stesso" not in sys.argv:
            print(f"Archivio non creato: {avviso}")
            return 1
        crea_archivio_release(NOME, escludi=FUORI)
    except (FileNotFoundError, OSError) as e:
        print(f"Archivio non creato: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
