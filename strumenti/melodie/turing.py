"""08 Macchina di Turing in canone: progetto della patch, solo dati, libreria standard.

L'IDEA. Una memoria di sedici tensioni gira in tondo: a ogni croma tutte avanzano di un passo e l'ultima rientra
nella prima. Una moneta truccata decide, a ogni croma, se la tensione che rientra è quella vecchia o un numero
casuale nuovo. La probabilità della moneta respira con un LFO di 64 secondi: per 32 secondi è zero, e la frase si
ripete identica, per altri 32 sale fino al 30 per cento e la frase si trasforma. Dalla stessa memoria leggono tre
voci in canone, e anche i ritmi, le pause e gli accenti sono la stessa memoria letta da passi diversi.

LA CATENA E I SUOI TEMPI, letta nei sorgenti alla versione installata (Fundamental 2.6.4, Bogaudio
2.6.47, Audible Instruments 2.0.0 dal ramo v2, Impromptu 2.5.0 dal ramo master).
In Rack ogni cavo ritarda di un campione. T è il campione in cui il fronte del passo arriva agli ingressi.
  T     SHASR (src/SHASR.cpp): scatta sopra 1 V, riarma sotto 0.1 V; i passi 2-8 prendono il valore che il passo prima
        aveva PRIMA dello scatto, quindi scorre davvero. Il trigger 1 vale per tutti gli otto passi. I due registri
        ricevono lo stesso fronte nello stesso campione, e il secondo legge l'ottava uscita del primo ancora vecchia:
        fanno un registro solo di 16 passi.
  T     Logic (src/Logic.cpp): NOT A scende a 0 V nello stesso campione in cui il registro si aggiorna.
  T+1   Compare (src/Compare.cpp): A>B vale 10 V se A > ingresso B + B offset. All'ingresso B arriva NOT passo, 10 V a
        passo spento e 0 V a passo acceso. Il registro non passa mai i 10 V: a passo spento la soglia sta fra 13 e
        17 V, irraggiungibile; a passo acceso è il solo B offset, 5 V, più o meno 2 V della marea.
        Un modulo solo fa comparatore e porta AND, e siccome registro e NOT cambiano nello stesso campione non nasce nessun gate spurio.
  T+2   Note tenute (SHASR usato come 8 S&H separati: una riga senza trigger suo usa quello della riga prima): il gate
        fotografa la nota, che è già quella nuova da due campioni. Senza, la nota che sta ancora risuonando cambierebbe altezza a ogni passo muto.
  T+3   8vert, T+4 Quantizer, T+5 Plaits, che di suo ritarda il trigger di 5 blocchi da 12 campioni, 1.25 ms
        (plaits/dsp/voice.h, kTriggerDelay): la nota arriva sempre prima del colpo.
  LA MONETA. Branches (AudibleInstruments src/Branches.cpp) lancia quando l'ingresso passa 2 V e tiene aperto il gate
  finché l'ingresso resta alto. Riceve NOT passo: lancia a metà passo e tiene l'esito fino a un campione dopo il fronte
  seguente, quando il registro ha già letto. L'esito B esce con probabilità manopola + CV / 10 V. L'interruttore
  (Bogaudio src/Switch.cpp) manda al registro High, il valore nuovo, a gate alto e Low, il vecchio, a gate basso.
  Random (Fundamental src/Random.cpp) con Shape a 0 dà un gradino netto: con Shape a 1, il valore iniziale, Stepped fa
  una scaletta di 16 gradini. Spread 0.6 mescola il 60 per cento di un numero uniforme 0-10 V col 40 per cento del
  precedente: valori raccolti attorno a 5 V, scarto tipo 1.9 V, quindi melodie senza troppi salti.
  I DUE OROLOGI. Clocked (src/Clocked.cpp): Clk 1 x2 dà le crome, Clk 2 /2 le minime. Il secondo può salire nello stesso
  campione del primo o in quello dopo, mai prima, quindi il basso legge sempre il registro già aggiornato. La larghezza
  di Clk 2 è 0.45 e non 0.5: a 0.5 scenderebbe insieme al fronte del terzo passo e potrebbe nascere un gate di un campione.

LE NOTE. Do4 = 0 V. Nota = tensione tenuta * 0.17 + Pre-offset del Quantizer: dieci volt fanno venti semitoni.
  Voce 1: Pre-offset 7 semitoni, da Sol4 in su, pentatonica di La minore (La Do Re Mi Sol).
  Voce 2: Pre-offset -10 semitoni, da Re3 in su, pentatonica di Mi minore (Mi Sol La Si Re): la stessa scala
  17 semitoni sotto, quindi la voce 2 è la trasposizione ESATTA della voce 1 all'undicesima inferiore, 8 crome dopo.
  Basso: Pre-offset -5 semitoni e VCO a -24 semitoni, 36 sotto la voce 1: la melodia della voce 1 tre ottave sotto, una nota ogni minima.

I PASSI LETTI (il numero è l'età della tensione in crome).
              nota  ritmo  accento
  voce 1       1      4      6
  voce 2       9     12     14     tutto 8 passi dopo: un canone vero, di note, di ritmo e di accenti
  basso       13     16      -

I LIVELLI. Plaits modello 12, risonatore modale: è già inviluppato, passa da un limitatore e non supera 5 V (uscita a 16 bit
  per 5 V). A Level collegato l'accento V/8 cambia forza e durezza del colpo (plaits/dsp/physical_modelling/modal_voice.cc).
  Riscrivendo il modello dai sorgenti: voce 1 picchi da 2.2 a 4.4 V secondo l'accento, voce 2 da 2.6 a 5 V.
  Mix4 con linear_cv: ampiezza per accento / 10 V, 0.5 in media, 0.93 al massimo. Pan +-0.45: cos((1 + pan) * 45 gradi), 0.91 dal
  proprio lato e 0.42 dall'altro. Basso: sega nel ladder, 3 V di picco, -2 dB, al centro 0.71. Master +3 dB, 1.41.
  Somma impossibile di tutti i massimi: (4.4*0.93*0.91 + 5*0.93*0.42 + 3*0.79*0.71) * 1.41 = 10.4 V al Riverbero, che al 25 per cento
  lascia passare 0.75 del suono diretto: 7.8 V. Stima fuori da Rack, ricalcolando le tre voci sui primi 25 secondi di
  note della simulazione: picchi attorno a 6 V dal Mixer, e 5.2 V dopo il Riverbero, effetto compreso. Da misurare in Rack.
  I due tagli del Riverbero (sst-effects Reverb1.h) agiscono sul solo effetto. Il valore iniziale del modulo, 0.4846, vale 523 Hz per tutti e due:
  passerebbe una fascia stretta, 16 dB sotto il suono diretto, quasi niente. Da 250 a 5000 Hz l'effetto sta 4 dB sotto.
"""

