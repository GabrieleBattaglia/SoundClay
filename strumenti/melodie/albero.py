# Patch 11, Albero delle probabilità. Solo plugin installati, nessuno da scaricare.
#
# L'IDEA. Ogni sedicesimo scende per una cascata di bivi casuali:
#   1 SE:      D1 ProbKey, Density: il passo diventa una nota o una pausa. La scelta resta in memoria.
#   2 QUALE:   D1 ProbKey, la tavola delle probabilità dei 12 semitoni, una tavola per ogni radice.
#   3 CHI:     B2 Branches, canale 1 a memoria (toggle) gira il turno a ogni battuta; il canale 2
#              manda la nota alla domanda (A) o alla risposta (B).
#   4 OTTAVA:  B4 Fate, scambia i registri delle due voci.
#   5 FORZA:   C4 Branches, accento e nota fantasma.
#   6 RAFFICA: C2 e C3 Burst, un colpo solo o una raffica.
# La memoria: il turno della risposta entra anche in Lock di D1. Quando parla la domanda la frase di
# 16 passi si rinnova un poco (Lock 0.75), quando parla la risposta è bloccata (0.75 + 1, cioè 1):
# la risposta ripete le stesse note e le stesse pause, con altro timbro, altra ottava, altri accenti.
#
# FATTI LETTI NEI SORGENTI
# Impromptu 2.5.0, src/ClockedCommon.hpp: ratioValues {1, 1.5, 2, 2.5, 3, 4, ...}; il rapporto 5 è
#   quindi per 4, il -5 diviso 4. src/Clocked.cpp: Delay 1 è 0.0625 del periodo del suo clock, e
#   l'impulso dura circa Pulse width per il periodo.
# Impromptu 2.5.0, src/ProbKey.cpp: a ogni gate, se Lock > uniform() il passo si ricicla
#   (stepWithKeepOld, note e pause), altrimenti calcRandomCv: nota con peso noteProbs, pausa se
#   uniform() >= Density. Lock e Density: manopola + volt / 10, fra 0 e 1. Index: manopola + volt * 12,
#   e con indexCvCap12 modulo 12. anchorToOct = round((ancora - 0.5) * 8), quindi 0.375 è un'ottava sotto.
#   noteRanges va da -3 a +3 ottave, l'indice 3 è l'ottava centrale. Il buffer buf0, lastCv0 e step
#   si leggono dai dati: la patch nasce con una frase scritta e non con sedici Do uguali.
#   Il gate d'uscita segue il gate d'ingresso, e nello stesso campione esce la nota.
# Audible Instruments 2.0.0, src/Branches.cpp: soglia 2 V, B se uniform() < manopola + volt / 10. Coi
#   dati modes = true il canale è a memoria: la moneta decide se cambiare lato, e il lato resta a 10 V.
# Geodesics 2.4.0, src/Fate.cpp: con probabilità Free will scambia i due ingressi fino al clock
#   seguente; aspetta un campione in più. Choices depth 0: nessuno scarto casuale, resta intonato.
# Befaco 2.11.0, src/Burst.cpp: Probability è la probabilità di NON fare la raffica, manopola + volt / 10
#   (il pannello mostra il complemento). Il primo colpo parte nello stesso campione, impulsi di 1 ms e
#   10 V. Time -1 vuol dire finestra di 2 passi del clock che entra in Ping.
# Fundamental 2.6.4: SHASR campiona sul fronte a 1 V; CVMix ha gli ingressi liberi a 10 V; VCMixer
#   moltiplica per volt / 10 e per il quadrato della manopola; Delay col clock: ritardo = secondi della
#   manopola * 2 * periodo del clock; Random Smooth va dal valore vecchio al nuovo in un giro intero.
# Bogaudio 2.6.47: AD dura 10 * manopola al quadrato secondi, uscita 0-10 V, Retrigger riparte dal
#   livello del momento; Mix4 livello dB = 66 * manopola - 60, panorama a potenza costante.
#
# L'ORDINE DEI CAMPIONI. Ogni cavo costa un campione. Detto t il campione in cui D1 dà nota e gate:
#   t+1 Branches e Octave; t+2 Burst, CVMix e Fate; t+3 SHASR vede insieme il colpo, la nota e la forza.
#   Turno, radice e pesi si decidono prima: i sedicesimi escono 12 ms dopo il battito (Delay clk 1).
#
# LE TENSIONI. Onda a dente di sega 5 V, il filtro con risonanza 0.25 la porta a circa 3 V; Plaits FM
#   0.6 * 5 = 3 V, il basso 0.8 * 5 = 4 V. Forza: 6 V la nota normale, 10 l'accento, 2.2 la fantasma,
#   6.2 se cadono insieme. Al banco: domanda +4 dB, risposta +1 dB, basso -4 dB, eco -7 dB,
#   generale +2 dB. Una resa approssimata delle voci, senza riverbero, dà picchi fra 5 e 8 V per lato al banco.
import math

