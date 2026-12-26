# SoundClay, la ricetta di PyInstaller: il pacchetto a cartella (prontuario, premessa).
# Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
# Nata il 4 dicembre 2026 con la 1.0.0, sul modello di Ciechino.spec.
#
# Si compila dalla cartella del progetto con: python -m PyInstaller --noconfirm SoundClay.spec
# Il pacchetto è a cartella, onedir con COLLECT e mai onefile. Dentro vanno le sole cose che
# SoundClay legge: il manuale e le novità; la collezione dei suoni di GBUtils, che Acusticator cerca
# accanto a GBUtils.py (prontuario 2.2); gli esempi; il componente di NVDA; il ponte compilato, che
# SoundClay copia fra i plugin della sua cartella di Rack e che va compilato prima, con make dist
# nella cartella bridge; i dati di accessible_output2, per GBsintesi. La licenza va accanto
# all'eseguibile. Ogni percorso parte da SPECPATH, così si compila da qualunque cartella.
# Analysis, PYZ, EXE, COLLECT, SPECPATH e DISTPATH li definisce PyInstaller quando esegue la ricetta.
# ruff: noqa: F821

import os
import shutil
import sys

import GBUtils
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

sys.path.insert(0, SPECPATH)
import controllo_pacchetto  # noqa: E402 - dopo aver messo la cartella del progetto nella path

NOME = "SoundClay"
PONTE = os.path.join(SPECPATH, "bridge", "dist", "SoundClay")
# Il ponte che entra nel pacchetto dev'essere quello dei sorgenti: compilato, della stessa
# versione di bridge\plugin.json e non più vecchio dei suoi sorgenti.
_avviso = controllo_pacchetto.avviso_sul_ponte(SPECPATH)
if _avviso:
    raise SystemExit("Pacchetto non creato: " + _avviso)


def _cartella(origine, destinazione):
    """I file di una cartella, a qualunque profondità, senza le cartelle di lavoro di Python."""
    voci = []
    for radice, cartelle, file in os.walk(origine):
        cartelle[:] = [c for c in cartelle if c != "__pycache__"]
        for nome in file:
            relativa = os.path.relpath(radice, origine)
            voci.append((os.path.join(radice, nome), os.path.normpath(os.path.join(destinazione, relativa))))
    return voci


datas = [
    (os.path.join(SPECPATH, "manuale.html"), "."),
    (os.path.join(SPECPATH, "CHANGELOG.md"), "."),
    (os.path.join(os.path.dirname(GBUtils.__file__), "Acu_Collection.json"), "."),
]
datas += _cartella(os.path.join(SPECPATH, "examples"), "examples")
datas += _cartella(os.path.join(SPECPATH, "nvda_addon"), "nvda_addon")
datas += _cartella(PONTE, os.path.join("bridge", "dist", "SoundClay"))
# Le DLL dei lettori di schermo, che accessible_output2 cerca nella sua cartella lib.
datas += collect_data_files("accessible_output2", include_py_files=False)

# Fuori dal pacchetto, come in Ciechino: le DLL proprietarie di accessible_output2, che non danno il
# permesso di ridistribuirle, quella a 32 bit di NVDA, e le varianti di PortAudio che sounddevice
# non carica mai su Windows a 64 bit.
FUORI = {
    "pctkusr.dll", "pctkusr64.dll", "zdsrapi.dll", "zdsrapi_x64.dll", "dolapi.dll", "saapi32.dll", "nvdacontrollerclient32.dll",
    "libportaudio.dylib", "libportaudio32bit.dll", "libportaudio32bit-asio.dll", "libportaudio64bit-asio.dll", "libportaudioarm64.dll",
    "libportaudioarm64-asio.dll",
}


def _dentro(voce):
    return os.path.basename(voce[0]).lower() not in FUORI


datas = [voce for voce in datas if _dentro(voce)]
# Le uscite della sintesi si aprono per nome, in GBsintesi, con importlib; GBsintesi stesso e gli
# altri moduli importati dentro le funzioni li trova PyInstaller seguendo gli import.
# Dalla 2.0.0 la libreria di Gemini, che carica parte dei suoi moduli quando servono.
hiddenimports = collect_submodules("accessible_output2.outputs") + collect_submodules("google.genai") + ["GBsintesi", "GBwx"]

# tomli non si esclude: con setuptools dalla 71 in su PyInstaller lo trova già dentro setuptools, e a escluderlo si ferma.
a = Analysis(
    [os.path.join(SPECPATH, "soundclay.py")],
    pathex=[SPECPATH],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pandas", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "jedi", "notebook", "pytest",
              "psutil", "chardet", "cryptography", "setuptools", "PIL"],
    noarchive=False,
    optimize=0,
)
a.binaries = [voce for voce in a.binaries if _dentro(voce)]
a.datas = [voce for voce in a.datas if _dentro(voce)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=NOME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=NOME,
)

shutil.copyfile(os.path.join(SPECPATH, "LICENSE"), os.path.join(DISTPATH, NOME, "LICENSE"))
