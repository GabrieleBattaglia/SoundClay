# Progetto 12, il finale: un brano intero che si scrive da solo, con una forma.
# Solo moduli già installati, letti nei sorgenti il 25 dicembre 2026. I fatti che reggono il progetto:
#
# TEMPO. Impromptu 2.5.0, src/Clocked.cpp: ratioValues[5] = 4, [2] = 2, [17] = 16, e il segno meno divide.
#   Con Master clock a 46 BPM il master è la mezza battuta di un 4/4 a 92 al minuto: Clk 1 x4 = ottavi (0.326 s),
#   Clk 2 :2 = battute (2.609 s), Clk 3 :16 = sezioni di 8 battute (20.87 s, 64 ottavi).
#   delayValues[1] = 1/16 del periodo: solo gli ottavi escono 20.4 ms dopo battute e sezioni. È voluto: regista e accordi
#   cambiano prima, e quando arriva l'ottavo l'indice è già quello giusto. resetClockOutputsHigh deve stare a false,
#   altrimenti il primo ottavo non aspetta il ritardo (ClockDelay::reset mette readState a true).
# REGIA. src/ProbKey.cpp: getIndex = round(Index + V * 12); con indexCvCap12 a 1 conta solo il resto della divisione per 12.
#   Le 25 tastiere (probKernels) sono 25 insiemi di pesi: qui 0..3 strofa, 4..7 ritornello, 8..11 pausa, un accordo ognuna.
#   Il Regista è un Prob-Key che non suona: estrae Do = 0 V strofa, Mi un'ottava sopra = 1.333 V ritornello,
#   Sol diesis due ottave sotto = -1.333 V pausa. Resto per 12 semitoni: 0, 4, 8. L'ottava serve agli altri moduli:
#   Bogaudio 2.6.47 OneEight (addressable_sequence.cpp): porta = parte intera di V / 10 * 8, cioè 0, 1 e -1, e -1 è l'ottava porta.
#   voxglitch Euclid (EuclidEngine.hpp): colpi = Hits + parte intera di V * 3.2 * Hits CV, con V = Regista + Progressione:
#   strofa 3 + (0..0.68) = 3; ritornello 3 + 3.63, 3.85, 4.08, 4.31 = 6 sui primi due accordi e 7 sugli altri due;
#   pausa 3 - 3.63, 3.40, 3.17, 2.95 = 0, e un colpo solo quando la Progressione è sul quarto accordo.
#   ChordKey.cpp non ha il resto per 12 ma si ferma a 0 e a 24: 1 + (0..3) strofa, 17 + (0..3) ritornello, sempre 0 in pausa.
# MEMORIA. ProbKey tiene un registro di 32 passi per ogni canale polifonico del Gate: tre canali, tre temi, e ognuno
#   avanza solo quando lo Smistatore gli manda gli ottavi. Lock 0.88: a ogni passaggio un passo su otto si riscrive.
#   La somma dei pesi di una tastiera, se è sotto 1, è la probabilità che il passo suoni: anche le pause sono in memoria.
#   Il primo gate porta al passo 1, non al passo 0 (OutputKernel::stepWithKeepOld): il primo ottavo di ogni sezione è il passo 1.
#   I bit di stepLock fissano dei passi del solo canale 1: nel Regista e negli Accordi danno gli appuntamenti fissi della forma.
# RIPRESA. src/NoteLoop.cpp: l'ingresso Loop è un interruttore a impulsi, uno accende e il successivo spegne. Fundamental Gates
#   dà un impulso quando la moneta sale e uno quando scende, quindi il loop dura sempre e solo mezza sezione.
#   È un interruttore, quindi non deve perdere nemmeno un impulso, altrimenti resta capovolto: per questo il cavo dell'orologio
#   alla moneta 1 è l'ultimo dell'elenco (vedi APERTURA). monoMode 1 fonde i tre canali in una voce sola. Branches.cpp: l'uscita B è quella che segue la probabilità.
# APERTURA. Rack apre la patch in un colpo, e tutti vedono il primo fronte. SoundClay invece crea i moduli uno alla volta e poi i
#   cavi, nell'ordine scritto qui, con Clocked che già corre: il primo fronte di sezioni e battute è perduto. Quindi: il Regista
#   nasce già sulla strofa (lastCv0 a 0 V), la moneta 1 riceve l'orologio per ultima, quando Gates e NoteLoop sono collegati,
#   ed Euclid riceve un Reset a ogni sezione, che lo rimette in riga con le battute. Il Reset arriva 20 ms prima dell'ottavo e
#   posa la testina sul passo 0, che con la rotazione 15 è muto fino a 8 colpi (EuclidEngine.hpp: base[15]).
#   La prima moneta all'apertura deve perdere, perché non c'è ancora una frase da riprendere: la Progressione parte da -3 V e
#   si somma al Regista nella probabilità, 0.25 - 0.3. Alla prima battuta passa a 0 V, e da lì sposta la moneta di 2 punti al massimo.
#   Meno 3 V sono tre ottave: per gli Index col resto per 12 è ancora il primo accordo di strofa; cassa e basso aspettano la battuta.
# DINAMICA. Fundamental Random: ogni tiro è una dissolvenza fra il valore vecchio e il nuovo, quindi la forza cammina e non salta.
#   Plaits.cpp e voice.cc: il modello 12 (risonatore modale) ha l'inviluppo suo e usa Level come forza del colpo.
#   Bogaudio Mix8.cpp: con poly_channel_offset 0 i canali del cavo nel canale 1 si aprono sui canali 1, 2 e 3 del mixer.

