"""SoundClay, l'ascolto dei suoni proposti: quelli nuovi, che non sono ancora nella collezione di GBUtils.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
Nato il 7 dicembre 2026 per la issue 6. La collezione comune si scrive solo dopo che Gabriele ha
sentito e approvato: ascolta_suoni.py suona soltanto i preset che ci sono già, questo suona le
proposte dal loro score, senza scrivere niente nella collezione.

Le proposte stanno in strumenti\\suoni_proposti.json, nella forma dei preset della collezione, con
in più l'evento, l'azione e i confronti, cioè gli eventi già in uso da sentire accanto. Quando una
proposta entra nella collezione si toglie dal file, e il file vuoto si cancella.
Prima di suonare aspetta il via, poi lascia tre secondi di silenzio. Per ogni suono scrive il
numero, l'azione, la descrizione e i confronti, e aspetta Invio, così NVDA legge prima che parta
il suono. Invio lo fa sentire tre volte di fila. Poi: Spazio lo ripete una volta, le cifre fanno
sentire i confronti, Invio chiede il giudizio, Escape esce. Il giudizio si scrive e si conferma con
Invio; vuoto vuol dire approvato. Ogni giudizio va subito in ascolto_proposti.txt, nella radice di
SoundClay, una riga per suono.
Uso, dalla cartella di SoundClay: python strumenti\\ascolta_proposti.py
"""

import json
import os
import sys
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)

from ascolta_suoni import SILENZIO_INIZIALE, scrivi  # noqa: E402
from GBUtils import Acusticator, dgt, enter_escape, key  # noqa: E402

import suoni  # noqa: E402

FILE_DELLE_PROPOSTE = os.path.join(RADICE, "strumenti", "suoni_proposti.json")
FILE_DEGLI_ESITI = os.path.join(RADICE, "ascolto_proposti.txt")
VOLTE = 3
PAUSA_FRA_LE_VOLTE = 0.8
APPROVATO = "approvato"


def leggi_proposte(percorso):
    """Le proposte del file, nome e dati; nessuna se il file non c'è."""
    if not os.path.exists(percorso):
        return {}
    with open(percorso, encoding="utf-8") as file:
        return json.load(file)


def suona_proposta(dati):
    """La proposta dal suo score, come la suonerebbe il programma una volta nella collezione."""
    score, kind, adsr = Acusticator.prepara(dati)
    Acusticator(score, kind=kind, adsr=adsr, sync=True)


def domanda_del_menu(quanti_confronti):
    """Il prompt dopo il suono, coi tasti dei confronti che ci sono."""
    confronti = {0: "", 1: "1 confronto, ", 2: "1 e 2 confronti, "}.get(quanti_confronti, f"da 1 a {quanti_confronti} confronti, ")
    return f"\rSpazio ripete, {confronti}Invio giudizio, Escape esce\r"


def ascolta_una(numero, totale, nome, dati):
    """Una proposta: la annuncia, la fa sentire e chiede il giudizio. None se si esce con Escape."""
    confronti = [evento for evento in dati.get("confronti", []) if evento in suoni.EVENTI]
    print(f"Suono {numero} di {totale}: {dati['azione']}. Proposta {nome}: {dati['descrizione']}")
    for cifra, evento in enumerate(confronti, 1):
        print(f"Confronto {cifra}, già in uso: {suoni.AZIONI[evento]}.")
    if key(f"\rInvio per sentirlo {VOLTE} volte, Escape esce\r") == "\x1b":
        print()
        return None
    print()
    for volta in range(VOLTE):
        if volta:
            time.sleep(PAUSA_FRA_LE_VOLTE)
        suona_proposta(dati)
    domanda = domanda_del_menu(len(confronti))
    while True:
        tasto = key(domanda)
        print()
        if tasto == "\x1b":
            return None
        if tasto == "\r":
            break
        if tasto == " ":
            suona_proposta(dati)
        elif tasto.isdigit() and 1 <= int(tasto) <= len(confronti):
            suoni.suona(confronti[int(tasto) - 1], sync=True)
    return dgt("Giudizio, vuoto se lo approvi: ", kind="s", smin=0, smax=2000,
               avvisi={"troppo_lunga": "Troppo lungo: {lunghezza} caratteri, al massimo {massimo}."}).strip()


def main():
    proposte = leggi_proposte(FILE_DELLE_PROPOSTE)
    if not proposte:
        print("Nessun suono proposto da ascoltare.")
        return 0
    print("Ascolto dei suoni proposti per SoundClay: " + ("un suono." if len(proposte) == 1 else f"{len(proposte)} suoni, uno alla volta."))
    print(f"Per ogni suono: Invio lo fa sentire {VOLTE} volte di fila. Poi Spazio lo ripete, le cifre fanno sentire i suoni di confronto già in uso, "
          "Invio chiede il giudizio, vuoto se lo approvi. Escape esce.")
    if not enter_escape("\rInvio per cominciare, Escape per uscire\r"):
        return 0
    time.sleep(SILENZIO_INIZIALE)
    for numero, (nome, dati) in enumerate(proposte.items(), 1):
        giudizio = ascolta_una(numero, len(proposte), nome, dati)
        if giudizio is None:
            print("Ascolto interrotto.")
            return 0
        scrivi(FILE_DEGLI_ESITI, dati["evento"], nome, giudizio or APPROVATO)
        print("Annotato.")
    print("Fine dell'ascolto: i giudizi sono in ascolto_proposti.txt.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as problema:
        # Il file dei giudizi che non si scrive, la scheda audio che non si apre.
        sys.exit(f"Ascolto interrotto: {problema}")