DO, RE, MIb, FA, SOL, LAb, SIb = 0, 2, 3, 5, 7, 8, 10
PAUSA = -100.0  # ProbKernel::IDEM_CV: passo senza nota


def tavola(pesi, gravi=(SOL, LAb, SIb), sopra=0.07):
    """Un ProbKernel: pesi per semitono, note gravi un'ottava sotto, e quanto spesso si sale di un'ottava."""
    return {"noteProbs": [float(pesi.get(s, 0.0)) for s in range(12)],
            "noteAnchors": [0.375 if s in gravi else 0.5 for s in range(12)],
            "noteRanges": [0.0, 0.0, 0.0, 1.0, sopra, 0.0, 0.0]}


# Una tavola per radice: le note dell'accordo pesano di più, le altre passano. Ogni riga somma 1.
SU_RADICE = {
    DO: {DO: 0.28, RE: 0.09, MIb: 0.22, FA: 0.09, SOL: 0.22, SIb: 0.10},
    MIb: {MIb: 0.26, FA: 0.09, SOL: 0.24, SIb: 0.22, DO: 0.12, RE: 0.07},
    FA: {FA: 0.26, LAb: 0.20, DO: 0.24, MIb: 0.14, SOL: 0.10, SIb: 0.06},
    SOL: {SOL: 0.28, SIb: 0.22, RE: 0.20, FA: 0.12, DO: 0.10, MIb: 0.08},
    LAb: {LAb: 0.20, DO: 0.26, MIb: 0.26, SOL: 0.14, SIb: 0.08, FA: 0.06},
    SIb: {SIb: 0.26, RE: 0.20, FA: 0.24, DO: 0.12, MIb: 0.10, SOL: 0.08},
}
TAVOLE_MELODIA = [tavola(SU_RADICE.get(i % 12, SU_RADICE[DO])) for i in range(25)]
# Le radici: la somma è 0.87, quindi 13 battute su 100, fra quelle nuove, tacciono e tengono la radice di prima.
TAVOLE_RADICI = [tavola({DO: 0.26, MIb: 0.15, FA: 0.12, SOL: 0.10, LAb: 0.14, SIb: 0.10}, gravi=(), sopra=0.0)] * 25


def probkey(tavole, frase):
    """I dati di ProbKey: le tavole e la frase di partenza; step è l'ultimo passo, così il primo gate suona il passo 1."""
    buf = [PAUSA if s is None else s / 12 for s in frase]
    ultimo = [v for v in buf if v != PAUSA][-1]
    return {"panelTheme": 0, "editMode": 0, "overlap": 0.5, "indexCvCap12": 1, "showTracer": 1, "perIndexManualLocks": 0,
            "stepLock": 0, "stepLocks": [0] * 25, "stepLocksCvs": [], "probKernels": tavole,
            "buf0": buf + [PAUSA] * (32 - len(buf)), "lastCv0": ultimo, "step0": len(frase) - 1, "step": len(frase) - 1}


# Semitoni dal Do4. Domanda: Do, Mib, Sol grave, Sib grave, Do, Re, Mib, Sol grave, con le pause in mezzo.
FRASE = [0, None, 3, None, -5, None, None, -2, 0, None, 2, 3, None, -5, None, None]
GIRO = [DO, LAb, MIb, SIb]  # il giro di partenza: primo, sesto, terzo e settimo grado di Do minore


def ad(secondi):
    return math.sqrt(secondi / 10)  # Bogaudio AD: secondi = 10 * manopola al quadrato


def banco(db):
    return (db + 60) / 66  # Bogaudio Mix4


def random_hz(secondi):
    return -math.log2(secondi)  # Fundamental Random: Hz = 2 alla potenza della manopola