NOTE = {"Do": 0, "Re": 2, "Mi": 4, "Fa": 5, "Sol": 7, "La": 9, "Si": 11, "Sol#": 8}
MUTO = -100.0  # ProbKernel::IDEM_CV, il passo che tace


def ancora(ottava):
    """ProbKernel::octToAnchor: 0.5 è l'ottava del Do centrale, un ottavo per ogni ottava."""
    return ottava / 8.0 + 0.5


def tastiera(pesi, somma, ottave, estensioni):
    """Una tastiera di Prob-Key: pesi per nota portati alla somma voluta, ottava di ogni nota, pesi delle ottave da -3 a +3."""
    totale = float(sum(pesi.values()))
    prob, anc = [0.0] * 12, [ancora(0)] * 12
    for nome, peso in pesi.items():
        prob[NOTE[nome]] = round(peso / totale * somma, 5)
        anc[NOTE[nome]] = ancora(ottave.get(nome, ottave.get("altre", 0)))
    campi = [0.0] * 7
    for ottava, peso in estensioni.items():
        campi[ottava + 3] = peso
    return {"noteProbs": prob, "noteAnchors": anc, "noteRanges": campi}


def dati_probkey(tastiere, modulo12=0, passi_fissi=0, registri=None, ultimo=None):
    """Il campo data di Prob-Key, completo. Le tastiere oltre quelle date ripetono l'ultima."""
    tutte = (tastiere + [tastiere[-1]] * 25)[:25]
    d = {"panelTheme": 0, "panelContrast": 220.0, "editMode": 0, "overlap": 0.5, "indexCvCap12": modulo12, "showTracer": 1,
         "perIndexManualLocks": 0, "stepLock": passi_fissi, "stepLocks": [0] * 25, "stepLocksCvs": [], "probKernels": tutte}
    registri, ultimo = registri or {}, ultimo or {}
    for c in range(16):
        d[f"buf{c}"] = (list(registri.get(c, [])) + [0.0] * 32)[:32]
        d[f"lastCv{c}"] = ultimo.get(c, 0.0)
        d[f"step{c}"] = 0
    return d


def tema(testo):
    """Un tema scritto in semitoni dal Do centrale, un punto è una pausa: il primo ottavo è il passo 1, l'ultimo il passo 0."""
    passi = [MUTO if x == "." else round(int(x) / 12.0, 6) for x in testo.split()]
    if len(passi) != 32:
        raise ValueError(f"il tema ha {len(passi)} passi invece di 32")
    return passi[-1:] + passi[:-1]


# Il Regista: le tre sezioni in volt, coi pesi delle due caselle libere. Somma 1.05, così esce sempre qualcosa.
STROFA, RITORNELLO, PAUSA = 0.0, 4 / 12 + 1, 8 / 12 - 2
REGIA = tastiera({"Do": 0.25, "Mi": 0.35, "Sol#": 0.45}, 1.05, {"Do": 0, "Mi": 1, "Sol#": -2}, {0: 1.0})
# La forma ha quattro caselle: 1 strofa fissa, 2 libera, 3 ritornello fisso, 0 libera. Bit 1 e 3 di stepLock = 2 + 8.
# lastCv0 a 0 V: se il primo fronte va perso, la prima sezione è comunque una strofa (vedi APERTURA).
DATI_REGISTA = dati_probkey([REGIA], passi_fissi=10, registri={0: [PAUSA, STROFA, STROFA, RITORNELLO]}, ultimo={0: STROFA})

# La progressione: quattro gradi, 0..3 semitoni, che si sommano al Regista. Il passo 1, la prima battuta, è sempre il grado 0.
GRADI = {"noteProbs": [0.15, 0.3, 0.3, 0.3] + [0.0] * 8, "noteAnchors": [0.5] * 12, "noteRanges": [0, 0, 0, 1.0, 0, 0, 0]}
DATI_ACCORDI = dati_probkey([GRADI], passi_fissi=2, registri={0: [3 / 12, 0.0, 1 / 12, 2 / 12]}, ultimo={0: -3.0})  # -3 V: vedi APERTURA