# La frase di partenza, sedici tensioni nell'ordine in cui la voce 1 le suona: cercata al calcolatore perché dia
# Sol4 La4 Re5, pausa, Mi5 Sol5 Mi5, Do5, La4, pausa, e un basso fra La, Mi e Sol. Il passo 16 del registro è il primo a rientrare.
# Il primo valore è 0 V apposta: Clocked parte col fronte già al primo campione, quando l'interruttore non ha ancora ricevuto
# l'uscita del registro e porta 0 V. Se il registro scatta subito prende quello zero, che è proprio il valore scritto.
FRASE = [0.0, 1.7, 3.9, 8.5, 6.1, 7.2, 4.2, 5.7, 4.6, 7.8, 2.8, 3.9, 1.5, 7.5, 7.3, 5.6]
REGISTRO = FRASE[::-1]

LA_MINORE = [n in (0, 2, 4, 7, 9) for n in range(12)]       # Do Re Mi Sol La
MI_MINORE = [n in (2, 4, 7, 9, 11) for n in range(12)]      # Re Mi Sol La Si: la stessa, 17 semitoni sotto
RESPIRO_64_S = -6.0                                         # LFO: Hz = 2 alla Frequency; 2 alla -6 = 1/64 Hz
MAREA_208_S = -7.7                                          # 1/208 Hz: non è multiplo del respiro, non si riallineano
MENO_2_DB, ZERO_DB, PIU_3_DB = 58 / 66, 60 / 66, 63 / 66    # Mix4: dB = valore * 66 - 60
TAGLIO_160_HZ = 0.429                                       # VCF: Hz = 261.63 * 2 alla (10 * valore - 5)
SURGE_250_HZ, SURGE_5000_HZ = 0.3863, 0.7852                # Surge XT: Hz = 440 * 2 alla ((130 * valore - 60) / 12)

