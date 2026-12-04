"""SoundClay, l'ascolto guidato degli effetti sonori, gruppo per gruppo, prima che entrino nel programma.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026, sul modello dell'ascolto di MESS, per la decisione della tappa 6.

Prima di suonare aspetta il via, poi lascia tre secondi di silenzio. Ogni gruppo si annuncia e si
può saltare. Per ogni evento scrive l'azione, il preset e la sua descrizione, e aspetta un tasto,
così NVDA legge prima che parta il suono: Invio lo fa sentire, Spazio lo ripete, Invio passa al
successivo, Escape chiude il gruppo. Ogni gruppo si chiude col menu comune dei collaudi, quello di
collaudo_comune di GBUtils: r riascolta il gruppo, c lascia un commento, Invio lo dà per superato,
Escape lo chiude senza giudizio. Le impressioni vanno in ascolto_suoni.txt, nella radice di
SoundClay, una riga per gruppo.
Uso, dalla cartella di SoundClay: python strumenti\\ascolta_suoni.py. Con una parola, per esempio
python strumenti\\ascolta_suoni.py cavi, fa sentire soltanto i gruppi il cui titolo la contiene.
"""

import os
import sys
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)

from collaudo_comune import Esiti, gruppo  # noqa: E402
from GBUtils import Acusticator, enter_escape, key  # noqa: E402

import suoni  # noqa: E402

FILE_DEGLI_ESITI = os.path.join(RADICE, "ascolto_suoni.txt")
SILENZIO_INIZIALE = 3.0


class Annotazioni(Esiti):
    """Il registro e il menu di collaudo_comune, con gli esiti scritti una riga per gruppo."""

    def registra(self, titolo, commento, misura=""):
        with open(self.percorso, "a", encoding="utf-8") as file:
            file.write(f"{titolo}, {time.strftime('%Y-%m-%d %H:%M')}: {commento or 'nessun commento'}\n")


def ascolta(voci):
    """Gli eventi di un gruppo uno dopo l'altro; Escape, in qualunque momento, chiude il gruppo."""
    for numero, (evento, (preset, azione)) in enumerate(voci.items(), 1):
        print(f"{numero} di {len(voci)}: {azione}. Preset {preset}: {Acusticator.descrizione(preset) or 'senza descrizione.'}")
        if key("\rInvio per sentirlo, Escape chiude il gruppo\r") == "\x1b":
            print()
            return
        print()
        while True:
            suoni.suona(evento, sync=True)
            tasto = key("\rSpazio ripete, Invio prosegue, Escape chiude il gruppo\r")
            print()
            if tasto == "\x1b":
                return
            if tasto != " ":
                break


def main():
    parola = " ".join(sys.argv[1:]).strip().casefold()
    gruppi = [(titolo, voci) for titolo, voci in suoni.GRUPPI if parola in titolo.casefold()]
    if not gruppi:
        print(f"Nessun gruppo contiene {parola}. I gruppi sono: {'; '.join(titolo for titolo, _v in suoni.GRUPPI)}.")
        return 1
    quanti = sum(len(voci) for _titolo, voci in gruppi)
    print(f"Ascolto degli effetti sonori di SoundClay: {len(gruppi)} gruppi, {quanti} suoni.")
    print("Ogni gruppo si annuncia e si può saltare. Per ogni suono: Invio lo fa sentire, Spazio lo ripete, Invio passa al successivo, Escape chiude il gruppo.")
    print("A fine gruppo: r riascolta, c commenta, Invio lo dà per superato, Escape lo chiude senza giudizio.")
    print("Le impressioni vanno in ascolto_suoni.txt, nella cartella di SoundClay.")
    if not enter_escape("\rInvio per cominciare, Escape per uscire\r"):
        return 0
    time.sleep(SILENZIO_INIZIALE)
    esiti = Annotazioni(FILE_DEGLI_ESITI)
    for titolo, voci in gruppi:
        if not gruppo(titolo, len(voci), "suoni"):
            continue
        ascolta(voci)
        esiti.esito(titolo, riproduci=lambda v=voci: ascolta(v))
    print("Fine dell'ascolto.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
