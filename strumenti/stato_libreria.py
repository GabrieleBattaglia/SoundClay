"""Lo stato della libreria in console: catalogo, plugin installati, aggiornamenti.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 3.

Legge il catalogo pubblico di VCV e i plugin della cartella di SoundClay; se c'è il token in
settings/secrets.json chiede anche quali plugin sono nell'account. Non scarica niente.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import libreria
import percorsi


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cartella", default=percorsi.cartella_plugin(), help="la cartella dei plugin")
    parser.add_argument("--senza-account", action="store_true", help="non usa il token salvato")
    argomenti = parser.parse_args()
    inizio = time.perf_counter()
    try:
        catalogo = libreria.manifesti()
        presenti = libreria.installati(argomenti.cartella)
    except (libreria.ErroreLibreria, OSError) as problema:
        sys.exit(f"Libreria non letta: {problema}")
    token = "" if argomenti.senza_account else libreria.carica_token(percorsi.file_segreti())
    account = None
    if token:
        try:
            account = libreria.posseduti(token)
        except libreria.ErroreLibreria as problema:
            print(f"Account non letto: {problema}")
    voci = libreria.elenco(catalogo, presenti, account)
    print(f"Catalogo: {len(catalogo)} plugin, letto in {time.perf_counter() - inizio:.1f} s.")
    print(f"Installati: {len(presenti)} in {argomenti.cartella}")
    print("Account: " + ("non collegato" if account is None else f"{len(account)} plugin"))
    for stato, quanti in sorted(libreria.riepilogo(voci).items(), key=lambda x: -x[1]):
        print(f"{stato}: {quanti}")
    for voce in voci:
        if voce.stato in (libreria.AGGIORNABILE, libreria.SOLO_QUI):
            dettaglio = f"{voce.installata} -> {voce.versione}" if voce.stato == libreria.AGGIORNABILE else voce.installata
            print(f"{voce.stato}: {voce.nome} {dettaglio}")


if __name__ == "__main__":
    main()