# Le dodici tastiere della melodia. Registro raccolto: strofa La3-Sol4, ritornello La4-Sol5, pausa Re4-Do5, con rari salti d'ottava.
O_STR, O_RIT, O_PAU = {"La": -1, "Si": -1, "altre": 0}, {"La": 0, "Si": 0, "altre": 1}, {"Do": 1, "altre": 0}
E_STR, E_RIT, E_PAU = {0: 1.0, 1: 0.07}, {0: 1.0, -1: 0.07}, {0: 1.0, -1: 0.12}
S_STR, S_RIT, S_PAU = 0.52, 0.64, 0.24  # quanta parte degli ottavi suona
MELODIA = [
    tastiera({"La": 3, "Do": 3, "Mi": 3, "Sol": 1.5, "Re": 1.5, "Si": 0.4}, S_STR, O_STR, E_STR),   # 0 La minore
    tastiera({"La": 3, "Do": 3, "Fa": 1.6, "Mi": 1.6, "Sol": 0.8, "Re": 0.8}, S_STR, O_STR, E_STR),  # 1 Fa maggiore
    tastiera({"Do": 3, "Mi": 3, "Sol": 3, "Re": 1.5, "La": 0.8}, S_STR, O_STR, E_STR),               # 2 Do maggiore
    tastiera({"Re": 3, "Sol": 2.4, "Si": 2.2, "Mi": 1.2, "La": 0.8}, S_STR, O_STR, E_STR),           # 3 Sol maggiore
    tastiera({"Do": 3, "La": 3, "Fa": 2.4, "Sol": 1.2, "Re": 1.0, "Mi": 0.4}, S_RIT, O_RIT, E_RIT),  # 4 Fa maggiore
    tastiera({"Re": 3, "Si": 2.6, "Sol": 2.6, "Mi": 1.0, "La": 1.0}, S_RIT, O_RIT, E_RIT),           # 5 Sol maggiore
    tastiera({"Mi": 3, "Do": 3, "La": 3, "Re": 1.0, "Sol": 1.0, "Si": 0.5}, S_RIT, O_RIT, E_RIT),    # 6 La minore
    tastiera({"Mi": 3, "Sol": 3, "Do": 3, "Re": 1.2, "La": 0.6, "Si": 0.5}, S_RIT, O_RIT, E_RIT),    # 7 Do maggiore
] + [tastiera({"La": 3, "Re": 2.6, "Fa": 2.2, "Do": 2, "Mi": 2}, S_PAU, O_PAU, E_PAU)] * 4           # 8..11 Re minore nona
# I tre temi di partenza, scritti a mano sulla progressione iniziale: da qui in poi li riscrive il caso, un passo su otto.
TEMI = {
    0: tema(" 4  .  .  2  0  . -3  .    0  .  .  2  4  .  .  .    7  .  .  4  2  .  0  .    2  . -1  .  2  .  .  ."),
    1: tema(" 9  . 12  . 12 14 12  .   11  . 14  . 14 16 14  .   16  . 16 14 12  .  9  .   16  .  . 14  . 12  .  ."),
    2: tema(" 9  .  .  .  .  .  4  .    .  .  .  .  2  .  .  .    5  .  .  .  .  . 12  .    .  .  .  .  .  .  .  ."),
}
DATI_MELODIA = dati_probkey(MELODIA, modulo12=1, registri=TEMI)

# Il basso: fondamentale tre volte su quattro, poi quinta, e l'accordo si riconosce sempre. Da La1 (-2.25 V) a Sol2 (-1.417 V).
O_BAS = {"La": -3, "Si": -3, "altre": -2}


def basso(radice, quinta, terza):
    return tastiera({radice: 0.76, quinta: 0.14, terza: 0.06}, 0.96, O_BAS, {0: 1.0, 1: 0.12})


BASSO = [basso("La", "Mi", "Do"), basso("Fa", "Do", "La"), basso("Do", "Sol", "Mi"), basso("Sol", "Re", "Si"),
         basso("Fa", "Do", "La"), basso("Sol", "Re", "Si"), basso("La", "Mi", "Do"), basso("Do", "Sol", "Mi")] + [basso("Re", "La", "Fa")] * 4
DATI_BASSO = dati_probkey(BASSO, modulo12=1)

# Gli accordi del tappeto: (nota, ottava) con l'ottava 4 = Do centrale. ChordKey: volt = ottava - 4 + nota / 12.
VOCI_STROFA = [
    [(7, 3), (9, 3), (0, 4), (4, 4)],   # La minore settima: Sol3 La3 Do4 Mi4
    [(5, 3), (9, 3), (0, 4), (4, 4)],   # Fa maggiore settima: Fa3 La3 Do4 Mi4
    [(7, 3), (0, 4), (2, 4), (4, 4)],   # Do con la nona: Sol3 Do4 Re4 Mi4
    [(7, 3), (11, 3), (2, 4), (4, 4)],  # Sol con la sesta: Sol3 Si3 Re4 Mi4
]
VOCI_RITORNELLO = [
    [(9, 3), (0, 4), (5, 4), (7, 4)],   # Fa con la nona: La3 Do4 Fa4 Sol4
    [(11, 3), (2, 4), (7, 4), (9, 4)],  # Sol con la nona: Si3 Re4 Sol4 La4
    [(0, 4), (4, 4), (7, 4), (9, 4)],   # La minore settima: Do4 Mi4 Sol4 La4
    [(0, 4), (4, 4), (7, 4), (0, 5)],   # Do maggiore: Do4 Mi4 Sol4 Do5
]
VOCI_PAUSA = [(2, 3), (5, 3), (0, 4), (4, 4)]  # Re minore nona: Re3 Fa3 Do4 Mi4
ACCORDI = [VOCI_PAUSA] + (VOCI_STROFA * 4) + VOCI_RITORNELLO * 2
DATI_CHORDKEY = {"panelTheme": 0, "panelContrast": 220.0, "octs": [o for a in ACCORDI for _n, o in a], "keys": [n for a in ACCORDI for n, _o in a],
                 "mergeOutputs": 3, "keypressEmitGate": 1, "autostepPaste": 0}


