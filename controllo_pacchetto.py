"""SoundClay, utilità: il pacchetto compilato in dist è quello dei sorgenti di adesso?

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
Nato il 5 dicembre 2026 con la revisione 1 del codice, rilievo M11.

zip_maker.py e setup_maker.py impacchettano quello che trovano in dist, e scrivono nel nome o
nell'installatore la versione di version.py: con una dist rimasta da una compilazione precedente
uscirebbe un pacchetto vecchio col numero nuovo. Qui si confronta l'ora dell'eseguibile compilato
con quella di ciò che il pacchetto porta: i moduli del programma, il manuale, gli esempi, il
componente di NVDA e il ponte compilato. Se qualcosa è più nuovo dell'eseguibile, la dist va
rifatta con PyInstaller. Lo usano i due script; importarlo non fa niente.
Dal rilievo M12, avviso_sul_ponte dice a SoundClay.spec se il ponte compilato è quello dei
sorgenti di bridge, per versione e per data.
"""

import os

NOME = "SoundClay"
RADICE = os.path.dirname(os.path.abspath(__file__))
# Gli script che fanno il pacchetto e non ci entrano: cambiarli non invecchia la dist.
FUORI_DAL_PACCHETTO = {"setup_maker.py", "zip_maker.py", "controllo_pacchetto.py"}
# Le cartelle che il pacchetto porta intere, da SoundClay.spec.
CARTELLE = ("examples", "nvda_addon", os.path.join("bridge", "dist", NOME))
FILE = ("manuale.html", "CHANGELOG.md", "LICENSE")
# Due secondi di tolleranza: i file copiati tengono l'ora con una precisione che cambia col disco.
TOLLERANZA = 2.0


def eseguibile(radice=RADICE):
    return os.path.join(radice, "dist", NOME, f"{NOME}.exe")


def _portati(radice):
    """I file che il pacchetto porta, coi percorsi relativi alla radice."""
    for nome in sorted(os.listdir(radice)):
        if nome.endswith(".py") and nome not in FUORI_DAL_PACCHETTO:
            yield nome
    for nome in FILE:
        if os.path.isfile(os.path.join(radice, nome)):
            yield nome
    for cartella in CARTELLE:
        for dove, cartelle, file in os.walk(os.path.join(radice, cartella)):
            cartelle[:] = [c for c in cartelle if c != "__pycache__"]
            for nome in file:
                yield os.path.relpath(os.path.join(dove, nome), radice)


def piu_nuovi_del_pacchetto(radice=RADICE):
    """I file cambiati dopo la compilazione, dal più recente; vuoto se la dist è fresca. Senza
    l'eseguibile solleva FileNotFoundError."""
    compilato = os.path.getmtime(eseguibile(radice))
    nuovi = [(os.path.getmtime(os.path.join(radice, nome)), nome) for nome in _portati(radice)]
    return [nome for ora, nome in sorted(nuovi, reverse=True) if ora > compilato + TOLLERANZA]


def avviso_sul_ponte(radice=RADICE):
    """None se il ponte compilato in bridge/dist è quello dei sorgenti di bridge; altrimenti il
    testo da stampare. Lo chiede SoundClay.spec prima di impacchettare: un ponte rimasto da una
    compilazione precedente entrerebbe nel pacchetto, e SoundClay all'avvio lo rifiuterebbe."""
    import json
    ponte = os.path.join(radice, "bridge")
    compilato = os.path.join(ponte, "dist", NOME)
    libreria = os.path.join(compilato, "plugin.dll")
    if not os.path.isfile(libreria):
        return "manca il ponte compilato in bridge\\dist\\SoundClay: compilalo con make dist, nella cartella bridge."
    versioni = []
    for cartella in (ponte, compilato):
        with open(os.path.join(cartella, "plugin.json"), encoding="utf-8") as f:
            versioni.append(json.load(f)["version"])
    if versioni[0] != versioni[1]:
        return f"il ponte compilato è la versione {versioni[1]}, i sorgenti dicono {versioni[0]}: ricompilalo con make dist, nella cartella bridge."
    compilata = os.path.getmtime(libreria)
    sorgenti = [os.path.join(ponte, nome) for nome in ("Makefile", "plugin.json")]
    sorgenti += [os.path.join(ponte, "src", nome) for nome in sorted(os.listdir(os.path.join(ponte, "src")))]
    nuovi = [os.path.relpath(s, radice) for s in sorgenti if os.path.isfile(s) and os.path.getmtime(s) > compilata + TOLLERANZA]
    if nuovi:
        return f"i sorgenti del ponte sono più nuovi di plugin.dll ({', '.join(nuovi)}): ricompilalo con make dist, nella cartella bridge."
    return None


def avviso_se_vecchio(radice=RADICE, quanti=5):
    """None se la dist è fresca; altrimenti il testo da stampare, coi primi file più nuovi."""
    nuovi = piu_nuovi_del_pacchetto(radice)
    if not nuovi:
        return None
    elenco = ", ".join(nuovi[:quanti]) + (f" e altri {len(nuovi) - quanti}" if len(nuovi) > quanti else "")
    return f"la cartella dist è più vecchia dei sorgenti: dopo la compilazione sono cambiati {elenco}. Ricompila con PyInstaller, o passa --lo-stesso per impacchettarla com'è."
