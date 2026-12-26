"""Le voci del menu contestuale dei moduli, che in Rack si scelgono col tasto destro.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026, nella 0.16.0.

Rack non le espone come parametri: stanno nei dati del modulo, quelli che dataToJson scrive nella
patch. Qui si descrivono, modello per modello, con la chiave dei dati, il nome che Rack dà alla
voce e le scelte, coi testi di Rack. Il Fronte le mostra come righe dopo i parametri, e le cambia
col comando opzioni del collegamento dal vivo. Per ora c'è il MIDI to CV del Core, letto nei
sorgenti di Rack 2.6.6, src/core/MIDI_CV.cpp e include/dsp/midi.hpp.

Dalla 0.19.0 c'è anche il Recorder del plugin VCV-Recorder 2.0.3, letto in src/Recorder.cpp: il
file, il formato audio, la profondità in bit, il bit rate dei formati compressi e l'aggiunta di
-001, -002 ai nomi. Il file è una voce di tipo file, che si sceglie col dialogo di Windows. La
frequenza di campionamento resta fuori: il Recorder la prende dal motore di Rack. Le voci video
restano fuori. Un Recorder nuovo nasce col file Registrazione.wav, in My SoundClay Recordings
nei Documenti: lo danno le opzioni di partenza.
"""

from lingua import _, plurale

# Dalla 1.9.0 il Fronte mostra anche il menu del modulo letto da Rack: una voce che una riga
# scritta qui già copre non si ripete. Si riconosce dal nome, o dai nomi in "nel_menu" quando nel
# menu di Rack si chiama in un altro modo, come Audio formats per la riga Audio format.


def nomi_nel_menu(opzioni):
    """I nomi delle voci del menu del modulo che le righe scritte a mano coprono già."""
    nomi = set()
    for opzione in opzioni:
        nomi.add(opzione["nome"])
        nomi.update(opzione.get("nel_menu", ()))
    return nomi


def _intervallo_bend(semitoni):
    if semitoni == 0:
        return "Off"
    if semitoni % 12 == 0:
        ottave = semitoni // 12
        return f"{ottave} octave" + ("" if ottave == 1 else "s")
    return f"{semitoni} semitone" + ("" if semitoni == 1 else "s")


MIDI_TO_CV = (
    {"chiave": "channels", "nome": "Polyphony channels",
     "scelte": [("Monophonic", 1)] + [(str(c), c) for c in range(2, 17)]},
    {"chiave": "monoMode", "nome": "Monophonic priority",
     "scelte": list(zip(("Last", "First", "Lowest", "Highest"), range(4), strict=True))},
    {"chiave": "polyMode", "nome": "Polyphony allocation",
     "scelte": list(zip(("Rotate", "Reuse", "Reset", "MPE"), range(4), strict=True))},
    {"chiave": "pwRange", "nome": "Pitch bend range",
     "scelte": [(_intervallo_bend(s), float(s)) for s in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 24, 36, 48)]},
    {"chiave": "smooth", "nome": "Smooth pitch/mod wheel", "scelte": [("Off", False), ("On", True)]},
)

# I formati audio del Recorder, coi nomi e le estensioni del suo menu.
FORMATI_DEL_RECORDER = (("WAV (.wav)", "wav"), ("AIFF (.aif)", "aiff"), ("FLAC (.flac)", "flac"),
                        ("ALAC (.m4a)", "alac"), ("MP3 (.mp3)", "mp3"), ("Opus (.opus)", "opus"))

RECORDER = (
    {"chiave": "path", "nome": "Output file", "tipo": "file", "scelte": []},
    {"chiave": "format", "nome": "Audio format", "scelte": list(FORMATI_DEL_RECORDER), "nel_menu": ("Audio formats",)},
    {"chiave": "depth", "nome": "Bit depth",
     "scelte": [("16 bit", 16), ("24 bit", 24), (_("32 bit, solo WAV e AIFF"), 32)]},
    {"chiave": "bitRate", "nome": _("Bit rate, per MP3 e Opus"), "nel_menu": ("Bit rate",),
     "scelte": [(f"{k} kbps", k * 1000) for k in (128, 160, 192, 224, 256, 320)]},
    {"chiave": "incrementPath", "nome": "Append -001, -002, etc.", "scelte": [("Off", False), ("On", True)]},
)

RECORDER_VCV = ("VCV-Recorder", "Recorder")
# Il pulsante Record: il Recorder non lo legge come parametro, e lo preme il comando registra.
INDICE_RECORD = 1
ESTENSIONI_DEL_RECORDER = {"wav": "wav", "aiff": "aif", "flac": "flac", "alac": "m4a", "mp3": "mp3", "opus": "opus"}

OPZIONI = {("Core", "MIDIToCVInterface"): MIDI_TO_CV, RECORDER_VCV: RECORDER}


def opzioni_del_modello(plugin, modello):
    """Le voci del menu del modello, o un elenco vuoto."""
    return list(OPZIONI.get((plugin, modello), ()))


def e_il_recorder(oggetto):
    return (oggetto.plugin, oggetto.modello) == RECORDER_VCV


