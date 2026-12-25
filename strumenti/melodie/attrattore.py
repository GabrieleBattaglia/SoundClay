"""Progetto della patch 10: attrattore caotico a tre voci. Solo moduli installati e gratuiti.

L'idea. Nessun generatore casuale: l'attrattore di Rucklidge (Sapphire Frolic) gira intorno a due lobi,
un giro in poco meno di 3 secondi, e le sue coordinate x, y e z sono le tre voci: controcanto, canto, basso.
Tutta la logica viaggia su cavi polifonici a tre canali, sempre nell'ordine x, y, z, quello di Frolic.

I fatti decisivi, letti nei sorgenti il 25 dicembre 2026
Sapphire v2.6.008, src/chaos.hpp e src/sapphire_chaos_module.hpp
  Rucklidge: dx/dt = -2x + a*y - y*z, dy/dt = x, dz/dt = -z + y*y, con a da 3.8 (Chaos -1) a 6.7 (Chaos 1).
  Quindi x è la velocità di y: il controcanto è massimo quando il canto corre e tace quando il canto è in cima.
  Il tempo dell'attrattore scorre a 2 alla Speed unità al secondo; un giro dura circa 4 unità.
  Le uscite sono riportate fra -5 e +5 V. Coi valori di qui x sta in +-4.3, y in +-4.7, z fra -5 e +4.1 V.
  Lo stato NON si salva: all'apertura parte sempre da (0.788174, 0.522280, 1.250344).
  CV: valore = manopola + attenuatore * volt/5 * ampiezza della manopola (14 per Speed, 2 per Chaos).
  Senza chaosMode nei dati, Glee va nel modo vecchio (Cantaloupe): i dati si scrivono completi, col modo 0.
Fundamental v2.6.4
  Quantizer.cpp: la nota accesa più vicina, a parità la più bassa; dati enabledNotes, da Do a Si.
  Compare.cpp: Clip gate = 10 V quando |A| > |B + B offset|; A>B e A<B danno 10 V, a tensioni uguali 0 V.
  Logic.cpp: soglia 1 V, polifonico. Process.cpp: S&H polifonico, scatta sopra 2 V e si riarma sotto 0.1 V.
  Gates.cpp: Rising edge trigger dura 1 ms; Gate dura 2 alla (Gate length + volt) secondi.
  VCF: taglio = 261.63 Hz * 2 alla (10 * Cutoff - 5 + volt * CV). ADSR: tempo in ms = 10000 alla valore.
  Delay.cpp: col clock il ritardo è 2 * 10000 alla Time / 1000 periodi del clock.
Bogaudio v2.6.47
  Switch.cpp: con un gate mono passa interi i cavi polifonici; sale a 1 V, scende a 0.1 V.
  Mix4.cpp e mixer.cpp: la CV di Pan MOLTIPLICA la manopola (volt/5); con linear_cv la CV di livello da
  0 a 10 V fa da VCA lineare. L'ordine dei parametri è livello, panoramica, muto.
Impromptu 2.5.0, src/ClockedCommon.hpp e src/Clocked.cpp (ramo master, versione 2.5.0)
  I rapporti sono indici: 2 è per 2, -4 è diviso 3. Pulse width 0 dà impulsi di 1 ms. Delay 5 è mezzo periodo.
Audible Instruments, ramo v2: Plaits legge il trigger ogni 12 campioni, soglia 0.9 V, e lo ritarda di 1 ms.

Perché la catena non perde e non inventa note. Il paragone fra nota candidata e nota tenuta è già pronto PRIMA
del battito; il battito dura 1 ms; appena la nota è presa il paragone si spegne, tre campioni dopo, e il colpo
finisce da solo: un impulso di tre campioni, che Gates allunga a 1 ms per Plaits. Nota e colpo arrivano alle
voci nello stesso campione. La simulazione rifà questo anello campione per campione.
"""
import math

