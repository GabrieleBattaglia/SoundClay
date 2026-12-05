"""Prove delle novità: il changelog in una forma da leggere.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
"""

import os

import novita

CHANGELOG = """# Changelog - SoundClay
Tutti i cambiamenti e le novità introdotte nelle versioni di SoundClay.

## [1.1.0] - 2026-12-05
La voce **Novità**, con `novita.py`.
- la prima voce;
- la seconda voce.
## [1.0.0]
### Corretto
Una frase sola.
"""


def test_il_changelog_da_leggere():
    assert novita.leggibile(CHANGELOG).split("\n") == [
        "Tutti i cambiamenti e le novità introdotte nelle versioni di SoundClay.",
        "Versione 1.1.0, sabato 5 dicembre 2026.",
        "La voce Novità, con novita.py.",
        "la prima voce;",
        "la seconda voce.",
        "Versione 1.0.0.",
        "Corretto.",
        "Una frase sola.",
    ]


def test_una_data_che_non_esiste_e_il_testo_vuoto():
    assert novita.leggibile("## [0.1.0] - 2026-13-40") == "Versione 0.1.0."
    assert novita.leggibile("") == "" and novita.leggibile(None) == ""
    assert novita.data_lunga(2026, 12, 4) == "venerdì 4 dicembre 2026"


def test_il_changelog_vero_non_porta_segni():
    """Il changelog del progetto, com'è oggi: ogni versione ha la sua frase, e non resta un cancelletto."""
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(radice, "CHANGELOG.md"), encoding="utf-8") as f:
        righe = novita.leggibile(f.read()).split("\n")
    assert righe[0].startswith("Tutti i cambiamenti") and righe[1].startswith("Versione ")
    assert not [riga for riga in righe if riga.startswith(("#", "- ")) or not riga.strip()]
    assert all(riga.endswith(".") and "," in riga for riga in righe if riga.startswith("Versione "))
