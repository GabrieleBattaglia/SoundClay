"""SoundClay, l'ascolto dei suoni proposti per gli eventi che non ne hanno ancora uno.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2; dall'11 dicembre 2026 Claude Opus 5.5, modalità auto).
Nato il 7 dicembre 2026 per la issue 6. La collezione comune si scrive solo dopo che Gabriele ha
sentito e approvato: ascolta_suoni.py suona i preset che SoundClay usa già, questo le proposte.
Dall'11 dicembre 2026 una proposta può essere anche un preset che c'è già nella collezione, con
"dalla_collezione"; gli altri sono suoni nuovi, suonati dal loro score senza scrivere niente.

Le proposte stanno in strumenti\\suoni_proposti.json, una per preset, con l'evento, l'azione e i
confronti, cioè gli eventi da sentire accanto: quelli già in uso e quelli proposti. Quando una
proposta entra nel programma si toglie dal file, e il file vuoto si cancella.
Prima di suonare aspetta il via, poi lascia tre secondi di silenzio. Per ogni suono scrive il
numero, l'azione, la descrizione e i confronti, e aspetta Invio, così NVDA legge prima che parta
il suono. Invio lo fa sentire tre volte di fila. Poi: Spazio lo ripete una volta, le cifre fanno
sentire i confronti, Invio chiede il giudizio, Escape esce. Il giudizio si scrive e si conferma con
Invio; vuoto vuol dire approvato. Ogni giudizio va subito in ascolto_proposti.txt, nella radice di
SoundClay, una riga per suono; rilanciato, riprende dal primo suono senza giudizio.
Uso, dalla cartella di SoundClay: python strumenti\\ascolta_proposti.py
"""

import json
import os
import sys
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)

from ascolta_suoni import SILENZIO_INIZIALE, gia_commentati, scrivi  # noqa: E402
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


def suona_proposta(nome, dati):
    """La proposta come la suonerebbe il programma: dalla collezione, o dal suo score."""
    if dati.get("dalla_collezione"):
        Acusticator.play(nome, sync=True)
        return
    score, kind, adsr = Acusticator.prepara(dati)
    Acusticator(score, kind=kind, adsr=adsr, sync=True)


def confronti_di(dati, proposte):
    """I confronti della proposta: (testo, riproduci), per gli eventi già in uso e per quelli proposti."""
    per_evento = {voce["evento"]: (nome, voce) for nome, voce in proposte.items()}
    elenco = []
    for evento in dati.get("confronti", []):
        if evento in suoni.EVENTI:
            elenco.append((f"già in uso: {suoni.AZIONI[evento]}", lambda evento=evento: suoni.suona(evento, sync=True)))
        elif evento in per_evento:
            nome, voce = per_evento[evento]
            elenco.append((f"proposto: {voce['azione']}", lambda nome=nome, voce=voce: suona_proposta(nome, voce)))
    return elenco


def domanda_del_menu(quanti_confronti):
    """Il prompt dopo il suono, coi tasti dei confronti che ci sono."""
    confronti = {0: "", 1: "1 confronto, ", 2: "1 e 2 confronti, "}.get(quanti_confronti, f"da 1 a {quanti_confronti} confronti, ")
    return f"\rSpazio ripete, {confronti}Invio giudizio, Escape esce\r"


def ascolta_una(numero, totale, nome, dati, proposte):
    """Una proposta: la annuncia, la fa sentire e chiede il giudizio. None se si esce con Escape."""
    confronti = confronti_di(dati, proposte)
    print(f"Suono {numero} di {totale}: {dati['azione']}. Proposta {nome}: {dati['descrizione']}")
    for cifra, (testo, _riproduci) in enumerate(confronti, 1):
        print(f"Confronto {cifra}, {testo}.")
    if key(f"\rInvio per sentirlo {VOLTE} volte, Escape esce\r") == "\x1b":
        print()
        return None
    print()
    for volta in range(VOLTE):
        if volta:
            time.sleep(PAUSA_FRA_LE_VOLTE)
        suona_proposta(nome, dati)
    domanda = domanda_del_menu(len(confronti))
    while True:
        tasto = key(domanda)
        print()
        if tasto == "\x1b":
            return None
        if tasto == "\r":
            break
        if tasto == " ":
            suona_proposta(nome, dati)
        elif tasto.isdigit() and 1 <= int(tasto) <= len(confronti):
            confronti[int(tasto) - 1][1]()
    return dgt("Giudizio, vuoto se lo approvi: ", kind="s", smin=0, smax=2000,
               avvisi={"troppo_lunga": "Troppo lungo: {lunghezza} caratteri, al massimo {massimo}."}).strip()


def main():
    proposte = leggi_proposte(FILE_DELLE_PROPOSTE)
    if not proposte:
        print("Nessun suono proposto da ascoltare.")
        return 0
    giudicati = gia_commentati(FILE_DEGLI_ESITI)
    da_sentire = [(nome, dati) for nome, dati in proposte.items() if dati["evento"] not in giudicati]
    if not da_sentire:
        print("Hai già giudicato tutti i suoni proposti: i giudizi sono in ascolto_proposti.txt.")
        return 0
    totale = len(proposte)
    fatti = totale - len(da_sentire)
    print(f"Ascolto dei suoni proposti per SoundClay: {totale} suoni, uno alla volta."
          + (f" Ne hai già giudicati {fatti}: riprendo dal {fatti + 1}." if fatti else ""))
    print(f"Per ogni suono: Invio lo fa sentire {VOLTE} volte di fila. Poi Spazio lo ripete, le cifre fanno sentire i confronti, "
          "Invio chiede il giudizio, vuoto se lo approvi. Escape esce, e la volta dopo si riprende da lì.")
    if not enter_escape("\rInvio per cominciare, Escape per uscire\r"):
        return 0
    time.sleep(SILENZIO_INIZIALE)
    numeri = {nome: numero for numero, nome in enumerate(proposte, 1)}
    for nome, dati in da_sentire:
        giudizio = ascolta_una(numeri[nome], totale, nome, dati, proposte)
        if giudizio is None:
            print("Ascolto interrotto: rilancialo per riprendere.")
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
