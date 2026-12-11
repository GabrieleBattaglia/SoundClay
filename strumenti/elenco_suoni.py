"""SoundClay, l'elenco dei suoni per Acu_Maker: per ogni azione, il preset della collezione di GBUtils che la fa suonare.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato l'11 dicembre 2026, con la 1.22.0, che dà un suono a ogni evento: un file di testo nella
cartella del progetto, suoni_di_soundclay.txt, che elenca ogni azione col nome del suo preset, così
Gabriele può ritoccare i suoni come vuole con Acu_Maker. Il file si genera dalla mappa dei suoni,
suoni.GRUPPI con suoni.AZIONI, e una prova controlla che sia aggiornato: quando la mappa cambia, si
rilancia lo strumento.
Il testo è una riga per voce, senza separatori grafici né righe vuote: in testa due righe che dicono
che cosa è il file, poi per ogni gruppo una riga col suo titolo e quanti suoni ha, e sotto le sue
voci, ciascuna con l'azione detta a parole, i due punti e il nome del preset.
Uso, dalla cartella di SoundClay: python strumenti\\elenco_suoni.py
"""

import os
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RADICE not in sys.path:
    sys.path.insert(0, RADICE)

import suoni  # noqa: E402

NOME_DEL_FILE = "suoni_di_soundclay.txt"


def _quanti(numero):
    return "1 suono" if numero == 1 else f"{numero} suoni"


def _voce(azione, preset):
    return f"{azione[0].upper()}{azione[1:]}: {preset}."


def righe():
    """Le righe del file, senza fine riga: l'intestazione, poi i gruppi con le loro voci."""
    uscita = [
        f"I suoni di SoundClay e i loro preset nella collezione di GBUtils, da ritoccare con Acu_Maker: {_quanti(len(suoni.EVENTI))}.",
        "Ogni riga dice l'azione che fa suonare il preset e, dopo i due punti, il suo nome. Il file lo scrive strumenti\\elenco_suoni.py "
        "dalla mappa dei suoni: non va modificato a mano.",
    ]
    for titolo, gruppo in suoni.GRUPPI:
        uscita.append(f"{titolo}, {_quanti(len(gruppo))}.")
        uscita.extend(_voce(azione, preset) for preset, azione in gruppo.values())
    return uscita


def testo():
    return "".join(f"{riga}\n" for riga in righe())


def percorso():
    return os.path.join(RADICE, NOME_DEL_FILE)


def main():
    with open(percorso(), "w", encoding="utf-8", newline="\n") as file:
        file.write(testo())
    print(f"Scritto {NOME_DEL_FILE}: {len(righe())} righe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
