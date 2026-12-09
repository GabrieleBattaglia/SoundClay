"""Crea i preset della cartella examples: piccoli sintetizzatori pronti per cominciare.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la 0.11.0.

Ogni esempio nasce nel Rack vero, senza finestra, coi soli moduli gratuiti di Fundamental e Core
che ogni Rack ha: la griglia, i parametri, i cavi. Poi si collauda misurando col modulo Bridge il
segnale che arriva al modulo Audio, e si salva coi preset di SoundClay, .vcv e .json commentato.
Nessun modulo Audio ha una scheda scelta: il generatore non suona, e chi apre un esempio sceglie
la sua nel Fronte dell'Audio 2. I moduli MIDI-CV ascoltano SoundClay keyboard, la tastiera
virtuale. I nomi dati con F2 non entrano negli esempi.

Uso: python strumenti/crea_esempi.py, a Rack chiuso. Si ferma da solo dopo LIMITE secondi.
Dal 9 dicembre 2026, con l'esempio 09: dopo il nome dello script si possono dare gli inizi dei nomi
degli esempi da rifare, per esempio python strumenti/crea_esempi.py 09, e gli altri restano come
sono. Un esempio può avere le sue opzioni del MIDI to CV, in opzioni_midi, e le sue prove: messaggi
MIDI mandati a SoundClay keyboard con l'accordo tenuto, e dopo ognuno la lettura di un oggetto.
Dalla 1.6.0 una prova può dire anche l'attesa prima della lettura e quanto dura la lettura, per
prendere il colpo appena partito; le note accese nelle prove si spengono. Tempi più fini di qualche
decina di millisecondi non si misurano così: fra Python e Rack le attese sbagliano di tanto.
Prima di salvare, le rotelle tornano a riposo, così il preset non nasce con la rotella spostata.
"""

import math
import os
import sys
import threading
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
import cache_nomi  # noqa: E402
import dal_vivo  # noqa: E402
import griglia as g  # noqa: E402
import nomi_personali  # noqa: E402
import percorsi  # noqa: E402
import preset  # noqa: E402
from rack import ATTESA_AVVIO  # noqa: E402
from version import __version__ as VERSIONE  # noqa: E402

LIMITE = 300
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
# Le formule di Fundamental 2.6.4, lette nei sorgenti, per l'esempio 09.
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
# Per l'esempio 10. ADSR: Decay e Release in ms sono 10 alla potenza di 4 per il valore, e un volt
# all'ingresso vale un decimo di Decay CV; la mod wheel, da 0 a 10 V, porta il tempo da 40 a 600 ms.
DECADIMENTO_40_MS = math.log10(40) / 4
DECADIMENTO_CV_FINO_A_600_MS = (math.log10(600) - math.log10(40)) / 4
# VCF del rumore: a inviluppo spento 200 Hz, a inviluppo pieno, 10 V, cinque ottave sopra, 6400 Hz.
VCF_200_HZ = (math.log2(200 / DO_CENTRALE) + 5) / 10


def nota_su(nota):
    return (0x90, nota, 100)

# Gli esempi: nome, descrizione per l'intestazione del .json, misura della griglia, oggetti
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
        "nome": "08 Pronto da suonare",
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
        "nome": "09 Tre quinte che vibrano",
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
        "nome": "10 Colpo intonato",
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
]


def main():
    inizio = time.monotonic()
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
        os.makedirs(CARTELLA, exist_ok=True)
        scelti = sys.argv[1:]
        for esempio in [e for e in ESEMPI if not scelti or any(e["nome"].startswith(s) for s in scelti)]:
            if time.monotonic() - inizio > LIMITE:
                sys.exit("tempo scaduto")
            griglia, esito_esempio = crea(vivo, cache, esempio, griglia)
            esito = esito or esito_esempio
    finally:
        vivo.chiudi(30)
    print(f"Fatto in {time.monotonic() - inizio:.1f} secondi.")
    return esito


def misure_di(segnali):
    """Le letture del Bridge in una riga: per ogni uscita i volt più bassi e più alti, e la frequenza."""
    return "; ".join(f"{s['nome']}: da {s['min']:.2f} a {s['max']:.2f} V" + (f", {s['frequenza']:.1f} Hz" if s["frequenza"] else "")
                     for s in segnali) or "nessun segnale"


def crea(vivo, cache, esempio, vecchia):
    colonne, righe = esempio["misura"]
    griglia = g.Griglia(colonne, righe)
    case = {}
    for casa, (plugin, modello, valori) in esempio["oggetti"].items():
        descrizione = cache_nomi.cerca_modello(cache, plugin, modello)
        if descrizione is None:
            sys.exit(f"{plugin} {modello} non è nella cache dei nomi")
        # I MIDI to CV degli esempi da suonare nascono come quello di Tastiera SoundClay.
        opzioni = dict(esempio.get("opzioni_midi", OPZIONI_MIDI)) if casa in esempio.get("midi", []) else {}
        oggetto = g.Oggetto(plugin, modello, descrizione["nome"], ingressi=descrizione["ingressi"], uscite=descrizione["uscite"],
                            valori=dict(valori), opzioni=opzioni)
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
    ponte.esigi("letture", id=ascoltato.id)
    # Con la tastiera si suona un accordo di Do maggiore: tre voci insieme.
    for nota in ACCORDO if esempio.get("midi") else ():
        ponte.esigi("nota", nota=nota, velocita=100)
    time.sleep(3.0)  # una misura lunga: le sequenze hanno passi muti
    segnali = ponte.esigi("letture", id=ascoltato.id)["segnali"]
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
            ponte.esigi("letture", id=case[casa].id)
            time.sleep(finestra)
            letti.append(f"{casa} {misure_di(ponte.esigi('letture', id=case[casa].id)['segnali'])}")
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
    suona = ampiezza > 0.5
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
    preset.salva(CARTELLA, esempio["nome"], foto, patch_rack, cache, nomi_personali.vuoti(), VERSIONE, esempio["descrizione"])
    return griglia, 0 if suona else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, LookupError, ValueError) as problema:
        # Rack che cade, un file che non si scrive, una risposta del ponte che non è quella attesa.
        sys.exit(f"Esempi non creati: {problema}")