DO_CENTRALE = 261.6256


def vcf(hertz):
    """Cutoff frequency del VCF di Fundamental."""
    return (math.log2(hertz / DO_CENTRALE) + 5) / 10


def tempo(ms):
    """Attack, Decay e Release dell'ADSR di Fundamental."""
    return math.log10(ms) / 4


def decibel(db):
    """Livelli di Bogaudio Mix4: da -60 a +6 dB."""
    return (db + 60) / 66


# Delay di Fundamental: Time che, col clock, dà tanti periodi del clock.
def eco(periodi):
    return math.log10(periodi * 500) / 4


# Le scale dei due lobi: pentatonica minore di Re a sinistra, di Mi a destra. Insieme sono i sette suoni
# di Re dorico, i tasti bianchi, e il cambio di lobo si sente come il cambio di accordo fra Re e Mi minore.
LOBO_SINISTRO = (0, 2, 5, 7, 9)
LOBO_DESTRO = (2, 4, 7, 9, 11)


def accese(classi):
    return {"enabledNotes": [n in classi for n in range(12)]}


# Le chiavi di dataFromJson dei moduli caotici di Sapphire, tutte ai valori iniziali.
def dati_caos(cruising):
    return {
        "lowSensitivityAttenuverters": [], "unipolarAttenuverters": [], "voltageFlippedOutputPorts": [],
        "neonMode": False, "chaosMode": 0, "cruisingSpeed": cruising, "flashPanelOnOverflow": True,
        "compressorLimit": 0.0, "xVoltageScale": 1.0, "yVoltageScale": 1.0, "zVoltageScale": 1.0,
        "oversampling": 1, "turboMode": False,
    }


RIGHE_DELLE_NOTE = (
    "Attrattore caotico a tre voci. Qui non c'è nessun dado: tre equazioni girano intorno a due lobi.",
    "La y è il canto, la x il controcanto, la z il basso. Il lobo sinistro suona in Re minore, il destro in Mi minore.",
    "Una nota parte solo quando la sua coordinata ne raggiunge una nuova, sul battito, e lontano dal centro.",
    "Prova 1: in Attrattore caotico porta Chaos attenuverter a 0 e Chaos a -1: la frase gira quasi uguale.",
    "Prova 2: in Soglia del silenzio porta B offset da 0.8 a 2 V: restano solo le punte delle frasi.",
    "Prova 3: in Attrattore caotico porta Speed da 0.5 a -1.5: lo stesso viaggio, quattro volte più lento.",
)
NOTE_DELLA_PATCH = "\n".join(RIGHE_DELLE_NOTE)

