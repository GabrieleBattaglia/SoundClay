"""Crea i preset della cartella examples: piccoli sintetizzatori pronti per cominciare.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la 0.11.0.

Ogni esempio nasce nel Rack vero, senza finestra, coi soli moduli gratuiti di Fundamental e Core
che ogni Rack ha: la griglia, i parametri, i cavi. Poi si collauda misurando col modulo Bridge il
segnale che arriva al modulo Audio, e si salva coi preset di SoundClay: dalla 2.2.0 il solo .vcv,
perché Gabriele il 21 dicembre 2026 ha tolto i .json commentati degli esempi.
Nessun modulo Audio ha una scheda scelta: il generatore non suona, e chi apre un esempio sceglie
la sua nel Fronte dell'Audio 2. I moduli MIDI-CV ascoltano SoundClay keyboard, la tastiera
virtuale. I nomi dati con F2 non entrano negli esempi.

Uso: python strumenti/crea_esempi.py, a Rack chiuso. Si ferma da solo dopo LIMITE secondi.
Dal 9 dicembre 2026, con Tre quinte che vibrano: dopo il nome dello script si possono dare gli inizi dei nomi
degli esempi da rifare, per esempio python strumenti/crea_esempi.py 11, e gli altri restano come
sono. Un esempio può avere le sue opzioni del MIDI to CV, in opzioni_midi, e le sue prove: messaggi
MIDI mandati a SoundClay keyboard con l'accordo tenuto, e dopo ognuno la lettura di un oggetto.
Dalla 1.6.0 una prova può dire anche l'attesa prima della lettura e quanto dura la lettura, per
prendere il colpo appena partito; le note accese nelle prove si spengono. Tempi più fini di qualche
decina di millisecondi non si misurano così: fra Python e Rack le attese sbagliano di tanto.
Prima di salvare, le rotelle tornano a riposo, così il preset non nasce con la rotella spostata.
Dal 21 dicembre 2026, con la 1.28.0 e la issue 8, ci sono anche le patch del capitolo 4 del libro di
Enrico Cosimi, nella loro cartella: coi moduli del libro, anche Befaco e Audible Instruments, che
vanno installati. Un esempio può dire la sua cartella, in cartella. Si rifanno con
python strumenti/crea_esempi.py 4.1, e le formule dei moduli sono scritte accanto agli esempi.
Dal 25 dicembre 2026, con la 2.11.0, ci sono anche i generatori di melodie casuali: i progetti stanno
in strumenti/melodie, uno per file, con la loro guida, che lo script scrive in Guida alle melodie
casuali.txt. I nomi degli oggetti lì entrano nella patch, e il collaudo ascolta le note delle voci e
controlla che stiano nella loro scala. I sette esempi di Stella non nascono qui. Con la 2.14.0 e la
issue 15 c'è la regia di un podcast, e dalla 3.1.2 ha due app e il sottofondo che si abbassa da solo.
Il 26 dicembre 2026 Gabriele ha riordinato la cartella: le melodie sono l'08, il 10, il 12, il 14 e il 16, e i vecchi 08, 09, 10 e 11 sono il 09, l'11, il 13 e il 15.
Con la 3.1.0 ci sono tre strumenti da suonare con le manopole della tastiera virtuale: il 18, il 19 e il 20.
Con la 3.3.4 c'è l'accordatore del manuale, il 21: vuole il plugin gratuito NYSTHI.
"""

import math
import os
import sys
import threading
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from melodie import MELODIE  # noqa: E402

import cache_nomi  # noqa: E402
import dal_vivo  # noqa: E402
import griglia as g  # noqa: E402
import manopole  # noqa: E402
import nomi_personali  # noqa: E402
import percorsi  # noqa: E402
import preset  # noqa: E402
from patch_vcv import PLAYER, SORGENTE_APP  # noqa: E402
from rack import ATTESA_AVVIO  # noqa: E402
from version import __version__ as VERSIONE  # noqa: E402

LIMITE = 600
# Il ducking del Player, dalla 3.3.0, coi valori con cui nasce: acceso, quanto abbassa e la soglia in dB, poi anticipo,
# attacco, tenuta e rilascio in secondi, e il volume delle voci, 1 come arrivano.
DUCKING = {10: 1.0, 11: 20.0, 12: -50.0, 13: 0.3, 14: 0.25, 15: 0.5, 16: 2.0, 17: 1.0}
PRIMO_GATE = 28  # i pulsanti Step del SEQ 3 sono i parametri da 28 a 35
CARTELLA = os.path.join(RADICE, "examples")
# I MIDI to CV degli esempi da suonare, come quello di Tastiera SoundClay: 8 voci e pitch bend di 2
# semitoni; il collaudo suona un accordo di Do maggiore.
OPZIONI_MIDI = {"channels": 8, "pwRange": 2.0}
ACCORDO = (60, 64, 67)
# Le note in volt per ottava: il Do centrale è 0 V, ogni semitono un dodicesimo di volt.
DO, RE, MIb, MI, FA, SOL, LA, SIb = 0.0, 2 / 12, 3 / 12, 4 / 12, 5 / 12, 7 / 12, 9 / 12, 10 / 12
# I messaggi MIDI delle rotelle, sul canale 1: il pitch bend in 14 bit, prima i 7 bassi, e il
# controllo 1, la rotella di modulazione.
BEND_SU, BEND_CENTRO, BEND_GIU = (0xE0, 0x7F, 0x7F), (0xE0, 0x00, 0x40), (0xE0, 0x00, 0x00)
MOD_ZERO, MOD_MASSIMA = (0xB0, 1, 0), (0xB0, 1, 127)
# Le formule di Fundamental 2.6.4, lette nei sorgenti, per l'esempio 11.
DO_CENTRALE = 261.6256  # dsp::FREQ_C4
# VCO in FM lineare: la frequenza sale di DO_CENTRALE * volt * Frequency modulation; l'LFO dà ±5 V.
FM_DI_80_HZ = 80 / (DO_CENTRALE * 5)
# LFO: Frequency in Hz è 2 alla potenza di Frequency + volt * Frequency modulation; la pitch wheel
# dà ±5 V, e da 8 a 45 Hz il centro, a rotella ferma, è la loro media geometrica, 19 Hz circa.
LFO_CENTRO, LFO_FM = (math.log2(8) + math.log2(45)) / 2, (math.log2(45) - math.log2(8)) / 2 / 5
# VCF: il taglio è DO_CENTRALE * 2 alla (10 * Cutoff frequency - 5 + volt * Cutoff frequency CV);
# la mod wheel dà da 0 a 10 V: a 0 V 2000 Hz, a 10 V 80 Hz.
VCF_2000_HZ = (math.log2(2000 / DO_CENTRALE) + 5) / 10
VCF_CV_FINO_A_80_HZ = (math.log2(80 / DO_CENTRALE) - math.log2(2000 / DO_CENTRALE)) / 10
# Audio 2: Level mostra 40 * log10(valore) dB.
AUDIO_MENO_25_DB = 10 ** (-25 / 40)
# Per l'esempio 13. ADSR: Decay e Release in ms sono 10 alla potenza di 4 per il valore, e un volt
# all'ingresso vale un decimo di Decay CV; la mod wheel, da 0 a 10 V, porta il tempo da 40 a 600 ms.
DECADIMENTO_40_MS = math.log10(40) / 4
DECADIMENTO_CV_FINO_A_600_MS = (math.log10(600) - math.log10(40)) / 4
# VCF del rumore: a inviluppo spento 200 Hz, a inviluppo pieno, 10 V, cinque ottave sopra, 6400 Hz.
VCF_200_HZ = (math.log2(200 / DO_CENTRALE) + 5) / 10
# Per gli esempi 18, 19 e 20: una manopola, da 0 a 10 V, porta il taglio da 100 a 8000 Hz.
VCF_100_HZ = (math.log2(100 / DO_CENTRALE) + 5) / 10
VCF_CV_MANOPOLA = math.log2(8000 / 100) / 10


def dati_manopole(*valori):
    """I dati del MIDI CC to CV con le manopole della tastiera virtuale, ognuna al suo valore, da 0 a 127."""
    tutti = [0] * 128
    for cc, valore in zip(manopole.CC, valori, strict=False):
        tutti[cc] = valore
    return {"ccs": list(manopole.OPZIONI["ccs"]), "values": tutti}


def nota_su(nota):
    return (0x90, nota, 100)

