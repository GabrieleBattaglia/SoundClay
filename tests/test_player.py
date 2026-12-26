"""Il cuore del Player, issue 17: compila tests/player_prova.cpp e lo lancia.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).

Senza il compilatore del ponte, MinGW64 di MSYS2, la prova si salta, come in test_misure.py.
"""

import os
import subprocess

import pytest

from tests.test_misure import COMPILATORE, SORGENTI


@pytest.mark.skipif(not os.path.isfile(COMPILATORE), reason="manca il compilatore del ponte")
def test_il_cuore_del_player(tmp_path):
    """Passaggi esatti al campione, dissolvenze, pause, brani che mancano, playlist che cambia mentre suona, e 150
    sequenze di comandi a caso."""
    ambiente = {**os.environ, "PATH": os.path.dirname(COMPILATORE) + os.pathsep + os.environ["PATH"]}
    eseguibile = str(tmp_path / "player.exe")
    # C++11, come il ponte.
    compilato = subprocess.run([COMPILATORE, "-std=c++11", "-O2", "-I" + SORGENTI, "-o", eseguibile, os.path.join(os.path.dirname(__file__), "player_prova.cpp")],  # noqa: S603 - il compilatore del ponte
                               env=ambiente, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    assert compilato.returncode == 0, compilato.stderr
    # In quattro parti insieme, perché ci mette parecchio.
    parti = [subprocess.Popen([eseguibile, str(n), "4"], env=ambiente, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace") for n in range(4)]  # noqa: S603 - il programma compilato qui sopra
    try:
        detti = [parte.communicate(timeout=120)[0] for parte in parti]
    finally:
        for parte in parti:
            parte.kill()
            parte.wait()
    assert all("difetti 0" in detto for detto in detti), "\n".join(detti)