# Dalla 1.16.0 MIDI-CAT e MIDI-CAT XL di stoermelder nascono in ascolto di SoundClay,
# come i moduli MIDI del Core; le loro porte non sono quelle del Core, e il ponte non le vede, così
# la si scrive nei dati: 5371 è il driver di SoundClay, in bridge/src/tastiera.cpp.
MIDI_CAT = (("Stoermelder-P1", "MidiCat"), ("Stoermelder-P1", "MidiCatXl"))
TASTIERA_DI_SOUNDCLAY = {"driver": 5371, "deviceName": "SoundClay keyboard", "channel": -1}
# Dalla 2.17.0, issue 20: i moduli che imparano un CC o una nota ascoltano invece SoundClay controller, dove
# arrivano tutti gli apparecchi MIDI collegati, tastiera compresa. Quelli che si suonano restano sulla tastiera,
# perché i cursori di molti controller mandano gli stessi CC della rotella di modulazione e del pedale.
CONTROLLER_DI_SOUNDCLAY = {"driver": 5371, "deviceName": "SoundClay controller", "channel": -1}
CHE_IMPARANO = {("Core", "MIDI-Map"), ("Core", "MIDICCToCVInterface"), ("Core", "MIDITriggerToCVInterface"), *MIDI_CAT}

# Dalla 2.3.0: Rack, per SoundClay, gira senza finestra, e la sua tastiera QWERTY, che legge i
# tasti premuti nella finestra, non riceve niente. -11 è il driver Computer keyboard/mouse, in
# src/keyboard.cpp di Rack.
DRIVER_QWERTY = -11
# I moduli MIDI del Core che mandano: la loro porta non ascolta.
MIDI_IN_USCITA = ("CV-MIDI", "CV-CC", "CV-Gate")


def porta_di_soundclay(plugin, modello):
    """La porta di SoundClay che quel modulo ascolta: SoundClay controller se impara, altrimenti la tastiera."""
    return CONTROLLER_DI_SOUNDCLAY if (plugin, modello) in CHE_IMPARANO else TASTIERA_DI_SOUNDCLAY


def porte_in_ascolto(plugin, modello, dati):
    """Dalla 2.4.0: le chiavi dei dati di un modulo che sono porte MIDI d'ingresso, come midi del
    MIDI to CV o midiInput di MIDI-CAT. Un modulo di altri che chiama la sua porta in un altro modo
    si riconosce soltanto se ascolta la tastiera QWERTY, che è un driver di soli ingressi."""
    if not isinstance(dati, dict):
        return []

    def ascolta(chiave, porta):
        if plugin == "Core":
            return chiave == "midi" and modello not in MIDI_IN_USCITA
        return chiave.casefold().startswith("midiin") or (porta.get("driver") == DRIVER_QWERTY and "output" not in chiave.casefold())
    return [chiave for chiave, porta in dati.items() if isinstance(porta, dict) and ascolta(chiave, porta)]


def opzioni_di_partenza(plugin, modello):
    """Le opzioni di un modulo nuovo, non da un preset: il Recorder nasce col suo file, MIDI-CAT
    in ascolto di SoundClay controller."""
    if (plugin, modello) == RECORDER_VCV:
        import percorsi
        return {"path": percorsi.file_registrazione()}
    if (plugin, modello) in MIDI_CAT:
        return {"midiInput": dict(porta_di_soundclay(plugin, modello))}
    return {}


def porte_nei_dati(plugin, modello):
    """Dalla 1.16.0: le chiavi dei dati che sono porte MIDI, nei moduli che non hanno quelle del
    Core, come MIDI-CAT; Initialize le rimette di partenza, e SoundClay quelle di prima."""
    return ("midiInput", "midiOutput") if (plugin, modello) in MIDI_CAT else ()


def testo_della_registrazione(dati):
    """Quel che si dice dopo registra: avviata o fermata, e i problemi."""
    problemi = "; ".join(dati.get("problemi", []))
    if not dati.get("quanti"):
        if dati.get("accesa"):
            return _("La registrazione non è partita: {problemi}").format(problemi=problemi)
        return _("La registrazione non si è fermata: {problemi}").format(problemi=problemi)
    testo = _("Registrazione avviata") if dati.get("accesa") else _("Registrazione fermata")
    if dati["quanti"] > 1:
        testo += ", " + plurale(dati["quanti"], "{n} Recorder", "{n} Recorder")
    if problemi:
        testo += ". " + _("Problemi: {problemi}").format(problemi=problemi)
    return testo


def testo_della_musica(dati):
    """Dalla 2.22.0, quel che si dice dopo l'esito, se con la registrazione è partito un Player. A parte, perché nei
    titoli C4 è una nota e non una casa."""
    import playlist
    frasi = []
    musica = dati.get("musica", [])
    for oggetto, file in musica:
        if file is not None:
            frase = _("Suona {nome}").format(nome=playlist.nome({"file": file}))
        else:
            frase = _("Non è partito nessun brano") if playlist.di(oggetto) else _("La playlist è vuota")
        frasi.append(f"{oggetto.detto}: {frase}" if len(musica) > 1 else frase)
    return ". ".join(frasi)


def testo_opzione(opzione, valore):
    """Il testo della scelta in uso, come "8" o "2 semitones"; un valore fuori elenco si dice com'è."""
    if opzione.get("tipo") == "file":
        return valore.replace("/", "\\") if valore else _("nessun file")
    for testo, scelta in opzione["scelte"]:
        if scelta == valore:
            return testo
    return _("non letto") if valore is None else str(valore)