def db(valore):
    """Le manopole di Mix8: da 0 a 1 valgono da -60 a +6 dB."""
    return round((valore + 60) / 66.0, 5)


def hz_surge(semitoni_da_la4):
    """I tagli di Surge: da 0 a 1 valgono da -60 a +70 semitoni attorno al La4."""
    return round((semitoni_da_la4 + 60) / 130.0, 5)


TESTO = (
    "Un'orchestra che scrive e dirige il suo brano. Il Regista estrae a caso strofa, ritornello o pausa ogni 21 secondi.\n"
    "Ogni sezione ha il suo tema, tenuto in memoria: quando ritorna lo riconosci, ma ogni volta è un po' cambiato.\n"
    "Prova 1: in Melodia porta Lock sequence a 0%, improvvisa; a 100%, il tema non cambia più.\n"
    "Prova 2: in Monete porta Channel 1 probability a 100%: quasi ogni sezione comincia ripetendo la coda della precedente.\n"
    "Prova 3: in Regista porta Lock sequence a 100%: la forma si ripete uguale, come una canzone."
)

ESEMPIO = {
    "nome": "12 Orchestra che si compone da sola",
    "misura": (7, 4),
    "oggetti": {
        # Riga 1: il tempo e la forma.
        "A1": ("ImpromptuModular", "Clocked", {0: 46.0, 1: 5.0, 2: -2.0, 3: -17.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0,
                                               8: 0.5, 9: 0.5, 10: 0.5, 11: 0.5, 12: 0.0, 13: 0.0, 15: 1.0, 16: 0.0, 17: 0.0}),
        "B1": ("ImpromptuModular", "Prob-Key", {0: 0.0, 1: 3.0, 2: 0.5, 3: 0.0, 4: 0.0, 5: 0.0, 9: 1.0}),
        "C1": ("ImpromptuModular", "Prob-Key", {0: 0.0, 1: 3.0, 2: 0.75, 3: 0.0, 4: 0.0, 5: 0.0, 9: 1.0}),
        "D1": ("Bogaudio", "Bogaudio-OneEight", {0: 8.0, 1: 1.0, 2: 0.0}),
        "E1": ("Fundamental", "Merge", {}),
        "F1": ("AudibleInstruments", "Branches", {0: 0.25, 1: 0.5, 2: 0.0, 3: 0.0}),
        "G1": ("Fundamental", "Gates", {0: -3.321928, 1: 0.0}),
        # Riga 2: la melodia, dalla dinamica all'uscita.
        "A2": ("Fundamental", "Random", {0: 1.0, 1: 0.5, 2: 1.0, 4: 0.55, 5: 0.45, 6: 0.0, 7: 0.0, 8: 1.0, 9: 0.0}),
        "B2": ("ImpromptuModular", "Prob-Key", {0: 0.0, 1: 15.0, 2: 0.88, 3: 0.0, 4: 0.0, 5: 0.0, 9: 1.0}),
        "C2": ("ImpromptuModular", "NoteLoop", {0: 0.0, 1: 2.0, 2: 0.0, 3: 0.0}),
        "D2": ("ImpromptuModular", "NoteEcho", {0: 3.0, 1: 8.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 12.0, 6: 0.0, 7: 0.0, 8: -0.25, 9: -0.15, 10: 0.0, 11: 0.0,
                                                12: 0.35, 13: 0.4, 14: 1.0, 15: 1.0, 16: 1.0, 17: 1.0, 18: 1.0, 19: 5.0, 20: 0.0, 21: 0.0,
                                                22: 0.0, 23: 0.0, 24: 0.0, 25: 0.0}),
        "E2": ("AudibleInstruments", "Plaits", {2: 0.0, 3: 0.28, 4: 0.42, 5: 0.36, 6: 0.0, 7: 0.0, 8: 0.0, 9: 0.5, 10: 0.5}),
        # Livelli: risonatore modale fino a 4 V di picco e 1 V efficace (stimato col codice di Plaits), basso 4 V, cassa 5 V, archi circa 6 V.
        # Dopo il banco, al centro (panorama a potenza costante, 0.707): melodia 2.3 V in media e 4 al massimo, basso 2.2, cassa 2.2, archi 1.3 per lato.
        "F2": ("Bogaudio", "Bogaudio-Mix8", {0: db(4), 1: 0.0, 2: -0.1, 3: db(-8), 4: 0.0, 5: -0.75, 6: db(-10), 7: 0.0, 8: 0.75,
                                             9: db(-2), 10: 0.0, 11: 0.0, 12: db(-13), 13: 0.0, 14: -0.7, 15: db(-13), 16: 0.0, 17: 0.7,
                                             18: db(-4), 19: 0.0, 20: 0.0, 21: db(-11), 22: 0.0, 23: 0.25, 24: db(-1), 25: 0.0, 26: 0.0}),
        # Reverb1 di Surge: Decay 0.56 = 3 s, Low Cut 200 Hz perché la cassa resti asciutta, High Cut 6 kHz.
        "G2": ("SurgeXTRack", "SurgeXTFXReverb", {0: 0.226, 1: 0.665, 2: 0.58, 3: 0.56, 4: 0.5, 5: hz_surge(-13.65), 6: 0.48462, 7: 0.5,
                                                  8: hz_surge(45.2), 9: 0.26, 10: 0.55, 60: 1.0, 61: 1.0}),
        # Riga 3: l'armonia, il basso e l'uscita.
        "A3": ("ImpromptuModular", "Chord-Key", {8: 1.0, 9: 0.0}),
        "B3": ("Fundamental", "VCO", {1: 1.0, 2: 0.0, 4: 0.0, 5: 0.5, 6: 0.0, 7: 0.0}),
        # LPG: attacco 0.6 al quadrato * 100 ms * 5 = 180 ms, discesa 3.6 s. Taglio = (LPF cutoff + V/5) al quadrato * 20000 Hz:
        # 88 Hz in pausa, 800 nella strofa, 4360 nel ritornello, più 1000 Hz d'inviluppo. Il VCA non chiude mai del tutto.
        "C3": ("Bogaudio", "Bogaudio-LPG", {0: 0.6, 1: 1.0, 2: 0.0, 3: -0.5, 4: 0.05, 5: 0.2, 6: 0.35, 7: 0.12, 8: 1.0}),
        "D3": ("SurgeXTRack", "SurgeXTFXChorus", {0: 0.38929, 1: 0.25938, 2: 0.55, 3: 0.0, 4: 0.27981, 5: 0.96663, 6: 0.5, 7: 0.55, 60: 1.0, 61: 1.0}),
        "E3": ("ImpromptuModular", "Prob-Key", {0: 0.0, 1: 15.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0, 9: 1.0}),
        "F3": ("AudibleInstruments", "Plaits", {2: 0.0, 3: 0.5, 4: 0.4, 5: 0.25, 6: 0.2, 7: 0.0, 8: 0.0, 9: 0.3, 10: 0.62}),
        "G3": ("Core", "AudioInterface2", {0: 0.8}),
        # Riga 4: la batteria leggera e il foglio delle note.
        "A4": ("voxglitch", "euclid", {0: 3.0, 1: 16.0, 2: 15.0, 3: 0.85, 4: 0.0, 5: 0.0}),
        "B4": ("4ms-XOXDrums", "Kick", {0: 23.0, 1: 40.0, 2: 15.0, 3: 140.0, 4: 15.0, 5: 0.0, 6: 0.0}),
        "C4": ("4ms-XOXDrums", "HiHat", {0: 1.5, 1: 60.0, 2: 0.0, 3: 12.0, 4: 4.0, 5: 0.0, 6: 0.0}),
        "D4": ("4ms-XOXDrums", "Maraca", {0: 12.0, 1: 0.0}),
        "E4": ("Core", "Notes", {}),
    },
    "nomi": {
        "A1": "Orologio a tre velocità", "B1": "Regista delle sezioni", "C1": "Progressione", "D1": "Smistatore degli ottavi",
        "E1": "Fascio delle tre memorie", "F1": "Monete", "G1": "Afferra e molla",
        "A2": "Mano che cresce e cala", "B2": "Melodia a tre memorie", "C2": "Ripresa della frase", "D2": "Eco e canone",
        "E2": "Vibrafono", "F2": "Banco dell'orchestra", "G2": "Sala",
        "A3": "Accordi del tappeto", "B3": "Archi", "C3": "Respiro degli archi", "D3": "Coro degli archi",
        "E3": "Note del basso", "F3": "Voce del basso", "G3": "Uscita",
        "A4": "Passo di cassa e basso", "B4": "Cassa", "C4": "Piattino", "D4": "Maraca del ritornello", "E4": "Foglio di sala",
    },
    "dati": {
        "A1": {"panelTheme": 0, "panelContrast": 220.0, "running": True, "displayDelayNoteMode": True, "bpmDetectionMode": False, "resetOnStartStop": 0,
               "ppqn": 4, "resetClockOutputsHigh": False, "momentaryRunInput": True, "forceCvOnBpmOut": False, "bpmInputScale": 1.0, "bpmInputOffset": 0.0},
        "B1": DATI_REGISTA,
        "C1": DATI_ACCORDI,
        "E1": {"channels": 3},
        "F1": {"modes": [False, True]},  # moneta 1 diretta, moneta 2 a scatto: testa cambia stato, croce lo lascia
        "B2": DATI_MELODIA,
        "C2": {"panelTheme": 0, "panelContrast": 220.0, "cv2NormalledVoltage": 0.0, "clockPeriod": 125217, "monoMode": 1, "delMult": 3},
        "D2": {"panelTheme": 0, "panelContrast": 220.0, "wetOnly": False, "clockPeriod": 15652, "ecoMode": 1, "delMult": 3},
        "E2": {"lowCpu": False, "model": 12},
        "F2": {"linear_cv": True, "dim_decibels": 12.0, "poly_channel_offset": 0},
        "A3": DATI_CHORDKEY,
        "C3": {"lpf_poles": 2},
        "E3": DATI_BASSO,
        "F3": {"lowCpu": False, "model": 0},
        "A4": {"version": "1.0.0", "trigger_length_index": 5},  # impulsi di 50 ms
        "E4": {"text": TESTO},
    },
    "cavi": [
        # Il tempo: sezioni, battute, ottavi.
        ("A1", 3, "B1", 5), ("A1", 3, "F1", 1), ("A1", 3, "A4", 1),
        ("A1", 2, "C2", 3), ("A1", 2, "A3", 1),
        ("A1", 1, "D1", 3), ("A1", 1, "D2", 3), ("A1", 1, "A4", 0),
        # Il Regista comanda tutti: sceglie la porta degli ottavi, le tastiere, i colpi, la luce degli archi, le monete.
        ("B1", 1, "D1", 2), ("B1", 1, "B2", 0), ("B1", 1, "E3", 0), ("B1", 1, "A3", 0), ("B1", 1, "A4", 2), ("B1", 1, "C3", 1),
        ("B1", 1, "A2", 4), ("B1", 1, "F1", 2),
        # La progressione si somma al Regista negli stessi ingressi Index.
        ("C1", 1, "B2", 0), ("C1", 1, "E3", 0), ("C1", 1, "A3", 0), ("C1", 1, "A4", 2), ("C1", 1, "F1", 2),
        # Tre porte, tre canali, tre memorie.
        ("D1", 0, "E1", 0), ("D1", 1, "E1", 1), ("D1", 7, "E1", 2), ("E1", 0, "B2", 5),
        ("D1", 0, "A2", 2), ("D1", 1, "A2", 2), ("D1", 1, "D4", 1),
        # Le monete: la prima accende la ripresa, la seconda decide la lunghezza della frase.
        ("F1", 2, "G1", 1), ("F1", 3, "B2", 1), ("G1", 0, "C2", 5), ("G1", 1, "C2", 5),
        # La melodia.
        ("B2", 1, "C2", 0), ("B2", 0, "C2", 1), ("C2", 0, "D2", 0), ("C2", 1, "D2", 1), ("A2", 0, "D2", 2),
        ("D2", 0, "E2", 7), ("D2", 1, "E2", 5), ("D2", 2, "E2", 6), ("E2", 0, "F2", 2), ("A2", 2, "F2", 0),
        # Il tappeto.
        ("A3", 0, "B3", 0), ("A3", 4, "C3", 3), ("B3", 2, "C3", 4), ("C3", 0, "D3", 0), ("D3", 0, "F2", 14), ("D3", 1, "F2", 17),
        # Cassa e basso insieme, piattino a caso, maraca nel ritornello.
        ("A4", 0, "B4", 0), ("A4", 0, "E3", 5), ("E3", 1, "F3", 7), ("E3", 0, "F3", 5), ("F3", 0, "F2", 11),
        ("B4", 0, "F2", 20), ("A2", 4, "C4", 0), ("C4", 0, "F2", 23), ("D4", 0, "F2", 23),
        # L'uscita.
        ("F2", 0, "G2", 0), ("F2", 1, "G2", 1), ("G2", 0, "G3", 0), ("G2", 1, "G3", 1),
        # Per ultimi, sempre, e in quest'ordine: la moneta della ripresa parte quando la sua catena è tutta collegata (vedi APERTURA).
        ("A1", 2, "C1", 5), ("A1", 3, "F1", 0),
    ],
    "ascolta": "G2",
    "prove": [
        ("Il Regista, uscita CV: la sezione in corso, che cambia ogni 20.87 s", ["B1"], 65, "solo tre valori: 0 V strofa, 1.333 V ritornello, -1.333 V pausa; la prima sezione dopo l'avvio è 0 V; il ritornello fisso è la terza, o la quarta se i cavi sono arrivati a orologio già partito"),
        ("Lo Smistatore: gli ottavi escono da una porta sola", ["D1"], 65, "onde quadre 0-10 V a 3.07 Hz sull'uscita 1 quando il Regista è a 0 V, sulla 2 a 1.333 V, sulla 8 a -1.333 V; le altre a 0 V"),
        ("La Progressione, uscita CV: un grado per battuta, 2.61 s", ["C1"], 22, "0, 0.083, 0.167 o 0.25 V, e -3 V solo prima della prima battuta; una battuta su quattro è sempre 0 V: la prima e la quinta di ogni sezione aprendo in Rack, un'altra del giro se i cavi sono arrivati a orologio partito"),
        ("La Melodia, uscite Gate e CV a tre canali", ["B2"], 65, "tre canali, uno solo in movimento per volta; CV multipli di 1/12 V fra -0.84 e 1.6 V, coi gate su circa metà degli ottavi nella strofa, sei su dieci nel ritornello, due su dieci in pausa"),
        ("La Ripresa: una voce sola", ["C2"], 65, "un canale, gate 10 V, note della scala; nella prima metà di qualche sezione ripete due volte le ultime due battute della sezione prima"),
        ("Eco e canone, tre canali", ["D2"], 45, "canale 1 uguale alla Ripresa, canale 2 la stessa nota dopo 0.98 s una volta su tre, canale 3 la nota più 1 V dopo 2.61 s due volte su cinque"),
        ("Passo di cassa e basso, coi colpi legati alla sezione", ["A4", "E3"], 65, "impulsi di 10 V e 50 ms: 3 ogni 5.22 s nella strofa, 6 o 7 nel ritornello, in pausa nessuno o uno isolato; il CV del basso fra -2.25 e -0.4 V"),
        ("Il segnale che va all'Uscita", ["G2"], 65, "picchi fra 3 e 8 V, più bassi in pausa, mai oltre 10 V"),
    ],
    "note_per_casa": {"C2": 0, "D2": 0, "E3": 1, "A3": 0},
    "scala": [0, 2, 4, 5, 7, 9, 11],
    "moduli_nuovi": {},
    "guida": [
        "12 Orchestra che si compone da sola.vcv",
        "Il finale: un brano intero, con strofa, ritornello e pausa, che si scrive, si arrangia e si dirige da solo. Parte appena aperto.",
        "Un regista estrae la sezione ogni 21 secondi e gli altri obbediscono: chi suona, quanto fitto, in che registro, su quali accordi.",
        "Ogni sezione ha un tema suo, tenuto in memoria: quando il ritornello torna lo riconosci, ma ogni volta qualche nota è cambiata.",
        "Posizioni in griglia (7x4):",
        "- A1 Orologio a tre velocità (Clocked): master a 46 BPM, cioè mezze battute di un 4/4 a 92; Clk 1 ottavi, Clk 2 battute, Clk 3 sezioni di 8 battute",
        "- B1 Regista delle sezioni (Prob-Key): non suona, la nota che estrae è la sezione: 0 V strofa, 1.333 V ritornello, -1.333 V pausa",
        "- C1 Progressione (Prob-Key): non suona, estrae ogni battuta uno dei quattro accordi della sezione",
        "- D1 Smistatore degli ottavi (Bogaudio 1:8): manda gli ottavi all'uscita 1 nella strofa, alla 2 nel ritornello, alla 8 nella pausa",
        "- E1 Fascio delle tre memorie (Merge): riunisce le tre uscite in un cavo a tre canali",
        "- F1 Monete (Branches): la prima decide se riprendere la frase vecchia, la seconda se la frase dura due o quattro battute",
        "- G1 Afferra e molla (Gates): un impulso quando la moneta sale e uno quando scende",
        "- A2 Mano che cresce e cala (Random): la forza delle note, e insieme il ritmo del piattino",
        "- B2 Melodia a tre memorie (Prob-Key): il compositore, con una tastiera di pesi per ogni accordo",
        "- C2 Ripresa della frase (NoteLoop): afferra le ultime due battute e le ripete",
        "- D2 Eco e canone (NoteEcho): un'eco dopo tre ottavi e un canone all'ottava alta dopo una battuta",
        "- E2 Vibrafono (Plaits, modello 12, risonatore modale)",
        "- F2 Banco dell'orchestra (Bogaudio Mix8): canali 1, 2 e 3 melodia, eco e canone; 4 basso; 5 e 6 archi; 7 cassa; 8 piattino e maraca",
        "- G2 Sala (riverbero SurgeXT, 3 secondi)",
        "- A3 Accordi del tappeto (ChordKey): nove accordi di quattro note, scritti nel modulo",
        "- B3 Archi (VCO, quattro voci a dente di sega)",
        "- C3 Respiro degli archi (Bogaudio LPG): filtro, volume e inviluppo in un modulo solo",
        "- D3 Coro degli archi (chorus stereo SurgeXT)",
        "- E3 Note del basso (Prob-Key): la fondamentale dell'accordo tre volte su quattro, poi la quinta o la terza",
        "- F3 Voce del basso (Plaits, modello 0, due onde classiche)",
        "- G3 Uscita (Audio 2, senza scheda scelta)",
        "- A4 Passo di cassa e basso (Euclid, 16 passi di un ottavo): 3 colpi nella strofa, 6 o 7 nel ritornello, quasi mai in pausa",
        "- B4 Cassa (4ms XOXDrums)",
        "- C4 Piattino (4ms XOXDrums, HiHat): suona a caso, 55% degli ottavi nella strofa e 68% nel ritornello",
        "- D4 Maraca del ritornello (4ms XOXDrums): tutti gli ottavi, ma solo nel ritornello",
        "- E4 Foglio di sala (Notes): che cosa fa la patch e tre prove da fare subito",
        "Come nasce la melodia:",
        "1. Il Regista gira su quattro caselle: la prima è sempre strofa, la terza ritornello. Le altre due, una volta su due, si riestraggono: pausa 43%, ritornello 33%, strofa 24%.",
        "2. Ogni battuta la Progressione dà un numero da 0 a 3, che si somma al Regista. Una battuta su quattro è fissa sul primo accordo, le altre si riestraggono una volta su quattro.",
        "3. La somma sceglie una delle dodici tastiere di pesi della Melodia: le note dell'accordo pesano circa il doppio o il triplo di quelle di passaggio, le altre pesano zero.",
        "4. I pesi di una tastiera, sommati, dicono quanto si suona: 0.52 nella strofa, 0.64 nel ritornello, 0.24 nella pausa. Il resto sono silenzi, e anche i silenzi restano in memoria.",
        "5. Lock sequence a 88%: a ogni passaggio la frase si ripete, ma circa una nota su otto viene estratta di nuovo. Le tre sezioni hanno memorie separate, e chi non suona non dimentica.",
        "6. All'inizio di ogni sezione la seconda moneta decide se la frase è di 16 ottavi, due battute, o di 32, quattro battute.",
        "7. La prima moneta, una volta su quattro, accende la Ripresa: per mezza sezione torna la coda di quella prima, su accordi nuovi. Se capita all'apertura, la melodia entra dopo dieci secondi.",
        "8. Eco e canone aggiunge la seconda voce: ogni nota torna dopo tre ottavi con probabilità 35%, e un'ottava sopra dopo una battuta con probabilità 40%.",
        "9. La forza delle note cammina a caso fra piano e forte senza saltare, perché in Random ogni nuovo tiro conta per il 45% e il valore di prima per il resto.",
        "Collegamenti principali:",
        "- Orologio Clock 3 verso Regista Gate, verso le due Monete e verso Passo Reset; Clock 2 verso Progressione Gate, Ripresa Tempo e Accordi Gate",
        "- Orologio Clock 1 verso Smistatore Signal, Passo Clock ed Eco e canone Tempo",
        "- Regista CV e Progressione CV verso gli Index di Melodia, Note del basso e Accordi: due cavi nello stesso ingresso, le tensioni si sommano",
        "- Regista CV anche verso Smistatore Select CV, Respiro degli archi LPF e Mano Trigger probability",
        "- Regista CV e Progressione CV, sommati, anche verso Passo Hits CV e verso Monete Channel 1 probability",
        "- Smistatore Signal 1, 2 e 8 verso Fascio Channel 1, 2 e 3; Fascio verso Melodia Gate",
        "- Smistatore Signal 1 e 2 verso Mano Trigger; Mano Trigger verso Piattino; Smistatore Signal 2 verso Maraca",
        "- Mano Stepped verso Eco e canone CV2, la forza del colpo; Mano Smooth verso Banco Channel 1 level CV, il volume",
        "- Monete 1 B verso Afferra e molla, le sue uscite Rising e Falling verso Ripresa Loop; Monete 2 B verso Melodia Length",
        "- Melodia verso Ripresa verso Eco e canone verso Vibrafono verso Banco canale 1",
        "- Accordi CV 1 e Gate 1, a quattro voci, verso Archi e Respiro; Respiro verso Coro verso Banco canali 5 e 6",
        "- Passo Trigger verso Cassa e verso Note del basso: partono insieme, salvo rare pause del basso; Note del basso verso Voce del basso verso Banco canale 4",
        "- Banco verso Sala verso Uscita, sinistra e destra",
        "Cosa studiare e provare:",
        "- Melodia B2, Lock sequence da 88% a 0%: la melodia improvvisa e non si ricorda più niente. A 100% i tre temi restano congelati e la canzone si ripete.",
        "- Regista B1, Lock sequence da 50% a 100%: la forma si ripete identica a ogni giro. A 0% le due caselle libere sono sempre una sorpresa.",
        "- Monete F1, Channel 1 probability da 25% a 100%: quasi ogni sezione comincia con la coda di quella prima. In Ripresa C2 porta Loop length da 2 a 1: il ricordo diventa un ostinato di una battuta.",
        "- Eco e canone D2, Tap 2 semitone offset da 12 a -12: il canone scende sotto la melodia. Con Tap 2 gate probability da 0.4 a 1 le due voci suonano sempre.",
        "- Passo A4, Hits da 3 a 5: cassa e basso fanno 5 colpi ogni due battute nella strofa, 8 o 9 nel ritornello e almeno 2 in pausa, che perde il suo vuoto.",
        "- Melodia B2, Density da 100% a 50%: le note nuove si diradano a poco a poco, perché quelle in memoria restano finché non vengono riscritte.",
        "- Banco F2, Channel 1 mute su Soloed: resta la melodia sola, senza eco né canone, e si sente bene quando un tema ritorna. Poi rimettilo su Unmuted.",
    ],
}
