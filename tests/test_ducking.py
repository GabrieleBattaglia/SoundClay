"""Il ducking del Player: compila tests/ducking_prova.cpp e lo lancia.

Autori: Gabriele Battaglia (IZ4APU) & Yannez (Claude Opus 5.6, UltraCode).

Senza il compilatore del ponte, MinGW64 di MSYS2, la prova si salta, come in test_misure.py.
"""

import os
import subprocess

import pytest

from tests.test_misure import COMPILATORE, SORGENTI


@pytest.mark.skipif(not os.path.isfile(COMPILATORE), reason="manca il compilatore del ponte")
def test_il_ducking(tmp_path):
    """La musica scende sempre della misura scelta, è già giù quando nelle uscite Ducking la voce comincia, e lì voci e
    musica restano insieme, al campione. Tenuta, rilascio, silenzio, manopole girate mentre suona."""
    ambiente = {**os.environ, "PATH": os.path.dirname(COMPILATORE) + os.pathsep + os.environ["PATH"]}
    eseguibile = str(tmp_path / "ducking.exe")
    # C++11, come il ponte.
    compilato = subprocess.run([COMPILATORE, "-std=c++11", "-O2", "-Wall", "-I" + SORGENTI, "-o", eseguibile, os.path.join(os.path.dirname(__file__), "ducking_prova.cpp")],  # noqa: S603 - il compilatore del ponte
                               env=ambiente, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    assert compilato.returncode == 0, compilato.stderr
    detto = subprocess.run([eseguibile], env=ambiente, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60).stdout  # noqa: S603 - il programma compilato qui sopra
    assert "difetti 0" in detto, detto