# Gli esempi: nome, descrizione, che fino alla 2.1.0 apriva il .json, misura della griglia, oggetti
# {casa: (plugin, modello, {indice del parametro: valore})}, i passi muti dei SEQ 3,
# cavi (casa, uscita, casa, ingresso), le case dei MIDI-CV e la casa da misurare, che è
# quella collegata all'Audio.
ESEMPI = [
    {
        "nome": "01 Primo suono",
        "descrizione": [
            "Il suono più semplice: un VCO, l'oscillatore, collegato all'Audio 2. Suona un Do centrale continuo, 261.63 Hz, con l'onda sinusoidale.",
            "Prova: nel Fronte del VCO cambia Frequency con le frecce; scollega e ricollega il cavo; sposta il cavo sull'uscita Sawtooth e senti la differenza.",
        ],
        "misura": (3, 2),
        "oggetti": {"A1": ("Fundamental", "VCO", {2: 0.0}), "B1": ("Core", "AudioInterface2", {0: 0.5})},
        "cavi": [("A1", 0, "B1", 0), ("A1", 0, "B1", 1)],
        "ascolta": "A1",
    },
    {
        "nome": "02 Sequenza che suona da sola",
        "descrizione": [
            "Un basso in sequenza, senza tastiera: il SEQ 3 suona otto note a 120 battiti al minuto. Il VCO dà l'onda a dente di sega, il VCF la filtra,",
            "l'ADSR apre filtro e VCA a ogni passo, il VCA dà il volume. Prova: cambia i CV 1 dei passi nel SEQ 3, il Tempo, Cutoff e Resonance del VCF, Release dell'ADSR.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Fundamental", "SEQ3", {0: 1.0, 3: 8.0, **{4 + i: v for i, v in enumerate((DO, MIb, SOL, SIb, 1.0, SOL, FA, MIb))}}),
            "B1": ("Fundamental", "VCO", {2: -12.0}),
            "C1": ("Fundamental", "VCF", {0: 0.5, 2: 0.35, 3: 0.5}),
            "C2": ("Fundamental", "ADSR", {0: 0.0, 1: 0.6, 2: 0.0, 3: 0.55}),
            "D1": ("Fundamental", "VCA-1", {0: 1.0}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 1, "B1", 0), ("A1", 0, "C2", 4), ("B1", 2, "C1", 3), ("C2", 0, "C1", 0), ("C1", 0, "D1", 1),
                 ("C2", 0, "D1", 0), ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        "ascolta": "D1",
    },
    {
        "nome": "03 Synth da tastiera",
        "descrizione": [
            "Il sintetizzatore classico, da suonare: il MIDI-CV riceve le note dalla tastiera virtuale di SoundClay, o da una tastiera MIDI scelta nel suo Fronte,",
            "e dà al VCO la nota e all'ADSR il gate. VCO, VCF e VCA come nella sequenza. Prova: Attack lungo per un suono d'archi, Sustain a zero per un suono pizzicato.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "C1": ("Fundamental", "VCF", {0: 0.55, 2: 0.25, 3: 0.35}),
            "C2": ("Fundamental", "ADSR", {0: 0.3, 1: 0.6, 2: 0.6, 3: 0.6}),
            "D1": ("Fundamental", "VCA-1", {0: 1.0}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 1, "C2", 4), ("B1", 2, "C1", 3), ("C2", 0, "C1", 0), ("C1", 0, "D1", 1),
                 ("C2", 0, "D1", 0), ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        "midi": ["A1"],
        "ascolta": "D1",
    },
    {
        "nome": "04 Filtro che respira",
        "descrizione": [
            "Due VCO quasi accordati, un Do grave e uno un decimo di semitono più su: battono fra loro. Il Mix li somma, il VCF li filtra,",
            "e un LFO lento, una volta ogni sei secondi circa, apre e chiude il filtro. Prova: cambia la Frequency dell'LFO, la Resonance del VCF, l'accordatura del secondo VCO.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Fundamental", "VCO", {2: -24.0}),
            "A2": ("Fundamental", "VCO", {2: -23.9}),
            "B1": ("Fundamental", "Mixer", {0: 0.5}),
            "C1": ("Fundamental", "VCF", {0: 0.55, 2: 0.5, 3: 0.6}),
            "C2": ("Fundamental", "LFO", {0: 0.0, 2: -2.5}),
            "D1": ("Fundamental", "VCA-1", {0: 0.7}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 2, "B1", 0), ("A2", 2, "B1", 1), ("B1", 0, "C1", 3), ("C2", 1, "C1", 0), ("C1", 0, "D1", 1),
                 ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        "ascolta": "D1",
    },
    {
        "nome": "05 Vento",
        "descrizione": [
            "Nessun oscillatore: il Noise dà il rumore rosa, il VCF con molta risonanza ne tiene una fascia, e un LFO lentissimo la sposta su e giù, come il vento.",
            "Prova: le altre uscite del Noise, dal bianco al nero; la Resonance del VCF; l'uscita Highpass del VCF invece della Lowpass.",
        ],
        "misura": (4, 2),
        "oggetti": {
            "A1": ("Fundamental", "Noise", {}),
            "B1": ("Fundamental", "VCF", {0: 0.6, 2: 0.75, 3: 0.5}),
            "B2": ("Fundamental", "LFO", {0: 0.0, 2: -3.0}),
            "C1": ("Fundamental", "VCA-1", {0: 0.6}),
            "D1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 1, "B1", 3), ("B2", 0, "B1", 0), ("B1", 0, "C1", 1), ("C1", 0, "D1", 0), ("C1", 0, "D1", 1)],
        "ascolta": "C1",
    },
    {
        "nome": "06 Eco nello spazio",
        "descrizione": [
            "Una melodia pentatonica in sequenza, con alcuni passi muti, l'onda triangolare del VCO e un Delay che la ripete sempre più piano.",
            "Prova: nel Delay cambia Time, Feedback e Mix; nel SEQ 3 accendi e spegni i passi con i pulsanti Step trigger.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Fundamental", "SEQ3", {0: 0.5, 3: 8.0, **{4 + i: v for i, v in enumerate((DO, RE, MI, SOL, LA, 1.0, LA, SOL))}}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "C1": ("Fundamental", "VCA-1", {0: 1.0}),
            "C2": ("Fundamental", "ADSR", {0: 0.0, 1: 0.6, 2: 0.0, 3: 0.62}),
            "D1": ("Fundamental", "Delay", {0: 0.7, 1: 0.55, 2: 0.5, 3: 0.45}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "muti": {"A1": [2, 5, 7]},
        "cavi": [("A1", 1, "B1", 0), ("A1", 0, "C2", 4), ("B1", 1, "C1", 1), ("C2", 0, "C1", 0), ("C1", 0, "D1", 4),
                 ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        "ascolta": "D1",
    },
    {
        "nome": "07 Flauto col vibrato",
        "descrizione": [
            "Un suono dolce da suonare con la tastiera: onda triangolare un'ottava sopra, un attacco morbido, e un LFO a 5 Hz che fa vibrare appena la nota,",
            "attraverso l'ingresso FM del VCO. Prova: Frequency modulation del VCO per un vibrato più largo, Frequency dell'LFO per uno più rapido.",
        ],
        "misura": (4, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 12.0, 4: 0.01}),
            "B2": ("Fundamental", "LFO", {0: 0.0, 2: 2.32}),
            "C1": ("Fundamental", "VCA-1", {0: 0.6}),
            "C2": ("Fundamental", "ADSR", {0: 0.45, 1: 0.6, 2: 0.8, 3: 0.6}),
            "D1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 0, "B1", 0), ("B2", 0, "B1", 1), ("A1", 1, "C2", 4), ("B1", 1, "C1", 1), ("C2", 0, "C1", 0),
                 ("C1", 0, "D1", 0), ("C1", 0, "D1", 1)],
        "midi": ["A1"],
        "ascolta": "C1",
    },
    {
        "nome": "09 Pronto da suonare",
        "descrizione": [
            "Un sintetizzatore completo da suonare con la tastiera virtuale, Ctrl+K, o con la tastiera MIDI: due VCO a dente di sega appena scordati, sommati dal Mix,",
            "un VCF che l'ADSR apre a ogni nota, il VCA e un Delay che allarga il suono. Prova: Resonance e Cutoff del VCF, Release dell'ADSR, Feedback e Mix del Delay.",
        ],
        "misura": (7, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "B2": ("Fundamental", "VCO", {2: 0.1}),
            "C1": ("Fundamental", "Mixer", {0: 0.5}),
            "D1": ("Fundamental", "VCF", {0: 0.45, 2: 0.3, 3: 0.4}),
            "D2": ("Fundamental", "ADSR", {0: 0.35, 1: 0.65, 2: 0.5, 3: 0.62}),
            "E1": ("Fundamental", "VCA-1", {0: 1.0}),
            "F1": ("Fundamental", "Delay", {0: 0.55, 1: 0.35, 2: 0.5, 3: 0.25}),
            "G1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 0, "B2", 0), ("A1", 1, "D2", 4), ("B1", 2, "C1", 0), ("B2", 2, "C1", 1),
                 ("C1", 0, "D1", 3), ("D2", 0, "D1", 0), ("D1", 0, "E1", 1), ("D2", 0, "E1", 0), ("E1", 0, "F1", 4),
                 ("F1", 0, "G1", 0), ("F1", 0, "G1", 1)],
        "midi": ["A1"],
        "ascolta": "F1",
    },
    {
        # Chiesto da Gabriele il 9 dicembre 2026, con tutti i numeri.
        "nome": "11 Tre quinte che vibrano",
        "descrizione": [
            "Tre VCO a onda quadra, a una quinta l'uno dall'altro, suonati dalla tastiera; un LFO sinusoidale li fa vibrare tutti di 80 Hz in su e in giù.",
            "La pitch wheel cambia la velocità del vibrato, da 8 a 45 Hz; la mod wheel chiude il filtro passa basso, da 2000 a 80 Hz. Audio 2 a -25 dB.",
        ],
        "misura": (6, 3),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "A2": ("Fundamental", "LFO", {0: 0.0, 2: LFO_CENTRO, 3: LFO_FM}),
            "B1": ("Fundamental", "VCO", {2: 0.0, 4: FM_DI_80_HZ, 7: 1.0}),
            "B2": ("Fundamental", "VCO", {2: 7.0, 4: FM_DI_80_HZ, 7: 1.0}),
            "B3": ("Fundamental", "VCO", {2: 14.0, 4: FM_DI_80_HZ, 7: 1.0}),
            "C1": ("Fundamental", "Mixer", {0: 0.5}),
            "D1": ("Fundamental", "VCF", {0: VCF_2000_HZ, 2: 0.0, 3: VCF_CV_FINO_A_80_HZ}),
            "D2": ("Fundamental", "ADSR", {0: 0.25, 1: 0.6, 2: 1.0, 3: 0.55}),
            "E1": ("Fundamental", "VCA-1", {0: 1.0}),
            "F1": ("Core", "AudioInterface2", {0: AUDIO_MENO_25_DB}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 0, "B2", 0), ("A1", 0, "B3", 0), ("A1", 1, "D2", 4), ("A1", 4, "A2", 0), ("A1", 5, "D1", 0),
                 ("A2", 0, "B1", 1), ("A2", 0, "B2", 1), ("A2", 0, "B3", 1), ("B1", 3, "C1", 0), ("B2", 3, "C1", 1), ("B3", 3, "C1", 2),
                 ("C1", 0, "D1", 3), ("D1", 0, "E1", 1), ("D2", 0, "E1", 0), ("E1", 0, "F1", 0), ("E1", 0, "F1", 1)],
        "midi": ["A1"],
        # La pitch wheel qui muove l'LFO e non piega le note: Pitch bend range a zero.
        "opzioni_midi": {"channels": 8, "pwRange": 0.0},
        "ascolta": "E1",
        "prove": [
            ("le tre quinte, Do, Sol e Re, prima voce", (), ["B1", "B2", "B3"]),
            ("LFO a rotella ferma, 19 Hz", (), ["A2"]),
            ("LFO con la pitch wheel in alto, 45 Hz", BEND_SU, ["A2"]),
            ("LFO con la pitch wheel in basso, 8 Hz", BEND_GIU, ["A2"]),
            ("mod wheel al massimo, 10 V e il filtro chiuso", BEND_CENTRO + MOD_MASSIMA, ["A1", "E1"]),
        ],
    },
    {
        # Chiesto da Gabriele il 9 dicembre 2026: un colpo di batteria intonato. Scelte sue: l'inviluppo
        # chiude il filtro, la mod wheel ne cambia la velocità, il colpo dura da 40 a 600 ms, il filtro
        # lavora sul solo rumore.
        "nome": "13 Colpo intonato",
        "descrizione": [
            "Un colpo di batteria che suona la nota: a ogni tasto un rumore bianco e un'onda sinusoidale partono insieme e si spengono subito, e il filtro",
            "si chiude sul rumore mentre il colpo decade. La mod wheel allunga il colpo, da 40 a 600 ms, e rallenta insieme la chiusura del filtro.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "A2": ("Fundamental", "Noise", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "B2": ("Fundamental", "VCF", {0: VCF_200_HZ, 2: 0.2, 3: 0.5}),
            "C1": ("Fundamental", "Mixer", {0: 1.0}),
            "C2": ("Fundamental", "ADSR", {0: 0.0, 1: DECADIMENTO_40_MS, 2: 0.0, 3: DECADIMENTO_40_MS,
                                            5: DECADIMENTO_CV_FINO_A_600_MS, 7: DECADIMENTO_CV_FINO_A_600_MS}),
            "D1": ("Fundamental", "VCA-1", {0: 1.0}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 1, "C2", 4), ("A1", 6, "C2", 5), ("A1", 5, "C2", 1), ("A1", 5, "C2", 3), ("A2", 0, "B2", 3),
                 ("C2", 0, "B2", 0), ("C2", 0, "D1", 0), ("B1", 0, "C1", 0), ("B2", 0, "C1", 1), ("C1", 0, "D1", 1), ("D1", 0, "E1", 0),
                 ("D1", 0, "E1", 1)],
        "midi": ["A1"],
        # Una voce sola, come un tamburo: un colpo nuovo riparte dal Retrigger anche a tasto tenuto.
        "opzioni_midi": {"channels": 1, "pwRange": 2.0},
        "ascolta": "D1",
        "prove": [
            # Il colpo appena partito: rumore filtrato e sinusoide.
            ("colpo appena partito, rumore filtrato", nota_su(72), ["B2"], 0.0, 0.08),
            # I tempi del Decay, 40 e 600 ms, non si misurano qui: fra Python e Rack le attese sbagliano
            # di decine di millisecondi. Misurati il 9 dicembre con un LFO che fa ripartire l'ADSR a ritmo
            # fisso: 40.7 e 600.7 ms.
            ("mod wheel al massimo", MOD_MASSIMA, ["A1"]),
        ],
    },
    {
        # Chiesto da Gabriele con la issue 15: la Sorgente app, un microfono, un mixer e il Recorder. Dalla 3.1.2, partendo
        # da un suo esperimento, le app sono due, e c'è il sottofondo, che si abbassa quando suona una qualunque delle altre
        # sorgenti. Nel monitor va solo il sottofondo, scelta di Gabriele del 27 dicembre 2026: NVDA e le app si sentono già
        # da sé, e la copia, che ritarda di un decimo di secondo, farebbe eco. Il Recorder è del plugin gratuito
        # VCV-Recorder, letto nel suo sorgente, 2.0.3: nella patch entra come appena posato, così prende la cartella delle
        # registrazioni di chi la apre.
        "nome": "15 Regia di un podcast",
        "descrizione": [
            "La regia di un podcast: NVDA, due app, il microfono e un sottofondo che si abbassa da solo, in un file MP3. Scegli le schede, le app e i brani, poi Ctrl+Shift+R registra.",
        ],
        "misura": (5, 3),
        "oggetti": {
            "A3": (*SORGENTE_APP, {0: 1.0}),
            "A2": (*SORGENTE_APP, {0: 0.6}),
            "B2": (*SORGENTE_APP, {0: 0.6}),
            "A1": ("Core", "AudioInterface2", {0: 0.0}),
            # Per NVDA: un po' meno bassi e un po' più di presenza. Bogaudio EQS va da -36 a +12 dB.
            "B3": ("Bogaudio", "Bogaudio-EQS", {0: -0.15, 1: 0.0, 2: 0.2}),
            # Per la voce: compressore 4 a 1, morbido, e 6 dB di guadagno in uscita.
            "B1": ("Bogaudio", "Bogaudio-Pressor", {0: 0.6, 1: 0.7, 2: 0.2, 3: 0.35, 4: 0.25}),
            # Il Player come l'ha messo Gabriele: dissolvenza di 2.5 s, Ripeti e Casuale accesi. Dalla 3.3.0 è lui ad
            # abbassare la musica, coi suoi valori di partenza, e manda alla registrazione le voci e la musica insieme.
            "C1": (*PLAYER, {5: 1.0, 6: 2.5, 7: 1.0, 8: 1.0, 9: 1.0, **DUCKING}),
            # NVDA nei canali 1 e 2, App 1 nel 3 e nel 4, il microfono nel 5, App 2 nel 6 e nel 7. Il sottofondo non passa di
            # qui: così l'uscita del banco è la somma di tutto quello che lo deve abbassare, e va negli ingressi Voce del Player.
            "C2": ("Bogaudio", "Bogaudio-Mix8", {0: 0.88, 2: -1.0, 3: 0.88, 5: 1.0, 6: 0.8, 8: -1.0, 9: 0.8, 11: 1.0, 12: 0.909, 14: 0.0,
                                                 15: 0.8, 17: -1.0, 18: 0.8, 20: 1.0}),
            # Il limitatore, perché le voci insieme non distorcano il file: riceve le uscite Ducking del Player.
            "D2": ("Bogaudio", "Bogaudio-Lmtr", {0: 0.75}),
            # Due Audio 2, come nel 17: il microfono e la cuffia sono quasi sempre due schede.
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
            "E2": ("VCV-Recorder", "Recorder", {0: 1.0}),
            "E3": ("Core", "Notes", {}),
        },
        "nomi": {"A3": "NVDA", "A2": "App 1", "B2": "App 2", "A1": "Microfono", "B3": "Toni di NVDA", "B1": "Compressore della voce",
                 "C1": "Sottofondo", "C2": "Banco", "D2": "Limitatore", "E1": "Monitor", "E2": "File MP3",
                 "E3": "Istruzioni"},
        "dati": {"A3": {"app": "nvda.exe", "nome": "NVDA"}, "A2": {"app": "", "nome": ""}, "B2": {"app": "", "nome": ""},
                 "C1": {"playlist": []},
                 "E2": {"format": "mp3", "bitRate": 192000, "incrementPath": True},
                 "E3": {"text": "Regia di un podcast: NVDA, due app, il microfono e un sottofondo in un file MP3.\n"
                                "1. In A1, Microfono, scegli il microfono; in E1, Monitor, la cuffia.\n"
                                "2. In A2, App 1, e in B2, App 2, scegli i programmi nella riga App. Una sola va bene lo stesso.\n"
                                "3. In C1, Sottofondo, Invio sulla riga Playlist, poi Alt+F: aggiungi i brani.\n"
                                "4. Ctrl+Shift+R registra e fa partire il sottofondo; di nuovo, lo sfuma e ferma. Il file va in My SoundClay Recordings.\n"
                                "Il sottofondo si abbassa da solo quando parli, quando parla NVDA e quando suona un'app.\n"
                                "Nel monitor c'è solo il sottofondo: NVDA e le app le senti già da Windows, e la loro copia farebbe eco."}},
        "assenti": {"E2": {"nome": "Recorder", "ingressi": [{"indice": i, "nome": n} for i, n in enumerate(("Gate", "Trigger", "Left/mono", "Right"))],
                           "uscite": []}},
        "cavi": [("A3", 0, "B3", 0), ("A3", 1, "B3", 1), ("B3", 0, "C2", 2), ("B3", 1, "C2", 5), ("A2", 0, "C2", 8), ("A2", 1, "C2", 11),
                 ("A1", 0, "B1", 0), ("B1", 1, "C2", 14), ("B2", 0, "C2", 17), ("B2", 1, "C2", 20),
                 # Il banco negli ingressi Voce del Player; le uscite Ducking al file, e Sinistra e Destra, senza ritardo, in cuffia.
                 ("C2", 0, "C1", 7), ("C2", 1, "C1", 8), ("C1", 2, "D2", 0), ("C1", 3, "D2", 1), ("D2", 0, "E2", 2), ("D2", 1, "E2", 3),
                 ("C1", 0, "E1", 0), ("C1", 1, "E1", 1)],
        # Si misura il banco: senza il Recorder il cavo del limitatore in Rack non c'è. Suona quello che
        # suonano le app, e nel collaudo possono tacere.
        "ascolta": "C2",
        "muto": True,
    },
    {
        # Dalla 2.21.0, issue 17 di Gabriele: il Player coi sottofondi, e la voce che li abbassa. Qui la musica va
        # anche alle casse, perché il Player si sente solo da Rack: non è la copia di niente.
        "nome": "17 Podcast con la musica che si abbassa",
        "descrizione": [
            "La tua voce con un sottofondo che si abbassa da solo quando parli, e torna su quando taci. Aggiungi i brani al Player, e Ctrl+Shift+R registra e fa partire la musica.",
        ],
        "misura": (5, 3),
        "oggetti": {
            "A3": (*PLAYER, {5: 1.0, 6: 2.0, 7: 1.0, 9: 1.0, **DUCKING}),
            # Due Audio 2, dalla 2.21.2: con WASAPI, il driver di partenza, il microfono e la cuffia sono quasi sempre
            # due schede, una senza uscite e una senza ingressi.
            "A1": ("Core", "AudioInterface2", {0: 0.0}),
            "C3": ("Core", "AudioInterface2", {0: 1.0}),
            # Lo stesso compressore della Regia di un podcast.
            "B1": ("Bogaudio", "Bogaudio-Pressor", {0: 0.6, 1: 0.7, 2: 0.2, 3: 0.35, 4: 0.25}),
            "D2": ("Bogaudio", "Bogaudio-Lmtr", {0: 0.75}),
            "E2": ("VCV-Recorder", "Recorder", {0: 1.0}),
            "E3": ("Core", "Notes", {}),
        },
        "nomi": {"A3": "Sottofondo", "A1": "Microfono", "C3": "Cuffia", "B1": "Compressore della voce",
                 "D2": "Limitatore", "E2": "File MP3", "E3": "Istruzioni"},
        "dati": {"A3": {"playlist": []},
                 "E2": {"format": "mp3", "bitRate": 192000, "incrementPath": True},
                 "E3": {"text": "Podcast con la musica: il sottofondo si abbassa da solo quando parli.\n"
                                "1. In A1, Microfono, scegli il microfono; in C3, Cuffia, da dove vuoi sentire.\n"
                                "2. In A3, Sottofondo, Invio sulla riga Playlist, poi Alt+F: aggiungi i brani.\n"
                                "3. Nella playlist, Invio su un brano lo fa partire.\n"
                                "4. Ctrl+Shift+R registra e fa partire la musica; di nuovo, la sfuma e ferma. Il file va in My SoundClay Recordings.\n"
                                "In cuffia senti la musica e non la tua voce. Usa la cuffia, o il microfono riprende la musica."}},
        "assenti": {"E2": {"nome": "Recorder", "ingressi": [{"indice": i, "nome": n} for i, n in enumerate(("Gate", "Trigger", "Left/mono", "Right"))],
                           "uscite": []}},
        # La voce nel Player, che la rimette al centro; al file le uscite Ducking, in cuffia Sinistra e Destra.
        "cavi": [("A1", 0, "B1", 0), ("B1", 1, "A3", 7), ("A3", 2, "D2", 0), ("A3", 3, "D2", 1), ("D2", 0, "E2", 2), ("D2", 1, "E2", 3),
                 ("A3", 0, "C3", 0), ("A3", 1, "C3", 1)],
        "ascolta": "A3",
        "muto": True,
    },
    # Dalla 3.1.0, chiesti da Gabriele: tre strumenti da suonare con le manopole della tastiera virtuale, una, due e tre.
    # Le manopole nascono in mezzo alla corsa, così il suono c'è già prima di toccarle.
    {
        "nome": "18 Filtro con una manopola",
        "descrizione": [
            "Un sintetizzatore da suonare con la tastiera virtuale, Ctrl+K, e una manopola sola: 1 e A muovono la Manopola 1A, che apre e chiude il filtro.",
            "Dal MIDI CC to CV, qui col nome Manopole, esce una tensione da 0 a 10 volt che va all'ingresso Frequency del VCF.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "A2": (*manopole.MODULO, {}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "C1": ("Fundamental", "VCF", {0: VCF_100_HZ, 2: 0.4, 3: VCF_CV_MANOPOLA}),
            "D1": ("Fundamental", "VCA-1", {0: 1.0}),
            "D2": ("Fundamental", "ADSR", {0: 0.3, 1: 0.6, 2: 0.7, 3: 0.62}),
            "E1": ("Core", "AudioInterface2", {0: 0.8}),
        },
        "nomi": {"A2": "Manopole"},
        "dati": {"A2": dati_manopole(64)},
        "cavi": [("A1", 0, "B1", 0), ("A1", 1, "D2", 4), ("B1", 2, "C1", 3), ("A2", 0, "C1", 0), ("C1", 0, "D1", 1), ("D2", 0, "D1", 0),
                 ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        "midi": ["A1"],
        "ascolta": "D1",
        "prove": [(f"Manopola 1A a {v}", (0xB0, manopole.CC[0], v), ("A2", "D1")) for v in (0, 64, 127)],
    },
    {
        "nome": "19 Vibrato con due manopole",
        "descrizione": [
            "Una voce di clarinetto, a onda quadra, da suonare con la tastiera virtuale. 1 e A aprono e chiudono il filtro; 4 e F danno più o meno vibrato.",
            "La Manopola 4F apre il VCA in B2, col nome Vibrato, che lascia passare l'LFO verso la frequenza del VCO: a zero la nota è ferma.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "A2": (*manopole.MODULO, {}),
            "B1": ("Fundamental", "VCO", {2: 0.0, 4: 0.02}),
            "B2": ("Fundamental", "VCA-1", {0: 1.0}),
            "C1": ("Fundamental", "VCF", {0: VCF_100_HZ, 2: 0.15, 3: VCF_CV_MANOPOLA}),
            "C2": ("Fundamental", "LFO", {0: 0.0, 2: math.log2(5.5)}),
            "D1": ("Fundamental", "VCA-1", {0: 1.0}),
            "D2": ("Fundamental", "ADSR", {0: 0.42, 1: 0.6, 2: 0.8, 3: 0.55}),
            "E1": ("Core", "AudioInterface2", {0: 0.8}),
        },
        "nomi": {"A2": "Manopole", "B2": "Vibrato"},
        "dati": {"A2": dati_manopole(64, 38)},
        "cavi": [("A1", 0, "B1", 0), ("A1", 1, "D2", 4), ("B1", 3, "C1", 3), ("A2", 0, "C1", 0), ("C2", 0, "B2", 1), ("A2", 1, "B2", 0), ("B2", 0, "B1", 1),
                 ("C1", 0, "D1", 1), ("D2", 0, "D1", 0), ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        "midi": ["A1"],
        "ascolta": "D1",
        "prove": [(f"Manopola 4F a {v}", (0xB0, manopole.CC[1], v), ("B2", "D1")) for v in (0, 64, 127)],
    },
    {
        "nome": "20 Eco con tre manopole",
        "descrizione": [
            "Due oscillatori appena scordati, da suonare con la tastiera virtuale e tre manopole: 1 e A il filtro, 4 e F la risonanza, 8 e K l'eco.",
            "Col latch, F9, le note restano accese da sole e le mani sono libere per le manopole.",
        ],
        "misura": (7, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "A2": (*manopole.MODULO, {}),
            "B1": ("Fundamental", "VCO", {2: -12.0}),
            "B2": ("Fundamental", "VCO", {2: -11.9}),
            "C1": ("Fundamental", "Mixer", {0: 0.5}),
            "D1": ("Fundamental", "VCF", {0: VCF_100_HZ, 2: 0.0, 3: VCF_CV_MANOPOLA, 5: 0.85}),
            "E1": ("Fundamental", "VCA-1", {0: 1.0}),
            "E2": ("Fundamental", "ADSR", {0: 0.25, 1: 0.6, 2: 0.6, 3: 0.55}),
            "F1": ("Fundamental", "Delay", {0: 0.62, 1: 0.45, 2: 0.5, 3: 0.0, 7: 0.5}),
            "G1": ("Core", "AudioInterface2", {0: 0.6}),
        },
        "nomi": {"A2": "Manopole"},
        "dati": {"A2": dati_manopole(64, 38, 38)},
        "cavi": [("A1", 0, "B1", 0), ("A1", 0, "B2", 0), ("A1", 1, "E2", 4), ("B1", 2, "C1", 0), ("B2", 2, "C1", 1), ("C1", 0, "D1", 3), ("A2", 0, "D1", 0), ("A2", 1, "D1", 1),
                 ("D1", 0, "E1", 1), ("E2", 0, "E1", 0), ("E1", 0, "F1", 4), ("A2", 2, "F1", 3), ("F1", 0, "G1", 0), ("F1", 0, "G1", 1)],
        "midi": ["A1"],
        "ascolta": "F1",
        "prove": [(f"Manopola {manopole.NOMI[n]} a {v}", (0xB0, manopole.CC[n], v), ("D1", "F1")) for n in (0, 1, 2) for v in (0, 127, 64 if n == 0 else 38)],
    },
    {
        # Dalla 3.3.4, chiesto da Gabriele: l'accordatore del capitolo Costruire un accordatore, già montato, nelle stesse
        # case. HotTuna, del plugin gratuito NYSTHI, dà la nota sull'uscita 4, in volt per ottava, col Do centrale a 0 V.
        # SoundClay i volt li dice a passi di 12 centesimi di semitono, e la frequenza di un VCO al decimo di hertz: per
        # questo la nota la canta un VCO.
        "nome": "21 Accordatore",
        "descrizione": [
            "Un accordatore: suoni una corda davanti al microfono, e in cuffia senti la tua nota insieme a quella giusta più vicina. F8 su Accordatore, in D1, dice le due frequenze.",
            "HotTuna riconosce la nota, e un VCO la ripete com'è. Il Quantizer la porta sul semitono più vicino, e un altro VCO canta quello.",
        ],
        "misura": (5, 2),
        "oggetti": {
            # Il microfono e la cuffia su due Audio 2, come nel 15 e nel 17.
            "A1": ("Core", "AudioInterface2", {0: 1.0}),
            "B1": ("NYSTHI", "HotTuna", {}),
            "C1": ("Fundamental", "VCO", {2: 0.0}),
            "D1": ("Fundamental", "Mixer", {0: 0.3}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
            "B2": ("Fundamental", "Quantizer", {}),
            "C2": ("Fundamental", "VCO", {2: 0.0}),
            "E2": ("Core", "Notes", {}),
        },
        "nomi": {"A1": "Microfono", "B1": "Riconosce la nota", "C1": "Nota suonata", "D1": "Accordatore", "E1": "Cuffia",
                 "B2": "Semitono più vicino", "C2": "Nota giusta", "E2": "Istruzioni"},
        "dati": {"E2": {"text": "Accordatore: senti la tua nota insieme a quella giusta più vicina.\n"
                                "1. In A1, Microfono, scegli il microfono; in E1, Cuffia, la cuffia. Con le casse il microfono risentirebbe le note di Rack.\n"
                                "2. Vai su D1, Accordatore, e suona una corda sola.\n"
                                "3. F8 dice le due frequenze: Channel 1 è la tua corda, Channel 2 la nota giusta. Se la tua è più bassa tira la corda, se è più alta allentala.\n"
                                "4. Gira la chiave ascoltando: più ti avvicini, più i battimenti rallentano. Quando quasi si fermano, la corda è accordata.\n"
                                "Le corde della chitarra: 82.4, 110, 146.8, 196, 246.9 e 329.6 Hz.\n"
                                "Quando la corda tace resta l'ultima nota. La spiegazione è nel manuale, in Costruire un accordatore."}},
        "cavi": [("A1", 0, "B1", 0), ("B1", 3, "C1", 0), ("B1", 3, "B2", 0), ("B2", 0, "C2", 0), ("C1", 0, "D1", 0), ("C2", 0, "D1", 1),
                 ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        # Senza microfono i due VCO cantano il Do centrale. Che riconosca le note è misurato a parte: qui non c'è chi suona.
        "ascolta": "D1",
    },
]

# Gli esempi del capitolo 4 del libro di Enrico Cosimi su VCV Rack, chiesti da Gabriele nella issue 8
# il 21 dicembre 2026: le patch del libro, nate per Rack 0.4, rifatte coi suoi moduli in Rack 2, nella
# loro cartella e coi loro nomi. Fuori i Multiple, perché in Rack 2 un'uscita regge più cavi, e lo
# Scope, che si guarda soltanto.
COSIMI = os.path.join(CARTELLA, "Enrico Cosimi, capitolo 4")


# Befaco A*B+C, letto nei sorgenti di Befaco 2.11.0: Out = A per B per 2 per curva(manopola B), diviso
# 5, più C per curva(manopola C). B scollegato vale 5 V, C scollegato 10 V. La curva non è lineare, e al
# massimo vale 0.98, non 1: una nota passata da C1 al massimo stona del 2%.
def curva_abc(x):
    return (0.109568 * x + 0.281588 * x ** 3 + 0.133841 * x ** 5) / (1 - 0.630374 * x ** 2 + 0.166271 * x ** 4)


def manopola_abc(valore):
    """La manopola di A*B+C, fra -1 e 1, che dà quel valore della curva: la curva sale sempre."""
    basso, alto = -1.0, 1.0
    for _passo in range(60):
        medio = (basso + alto) / 2
        basso, alto = (medio, alto) if curva_abc(medio) < valore else (basso, medio)
    return (basso + alto) / 2


ABC_MASSIMO = curva_abc(1.0)


# L'uscita dell'A*B+C passa da un taglio morbido: sotto i 5 V non cambia niente, sopra si piega, e
# 9.8 V diventano 9.34 V.
def taglio_abc(volt):
    x = max(-1.16691853009184, min(1.16691853009184, volt * 0.1))
    return 10 * (x + 1.45833 * x ** 13 + 0.559028 * x ** 25 + 0.0427035 * x ** 37) / (
        1 + 1.54167 * x ** 12 + 0.642361 * x ** 24 + 0.0579909 * x ** 36)


def prima_del_taglio(volt):
    """I volt che, passati dal taglio, danno quelli: il taglio sale sempre."""
    basso, alto = -11.6691853009184, 11.6691853009184
    for _passo in range(60):
        medio = (basso + alto) / 2
        basso, alto = (medio, alto) if taglio_abc(medio) < volt else (basso, medio)
    return (basso + alto) / 2


# A1 per 1, con B1 scollegato: la nota che entra in A1 esce intonata.
ABC_PER_UNO = manopola_abc(0.5)
# La pitch wheel dà più o meno 5 V: in C1, scalata a 2 semitoni.
ABC_BEND_2 = manopola_abc(2 / 12 / 5)
# A*B+C da amplificatore: l'inviluppo in B1, e a 10 V la voce passa intera.
ABC_AMPLIFICATORE = manopola_abc(0.25)
# Il tremolo della Patch 03: il Tidal Modulator unipolare, da 0 a 8 V, diventa da 5 a 10 V.
ABC_TREMOLO_B, ABC_TREMOLO_C = manopola_abc(5 / 8 / 2), manopola_abc(0.5)
# Patch 04a: C1 al massimo dà 9.34 V costanti, B2 li porta a -8 V, e l'FM del VCO modulante, con
# 1V/octave, lo porta da 261.63 Hz a 5 Hz.
COSTANTE_C1 = taglio_abc(10 * ABC_MASSIMO)
ABC_MENO_8 = manopola_abc(prima_del_taglio(-8) / COSTANTE_C1 / 2)
FM_FINO_A_5_HZ = math.log2(DO_CENTRALE / 5) / 8
# Patch 06: il Tidal Modulator unipolare, da 0 a 8 V, diventa da 0 a 9.34 V a sinistra e da 9.34 a 0 V
# a destra: B1 per K, B2 per meno K e C2 al massimo, prima del taglio 9.8 V.
ABC_PAN = manopola_abc(10 * ABC_MASSIMO / 8 / 2)
# Fundamental LFO e LFO 2: Frequency in Hz è 2 alla potenza del valore.
def lfo(hertz):
    return math.log2(hertz)


# Tidal Modulator: Main frequency è in semitoni. Nella gamma media, dove nasce, a zero va a 16.47 Hz,
# misurati nel Rack vero il 21 dicembre 2026; la gamma lenta, dal firmware di Mutable Instruments, è
# sei ottave sotto con un passo quattro volte più lungo, sedici volte più lenta. I dati del modulo
# dicono la gamma in range: 1 la media, 2 la lenta.
TIDES_MEDIA_A_ZERO = 16.47
TIDES_LENTA_A_ZERO = TIDES_MEDIA_A_ZERO / 16
TIDES_GAMMA_LENTA = {"range": 2}


def tides(hertz, a_zero=TIDES_MEDIA_A_ZERO):
    return 12 * math.log2(hertz / a_zero)


# Il vibrato col VCO in 1V/octave: l'LFO dà più o meno 5 V, e Frequency modulation ne fa i semitoni.
def vibrato(semitoni):
    return semitoni / 12 / 5


# Braids, il Macro Oscillator: Model va da 0 a 1 sui suoi 47 modelli, dal 0 al 46.
def braids(modello):
    return modello / 46


BRAIDS_FM, BRAIDS_SNARE, BRAIDS_WTBL = braids(25), braids(36), braids(37)
# Il MIDI to CV dove il bend arriva dall'A*B+C, come nel libro: il suo Pitch bend range resta a zero.
MIDI_SENZA_BEND = {"channels": 8, "pwRange": 0.0}
# Una voce sola, per i moduli Audible che non sono polifonici e per la sequenza trasposta.
MIDI_UNA_VOCE = {"channels": 1, "pwRange": 2.0}
# La melodia, gli accenti e i ritardi delle sequenze: le file A, B e C del SEQ 3.
SEQ_NOTE = (DO, MIb, FA, SOL, SIb, SOL, FA, MIb)
SEQ_ACCENTI = (5.0, 0.0, 0.0, 5.0, 0.0, 5.0, 0.0, 0.0)
SEQ_RITARDI = (0.0, 0.0, 2.0, 0.0, 4.0, 0.0, 1.0, 3.0)
# Il Delay: Time in secondi è un millesimo per 10000 alla potenza del valore; 0.375 s, un ottavo puntato a 120.
DELAY_375_MS = math.log10(375) / 4


def seq_cosimi():
    return ("Fundamental", "SEQ3", {0: 1.0, 3: 8.0, **{4 + i: v for i, v in enumerate(SEQ_NOTE)},
                                    **{12 + i: v for i, v in enumerate(SEQ_ACCENTI)},
                                    **{20 + i: v for i, v in enumerate(SEQ_RITARDI)}})


ESEMPI_COSIMI = [
    {
        "nome": "4.1.02 Patch 01 OscFltAmp",
        "descrizione": [
            "Il primo sintetizzatore del libro: VCO, VCF e VCA in fila, con la nota e il gate dal MIDI-CV. Un solo ADSR apre insieme il filtro e il volume:",
            "il VCA è quello doppio di Fundamental, e l'inviluppo entra nel suo ingresso lineare. Prova: sposta quel cavo sull'ingresso esponenziale, passa dall'uscita Lowpass a Highpass.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "C1": ("Fundamental", "VCF", {0: 0.55, 2: 0.25, 3: 0.35}),
            "C2": ("Fundamental", "ADSR", {0: 0.3, 1: 0.6, 2: 0.6, 3: 0.6}),
            "D1": ("Fundamental", "VCA", {0: 1.0}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 1, "C2", 4), ("B1", 2, "C1", 3), ("C2", 0, "C1", 0), ("C1", 0, "D1", 2),
                 ("C2", 0, "D1", 1), ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        "midi": ["A1"],
        "ascolta": "D1",
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.02 Patch 01a 1VOCT & Bend",
        "descrizione": [
            "La Patch 01 col pitch bend sommato alla nota dal Befaco A*B+C. In Rack 2 la manopola C1 al massimo moltiplica per 0.98, e la nota stonerebbe:",
            "la nota entra in A1, con B1 che la moltiplica per 1, e la pitch wheel in C1, scalata a 2 semitoni. Prova: muovi la pitch wheel, poi alza C1 per un bend più largo.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "A2": ("Befaco", "ABC", {0: ABC_PER_UNO, 1: ABC_BEND_2}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "C1": ("Fundamental", "VCF", {0: 0.55, 2: 0.25, 3: 0.35}),
            "C2": ("Fundamental", "ADSR", {0: 0.3, 1: 0.6, 2: 0.6, 3: 0.6}),
            "D1": ("Fundamental", "VCA", {0: 1.0}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 0, "A2", 0), ("A1", 4, "A2", 2), ("A2", 0, "B1", 0), ("A1", 1, "C2", 4), ("B1", 2, "C1", 3), ("C2", 0, "C1", 0),
                 ("C1", 0, "D1", 2), ("C2", 0, "D1", 1), ("D1", 0, "E1", 0), ("D1", 0, "E1", 1)],
        "midi": ["A1"],
        "opzioni_midi": MIDI_SENZA_BEND,
        "ascolta": "D1",
        "prove": [
            ("la nota, Do centrale", (), ["B1"]),
            ("pitch wheel in alto, 2 semitoni sopra", BEND_SU, ["B1"]),
            ("pitch wheel in basso, 2 semitoni sotto", BEND_GIU, ["B1"]),
        ],
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.03 Patch 040 Fund Basic Synth",
        "descrizione": [
            "Un sintetizzatore coi soli moduli Fundamental: due VCO mescolati nel Mix, il VCF, il VCA. Sotto, due ADSR, uno per il filtro e uno per il volume;",
            "un LFO lento si somma all'inviluppo del filtro nel CV Mix, e un LFO veloce fa il vibrato dei due VCO, dosato dalla mod wheel nel VCA Mix. Prova: alza la mod wheel.",
        ],
        "misura": (7, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0, 4: vibrato(0.5)}),
            "C1": ("Fundamental", "VCO", {2: 0.1, 4: vibrato(0.5)}),
            "D1": ("Fundamental", "Mixer", {0: 0.5}),
            "E1": ("Fundamental", "VCF", {0: 0.45, 2: 0.3, 3: 0.4}),
            "F1": ("Fundamental", "VCA-1", {0: 1.0}),
            "G1": ("Core", "AudioInterface2", {0: 1.0}),
            "A2": ("Fundamental", "LFO", {0: 0.0, 2: lfo(5.5)}),
            "B2": ("Fundamental", "VCMixer", {0: 1.0, 1: 1.0}),
            "C2": ("Fundamental", "LFO", {0: 0.0, 2: lfo(0.25)}),
            "D2": ("Fundamental", "ADSR", {0: 0.1, 1: 0.6, 2: 0.4, 3: 0.6}),
            "E2": ("Fundamental", "CVMix", {0: 1.0, 1: 0.15}),
            "F2": ("Fundamental", "ADSR", {0: 0.3, 1: 0.6, 2: 0.7, 3: 0.6}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 0, "C1", 0), ("A1", 1, "D2", 4), ("A1", 1, "F2", 4), ("A1", 5, "B2", 5), ("A2", 0, "B2", 1),
                 ("B2", 0, "B1", 1), ("B2", 0, "C1", 1), ("B1", 2, "D1", 0), ("C1", 2, "D1", 1), ("D1", 0, "E1", 3), ("D2", 0, "E2", 0),
                 ("C2", 0, "E2", 1), ("E2", 0, "E1", 0), ("E1", 0, "F1", 1), ("F2", 0, "F1", 0), ("F1", 0, "G1", 0), ("F1", 0, "G1", 1)],
        "midi": ["A1"],
        "ascolta": "F1",
        "prove": [
            ("vibrato a mod wheel ferma", (), ["B2"]),
            ("mod wheel al massimo, il vibrato pieno", MOD_MASSIMA, ["B2", "A2", "C2"]),
        ],
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.04 Patch 02 2Osc2Env",
        "descrizione": [
            "Due VCO quasi accordati sommati nel VCA Mix, poi il VCF e il VCA. Ognuno dei due ha il suo ADSR: il filtro si apre e si chiude in fretta,",
            "il volume ha un attacco più morbido. Prova: accorda il secondo VCO una quinta o un'ottava sopra; mettilo un'ottava sotto con l'onda quadra, come un sub-oscillatore.",
        ],
        "misura": (6, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "B2": ("Fundamental", "VCO", {2: 0.1}),
            "C1": ("Fundamental", "VCMixer", {0: 1.0, 1: 0.8, 2: 0.8}),
            "D1": ("Fundamental", "VCF", {0: 0.45, 2: 0.3, 3: 0.4}),
            "D2": ("Fundamental", "ADSR", {0: 0.05, 1: 0.55, 2: 0.3, 3: 0.55}),
            "E1": ("Fundamental", "VCA-1", {0: 1.0}),
            "E2": ("Fundamental", "ADSR", {0: 0.3, 1: 0.6, 2: 0.7, 3: 0.6}),
            "F1": ("Core", "AudioInterface2", {0: 1.0}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 0, "B2", 0), ("A1", 1, "D2", 4), ("A1", 1, "E2", 4), ("B1", 2, "C1", 1), ("B2", 2, "C1", 2),
                 ("C1", 0, "D1", 3), ("D2", 0, "D1", 0), ("D1", 0, "E1", 1), ("E2", 0, "E1", 0), ("E1", 0, "F1", 0), ("E1", 0, "F1", 1)],
        "midi": ["A1"],
        "ascolta": "E1",
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.06 Patch 03 LFO Vib-PW-Cut-AM",
        "descrizione": [
            "Sopra la voce, VCO, VCF e due VCA in fila; sotto le modulazioni. Il Tidal Modulator fa da LFO per quattro cose: vibrato e larghezza d'impulso sul VCO,",
            "il wah sul filtro, sommato all'inviluppo nel Befaco Mixer, e il tremolo sul secondo VCA, con l'A*B+C. Prova: cambia la velocità del Tidal, e Ch 2 del Mixer.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0, 4: vibrato(0.3), 6: 0.4}),
            "C1": ("Fundamental", "VCF", {0: 0.5, 2: 0.3, 3: 0.4}),
            "D1": ("Fundamental", "VCA", {0: 1.0, 1: 1.0}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
            "A2": ("Befaco", "ABC", {0: ABC_PER_UNO, 1: ABC_BEND_2, 2: ABC_TREMOLO_B, 3: ABC_TREMOLO_C}),
            "B2": ("AudibleInstruments", "Tides", {2: tides(4.0)}),
            "C2": ("Befaco", "Mixer", {0: 1.0, 1: 0.15}),
            "D2": ("Fundamental", "ADSR", {0: 0.1, 1: 0.6, 2: 0.4, 3: 0.6}),
            "E2": ("Fundamental", "ADSR", {0: 0.3, 1: 0.6, 2: 0.7, 3: 0.6}),
        },
        "cavi": [("A1", 0, "A2", 0), ("A1", 4, "A2", 2), ("A2", 0, "B1", 0), ("B2", 3, "B1", 1), ("B2", 3, "B1", 3), ("B1", 3, "C1", 3),
                 ("D2", 0, "C2", 0), ("B2", 3, "C2", 1), ("C2", 0, "C1", 0), ("C1", 0, "D1", 2), ("E2", 0, "D1", 1), ("D1", 0, "D1", 5),
                 ("B2", 2, "A2", 3), ("A2", 1, "D1", 4), ("A1", 1, "D2", 4), ("A1", 1, "E2", 4), ("D1", 1, "E1", 0), ("D1", 1, "E1", 1)],
        "midi": ["A1"],
        "opzioni_midi": MIDI_SENZA_BEND,
        "ascolta": "D1",
        "prove": [
            ("il Tidal Modulator", (), ["B2"]),
            ("il tremolo, da 5 a 10 V", (), ["A2"]),
        ],
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.07 Patch 04 FM Exp Audio",
        "descrizione": [
            "Modulazione di frequenza esponenziale: il VCO a sinistra, il modulante, entra nell'ingresso FM del VCO a destra, il portante. Il VCA doppio fa due lavori:",
            "sopra dosa la modulazione col primo ADSR, e cambia il timbro; sotto dà il volume col secondo. Prova: cambia l'onda e la frequenza del modulante.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "C1": ("Fundamental", "VCA", {0: 1.0, 1: 1.0}),
            "D1": ("Fundamental", "VCO", {2: 0.0, 4: 0.15}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
            "B2": ("Fundamental", "ADSR", {0: 0.0, 1: 0.55, 2: 0.2, 3: 0.5}),
            "C2": ("Fundamental", "ADSR", {0: 0.1, 1: 0.6, 2: 0.6, 3: 0.6}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 0, "D1", 0), ("A1", 1, "B2", 4), ("A1", 1, "C2", 4), ("B1", 0, "C1", 2), ("B2", 0, "C1", 1),
                 ("C1", 0, "D1", 1), ("D1", 0, "C1", 5), ("C2", 0, "C1", 4), ("C1", 1, "E1", 0), ("C1", 1, "E1", 1)],
        "midi": ["A1"],
        "ascolta": "C1",
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.07 Patch 04a From VCO to LFO",
        "descrizione": [
            "La Patch 04 col modulante che diventa un LFO: l'A*B+C dà una tensione costante, C1 al massimo, che B2 porta a -8 V, e nell'FM del modulante lo fa scendere",
            "a 5 Hz circa. Il portante ha così un vibrato, che il primo ADSR fa arrivare piano, come un violinista. Prova: cambia B2, e Attack del primo ADSR.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "A2": ("Befaco", "ABC", {1: 1.0, 2: ABC_MENO_8}),
            "B1": ("Fundamental", "VCO", {2: 0.0, 4: FM_FINO_A_5_HZ}),
            "C1": ("Fundamental", "VCA", {0: 1.0, 1: 1.0}),
            "D1": ("Fundamental", "VCO", {2: 0.0, 4: vibrato(0.5)}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
            "B2": ("Fundamental", "ADSR", {0: 0.75, 1: 0.5, 2: 1.0, 3: 0.5}),
            "C2": ("Fundamental", "ADSR", {0: 0.1, 1: 0.6, 2: 0.6, 3: 0.6}),
        },
        "cavi": [("A2", 0, "A2", 3), ("A2", 1, "B1", 1), ("A1", 0, "B1", 0), ("A1", 0, "D1", 0), ("A1", 1, "B2", 4), ("A1", 1, "C2", 4),
                 ("B1", 0, "C1", 2), ("B2", 0, "C1", 1), ("C1", 0, "D1", 1), ("D1", 0, "C1", 5), ("C2", 0, "C1", 4), ("C1", 1, "E1", 0),
                 ("C1", 1, "E1", 1)],
        "midi": ["A1"],
        "ascolta": "C1",
        "prove": [
            ("la costante, -8 V", (), ["A2"]),
            ("il modulante diventato LFO, 5 Hz col Do centrale", (), ["B1"]),
        ],
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.08 Patch 05 FM Lin Audio",
        "descrizione": [
            "La FM lineare del Macro Oscillator di Audible, sul modello FM: Timbre è la quantità di modulazione, che un ADSR muove a ogni nota, Color l'intonazione del modulante.",
            "Nel libro il suono non si ferma mai: qui un VCA, con lo stesso ADSR, lo spegne quando lasci il tasto. Una voce sola. Prova: cambia Color, e Model fra i tre modelli FM.",
        ],
        "misura": (4, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("AudibleInstruments", "Braids", {1: 0.0, 3: 0.2, 4: 0.35, 5: 0.5, 6: BRAIDS_FM}),
            "C1": ("Fundamental", "VCA-1", {0: 1.0}),
            "D1": ("Core", "AudioInterface2", {0: 1.0}),
            "B2": ("Fundamental", "ADSR", {0: 0.0, 1: 0.6, 2: 0.3, 3: 0.6}),
        },
        "cavi": [("A1", 0, "B1", 1), ("A1", 1, "B2", 4), ("B2", 0, "B1", 3), ("B2", 0, "C1", 0), ("B1", 0, "C1", 1), ("C1", 0, "D1", 0),
                 ("C1", 0, "D1", 1)],
        "midi": ["A1"],
        "opzioni_midi": MIDI_UNA_VOCE,
        "ascolta": "C1",
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.09 Patch 06 Auto Pan w CV Inversion",
        "descrizione": [
            "Il suono va da sinistra a destra e torna. Il Tidal Modulator, lento, entra nei due lati dell'A*B+C in basso: sopra moltiplicato per un numero positivo,",
            "sotto per uno negativo e alzato da C2, così è rovesciato. I due VCA si aprono a turno. L'A*B+C in alto fa da VCA della nota, con l'ADSR. Prova: cambia la velocità del Tidal.",
        ],
        "misura": (5, 2),
        "oggetti": {
            "A1": ("Core", "MIDIToCVInterface", {}),
            "B1": ("Fundamental", "VCO", {2: 0.0}),
            "C1": ("Befaco", "ABC", {0: ABC_AMPLIFICATORE}),
            "D1": ("Fundamental", "VCA", {0: 1.0, 1: 1.0}),
            "E1": ("Core", "AudioInterface2", {0: 1.0}),
            "B2": ("Fundamental", "ADSR", {0: 0.2, 1: 0.6, 2: 0.7, 3: 0.65}),
            "C2": ("AudibleInstruments", "Tides", {2: tides(0.3, TIDES_LENTA_A_ZERO)}),
            "D2": ("Befaco", "ABC", {0: ABC_PAN, 2: -ABC_PAN, 3: 1.0}),
        },
        "cavi": [("A1", 0, "B1", 0), ("A1", 1, "B2", 4), ("B1", 1, "C1", 0), ("B2", 0, "C1", 1), ("C1", 0, "D1", 2), ("C1", 0, "D1", 5),
                 ("C2", 2, "D2", 0), ("C2", 2, "D2", 3), ("D2", 0, "D1", 1), ("D2", 1, "D1", 4), ("D1", 0, "E1", 0), ("D1", 1, "E1", 1)],
        "midi": ["A1"],
        "dati": {"C2": TIDES_GAMMA_LENTA},
        "ascolta": "D1",
        "prove": [
            # Un giro intero, 3.3 secondi a 0.3 Hz, in quattro secondi di lettura.
            ("il Tidal Modulator lento, un giro intero", (), ["C2"], 0.5, 4.0),
            ("i due volumi, uno dritto e uno rovesciato", (), ["D2"], 0.5, 4.0),
        ],
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.10 Patch 040 Multi LFO Audible",
        "descrizione": [
            "Suona da sola: il Macro Oscillator, sui modelli a tabelle d'onda, fa vibrare il Resonator. Quattro LFO 2 lenti, ognuno con la sua velocità, muovono Timbre",
            "e tre parametri del Resonator; due LFO in opposizione portano il suono fra sinistra e destra. C2 dell'A*B+C è il volume di tutto. Prova: cambia le velocità degli LFO.",
        ],
        "misura": (4, 3),
        "oggetti": {
            "A1": ("AudibleInstruments", "Braids", {1: -1.0, 3: 0.5, 4: 0.3, 5: 0.3, 6: BRAIDS_WTBL}),
            "B1": ("AudibleInstruments", "Rings", {2: 35.0, 3: 0.5, 4: 0.5, 5: 0.6, 6: 0.5, 7: 0.3, 10: 0.3, 11: 0.4}),
            "C1": ("Fundamental", "VCA", {0: 1.0, 1: 1.0}),
            "D1": ("Core", "AudioInterface2", {0: 1.0}),
            "A2": ("Fundamental", "LFO2", {0: 0.0, 2: lfo(0.13)}),
            "B2": ("Fundamental", "LFO2", {0: 0.0, 2: lfo(0.07)}),
            "C2": ("Fundamental", "LFO", {0: 1.0, 2: lfo(0.2)}),
            "D2": ("Befaco", "ABC", {3: 1.0}),
            "A3": ("Fundamental", "LFO2", {0: 0.0, 2: lfo(0.11)}),
            "B3": ("Fundamental", "LFO2", {0: 0.0, 2: lfo(0.05), 3: 0.5}),
            "C3": ("Fundamental", "LFO", {0: 1.0, 1: 1.0, 2: lfo(0.2)}),
        },
        "cavi": [("A1", 0, "B1", 7), ("A2", 0, "A1", 3), ("B2", 0, "B1", 3), ("A3", 0, "B1", 0), ("B3", 0, "B1", 4), ("B1", 0, "C1", 2),
                 ("B1", 0, "C1", 5), ("C2", 0, "C1", 1), ("C3", 0, "C1", 4), ("D2", 1, "C1", 0), ("D2", 1, "C1", 3), ("C1", 0, "D1", 0),
                 ("C1", 1, "D1", 1)],
        "ascolta": "C1",
        "prove": [
            ("gli LFO 2", (), ["A2", "B3"]),
            ("i due LFO del volume", (), ["C2", "C3"]),
            ("il volume generale, C2 dell'A*B+C", (), ["D2"]),
        ],
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.11 Patch 040 Seq Basic",
        "descrizione": [
            "Una sequenza che suona da sola, col SEQ 3. La fila A, fermata dal Sample & Hold, dà la nota al VCO; la fila B, fermata e poi passata dal Bernoulli Gate, accenta",
            "a caso il Drive del filtro; la fila C muove forte il tempo del Delay. Prova: cambia le tre file del SEQ 3, Channel 1 probability del Bernoulli Gate, Time CV del Delay.",
        ],
        "misura": (7, 2),
        "oggetti": {
            "A1": seq_cosimi(),
            "B1": ("Fundamental", "SHASR", {}),
            "C1": ("Fundamental", "VCO", {2: -12.0}),
            "D1": ("Fundamental", "VCF", {0: 0.45, 2: 0.4, 3: 0.5, 6: 0.5}),
            "E1": ("Fundamental", "VCA-1", {0: 1.0}),
            "F1": ("Fundamental", "Delay", {0: DELAY_375_MS, 1: 0.4, 3: 0.35, 4: 0.15}),
            "G1": ("Core", "AudioInterface2", {0: 1.0}),
            "B2": ("AudibleInstruments", "Branches", {0: 0.5}),
            "D2": ("Fundamental", "ADSR", {0: 0.0, 1: 0.5, 2: 0.0, 3: 0.5}),
        },
        "cavi": [("A1", 1, "B1", 0), ("A1", 2, "B1", 1), ("A1", 0, "B1", 8), ("A1", 0, "D2", 4), ("B1", 0, "C1", 0), ("B1", 1, "B2", 0),
                 ("B2", 2, "D1", 2), ("C1", 2, "D1", 3), ("D2", 0, "D1", 0), ("D1", 0, "E1", 1), ("D2", 0, "E1", 0), ("E1", 0, "F1", 4),
                 ("A1", 3, "F1", 0), ("F1", 0, "G1", 0), ("F1", 0, "G1", 1)],
        "ascolta": "F1",
        "prove": [
            ("il Sample & Hold, note e accenti", (), ["B1"]),
            ("il Bernoulli Gate", (), ["B2"]),
        ],
        "cartella": COSIMI,
    },
    {
        "nome": "4.1.12 Patch 040 Seq & Sub & Perc",
        "descrizione": [
            "La Seq Basic con due voci in più. Ogni passo del SEQ 3 passa da un Bernoulli Gate, che lo lascia suonare o no; Merge e Sum li riuniscono, e suonano il sub, un Wavetable VCO",
            "con l'ADSR e l'A*B+C da VCA, trasposto dalla tastiera. I passi 3 e 7, uniti dal Kinks, suonano il rullante del Macro Oscillator. Un VCA Mix manda tutto nel Delay.",
        ],
        "misura": (8, 4),
        "oggetti": {
            "A1": seq_cosimi(),
            "B1": ("Fundamental", "SHASR", {}),
            "C1": ("Fundamental", "VCO", {2: -12.0}),
            "D1": ("Fundamental", "VCF", {0: 0.45, 2: 0.4, 3: 0.5, 6: 0.5}),
            "E1": ("Fundamental", "VCA-1", {0: 1.0}),
            "F1": ("Fundamental", "VCMixer", {0: 1.0, 1: 0.9, 2: 0.8, 3: 0.8}),
            "G1": ("Fundamental", "Delay", {0: DELAY_375_MS, 1: 0.4, 3: 0.35, 4: 0.15}),
            "H1": ("Core", "AudioInterface2", {0: 1.0}),
            "B2": ("AudibleInstruments", "Branches", {0: 0.5}),
            "D2": ("Fundamental", "ADSR", {0: 0.0, 1: 0.5, 2: 0.0, 3: 0.5}),
            "E2": ("AudibleInstruments", "Kinks", {}),
            "F2": ("AudibleInstruments", "Braids", {6: BRAIDS_SNARE}),
            "A3": ("AudibleInstruments", "Branches", {0: 1.0, 1: 0.0}),
            "B3": ("AudibleInstruments", "Branches", {0: 0.5, 1: 1.0}),
            "C3": ("AudibleInstruments", "Branches", {0: 0.0, 1: 0.5}),
            "D3": ("AudibleInstruments", "Branches", {0: 1.0, 1: 0.3}),
            "E3": ("Fundamental", "Merge", {}),
            "F3": ("Fundamental", "Sum", {0: 1.0}),
            "A4": ("Core", "MIDIToCVInterface", {}),
            "B4": ("Fundamental", "VCO2", {2: 0.0, 3: 0.2, 5: 0.5}),
            "C4": ("Fundamental", "ADSR", {0: 0.0, 1: 0.45, 2: 0.0, 3: 0.45}),
            "D4": ("Befaco", "ABC", {0: ABC_AMPLIFICATORE}),
        },
        "cavi": [("A1", 1, "B1", 0), ("A1", 2, "B1", 1), ("A1", 0, "B1", 8), ("A1", 0, "D2", 4), ("B1", 0, "C1", 0), ("B1", 1, "B2", 0),
                 ("B2", 2, "D1", 2), ("C1", 2, "D1", 3), ("D2", 0, "D1", 0), ("D1", 0, "E1", 1), ("D2", 0, "E1", 0), ("E1", 0, "F1", 1),
                 ("A1", 3, "G1", 0), ("F1", 0, "G1", 4), ("G1", 0, "H1", 0), ("G1", 0, "H1", 1),
                 ("A1", 4, "A3", 0), ("A1", 5, "A3", 1), ("A1", 6, "B3", 0), ("A1", 7, "B3", 1), ("A1", 8, "C3", 0), ("A1", 9, "C3", 1),
                 ("A1", 10, "D3", 0), ("A1", 11, "D3", 1), ("A3", 2, "E3", 0), ("A3", 3, "E3", 1), ("B3", 2, "E3", 2), ("B3", 3, "E3", 3),
                 ("C3", 2, "E3", 4), ("C3", 3, "E3", 5), ("D3", 2, "E3", 6), ("D3", 3, "E3", 7), ("E3", 0, "F3", 0), ("F3", 0, "C4", 4),
                 ("A4", 0, "B4", 3), ("C4", 0, "B4", 2), ("B4", 0, "D4", 0), ("C4", 0, "D4", 1), ("D4", 0, "F1", 2),
                 ("A1", 6, "E2", 1), ("A1", 10, "E2", 2), ("E2", 3, "F2", 0), ("F2", 0, "F1", 3)],
        "midi": ["A4"],
        "opzioni_midi": MIDI_UNA_VOCE,
        "ascolta": "G1",
        "prove": [
            ("i passi riuniti dal Sum", (), ["F3"]),
            ("il sub", (), ["D4"]),
            ("il rullante", (), ["F2"]),
        ],
        "cartella": COSIMI,
    },
]
ESEMPI.extend(ESEMPI_COSIMI)

# I generatori di melodie casuali, fra gli altri esempi: i progetti in strumenti/melodie.
ESEMPI.extend(MELODIE)
GUIDA = os.path.join(CARTELLA, "Guida alle melodie casuali.txt")
PREMESSA_DELLE_MELODIE = [
    "GUIDA ALLE MELODIE CASUALI DI SOUNDCLAY",
    "Le patch 08, 10, 12, 14 e 16 di questa cartella sono generatori casuali di melodie, uno per ogni modo di usare il caso.",
    "Suonano da sole appena aperte: scegli la scheda audio nell'Audio 2 e ascolta per qualche minuto, perché cambiano piano.",
    "Usano solo moduli gratuiti. Se ti manca un plugin, aprendo la patch SoundClay ti propone di installarlo.",
    "In ognuna c'è un foglietto Notes con che cosa fa e tre cose da provare: passandoci sopra nella griglia ne senti l'inizio, e nel Fronte lo leggi tutto.",
    "Le note partono dal Do centrale, che è 0 V e qui si chiama Do4; ogni volt è un'ottava.",
]


def scrivi_la_guida():
    """La guida delle melodie, dai progetti: senza righe vuote e senza righe di segni, che con la sintesi
    e col braille sono d'intralcio."""
    righe = list(PREMESSA_DELLE_MELODIE)
    for melodia in MELODIE:
        righe += melodia["guida"]
    with open(GUIDA, "w", encoding="utf-8", newline="\n") as file:
        file.write("\n".join(righe) + "\n")


def main():
    inizio = time.monotonic()
    # Il collaudo parla col ponte da questo filo: quello del collegamento non deve chiedergli il carico
    # nello stesso momento.
    dal_vivo.OGNI_QUANTO_IL_CARICO = None
    cache = cache_nomi.carica(percorsi.file_cache_nomi())
    notizie = []
    arrivata = threading.Condition()

    def notifica(evento, dati):
        with arrivata:
            notizie.append((evento, dati))
            arrivata.notify_all()

    vivo = dal_vivo.Collegamento(notifica, percorsi.cartella_rack(), percorsi.ponte_compilato())
    vivo.avvia(g.Griglia())
    esito = 0
    griglia = g.Griglia()
    # Da qui in poi Rack può essere partito: qualunque uscita passa dal finally, che lo chiude.
    try:
        # Il programma dà a Rack ATTESA_AVVIO secondi per partire: lo strumento un po' di più.
        with arrivata:
            if not arrivata.wait_for(lambda: any(e in ("avviato", "non_avviato") for e, _d in notizie), timeout=ATTESA_AVVIO + 10):
                sys.exit("Rack non risponde")
        esiti = [(e, d) for e, d in notizie if e in ("avviato", "non_avviato")]
        if esiti[-1][0] != "avviato":
            sys.exit(f"Rack non avviato: {esiti[-1][1]}")
        scelti = sys.argv[1:]
        for esempio in [e for e in ESEMPI if not scelti or any(e["nome"].startswith(s) for s in scelti)]:
            if time.monotonic() - inizio > LIMITE:
                sys.exit("tempo scaduto")
            griglia, esito_esempio = crea(vivo, cache, esempio, griglia)
            esito = esito or esito_esempio
        scrivi_la_guida()
    finally:
        vivo.chiudi(30)
    print(f"Fatto in {time.monotonic() - inizio:.1f} secondi.")
    return esito


def ascolta_le_voci(ponte, case, esempio, secondi=12.0):
    """Le note di ogni voce per qualche secondo, dalle uscite in note_per_casa, 1 volt per ottava: quante
    sono, l'estensione e quante stanno fuori dalla scala. Restituisce quante sono stonate."""
    note = {casa: [] for casa in esempio["note_per_casa"]}
    fine = time.monotonic() + secondi
    while time.monotonic() < fine:
        for casa, uscita in esempio["note_per_casa"].items():
            nota = 12 * ponte.esigi("info", id=case[casa].id)["uscite"][uscita]["tensione"]
            if not note[casa] or abs(note[casa][-1] - nota) > 0.01:
                note[casa].append(nota)
        time.sleep(0.01)
    stonate = 0
    for casa, elenco in note.items():
        fuori = [nota for nota in elenco if abs(nota - round(nota)) > 0.03 or round(nota) % 12 not in esempio["scala"]]
        stonate += len(fuori)
        print(f"  voce {casa}, {esempio['nomi'][casa]}: {len(elenco)} note, {len({round(nota) for nota in elenco})} diverse, "
              f"da {min(elenco):.0f} a {max(elenco):.0f} semitoni dal Do centrale, {len(fuori)} fuori scala")
    return stonate


def misure_di(segnali):
    """Le letture del Bridge in una riga: per ogni uscita i volt più bassi e più alti, e la frequenza."""
    return "; ".join(f"{s['nome']}: da {s['min']:.2f} a {s['max']:.2f} V" + (f", {s['frequenza']:.1f} Hz" if s["frequenza"] else "")
                     for s in segnali) or "nessun segnale"


def misura(ponte, oggetto, durata):
    """Le uscite collegate dell'oggetto, misurate per durata secondi: dal ponte 2.24.0 una lettura parla solo dell'ultimo
    mezzo secondo, e si mettono insieme. La frequenza è l'ultima trovata."""
    uscite, fine = {}, time.monotonic() + durata
    ponte.esigi("letture", id=oggetto.id)
    while True:
        time.sleep(0.45)
        for presa in ponte.esigi("letture", id=oggetto.id)["prese"]:
            if presa["tipo"] != "uscita" or not presa["misure"] or presa["misure"][0]["min"] is None:
                continue
            m = presa["misure"][0]
            s = uscite.setdefault(presa["indice"], {"nome": presa["nome"], "min": m["min"], "max": m["max"], "frequenza": None})
            s.update(min=min(s["min"], m["min"]), max=max(s["max"], m["max"]), frequenza=m["frequenza"] or s["frequenza"])
        if time.monotonic() >= fine:
            return list(uscite.values())


def crea(vivo, cache, esempio, vecchia):
    colonne, righe = esempio["misura"]
    griglia = g.Griglia(colonne, righe)
    case = {}
    for casa, (plugin, modello, valori) in esempio["oggetti"].items():
        # Un modulo assente è di un plugin che qui può mancare: le sue prese le dice l'esempio, e nella
        # patch entra come appena posato.
        descrizione = esempio.get("assenti", {}).get(casa) or cache_nomi.cerca_modello(cache, plugin, modello)
        if descrizione is None:
            sys.exit(f"{plugin} {modello} non è nella cache dei nomi")
        # I MIDI to CV degli esempi da suonare nascono come quello di Tastiera SoundClay.
        opzioni = dict(esempio.get("opzioni_midi", OPZIONI_MIDI)) if casa in esempio.get("midi", []) else {}
        # E i dati di altri moduli, come la gamma del Tidal Modulator: entrano nel modulo alla nascita.
        opzioni.update(esempio.get("dati", {}).get(casa, {}))
        oggetto = g.Oggetto(plugin, modello, descrizione["nome"], ingressi=descrizione["ingressi"], uscite=descrizione["uscite"],
                            valori=dict(valori), opzioni=opzioni, proprio=esempio.get("nomi", {}).get(casa, ""))
        griglia.metti(*g.leggi_coordinata(casa), oggetto)
        case[casa] = oggetto
    for da, uscita, a, ingresso in esempio["cavi"]:
        griglia.collega(case[da], uscita, case[a], ingresso)
    # Carica toglie la griglia di prima e crea questa: i valori li applica Rack alla nascita.
    vivo.carica(vecchia.case.values(), griglia)
    # L'esportazione fa anche da attesa: torna quando Rack ha finito di creare la griglia.
    if vivo.esporta_e_aspetta(griglia, 30) is None:
        sys.exit(f"{esempio['nome']}: Rack non ha creato la griglia in tempo")
    ponte = vivo.ponte
    # I passi muti del SEQ 3: i suoi gate nascono tutti accesi, e il pulsante Step, premuto e
    # rilasciato, ne spegne uno. Il pulsante torna a zero, così aprendo il preset non scatta.
    # A modulo appena nato la prima pressione può andare persa: si guarda e si ripreme.
    for casa, passi in esempio.get("muti", {}).items():
        def sbagliati(casa=casa, passi=passi):
            gate = ponte.esigi("info", id=case[casa].id)["dati"]["gates"]
            return [i for i, acceso in enumerate(gate) if bool(acceso) == (i + 1 in passi)]
        # Quattro giri di pressioni al massimo, e dopo l'ultimo si guarda ancora.
        for _tentativo in range(4):
            da_premere = sbagliati()
            if not da_premere:
                break
            for i in da_premere:
                ponte.esigi("param", id=case[casa].id, indice=PRIMO_GATE + i, valore=1.0)
                time.sleep(0.05)
                ponte.esigi("param", id=case[casa].id, indice=PRIMO_GATE + i, valore=0.0)
                time.sleep(0.05)
        rimasti = sbagliati()
        if rimasti:
            sys.exit(f"{esempio['nome']}: i passi {[i + 1 for i in rimasti]} del SEQ 3 in {casa} non sono come devono")
    for casa in esempio.get("midi", []):
        porta = ponte.esigi("periferiche", id=case[casa].id)["porte"][0]
        driver = next((d["id"] for d in porta["drivers"] if d["nome"] == "SoundClay"), None)
        if driver is None:
            sys.exit(f"{esempio['nome']}: fra i driver MIDI manca SoundClay: {[d['nome'] for d in porta['drivers']]}")
        ponte.esigi("periferica", id=case[casa].id, indice=0, driver=driver, dispositivo=0)
    # Il collaudo: il segnale che arriva all'Audio, con una nota se si suona con la tastiera.
    ascoltato = case[esempio["ascolta"]]
    # Con la tastiera si suona un accordo di Do maggiore: tre voci insieme.
    for nota in ACCORDO if esempio.get("midi") else ():
        ponte.esigi("nota", nota=nota, velocita=100)
    segnali = misura(ponte, ascoltato, 3.0)  # una misura lunga: le sequenze hanno passi muti
    stonate = ascolta_le_voci(ponte, case, esempio) if esempio.get("scala") else 0
    # Le prove dell'esempio, con l'accordo ancora tenuto: il messaggio, un momento perché le rotelle,
    # che il MIDI to CV addolcisce, arrivino al loro posto, poi per ogni oggetto una lettura nuova:
    # il Bridge segue un oggetto alla volta, e la prima lettura comincia la misura. Una prova può
    # dire l'attesa e la durata della lettura; senza, mezzo secondo e un secondo e mezzo.
    prove, accese = [], []
    for descrizione, messaggio, osservati, *tempi in esempio.get("prove", []):
        attesa, finestra = tempi or (0.5, 1.5)
        for inizio in range(0, len(messaggio), 3):
            byte = list(messaggio[inizio:inizio + 3])
            ponte.esigi("messaggio", byte=byte)
            if byte[0] == 0x90:
                accese.append(byte[1])
        time.sleep(attesa)
        letti = []
        for casa in osservati:
            letti.append(f"{casa} {misure_di(misura(ponte, case[casa], finestra))}")
        prove.append(f"  {descrizione}: {'; '.join(letti)}")
    for nota in ACCORDO if esempio.get("midi") else ():
        ponte.esigi("nota", nota=nota, velocita=0)
    for nota in accese:
        ponte.esigi("messaggio", byte=[0x80, nota, 0])
    if esempio.get("prove"):
        # Le rotelle a riposo, prima di salvare: il MIDI to CV si ricorda dove le ha lasciate.
        for messaggio in (BEND_CENTRO, MOD_ZERO):
            ponte.esigi("messaggio", byte=list(messaggio))
        time.sleep(1.0)
    ampiezza = max((s["max"] - s["min"] for s in segnali), default=0.0)
    suona = ampiezza > 0.5 or esempio.get("muto", False)
    # L'Audio divide per 10: oltre i 10 V la scheda satura.
    picco = max((max(abs(s["min"]), abs(s["max"])) for s in segnali), default=0.0)
    satura = ", SATURA" if picco > 10.0 else ""
    print(f"{esempio['nome']}: {'suona' if suona else 'MUTO'}{satura}. {misure_di(segnali)}")
    for riga in prove:
        print(riga)
    dati = vivo.esporta_e_aspetta(griglia, 30)
    if dati is None:
        sys.exit("esportazione non riuscita")
    patch_rack, foto = dati
    assenti = {case[casa].id for casa in esempio.get("assenti", {})}
    patch_rack["modules"] = [m for m in patch_rack["modules"] if m.get("id") not in assenti]
    for casa in esempio.get("assenti", {}):
        # Se qui il Recorder è installato è nato col file nei Documenti di questo computer, che negli altri non c'è: chi
        # apre l'esempio deve avere il suo, come da un Recorder appena posato.
        case[casa].opzioni.pop("path", None)
    # I dati di partenza dell'esempio, e non quelli rimasti dopo il collaudo: una sequenza casuale deve
    # ricominciare dalla frase scritta nel progetto.
    di_partenza = {case[casa].id: dati_casa for casa, dati_casa in esempio.get("dati", {}).items()}
    for modulo in patch_rack["modules"]:
        if modulo.get("id") in di_partenza:
            modulo["data"] = {**(modulo.get("data") or {}), **di_partenza[modulo["id"]]}
    cartella = esempio.get("cartella", CARTELLA)
    os.makedirs(cartella, exist_ok=True)
    preset.salva(cartella, esempio["nome"], foto, patch_rack, cache, nomi_personali.vuoti(), VERSIONE, esempio["descrizione"],
                 con_json=False)
    return griglia, 0 if suona and not stonate else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, LookupError, ValueError) as problema:
        # Rack che cade, un file che non si scrive, una risposta del ponte che non è quella attesa.
        sys.exit(f"Esempi non creati: {problema}")