ECO = math.log10(375) / 4  # Fundamental Delay: 0.375 s per 2 per un battito, cioè tre sedicesimi
CLOCKED = {"panelTheme": 0, "running": True, "displayDelayNoteMode": True, "bpmDetectionMode": False, "resetOnStartStop": 0,
           "ppqn": 4, "resetClockOutputsHigh": True, "momentaryRunInput": True, "forceCvOnBpmOut": False, "clockMaster": False}

ESEMPIO = {
    "nome": "14 Albero delle probabilità",
    "misura": (7, 4),
    "oggetti": {
        # Riga 1, il tronco: battito, radici, peso del battito, melodia, basso, eco, uscita.
        # 76 BPM; clk 1 per 4, sedicesimi, con swing 0.12, impulso 0.9 e ritardo 1/16 di passo, 12 ms;
        # clk 2 diviso 4, le battute. Il battito principale è alto per un quinto: copre solo il primo sedicesimo.
        "A1": ("ImpromptuModular", "Clocked", {0: 76.0, 1: 5.0, 2: -5.0, 3: 0.0, 4: 0.0, 5: 0.12, 6: 0.0, 7: 0.0, 8: 0.2, 9: 0.9, 10: 0.5, 11: 0.5,
                                               12: 0.0, 13: 0.0, 15: 1.0, 16: 0.0, 17: 0.0}),
        # Lunghezza 4 battute, Lock 0.75, Density piena.
        "B1": ("ImpromptuModular", "Prob-Key", {0: 0.0, 1: 3.0, 2: 0.75, 4: 0.0, 5: 0.0, 9: 1.0}),
        # Density = 0.38 della melodia + (casuale lento + 3.5 V sul battito) / 10; il terzo livello è una spinta fissa, a zero.
        "C1": ("Fundamental", "CVMix", {0: 1.0, 1: 0.35, 2: 0.0}),
        # Lunghezza 16 passi, Lock 0.75, Density 0.38.
        "D1": ("ImpromptuModular", "Prob-Key", {0: 0.0, 1: 15.0, 2: 0.75, 4: 0.0, 5: 0.0, 9: 0.38}),
        # Modello 0, coppia analogica; due ottave sotto: da Do2 a Sib2. Il gate interno decade in un paio di secondi.
        "E1": ("AudibleInstruments", "Plaits", {0: 0.0, 1: 0.0, 2: -2.0, 3: 0.5, 4: 0.35, 5: 0.3, 6: 0.0, 7: 0.0, 8: 0.0, 9: 0.3, 10: 0.85}),
        "F1": ("Fundamental", "Delay", {0: ECO, 1: 0.42, 2: 0.33, 3: 1.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0}),
        "G1": ("Core", "AudioInterface2", {0: 0.8}),
        # Riga 2, la domanda.
        # Un valore nuovo ogni 24 s, mescolato al 70% col vecchio: in media scarta di 2 V da zero.
        "A2": ("Fundamental", "Random", {0: random_hz(24), 1: 1.0, 2: 0.0, 4: 1.0, 5: 0.7, 6: 0.0, 7: 0.0, 8: 0.0, 9: 0.0}),
        # Canale 1: a ogni battuta il turno cambia 60 volte su 100. Canale 2: una nota su 10 della domanda scappa alla risposta.
        "B2": ("AudibleInstruments", "Branches", {0: 0.6, 1: 0.1, 2: 0.0, 3: 0.0}),
        # Raffica di 4 colpi in 2 passi, trentaduesimi; 82 volte su 100 il colpo è uno solo.
        "C2": ("Befaco", "Burst", {0: 0.0, 1: 4.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: -1.0, 6: 0.82}),
        "D2": ("Bogaudio", "Bogaudio-AD", {0: ad(0.002), 1: ad(0.28), 2: 0.0, 3: 0.0, 4: 1.0}),
        "E2": ("Fundamental", "VCO", {1: 1.0, 2: 0.0, 4: 0.0, 5: 0.5, 6: 0.0, 7: 0.0}),
        # Taglio = 322 Hz per 2 alla (volt * 0.42): fantasma 610 Hz, normale 1850, accento 5900.
        "F2": ("Fundamental", "VCF", {0: 0.53, 2: 0.25, 3: 0.42, 4: 0.0, 5: 0.0, 6: 0.0}),
        # Reverb2: predelay 2 alla (9v - 8) s, 40 ms; decadimento 2 alla (10v - 4) s, 2.6 s; Mix 0.28.
        "G2": ("SurgeXTRack", "SurgeXTFXReverb2", {0: 0.373, 1: 0.55, 2: 0.538, 3: 0.7, 4: 0.6, 5: 0.4, 6: 0.35, 7: 0.45, 8: 0.5, 9: 0.28}),
        # Riga 3, la risposta.
        "A3": ("Fundamental", "Random", {0: random_hz(37), 1: 1.0, 2: 0.0, 4: 1.0, 5: 0.7, 6: 0.0, 7: 0.0, 8: 0.0, 9: 0.0}),
        "B3": ("Fundamental", "Octave", {0: 1.0}),
        # Raffica di 3 colpi in 2 passi, una terzina.
        "C3": ("Befaco", "Burst", {0: 0.0, 1: 3.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: -1.0, 6: 0.82}),
        "D3": ("Bogaudio", "Bogaudio-AD", {0: ad(0.006), 1: ad(0.7), 2: 0.0, 3: 0.0, 4: 1.0}),
        # Modello 2, FM: Harmonics 0.476 è il rapporto 2 a 1. Timbre 0.12, più il colpo per la forza: 0.65 sulla manopola del CV
        # vale 0.41 (curva quadratica di voice.h), e l'ingresso conta volt / 8: fantasma 0.23, normale 0.43, accento 0.63.
        "E3": ("AudibleInstruments", "Plaits", {0: 0.0, 1: 0.0, 2: 0.0, 3: 0.476, 4: 0.12, 5: 0.5, 6: 0.65, 7: 0.0, 8: 0.0, 9: 0.5, 10: 0.5}),
        # Canali 1 e 2: colpo per forza. Canali 3 e 4: suono per colpo.
        "F3": ("Fundamental", "VCMixer", {0: 1.0, 1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0}),
        # Canali: domanda a sinistra, risposta a destra, basso ed eco al centro.
        "G3": ("Bogaudio", "Bogaudio-Mix4", {0: banco(4), 1: -0.45, 2: 0.0, 3: banco(1), 4: 0.45, 5: 0.0, 6: banco(-4), 7: 0.0, 8: 0.0,
                                             9: banco(-7), 10: 0.0, 11: 0.0, 12: banco(2), 13: 0.0, 14: 0.0}),
        # Riga 4, le note di patch e le scelte comuni alle due voci.
        "A4": ("Core", "Notes", {}),
        "B4": ("Geodesics", "Fate", {0: 0.12, 1: 0.0}),
        # Canale 1, accento: 0.10 + peso del battito / 10. Canale 2, fantasma: 0.25 + umore / 10.
        "C4": ("AudibleInstruments", "Branches", {0: 0.1, 1: 0.25, 2: 0.0, 3: 0.0}),
        # 10 V fissi per 0.6, più 4 V se c'è l'accento, meno 3.8 V se è una fantasma.
        "D4": ("Fundamental", "CVMix", {0: 0.6, 1: 0.4, 2: -0.38}),
        "E4": ("Fundamental", "SHASR", {0: 0.0, 1: 0.0, 2: 0.0}),
    },
    "nomi": {
        "A1": "Orologio", "B1": "Giro delle radici", "C1": "Peso del battito", "D1": "Melodia con memoria", "E1": "Basso delle radici",
        "F1": "Eco sul puntato", "G1": "Uscita",
        "A2": "Stagioni rade e fitte", "B2": "Chi parla", "C2": "Raffica della domanda", "D2": "Colpo della domanda", "E2": "Corda della domanda",
        "F2": "Luce della domanda", "G2": "Stanza",
        "A3": "Umore calmo o agitato", "B3": "Un'ottava sopra", "C3": "Raffica della risposta", "D3": "Colpo della risposta", "E3": "Campana della risposta",
        "F3": "Dinamica delle voci", "G3": "Banco stereo",
        "A4": "Leggimi", "B4": "Scambio di registro", "C4": "Accento e fantasma", "D4": "Forza della nota", "E4": "Memoria di nota e forza",
    },
    "dati": {
        "A1": CLOCKED,
        "B1": probkey(TAVOLE_RADICI, GIRO),
        "D1": probkey(TAVOLE_MELODIA, FRASE),
        "E1": {"lowCpu": False, "model": 0},
        "E3": {"lowCpu": False, "model": 2},
        "B2": {"modes": [True, False]},
        "C4": {"modes": [False, False]},
        "B4": {"panelTheme": 0, "holdTrigOut": 0},
        "C2": {"includeOriginalTrigger": True},
        "C3": {"includeOriginalTrigger": True},
        "E4": {"values": [0.0, 1.0, 6.0, 6.0, 0.0, 0.0, 0.0, 0.0], "randomGain": 10.0, "randomOffset": 0.0},
        "F3": {"chExp": False, "mixExp": False},
        "A4": {"text": "Albero delle probabilità. Ogni sedicesimo passa da sei bivi: se suonare, che nota, chi la suona, in che ottava, quanto forte, uno o più colpi.\n"
                       "La domanda inventa e la risposta ripete, perché nel suo turno la memoria della melodia è bloccata.\n"
                       "Prova 1: in B2 Channel 1 probability a 100%, domanda e risposta si alternano a ogni battuta.\n"
                       "Prova 2: in D1 Lock sequence a 100%, la frase non cambia più; a 0% non torna quasi mai.\n"
                       "Prova 3: in C1 Level 2 a 0%, sparisce il battito e le note cadono dove capita."},
    },
    "cavi": [
        # Il tronco.
        ("A1", 2, "B1", 5), ("A1", 2, "B2", 0),            # la battuta: radici e turno
        ("A1", 1, "D1", 5), ("A1", 1, "C2", 2), ("A1", 1, "C3", 2),  # il sedicesimo: melodia e tempo delle raffiche
        ("A1", 0, "C1", 1), ("A1", 0, "F1", 5),            # il battito: peso e tempo dell'eco
        ("A2", 2, "C1", 0), ("C1", 0, "D1", 7),            # stagioni e battito in Density
        ("B1", 1, "D1", 0),                                # la radice sceglie la tavola
        ("B1", 1, "E1", 7), ("B1", 0, "E1", 5),            # il basso
        # Chi suona: il turno entra nella probabilità del canale 2 e nel Lock della melodia.
        ("D1", 0, "B2", 1), ("B2", 2, "B2", 3), ("B2", 2, "D1", 2),
        # Quale ottava.
        ("D1", 1, "B4", 2), ("D1", 1, "B3", 0), ("B3", 0, "B4", 3), ("D1", 0, "B4", 1),
        # Quanto forte.
        ("D1", 0, "C4", 0), ("D1", 0, "C4", 1), ("C1", 0, "C4", 2), ("A3", 2, "C4", 3),
        ("C4", 2, "D4", 1), ("C4", 3, "D4", 2),
        # Uno o più colpi.
        ("B2", 1, "C2", 5), ("B2", 3, "C3", 5), ("A3", 2, "C2", 4), ("A3", 2, "C3", 4),
        # La memoria di nota e forza: ogni voce tiene le sue fino al suo colpo seguente.
        ("B4", 0, "E4", 0), ("B4", 1, "E4", 1), ("D4", 0, "E4", 2), ("D4", 0, "E4", 3),
        ("C2", 2, "E4", 8), ("C3", 2, "E4", 9), ("C2", 2, "E4", 10), ("C3", 2, "E4", 11),
        # La domanda: dente di sega, filtro, volume.
        ("C2", 2, "D2", 0), ("D2", 0, "F3", 1), ("E4", 2, "F3", 5), ("E4", 0, "E2", 0), ("E2", 2, "F2", 3), ("F3", 1, "F2", 0),
        ("F2", 0, "F3", 3), ("F3", 1, "F3", 7),
        # La risposta: FM, volume.
        ("C3", 2, "D3", 0), ("D3", 0, "F3", 2), ("E4", 3, "F3", 6), ("E4", 1, "E3", 7), ("F3", 2, "E3", 1),
        ("E3", 0, "F3", 4), ("F3", 2, "F3", 8),
        # Banco, eco, stanza, uscita.
        ("F3", 3, "G3", 2), ("F3", 4, "G3", 5), ("E1", 0, "G3", 8), ("F3", 3, "F1", 4), ("F3", 4, "F1", 4), ("F1", 1, "G3", 11),
        ("G3", 0, "G2", 0), ("G3", 1, "G2", 1), ("G2", 0, "G1", 0), ("G2", 1, "G1", 1),
    ],
    "ascolta": "G2",
    "prove": [
        ("il turno, uscita Channel 1 B di Chi parla", ["B2"], 40, "0 oppure 10 V, cambia solo sull'inizio delle battute, ogni 3.16 s o un multiplo; in media ogni 5 s"),
        ("la domanda e la risposta, uscite Channel 2 A e Channel 2 B di Chi parla", ["B2"], 60, "gate di 10 V lunghi circa 150 ms, mai alti insieme; in tutto di solito fra 75 e 200 al minuto"),
        ("la melodia, uscita CV", ["D1"], 60, "gradini di 1/12 di volt fra -0.417 e 1.417 V, con classi di altezza solo di Do minore naturale"),
        ("la memoria: la melodia nelle battute della risposta", ["D1", "B2"], 60, "finché Channel 1 B è a 10 V le 16 posizioni ripetono la battuta di prima, note e pause"),
        ("nota e forza tenute, uscite da 1 a 4", ["E4"], 60, "uscite 1 e 2 fra -0.417 e 2.417 V; uscite 3 e 4 solo 2.2, 6.0, 6.2 o 10 V"),
        ("le raffiche, uscita Burst", ["C2", "C3"], 60, "impulsi di 1 ms e 10 V; circa 18 note su 100 aprono una raffica; con lo swing i colpi distano da 87 a 110 ms nella domanda e da 116 a 147 ms nella risposta"),
        ("le stagioni, uscita Smooth, e la spinta alla densità", ["A2", "A3", "C1"], 180, "A2 e A3 curve lente fra -5 e 5 V; C1 la stessa di A2 con 3.5 V in più nel primo quinto del battito"),
        ("il segnale all'uscita", ["G3", "G2"], 60, "picco fra 3 e 8 V su sinistra e destra"),
    ],
    "note_per_casa": {"B1": 1, "D1": 1, "B4": 1, "E4": 0},
    "scala": [0, 2, 3, 5, 7, 8, 10],
    "moduli_nuovi": {},
    "guida": [
        "14 Albero delle probabilità.vcv",
        "Ogni sedicesimo scende per un albero di scelte casuali: se suonare, che nota, chi la suona, in che ottava, quanto forte, con un colpo o con una raffica.",
        "Due strumenti dialogano sopra un basso: la domanda, una corda pizzicata a sinistra, inventa la frase; la risposta, una campana elettrica a destra, la ripete a modo suo.",
        "I pesi dei bivi si spostano da soli nel giro di mezzo minuto, e la musica passa da poche note isolate a momenti fitti. Tutto resta in Do minore naturale.",
        "Posizioni in griglia (7x4):",
        "- A1 Orologio, Impromptu Clocked: 76 BPM, clk 1 in sedicesimi con un po' di swing, clk 2 in battute",
        "- B1 Giro delle radici, Impromptu Prob-Key: 4 battute in memoria, una radice ogni battuta",
        "- C1 Peso del battito, Fundamental CV Mix: somma le stagioni e una spinta sul battito",
        "- D1 Melodia con memoria, Impromptu Prob-Key: 16 passi, una tavola di probabilità per ogni radice",
        "- E1 Basso delle radici, Plaits modello 0, due ottave sotto",
        "- F1 Eco sul puntato, Fundamental Delay: ripete dopo tre sedicesimi",
        "- G1 Uscita, Audio 2",
        "- A2 Stagioni rade e fitte, Fundamental Random: un valore nuovo ogni 24 secondi",
        "- B2 Chi parla, Audible Branches: il canale 1 gira il turno, il canale 2 smista le note",
        "- C2 Raffica della domanda, Befaco Burst: 4 colpi in due sedicesimi",
        "- D2 Colpo della domanda, Bogaudio AD: 0.28 secondi",
        "- E2 Corda della domanda, Fundamental VCO, dente di sega",
        "- F2 Luce della domanda, Fundamental VCF: si apre con la forza della nota",
        "- G2 Stanza, SurgeXT Reverb2",
        "- A3 Umore calmo o agitato, Fundamental Random: un valore nuovo ogni 37 secondi",
        "- B3 Un'ottava sopra, Fundamental Octave",
        "- C3 Raffica della risposta, Befaco Burst: 3 colpi in due sedicesimi",
        "- D3 Colpo della risposta, Bogaudio AD: 0.7 secondi",
        "- E3 Campana della risposta, Plaits modello 2, FM",
        "- F3 Dinamica delle voci, Fundamental VCA Mix: moltiplica colpo per forza, poi suono per colpo",
        "- G3 Banco stereo, Bogaudio Mix4",
        "- A4 Leggimi, le note della patch",
        "- B4 Scambio di registro, Geodesics Fate",
        "- C4 Accento e fantasma, Audible Branches",
        "- D4 Forza della nota, Fundamental CV Mix",
        "- E4 Memoria di nota e forza, Fundamental SHASR: quattro sample and hold",
        "Come nasce la melodia:",
        "1. La radice. A ogni battuta B1 rilegge il suo giro di 4 radici: 75 volte su 100 tiene quella che c'era, altrimenti ne pesca una nuova. Il basso la suona e D1 cambia tavola.",
        "2. Se suonare. Sul battito un passo nuovo di D1 diventa nota 73 volte su 100, fuori dal battito 38. Le stagioni di A2 spostano questi numeri, di solito di 20 in più o in meno.",
        "3. Che nota. D1 pesca con la tavola della radice: sul Do pesano Do 28, Mib 22 e Sol 22, e Re, Fa e Sib passano. Sol, Lab e Sib stanno sotto il Do, così la frase resta raccolta.",
        "4. Chi suona. A ogni battuta il canale 1 di B2 gira il turno 60 volte su 100. Nel turno della domanda una nota su dieci scappa alla risposta; nel turno della risposta parla solo lei.",
        "5. La memoria. Lock di D1 vale 75%: nel turno della domanda si rinnova un passo su quattro. Il turno della risposta aggiunge 10 V e porta Lock a 100%: lei ripete note e pause senza cambiarle.",
        "6. Che ottava. La domanda suona al centro e la risposta un'ottava sopra; per una nota su otto Fate, in B4, scambia i due registri.",
        "7. Quanto forte. C4 lancia due monete: l'accento, 45 volte su 100 sul battito e 10 fuori, e la fantasma, 25. D4 ne fa 10 V, 6 V o 2.2 V, e la forza decide volume e brillantezza.",
        "8. Quanti colpi. 18 note su 100 aprono una raffica, ma la nota seguente della stessa voce può troncarla. A3 rende le raffiche più frequenti quando è basso, le fantasmi quando è alto.",
        "9. E4 tiene per ogni voce la sua nota e la sua forza fino al colpo seguente, così la coda di uno strumento non cambia quando suona l'altro.",
        "Collegamenti principali:",
        "- Orologio clk 1 verso Melodia Gate; clk 2 verso Giro delle radici Gate e Chi parla Channel 1",
        "- Giro delle radici CV verso Melodia Index e Basso; Peso del battito verso Melodia Density e probabilità dell'accento",
        "- Melodia Gate verso Chi parla Channel 2, Scambio di registro Clock e i due canali di Accento e fantasma",
        "- Chi parla Channel 1 B verso Channel 2 probability dello stesso modulo e verso Melodia Lock",
        "- Chi parla Channel 2 A verso Raffica della domanda; Channel 2 B verso Raffica della risposta",
        "- Raffiche verso i due inviluppi e verso i Trigger della Memoria di nota e forza",
        "- Colpo per forza, nella Dinamica delle voci, verso il filtro della domanda, il Timbre della campana e il volume di tutte e due",
        "- Voci, basso ed eco verso Banco stereo, poi Stanza, poi Uscita",
        "Cosa studiare e provare:",
        "- In B2 porta Channel 1 probability da 60% a 100%: domanda e risposta si alternano a ogni battuta, e la ripetizione si riconosce subito. A 0% il turno resta a chi parla in quel momento.",
        "- In B2 porta Channel 2 probability da 10% a 50%: nel turno della domanda le note rimbalzano fra sinistra e destra, una frase sola cucita da due strumenti.",
        "- In D1 porta Lock sequence da 75% a 100%: la frase si ferma e diventa un ostinato. A 0% la domanda improvvisa sempre, ma la risposta continua a ripeterla.",
        "- In C1 porta Level 2 da 35% a 0%: sparisce la spinta sul battito e il ritmo galleggia. Poi porta Level 3 da 0% a 30%: tre note in più ogni dieci passi nuovi.",
        "- In C2 e C3 abbassa Probability: il valore letto sale da 18 a 60 per cento e le raffiche invadono la frase. In C2 prova anche Number of bursts da 4 a 6.",
        "- In B4 porta Free will da 0.12 a 0.5: le due voci si incrociano di continuo. Lascia Choices depth a zero, perché aggiunge volt a caso e stona.",
        "- In A2 porta Internal trigger rate da 0.042 a 0.2 Hz: le stagioni cambiano ogni 5 secondi e la musica diventa nervosa.",
    ],
}