ESEMPIO = {
    "nome": "10 Attrattore caotico a tre voci",
    "misura": (7, 4),
    "oggetti": {
        "A1": ("Core", "Notes", {}),
        # 80 battiti: l'ottavo dura 375 ms, la battuta di tre 2.25 s. Clk 1 il controcanto, un colpo per
        # battito ma spostato di mezzo battito; Clk 2 il canto, a ottavi; Clk 3 il basso, uno ogni tre battiti.
        "A2": ("ImpromptuModular", "Clocked", {0: 80.0, 1: 0.0, 2: 2.0, 3: -4.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0,
                                               8: 0.0, 9: 0.0, 10: 0.0, 11: 0.0, 15: 5.0, 16: 0.0, 17: 0.0}),
        # Un giro in 4 / 2**0.5 = 2.8 s circa. La deriva muove Speed di +-0.39 ottave e Chaos di +-0.7.
        "A3": ("CosineKitty-Sapphire", "Frolic", {0: 0.5, 1: 0.0, 2: 0.028, 3: 0.35}),
        # 2**-5.3 unità al secondo: la z di Glee fa un'onda in 4 o 5 minuti, x e y in 71 secondi.
        "A4": ("CosineKitty-Sapphire", "Glee", {0: -5.3, 1: 0.0, 2: 0.0, 3: 0.0}),
        "B1": ("Fundamental", "Logic", {0: 0.0}),
        "B2": ("Fundamental", "Merge", {}),
        "B3": ("Fundamental", "Compare", {0: 0.8}),
        "B4": ("Fundamental", "Rescale", {0: 0.25, 1: 0.0, 2: 10.0, 3: -10.0}),
        "C1": ("Fundamental", "Compare", {0: 0.0}),
        "C2": ("Bogaudio", "Bogaudio-Switch", {0: 0.0, 1: 0.0}),
        "C3": ("Fundamental", "Quantizer", {0: 0.0}),
        "C4": ("Fundamental", "Quantizer", {0: 0.0}),
        "D1": ("Fundamental", "Split", {}),
        "D2": ("Fundamental", "Logic", {0: 0.0}),
        # 350 ms al centro; la coordinata scalata, +-1.2 V, la porta da 150 a 800 ms: le note alte durano di più.
        "D3": ("Fundamental", "Gates", {0: math.log2(0.35), 1: 0.0}),
        # Slew al suo minimo esatto, log2(0.001) in virgola mobile a 32 bit: tempo zero. Con Slew più alto la nota
        # tenuta arriverebbe tardi, e il paragone con quella candidata resterebbe acceso.
        "D4": ("Fundamental", "Process", {0: -9.965784072875977, 1: 0.0}),
        # Basso: Plaits modello 0, onde classiche, un'ottava sotto, col suo inviluppo da lowpass gate.
        "E1": ("AudibleInstruments", "Plaits", {2: -1.0, 3: 0.5, 4: 0.3, 5: 0.3, 6: 0.0, 7: 0.0, 8: 0.15, 9: 0.3, 10: 0.7}),
        # Controcanto: onda quadra, con la larghezza che respira di +-14 per cento in 71 secondi.
        "E2": ("Fundamental", "VCO", {1: 1.0, 2: 0.0, 4: 0.0, 5: 0.5, 6: 0.3, 7: 0.0}),
        # Canto: Plaits modello 11, la corda, un'ottava sopra. Harmonics 0.25 è la corda pura e intonata.
        # Timbre CV: la x, velocità del canto, dà +-0.32: forte quando sale, piano quando scende. Morph 0.65, che la
        # deriva porta da 0.4 a 0.9: a 0.5 la corda si spegne in due decimi di secondo e il canto sparisce.
        "E3": ("AudibleInstruments", "Plaits", {2: 1.0, 3: 0.25, 4: 0.5, 5: 0.65, 6: 0.6, 7: 0.0, 8: 0.4, 9: 0.5, 10: 0.5}),
        "E4": ("Fundamental", "Split", {}),
        "F1": ("Fundamental", "ADSR", {0: tempo(40), 1: tempo(400), 2: 0.6, 3: tempo(700), 4: 0.0, 5: 0.0, 6: 0.5, 7: 0.0}),
        # Taglio a 500 Hz; 10 V di inviluppo lo alzano di un'ottava e mezza, la z di altri +-0.7 ottave.
        "F2": ("Fundamental", "VCF", {0: vcf(500), 2: 0.2, 3: 0.15, 4: 0.0, 5: 0.0, 6: 0.0}),
        # Tre quarti di battito, 562 ms: l'ottavo puntato.
        "F3": ("Fundamental", "Delay", {0: eco(0.75), 1: 0.35, 2: 0.35, 3: 1.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0}),
        "G1": ("Core", "AudioInterface2", {0: 0.8}),
        "G2": ("SurgeXTRack", "SurgeXTFXReverb2", {0: 0.4444, 1: 0.6, 2: 0.56, 3: 0.8, 4: 0.6, 5: 0.4, 6: 0.4, 7: 0.45, 8: 0.5, 9: 0.28}),
        # Livelli in dB: canto +6, controcanto -14, basso -7, eco -2, tutto +1. La corda di Plaits, riscritta dai
        # sorgenti, fa un colpo da 1 a 4 V e una coda di pochi decimi di volt, mentre la quadra tiene la nota a più
        # di 3 V: con 0 e -6 dB il canto restava 17 dB sotto il controcanto. Coi livelli di qui le due voci si
        # equivalgono e il basso sta poco sotto. Caso peggiore su un lato, coi picchi tutti insieme: canto 4.0 * 2.0 *
        # 0.98, controcanto 5.5 * 0.20 * 0.95, basso 3.2 * 0.45 * 0.71, eco 4.0 * 0.79 * 0.20 = 7.8 + 1.0 + 1.0 + 0.6
        # = 10.4 V, per 1.12 = 11.7 V, che il limitatore dolce del Mix4 abbassa; il riverbero ne lascia il 72 per cento, 8 V.
        # Nella stima su 24 secondi di note i picchi all'uscita stanno fra 3 e 5 V: il valore vero lo dice Rack.
        "G3": ("Bogaudio", "Bogaudio-Mix4", {0: decibel(6), 1: 0.8, 2: 0.0, 3: decibel(-14), 4: 0.8, 5: 0.0,
                                             6: decibel(-7), 7: 0.0, 8: 0.0, 9: decibel(-2), 10: -0.8, 11: 0.0,
                                             12: decibel(1), 13: 0.0, 14: 0.0}),
    },
    "nomi": {
        "A1": "Note della patch", "A2": "Orologio", "A3": "Attrattore caotico", "A4": "Deriva lenta",
        "B1": "Griglia fuori dal silenzio", "B2": "Tre griglie in un cavo", "B3": "Soglia del silenzio", "B4": "Estensione delle voci",
        "C1": "Nota cambiata", "C2": "Scelta del lobo", "C3": "Scala del lobo sinistro", "C4": "Scala del lobo destro",
        "D1": "Colpi divisi", "D2": "Via alla nota", "D3": "Durata delle note", "D4": "Nota tenuta",
        "E1": "Basso, voce z", "E2": "Controcanto, voce x", "E3": "Canto, voce y", "E4": "Note divise",
        "F1": "Inviluppo del controcanto", "F2": "Filtro del controcanto", "F3": "Eco del canto",
        "G1": "Uscita audio", "G2": "Riverbero", "G3": "Mixer che orbita",
    },
    "dati": {
        "A1": {"text": NOTE_DELLA_PATCH},
        "A2": {"panelTheme": 2, "panelContrast": 220.0, "running": True, "displayDelayNoteMode": True, "bpmDetectionMode": False,
               "resetOnStartStop": 0, "ppqn": 4, "resetClockOutputsHigh": True, "momentaryRunInput": True,
               "forceCvOnBpmOut": False, "clockMaster": False},
        "A3": dati_caos(25.0),
        "A4": dati_caos(1.8),
        "B4": {"multiplier": 1.0, "reflectMin": False, "reflectMax": False},
        "C3": accese(LOBO_SINISTRO),
        "C4": accese(LOBO_DESTRO),
        "E1": {"lowCpu": False, "model": 0},
        "E3": {"lowCpu": False, "model": 11},
        "G3": {"linear_cv": True, "dim_decibels": 12.0, "poly_channel_offset": -1},
    },
    "cavi": [
        # La deriva lenta muove l'attrattore: la z il caos, la x la velocità.
        ("A4", 2, "A3", 1), ("A4", 0, "A3", 0),
        # Le tre coordinate: scalate, quantizzate in due scale, e la scala la sceglie il lobo, cioè il segno di y.
        ("A3", 3, "B4", 0), ("B4", 0, "C3", 0), ("B4", 0, "C4", 0), ("A3", 1, "C2", 0), ("C4", 0, "C2", 1), ("C3", 0, "C2", 2),
        # I momenti: la griglia di ogni voce, fuori dalla zona di silenzio, e solo se la nota è cambiata.
        ("A2", 1, "B2", 0), ("A2", 2, "B2", 1), ("A2", 3, "B2", 2), ("A3", 3, "B3", 0), ("B2", 0, "B1", 0), ("B3", 4, "B1", 1),
        ("C2", 0, "C1", 0), ("D4", 0, "C1", 1), ("C1", 6, "D2", 0), ("C1", 7, "D2", 0), ("B1", 4, "D2", 1),
        ("C2", 0, "D4", 1), ("D2", 4, "D4", 2), ("D2", 4, "D3", 1), ("B4", 0, "D3", 0),
        ("D4", 0, "E4", 0), ("D3", 0, "D1", 0),
        # Il canto, voce y, e la sua eco.
        ("E4", 1, "E3", 7), ("D1", 1, "E3", 5), ("A3", 0, "E3", 1), ("A4", 1, "E3", 3), ("E3", 0, "F3", 4), ("A2", 0, "F3", 5),
        # Il controcanto, voce x. L'inviluppo lavora a tre canali; filtro e mixer ne leggono il primo, la x.
        ("E4", 0, "E2", 0), ("A4", 1, "E2", 3), ("E2", 3, "F2", 3), ("D3", 4, "F1", 4), ("A3", 2, "F1", 2), ("F1", 0, "F2", 0), ("A3", 2, "F2", 0),
        # Il basso, voce z.
        ("E4", 2, "E1", 7), ("D1", 2, "E1", 5), ("A3", 2, "E1", 3),
        # Il mixer: la y porta il canto da un orecchio all'altro e l'eco dalla parte opposta, la x il controcanto.
        ("E3", 0, "G3", 2), ("A3", 1, "G3", 1), ("F2", 0, "G3", 5), ("F1", 0, "G3", 3), ("A3", 0, "G3", 4), ("E1", 0, "G3", 8),
        ("F3", 1, "G3", 11), ("A3", 1, "G3", 10),
        ("G3", 0, "G2", 0), ("G3", 1, "G2", 1), ("G2", 0, "G1", 0), ("G2", 1, "G1", 1),
    ],
    "ascolta": "G2",
    "prove": [
        ("l'attrattore gira", ["A3"], 60, "tensioni lente: x e y passano da valori sopra 2 V a sotto -2 V e restano entro 4.8 V, z fra -5 e 4.3 V; il segno di y cambia da 10 a 22 volte al minuto"),
        ("la deriva lenta", ["A4"], 60, "tensioni fra -5.3 e 5.3 V; all'inizio z vicina a -4.5 V, che dopo un minuto sale verso i valori positivi"),
        ("le note tenute, x, y e z sui tre canali", ["D4"], 60, "solo gradini di un dodicesimo di volt, note Do Re Mi Fa Sol La Si, fra -1.25 e 1.2 V"),
        ("la nota candidata e la nota tenuta tornano pari", ["C1"], 30, "uscite A>B e A<B a 0 o 10 V, mai tutte e due a 10 V sullo stesso canale; tornano a 0 V dopo ogni colpo"),
        ("i colpi per voce", ["D1"], 60, "impulsi di 10 V e 1 ms: canale 1 da 25 a 40 al minuto, canale 2 da 65 a 115, canale 3 da 12 a 26"),
        ("la durata delle note", ["D3"], 30, "uscita Gate a 10 V per un tempo fra 0.15 e 0.8 s, più lungo per le note alte"),
        ("le tre voci prima del mixer", ["E3", "F2", "E1"], 30, "canto e basso con picchi fra 1.5 e 4 V, controcanto fra 3 e 5.5 V"),
        ("mixer e riverbero", ["G3", "G2"], 60, "picchi fra 3 e 8 V, mai oltre 10 V, e i due canali diversi fra loro"),
    ],
    # D4 uscita 0 porta tutte e tre le voci, canale 1 controcanto, 2 canto, 3 basso; E4 uscita 1 è il solo canto
    # (uscita 0 il controcanto, uscita 2 il basso). Plaits traspone poi il canto di +1 ottava e il basso di -1.
    "note_per_casa": {"D4": 0, "E4": 1},
    "scala": sorted(set(LOBO_SINISTRO) | set(LOBO_DESTRO)),
    "moduli_nuovi": {},
    "guida": [
        "10 Attrattore caotico a tre voci.vcv",
        "Una melodia generativa senza nessun dado: un attrattore, cioè tre equazioni che girano intorno a due lobi senza mai richiudersi, guida tre voci in Re dorico.",
        "Il caso è un dado: ogni nota ignora la precedente. Il caos è un'orbita: ogni punto nasce da quello prima, con una regola fissa. Le frasi si somigliano, ma la strada non si prevede.",
        "In una simulazione di 20 minuti, quattro gruppi di quattro note su cinque si erano già sentiti, nessuno di sedici. Mescolando a caso le stesse note, solo uno su sette.",
        "Posizioni in griglia (7x4):",
        "- A1 Note della patch: che cosa fa e tre prove",
        "- A2 Orologio: Clocked a 80 battiti, battute di tre, una griglia per ogni voce",
        "- A3 Attrattore caotico: Sapphire Frolic, un giro in poco meno di 3 secondi",
        "- A4 Deriva lenta: Sapphire Glee, un secondo attrattore, un'onda ogni 4 o 5 minuti",
        "- B1 Griglia fuori dal silenzio: lascia passare i battiti solo quando la coordinata è lontana dal centro",
        "- B2 Tre griglie in un cavo: canale 1 controcanto, canale 2 canto, canale 3 basso",
        "- B3 Soglia del silenzio: 0.8 V, sotto i quali la voce tace",
        "- B4 Estensione delle voci: riduce le coordinate a un quarto, circa due ottave per voce",
        "- C1 Nota cambiata: confronta la nota nuova con quella che sta suonando",
        "- C2 Scelta del lobo: y positiva, scala destra; y negativa, scala sinistra",
        "- C3 Scala del lobo sinistro: pentatonica minore di Re, cioè Re, Fa, Sol, La, Do",
        "- C4 Scala del lobo destro: pentatonica minore di Mi, cioè Mi, Sol, La, Si, Re",
        "- D1 Colpi divisi: un trigger per voce",
        "- D2 Via alla nota: battito e nota cambiata insieme",
        "- D3 Durata delle note: da 0.15 a 0.8 secondi, più lunghe le note alte",
        "- D4 Nota tenuta: prende la nota nuova sul battito e la tiene",
        "- E1 Basso, voce z: Plaits, onde classiche",
        "- E2 Controcanto, voce x: VCO a onda quadra",
        "- E3 Canto, voce y: Plaits, modello della corda pizzicata",
        "- E4 Note divise: una nota per voce",
        "- F1 Inviluppo del controcanto",
        "- F2 Filtro del controcanto",
        "- F3 Eco del canto: tre quarti di battito",
        "- G1 Uscita audio",
        "- G2 Riverbero: Surge XT Reverb2, coda di 3 secondi",
        "- G3 Mixer che orbita: il canto sta nell'orecchio del lobo in cui si trova",
        "Le case F4 e G4 sono vuote.",
        "Come nasce la melodia:",
        "1. L'attrattore gira intorno a un lobo una o più volte, poi salta all'altro. La y dice il lobo: positiva a destra, negativa a sinistra. Il canto è la y: frasi acute a destra, gravi a sinistra.",
        "2. Nelle equazioni la x è proprio la velocità della y. Il controcanto si muove quindi quando il canto corre, e tace quando il canto è fermo in cima alla frase: un dialogo che nessuno ha scritto.",
        "3. La z cresce quando l'orbita si allarga e cade quando passa dal centro. È il basso, e dà anche forza e luce al controcanto.",
        "4. Le coordinate, ridotte a un quarto, diventano note in due scale insieme, e il lobo sceglie quale ascoltare. Le due pentatoniche unite danno le sette note di Re dorico.",
        "5. Una nota parte solo se tre cose sono vere: c'è un battito della sua griglia, la coordinata dista dal centro più di 0.8 V, la nota è diversa da quella tenuta.",
        "6. Le griglie: canto a ottavi, controcanto una volta per battito ma mezzo battito dopo, basso ogni tre battiti. L'orbita non segue il tempo: la stessa frase entra ogni volta in un punto diverso.",
        "7. Dove l'orbita rallenta la nota resta la stessa e si allunga, dove passa dal centro c'è una pausa. Il ritmo è la velocità dell'attrattore.",
        "8. La deriva lenta sposta Chaos fra circa -0.7 e 0.7. All'inizio il giro è quasi regolare, dopo due o tre minuti diventa inquieto, poi torna calmo, mai allo stesso modo.",
        "Collegamenti principali:",
        "- Deriva lenta Z verso Chaos CV dell'attrattore, e X verso Speed CV",
        "- Attrattore, uscita polifonica, verso Estensione delle voci, verso le due scale, verso Scelta del lobo; Y verso il gate di Scelta del lobo",
        "- Orologio, Clock 1, 2 e 3, verso Tre griglie in un cavo, verso Griglia fuori dal silenzio, insieme a Clip gate della Soglia del silenzio",
        "- Scelta del lobo e Nota tenuta verso Nota cambiata; le uscite A>B e A<B entrano nello stesso ingresso di Via alla nota, e si sommano: maggiore oppure minore, cioè diversa",
        "- Via alla nota verso Nota tenuta e verso Durata delle note",
        "- Nota tenuta verso Note divise, verso le tre voci; Durata delle note verso Colpi divisi, verso canto e basso, e uscita Gate verso l'inviluppo del controcanto",
        "- Attrattore X verso Timbre del canto: la corda suona più forte e chiara quando la melodia sale",
        "- Attrattore Y verso Pan del canto e dell'eco, che ha la manopola negativa e risponde dall'altra parte; X verso Pan del controcanto",
        "- Mixer verso Riverbero, verso Uscita audio",
        "Cosa studiare e provare:",
        "- Il caos si spegne: in Attrattore caotico porta Chaos attenuverter da 35% a 0 e Chaos da 0 a -1. I lobi si alternano regolari e le frasi quasi si ripetono. Con Chaos a 1 si somigliano molto meno.",
        "- L'effetto farfalla: riapri la patch e ascolta l'inizio, poi riaprila e sposta subito Chaos da 0 a 0.001. Le prime frasi tornano quasi uguali, dopo due o tre minuti è un altro brano.",
        "- La velocità dell'orbita: in Attrattore caotico Speed da 0.5 a -1.5 dà archi lenti per gradi vicini e pause lunghe; a 2 la melodia diventa un arpeggio a salti.",
        "- Il silenzio: in Soglia del silenzio porta B offset da 0.8 a 2 V, e restano solo le punte delle frasi, col controcanto quasi muto; a 0 le voci non respirano più.",
        "- L'estensione: in Estensione delle voci porta Gain da 25% a 10%, e il canto gira su cinque note vicine; a 40% il canto copre oltre tre ottave.",
        "- Da dorico a lidio: accendi solo Do, Re, Mi, Sol, La nella scala sinistra e solo Re, Mi, Fa diesis, La, Si nella destra. Le due pentatoniche maggiori danno Do lidio, più luminoso.",
        "- Il levare: in Orologio porta Delay clk 1 da 5 a 0. Il controcanto cade sul battito, insieme al basso, invece che a metà fra un battito e l'altro.",
    ],
}
