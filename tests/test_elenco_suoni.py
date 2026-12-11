"""Prove dell'elenco dei suoni per Acu_Maker, strumenti/elenco_suoni.py: suoni_di_soundclay.txt è
aggiornato rispetto alla mappa dei suoni, una riga per voce con l'azione e il preset, senza
separatori grafici né righe vuote. Se la prova fallisce dopo un cambio della mappa, si rilancia
python strumenti\\elenco_suoni.py.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "strumenti"))

import elenco_suoni

import suoni


def test_il_file_dell_elenco_e_aggiornato():
    percorso = elenco_suoni.percorso()
    assert os.path.exists(percorso), "manca suoni_di_soundclay.txt: si scrive con python strumenti\\elenco_suoni.py"
    # A capo universali: con autocrlf git può dare al file i CRLF di Windows.
    with open(percorso, encoding="utf-8") as file:
        scritto = file.read()
    assert scritto == elenco_suoni.testo(), "suoni_di_soundclay.txt non è aggiornato: si rilancia python strumenti\\elenco_suoni.py"


def test_una_riga_per_voce_con_l_azione_e_il_preset():
    righe = elenco_suoni.righe()
    # Due righe d'intestazione, una per gruppo e una per voce.
    assert len(righe) == 2 + len(suoni.GRUPPI) + len(suoni.EVENTI)
    assert all(riga.strip() == riga and riga for riga in righe)
    assert not any(s in riga for riga in righe for s in ("--", "==", "__", "**"))
    for evento, preset in suoni.EVENTI.items():
        azione = suoni.AZIONI[evento]
        assert f"{azione[0].upper()}{azione[1:]}: {preset}." in righe, evento
