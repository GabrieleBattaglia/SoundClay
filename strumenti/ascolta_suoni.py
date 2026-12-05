"""SoundClay, l'ascolto degli effetti sonori, un suono dopo l'altro, prima che entrino nel programma.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026, sul modello dell'ascolto di MESS, per la decisione della tappa 6. Dalla
0.19.3, chiesto da Gabriele, niente gruppi, che a fine gruppo non si ricordano: un suono alla volta,
e il commento subito dopo ciascuno.

Prima di suonare aspetta il via, poi lascia tre secondi di silenzio. Per ogni suono scrive il
numero, l'azione e il preset, e aspetta Invio, così NVDA legge prima che parta il suono. Dopo il
suono: Spazio lo ripete, Invio chiede il commento, Escape esce. Il commento si scrive e si conferma
con Invio; vuoto vuol dire che va bene. Ogni commento va subito in ascolto_suoni.txt, nella radice di
SoundClay, una riga per suono. Chi esce a metà riprende da dove era rimasto: i suoni già commentati
nel file si saltano. Per ricominciare da capo si cancella il file.
Uso, dalla cartella di SoundClay: python strumenti\\ascolta_suoni.py
"""

import os
import sys
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)

from GBUtils import Acusticator, dgt, enter_escape, key  # noqa: E402

import suoni  # noqa: E402

FILE_DEGLI_ESITI = os.path.join(RADICE, "ascolto_suoni.txt")
SILENZIO_INIZIALE = 3.0
VA_BENE = "va bene"


def gia_commentati(percorso):
    """Gli eventi che hanno già una riga nel file: la riga comincia con il nome dell'evento."""
    if not os.path.exists(percorso):
        return set()
    with open(percorso, encoding="utf-8") as file:
        return {riga.split(",", 1)[0].strip() for riga in file if riga.strip()}


def scrivi(percorso, evento, preset, commento):
    with open(percorso, "a", encoding="utf-8") as file:
        file.write(f"{evento}, {preset}, {time.strftime('%Y-%m-%d %H:%M')}: {commento or VA_BENE}\n")


def ascolta_uno(numero, totale, evento, preset, azione):
    """Un suono: lo annuncia, lo fa sentire e chiede il commento. None se si esce con Escape."""
    print(f"Suono {numero} di {totale}: {azione}. Preset {preset}: {Acusticator.descrizione(preset) or 'senza descrizione.'}")
    if key("\rInvio per sentirlo, Escape esce\r") == "\x1b":
        print()
        return None
    print()
    while True:
        suoni.suona(evento, sync=True)
        tasto = key("\rSpazio ripete, Invio per il commento, Escape esce\r")
        print()
        if tasto == "\x1b":
            return None
        if tasto != " ":
            break
    return dgt("Commento, vuoto se va bene: ", kind="s", smin=0, smax=2000,
               avvisi={"troppo_lunga": "Troppo lungo: {lunghezza} caratteri, al massimo {massimo}."}).strip()


def main():
    voci = [(evento, preset, azione) for _titolo, gruppo in suoni.GRUPPI for evento, (preset, azione) in gruppo.items()]
    fatti = gia_commentati(FILE_DEGLI_ESITI)
    da_fare = [(numero, *voce) for numero, voce in enumerate(voci, 1) if voce[0] not in fatti]
    if not da_fare:
        print(f"Tutti i {len(voci)} suoni hanno già il loro commento in ascolto_suoni.txt. Per ricominciare, cancella il file.")
        return 0
    print(f"Ascolto degli effetti sonori di SoundClay: {len(voci)} suoni, uno alla volta.")
    if fatti:
        print(f"Ne hai già commentati {len(voci) - len(da_fare)}: restano {len(da_fare)}, dal numero {da_fare[0][0]}.")
    print("Per ogni suono: Invio lo fa sentire, Spazio lo ripete, Invio chiede il commento, vuoto se va bene. Escape esce, e la prossima volta si riprende da lì.")
    if not enter_escape("\rInvio per cominciare, Escape per uscire\r"):
        return 0
    time.sleep(SILENZIO_INIZIALE)
    for numero, evento, preset, azione in da_fare:
        commento = ascolta_uno(numero, len(voci), evento, preset, azione)
        if commento is None:
            print("Ascolto interrotto: la prossima volta riprendi da qui.")
            return 0
        scrivi(FILE_DEGLI_ESITI, evento, preset, commento)
        print("Annotato.")
    print("Fine dell'ascolto: i commenti sono in ascolto_suoni.txt.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as problema:
        # Il file dei commenti che non si legge o non si scrive, la scheda audio che non si apre.
        sys.exit(f"Ascolto interrotto: {problema}")