LEGGIMI = ("08 Macchina di Turing in canone. Parte da sola.\n"
           "Sedici tensioni girano in tondo nei due registri; una moneta decide se quella che rientra è vecchia o nuova.\n"
           "Per 32 secondi la frase si ripete identica, per altri 32 si trasforma. Tre voci leggono la stessa memoria in canone.\n"
           "Prova 1: Moneta, Channel 1 probability da 0 a 100 per cento: la frase sparisce, resta il caso.\n"
           "Prova 2: Attenuatori, Row 4 gain da 60 per cento a 0: la frase resta bloccata per sempre.\n"
           "Prova 3: Soglia voce 1, B offset da 5 a 2 V: quasi niente pause.")

ESEMPIO = {
    "nome": "08 Macchina di Turing in canone",
    "misura": (7, 4),
    "oggetti": {
        # Colonna A: il tempo, veloce e lento.
        "A1": ("ImpromptuModular", "Clocked", {0: 104.0, 1: 2.0, 2: -2.0, 3: 0.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0, 8: 0.5, 9: 0.5, 10: 0.45, 11: 0.5,
                                               15: 0.0, 16: 0.0, 17: 0.0}),
        "A2": ("Fundamental", "Logic", {0: 0.0}),
        "A3": ("Fundamental", "LFO", {0: 0.0, 1: 1.0, 2: RESPIRO_64_S, 3: 0.0, 5: 0.5, 6: 0.0}),   # rovesciato: nasce scendendo, quindi con la frase ferma
        "A4": ("Fundamental", "LFO", {0: 0.0, 1: 0.0, 2: MAREA_208_S, 3: 0.0, 5: 0.5, 6: 0.0}),
        # Colonna B: il caso.
        "B1": ("Fundamental", "Random", {0: 1.0, 1: 0.0, 2: 1.0, 4: 1.0, 5: 0.6, 6: 0.0, 7: 0.0, 8: 0.0, 9: 0.0}),
        "B2": ("AudibleInstruments", "Branches", {0: 0.0, 1: 0.0, 2: 0.0, 3: 0.0}),
        "B3": ("Bogaudio", "Bogaudio-Switch", {0: 0.0, 1: 0.0}),
        "B4": ("Fundamental", "8vert", {0: 0.17, 1: 0.17, 2: 0.17, 3: 0.6, 4: 0.5, 5: -0.4, 6: 0.4, 7: 0.0}),
        # Colonna C: la memoria.
        "C1": ("Fundamental", "SHASR", {0: 0.0, 1: 0.0, 2: 0.0}),
        "C2": ("Fundamental", "SHASR", {0: 0.0, 1: 0.0, 2: 0.0}),
        "C3": ("Fundamental", "SHASR", {0: 0.0, 1: 0.0, 2: 0.0}),
        "C4": ("Core", "Notes", {}),
        # Colonna D: i ritmi.
        "D1": ("Fundamental", "Compare", {0: 3.5}),
        "D3": ("Fundamental", "Compare", {0: 5.0}),
        "D4": ("Fundamental", "Compare", {0: 5.0}),
        # Colonna E: le note.
        "E1": ("Fundamental", "Quantizer", {0: -5 / 12}),
        "E2": ("Fundamental", "ADSR", {0: 0.2, 1: 0.65, 2: 0.35, 3: 0.6, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0, 8: 0.0}),   # costanti di tempo 6, 398 e 251 ms: 10 alla (4 * valore)
        "E3": ("Fundamental", "Quantizer", {0: -10 / 12}),
        "E4": ("Fundamental", "Quantizer", {0: 7 / 12}),
        # Colonna F: gli strumenti. Plaits: Harmonics è la materia, Timbre la durezza del colpo, Morph quanto risuona.
        "F1": ("Fundamental", "VCO", {1: 1.0, 2: -24.0, 4: 0.0, 5: 0.5, 6: 0.0, 7: 0.0}),
        "F2": ("Fundamental", "VCF", {0: TAGLIO_160_HZ, 2: 0.2, 3: 0.25, 4: 0.0, 5: 0.0, 6: 0.0}),   # inviluppo pieno: 2.5 ottave sopra, 905 Hz
        "F3": ("AudibleInstruments", "Plaits", {2: 0.0, 3: 0.28, 4: 0.3, 5: 0.5, 6: 0.7, 7: 0.0, 8: 0.0, 9: 0.5, 10: 0.5}),
        "F4": ("AudibleInstruments", "Plaits", {2: 0.0, 3: 0.5, 4: 0.3, 5: 0.55, 6: 0.7, 7: 0.0, 8: 0.0, 9: 0.5, 10: 0.5}),
        # Colonna G: l'uscita.
        "G1": ("Core", "AudioInterface2", {0: 0.8}),
        "G2": ("SurgeXTRack", "SurgeXTFXReverb", {0: 0.12, 1: 0.665, 2: 0.55, 3: 0.58, 4: 0.65, 5: SURGE_250_HZ, 6: 0.4846, 7: 0.5, 8: SURGE_5000_HZ, 9: 0.25, 10: 0.6, 60: 1.0, 61: 1.0}),
        "G3": ("Bogaudio", "Bogaudio-Mix4", {0: ZERO_DB, 1: -0.45, 2: 0.0, 3: ZERO_DB, 4: 0.45, 5: 0.0, 6: MENO_2_DB, 7: 0.0, 8: 0.0,
                                             9: ZERO_DB, 10: 0.0, 11: 0.0, 12: PIU_3_DB, 13: 0.0, 14: 0.0}),
    },
    "nomi": {
        "A1": "Orologio", "A2": "Rovescio del tempo", "A3": "Respiro delle mutazioni", "A4": "Marea fra le voci",
        "B1": "Valori nuovi", "B2": "Moneta", "B3": "Vecchio o nuovo", "B4": "Attenuatori",
        "C1": "Registro passi da 1 a 8", "C2": "Registro passi da 9 a 16", "C3": "Note tenute", "C4": "Leggimi",
        "D1": "Soglia del basso", "D3": "Soglia voce 2", "D4": "Soglia voce 1",
        "E1": "Scala del basso", "E2": "Inviluppo del basso", "E3": "Scala voce 2", "E4": "Scala voce 1",
        "F1": "Oscillatore del basso", "F2": "Filtro del basso", "F3": "Arpa voce 2", "F4": "Lamine voce 1",
        "G1": "Uscita audio", "G2": "Riverbero", "G3": "Mixer con accenti",
    },
    "dati": {
        # Le stesse chiavi delle patch di Stella: dataFromJson di Clocked legge ognuna solo se c'è.
        "A1": {"panelTheme": 2, "panelContrast": 220.0, "running": True, "displayDelayNoteMode": True, "bpmDetectionMode": False, "resetOnStartStop": 0,
               "ppqn": 4, "resetClockOutputsHigh": True, "momentaryRunInput": True, "forceCvOnBpmOut": False, "bpmInputScale": 1.0, "bpmInputOffset": 0.0,
               "clockMaster": False},
        "B2": {"modes": [False, False]},
        # SHASR salva le sue otto tensioni in values (dataFromJson, src/SHASR.cpp): così la patch si apre con una frase già scritta.
        "C1": {"values": REGISTRO[:8], "randomGain": 10.0, "randomOffset": 0.0},
        "C2": {"values": REGISTRO[8:], "randomGain": 10.0, "randomOffset": 0.0},
        # Le note tenute nascono uguali a quelle che i registri mostrano prima del primo passo.
        "C3": {"values": [REGISTRO[0], REGISTRO[5], REGISTRO[8], REGISTRO[13], REGISTRO[12], 0.0, 0.0, 0.0], "randomGain": 10.0, "randomOffset": 0.0},
        "C4": {"text": LEGGIMI},
        "E1": {"enabledNotes": LA_MINORE},
        "E3": {"enabledNotes": MI_MINORE},
        "E4": {"enabledNotes": LA_MINORE},
        "F3": {"lowCpu": False, "model": 12},
        "F4": {"lowCpu": False, "model": 12},
        # linear_cv: gli ingressi Level CV moltiplicano l'ampiezza per volt / 10 (Bogaudio src/mixer.cpp), come un VCA lineare.
        "G3": {"linear_cv": True, "dim_decibels": 12.0, "poly_channel_offset": -1},
    },
    "cavi": [
        # Il tempo: crome al rovescio A, minime al rovescio B. Le crome dei registri stanno in fondo.
        ("A1", 1, "A2", 0), ("A1", 2, "A2", 1),
        ("A2", 0, "B1", 2), ("A2", 0, "B2", 0), ("A2", 0, "D4", 1), ("A2", 0, "D3", 1), ("A2", 1, "D1", 1),
        # Il respiro e la marea, dosati dagli Attenuatori; le righe 5 e 7 non hanno cavo: 8vert vi porta l'ingresso della riga prima.
        # La marea passa prima dalla riga 6 delle Note tenute, aggiornata a passo spento: una soglia non si muove mai a gate aperto.
        ("A3", 0, "B4", 3), ("A4", 0, "C3", 5), ("A2", 0, "C3", 13), ("C3", 5, "B4", 5),
        ("B4", 3, "B2", 2), ("B4", 5, "D4", 1), ("B4", 6, "D3", 1),
        ("B4", 4, "F4", 1), ("B4", 4, "F3", 1), ("B4", 4, "F2", 0),
        # La macchina di Turing: l'anello.
        ("B1", 0, "B3", 1), ("C2", 7, "B3", 2), ("B2", 2, "B3", 0), ("B3", 0, "C1", 0), ("C1", 7, "C2", 0),
        # Il ritmo: passi 4, 12 e 16 ai comparatori.
        ("C1", 3, "D4", 0), ("C2", 3, "D3", 0), ("C2", 7, "D1", 0),
        # I gate: fotografano la nota e fanno partire lo strumento. Le righe 2 e 4 delle Note tenute usano il trigger della riga prima.
        ("D4", 6, "C3", 8), ("D4", 6, "F4", 5), ("D3", 6, "C3", 10), ("D3", 6, "F3", 5), ("D1", 6, "C3", 12), ("D1", 6, "E2", 4),
        # Le note, passi 1, 9 e 13, e gli accenti, passi 6 e 14.
        ("C1", 0, "C3", 0), ("C1", 5, "C3", 1), ("C2", 0, "C3", 2), ("C2", 5, "C3", 3), ("C2", 4, "C3", 4),
        ("C3", 0, "B4", 0), ("C3", 2, "B4", 1), ("C3", 4, "B4", 2),
        ("B4", 0, "E4", 0), ("B4", 1, "E3", 0), ("B4", 2, "E1", 0),
        ("E4", 0, "F4", 7), ("E3", 0, "F3", 7), ("E1", 0, "F1", 0),
        # Gli accenti: durezza del colpo su Plaits, volume sul Mixer.
        ("C3", 1, "F4", 6), ("C3", 1, "G3", 0), ("C3", 3, "F3", 6), ("C3", 3, "G3", 3),
        # Il basso e l'uscita.
        ("F1", 2, "F2", 3), ("E2", 0, "F2", 0), ("E2", 0, "G3", 6),
        ("F4", 0, "G3", 2), ("F3", 0, "G3", 5), ("F2", 0, "G3", 8),
        ("G3", 0, "G2", 0), ("G3", 1, "G2", 1), ("G2", 0, "G1", 0), ("G2", 1, "G1", 1),
        # Per ultime le crome ai registri: SoundClay collega i cavi uno alla volta col motore acceso (dal_vivo.py, _ricrea), e un registro che
        # scatta prima che l'anello sia chiuso si riempie di zeri e perde la frase scritta nei dati.
        ("A1", 1, "C1", 8), ("A1", 1, "C2", 8),
    ],
    "ascolta": "G2",
    "prove": [
        ("Il registro: l'uscita 0 tiene una tensione per croma, 0.288 s, e nei primi 30 s la stessa fila torna ogni 16 crome, 4.615 s", ["C1"], 20,
         "gradini fra 0 e 8.5 V, nell'ordine 0 1.7 3.9 8.5 6.1 7.2 4.2 5.7 4.6 7.8 2.8 3.9 1.5 7.5 7.3 5.6, poi da capo"),
        ("Il respiro dosato, uscita 3, che comanda la probabilità della Moneta", ["B4"], 70, "sinusoide fra -3 e +3 V, periodo 64 s, nasce scendendo: per i primi 32 s sotto zero"),
        ("La moneta, uscita 2: un impulso di 10 V lungo mezza croma per ogni tensione cambiata", ["B2"], 66,
         "fissa a 0 V per i primi 32 s, poi circa 20 impulsi, fra 12 e 30, nei 32 s seguenti"),
        ("I ritmi: uscita 6 dei due comparatori, 0 o 10 V, ogni gate lungo mezza croma, 0.144 s", ["D4", "D3"], 60,
         "nel primo minuto circa 150 gate per la voce 1 e 70 per la voce 2, che la marea dirada; dopo due minuti i ruoli si scambiano; nessun gate più corto di 0.14 s"),
        ("Il canone: le uscite 0 delle due scale", ["E4", "E3"], 25,
         "ogni nota della voce 2 è quella che la voce 1 aveva, o avrebbe avuto senza la pausa, 8 crome prima, 2.308 s, meno 17 semitoni: 1.4167 V sotto, esatti"),
        ("Le note tenute: le uscite 0, 2 e 4 cambiano solo quando si apre il gate della loro voce", ["C3"], 20, "gradini fra 0 e 9.7 V, mai un cambio durante una pausa"),
        ("Il basso: frequenza dell'oscillatore e inviluppo", ["F1", "E2"], 30, "fra 49 Hz, Sol1, e 147 Hz, Re3, una nota ogni 1.154 s, a volte in ritardo di 0.288 s; inviluppo fino a 10 V"),
        ("Il livello prima dell'uscita", ["G3", "G2"], 60, "Mixer: picchi attorno a 6 V; Riverbero: fra 3 e 6 V, mai oltre 8. Se serve si ritocca Master level del Mixer"),
    ],
    "note_per_casa": {"E4": 0, "E3": 0, "E1": 0},
    "scala": [0, 2, 4, 7, 9, 11],
    "moduli_nuovi": {},
    "guida": [
        "08 Macchina di Turing in canone.vcv",
        "Una macchina di Turing smontata nei suoi pezzi: una memoria di sedici tensioni che gira in tondo e una moneta truccata che ogni tanto ne cambia una.",
        "Dalla stessa memoria leggono tre voci in canone, lamine, arpa e basso, e nascono anche i ritmi, le pause e gli accenti.",
        "Suona da sola. Per mezzo minuto la frase si ripete identica, nel mezzo minuto dopo si trasforma, e così via, senza mai tornare uguale.",
        "Posizioni in griglia (7x4):",
        "- A1 Orologio: Clocked a 104 battiti; Clock 1 dà le crome, Clock 2 le minime del basso",
        "- A2 Rovescio del tempo: Logic, 10 V quando la croma è spenta; tiene chiuse le soglie e lancia la moneta",
        "- A3 Respiro delle mutazioni: LFO di 64 secondi, rovesciato",
        "- A4 Marea fra le voci: LFO di 208 secondi",
        "- B1 Valori nuovi: Random, un numero fra 0 e 10 V a ogni croma",
        "- B2 Moneta: Branches, decide se cambiare",
        "- B3 Vecchio o nuovo: interruttore Bogaudio, manda alla memoria il valore scelto",
        "- B4 Attenuatori: 8vert; righe da 1 a 3 l'ampiezza delle note, 4 e 5 il respiro, 6 e 7 la marea",
        "- C1 Registro passi da 1 a 8: SHASR, prima metà della memoria",
        "- C2 Registro passi da 9 a 16: SHASR, seconda metà; la sua ottava uscita torna indietro",
        "- C3 Note tenute: un terzo SHASR usato come otto memorie separate; una nota cambia solo quando suona",
        "- C4 Leggimi: le note della patch",
        "- D1 Soglia del basso: Compare a 3.5 V",
        "- D3 Soglia voce 2: Compare a 5 V",
        "- D4 Soglia voce 1: Compare a 5 V",
        "- E1 Scala del basso: pentatonica di La minore",
        "- E2 Inviluppo del basso: ADSR",
        "- E3 Scala voce 2: pentatonica di Mi minore, la stessa scala 17 semitoni sotto",
        "- E4 Scala voce 1: pentatonica di La minore",
        "- F1 Oscillatore del basso: VCO a dente di sega, due ottave sotto",
        "- F2 Filtro del basso: VCF passa basso, aperto dall'inviluppo",
        "- F3 Arpa voce 2: Plaits, modello 12, risonatore modale armonico",
        "- F4 Lamine voce 1: Plaits, modello 12, più metallico e più lungo",
        "- G1 Uscita audio",
        "- G2 Riverbero: Reverb di Surge XT, 25 per cento",
        "- G3 Mixer con accenti: Mix4, voce 1 a sinistra, voce 2 a destra, basso al centro",
        "Come nasce la melodia:",
        "A ogni croma, 0.288 secondi, le sedici tensioni avanzano di un passo, e quella del passo 16 rientra nel passo 1: da sola, questa è una frase di due battute che si ripete.",
        "Mezza croma prima la Moneta è già caduta. Se dice vecchio rientra la stessa tensione; se dice nuovo entra un numero casuale fra 0 e 10 V, più spesso vicino a 5.",
        "La probabilità del nuovo respira in 64 secondi: per 32 è zero e la frase è bloccata, per 32 sale fino al 30 per cento e ridiscende. Di sedici tensioni ne sopravvivono in media tre o quattro.",
        "La nota è la tensione per 0.17, arrotondata alla scala: dieci volt fanno venti semitoni. La voce 1 legge il passo 1 e sta fra Sol4 e Re6.",
        "Il canone: la voce 2 legge il passo 9, cioè ripete la voce 1 otto crome dopo, un'undicesima sotto. Il basso legge il passo 13: una nota ogni quattro crome, tre ottave sotto.",
        "Il ritmo è la stessa memoria letta altrove: passo 4 per la voce 1, 12 per la voce 2, 16 per il basso. Sopra la soglia la croma suona, sotto è una pausa.",
        "Gli accenti vengono dai passi 6 e 14: più volt vuol dire un colpo più duro sullo strumento e più volume sul Mixer.",
        "La marea sposta le soglie di 2 V in versi opposti: all'inizio la voce 1 è fitta e la voce 2 rada, dopo circa due minuti si scambiano i ruoli.",
        "Se la prima croma del basso sotto soglia tace ma la seconda la supera, il basso entra in ritardo di una croma: succede una volta su cinque.",
        "Collegamenti principali:",
        "- Orologio Clock 1 verso il trigger dei due Registri e verso il Rovescio del tempo; Clock 2 verso il Rovescio, ingresso B",
        "- Rovescio del tempo NOT A verso Valori nuovi, Moneta e Soglie delle voci 1 e 2; NOT B verso Soglia del basso",
        "- Valori nuovi verso Vecchio o nuovo, High 1; Registro passi da 9 a 16, Sample 8, verso Vecchio o nuovo, Low 1",
        "- Moneta, Channel 1 B, verso il Gate di Vecchio o nuovo; Vecchio o nuovo verso Registro passi da 1 a 8, Sample 1: l'anello è chiuso",
        "- Registro passi da 1 a 8, Sample 8, verso Registro passi da 9 a 16, Sample 1",
        "- Respiro verso Attenuatori riga 4, poi verso la probabilità della Moneta; dalla riga 5 verso Timbre delle due voci e Filtro del basso",
        "- Marea verso Note tenute riga 6, poi Attenuatori righe 6 e 7, poi verso le Soglie, sommata al Rovescio del tempo nello stesso ingresso B",
        "- Registri verso le Soglie per il ritmo, verso le Note tenute per note e accenti",
        "- Soglie, uscita A>B, verso il trigger delle Note tenute, verso gli strumenti e verso l'Inviluppo del basso",
        "- Note tenute verso Attenuatori, poi verso le tre Scale, poi verso Lamine, Arpa e Oscillatore del basso",
        "- Note tenute, righe 2 e 4, gli accenti, verso Level di Lamine e Arpa e verso i Level CV del Mixer",
        "- Lamine, Arpa e Filtro del basso verso il Mixer, poi verso il Riverbero e l'Uscita audio",
        "Cosa studiare e provare:",
        "- Moneta, Channel 1 probability da 0 a 100 per cento: quasi ogni croma è nuova e la frase sparisce. Riportala a 0 mentre il respiro è fermo: l'ultima frase resta in memoria e gira.",
        "- Attenuatori, Row 4 gain da 60 per cento a 0: la frase resta bloccata per sempre. A 100 per cento, al culmine del respiro, cambia una croma su due.",
        "- Soglia voce 1, B offset da 5 a 2 V: quasi niente pause; a 8 V solo note isolate. Non scendere sotto 2: la nota non si chiuderebbe più a croma spenta.",
        "- Sposta il cavo di ritorno, nel Registro passi da 9 a 16, da Sample 8 a Sample 5: la frase diventa di 13 crome e il basso, che conta a quattro, le cade sotto ogni volta in un punto diverso.",
        "- Canone allo specchio: Attenuatori, Row 2 gain da 17 a -17 per cento, e Scala voce 2, Pre-offset da -10 a 10 semitoni. Quando la voce 1 sale, otto crome dopo la voce 2 scende.",
        "- Orologio, Pulse width clk 2 da 0.45 a 0.2: il basso suona solo in battere, senza più ritardi. Poi Clk 2 ratio da diviso 2 a diviso 4: il basso va lento il doppio.",
        "- Respiro delle mutazioni, Frequency da 0.0156 a 0.0625 Hz: il respiro dura 16 secondi e la frase non fa in tempo a farsi ricordare.",
    ],
}
