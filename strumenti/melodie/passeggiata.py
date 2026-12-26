"""10 Passeggiata fra gli accordi. Progetto sulla carta: il file .vcv lo crea il generatore.

L'IDEA. Due passeggiate casuali a velocità diverse. La prima è armonica: un giro di otto battute dice la
FUNZIONE dell'accordo (tonica, sottodominante, predominante, dominante) e una passeggiata lenta e a passi
piccoli sceglie, dentro la funzione, il COLORE, da 0 il più semplice a 5 il più teso. La seconda è
melodica: il Walk di Bogaudio vaga di continuo, la nota si prende quando un dado accende il gate, e
l'espansore di ChordKey la porta sulla nota più vicina dell'accordo che suona IN QUEL MOMENTO. NoteLoop
ripete le frasi di due battute, NoteEcho le imita una battuta dopo e un'ottava sopra: tutte e due tengono
la tensione GREZZA, e quando la frase ritorna su un altro accordo si riaccorda da sola.
Tutti i moduli sono installati e gratuiti: niente da scaricare.

FATTI LETTI NEI SORGENTI (il tag o il commit è quello della versione installata).
ImpromptuModular 2.5.0, commit 5ba4ccd4 di MarcBoule/ImpromptuModular:
- ClockedCommon.hpp: ratioValues = 1, 1.5, 2, 2.5, 3, 4... La manopola è un INDICE: 2 vale per 2, -5 vale diviso 4.
  A 72 BPM un movimento dura 36750 campioni a 44.1 kHz e 40000 a 48 kHz, numeri interi: NoteLoop non slitta.
- ChordKey.cpp: indice = round(manopola + 12 * volt), fra 0 e 24: ogni dodicesimo di volt è un accordo.
  Nota = (octs - 4) + keys / 12, in volt; octs -1 spegne la voce. mergeOutputs 2: le voci 1, 2 e 3 escono
  polifoniche dall'uscita CV 1, la voce 4 resta sola sull'uscita CV 4. Qui la 4 è sempre la fondamentale.
- ChordKeyExpander.cpp: quantizza alla classe d'altezza più vicina fra le quattro dell'accordo; l'accordo
  gli arriva dal ChordKey alla sua SINISTRA e le soglie si rifanno ogni 256 campioni: ritardo massimo 6 ms,
  coperto dagli attacchi.
- Variations.cpp: a ogni gate uscita = ingresso + spread * rumore + offset, chiusa fra lowClamp e highClamp. In
  modo Normal il rumore ha deviazione 1 V. Col cavo dall'uscita al suo ingresso diventa una passeggiata vera.
- NoteLoop.cpp: un fronte su Loop accende o spegne il giro; acceso, ripete gli ultimi Length battiti con CV e CV2
  com'erano. Le uscite CV restano ferme fra una nota e l'altra: fa anche da sample and hold.
- NoteEcho.cpp: un tap a 0 è spento; con wetOnly esce solo il ritardo; Tap 1 semitone offset in semitoni; CV2 mode 0
  MOLTIPLICA la dinamica per il valore di Tap 1 CV2. La probabilità si tira una volta per nota.
Fundamental 2.6.4, tag v2.6.4:
- SEQ3.cpp: con clockPassthrough l'uscita Trigger ripassa il clock, senza dà 1 ms a ogni cambio di passo, e solo sui
  passi accesi (gates). Il clock che arriva insieme al reset si ignora: il passo 1 cade sempre sul battere.
  CV e Trigger escono nello stesso campione: Branches legge la probabilità del passo giusto.
- ADSR.cpp: tempo in ms = 10 alla (4 * valore), è una costante di tempo; un volt sull'ingresso Release vale un decimo di
  Release CV. VCF.cpp: taglio = 261.63 * 2 alla (10 * Cutoff - 5 + volt * CV); uscita circa più o meno 5 V.
AudibleInstruments 2.0.0, ramo v2:
- Branches.cpp: esito = caso uniforme < manopola + volt / 10. L'esito favorevole esce da B, non da A.
- Plaits.cpp: uscita per 5 V, col guadagno del modello (0.8 la coppia d'onde, 0.6 la FM): 4 V e 3 V di picco.
Bogaudio 2.6.47, tag v.2.6.47:
- Walk.cpp e dsp/noise.cpp: cambio = 0.2 * Rate alla quinta; cammina fra -5 e 5 V, poi per Scale, più Offset * 5 V. Sotto
  Rate 21% la velocità non scende più: la costante di tempo è circa 80 secondi, buona per un umore.
- mixer.cpp: livello in dB = 66 * manopola - 60; con linear_cv il CV di livello moltiplica l'ampiezza per volt / 10.
  Mix4.cpp: ogni ingresso polifonico si somma da sé; pan costante in potenza, -3 dB al centro.

ORDINE DEI CAMPIONI. Clocked esce a t. Il Giro armonico e il Peso degli ottavi rispondono a t+1, i due Branches a t+2,
NoteLoop riceve insieme, a t+3, il fronte di Loop e il gate della nota, e guarda il Loop per primo: niente note doppie.

DA VERIFICARE IN RACK. Il cavo di D4 dalla propria uscita al proprio ingresso, che Rack ammette. L'espansore F4 attaccato a E4:
senza, melodia e campana diventano cromatiche. Il livello finale, alzato dopo una prima misura. La battuta da cui parte il
giro all'apertura: la 1 o la 2, secondo che il SEQ 3 veda o no il primo fronte del clock. La coda di una nota tenuta a
cavallo della battuta si riaccorda sul nuovo accordo: è voluto, ma va ascoltato."""
import math

DO4 = 261.6256


def taglio(hz):
    """Cutoff del VCF di Fundamental per una frequenza in Hz."""
    return round((math.log2(hz / DO4) + 5) / 10, 4)


def tempo(ms):
    """Manopola di un tempo dell'ADSR di Fundamental: ms = 10 alla (4 * valore)."""
    return round(math.log10(ms) / 4, 4)


def livello(db):
    """Cursore del Mix4 di Bogaudio per un livello in dB, da -60 a +6."""
    return round((db + 60) / 66, 4)


# IL LIBRO DEGLI ACCORDI, in Re minore. Note MIDI: tre voci per il tappeto, da 53 a 69, cioè da Fa3 a La4, e il
# basso sulla fondamentale, da 33 a 43, cioè da La1 a Sol2. Quattro funzioni per sei colori, dal più semplice al più teso, più un accordo di riserva.
# Il Do diesis, la sensibile, sta solo nei tre colori più tesi della dominante.
ACCORDI = [
    # tonica: battute 1, 5 e 8
    ("Re minore settima", (57, 60, 65), 38), ("Re minore con la nona", (53, 57, 64), 38), ("Re minore settima e nona", (53, 60, 64), 38),
    ("Re minore undicesima", (55, 60, 65), 38), ("Fa maggiore settima", (57, 60, 64), 41), ("Si bemolle maggiore settima", (57, 62, 65), 34),
    # sottodominante: battute 2 e 6
    ("Si bemolle con la nona", (53, 60, 62), 34), ("Sol minore settima", (58, 62, 65), 43), ("Fa con sesta e nona", (57, 62, 67), 41),
    ("Do con la nona", (55, 62, 64), 36), ("La minore settima", (55, 60, 64), 33), ("Sol minore nona", (58, 65, 69), 43),
    # predominante: battuta 3
    ("Sol minore settima stretto", (53, 58, 62), 43), ("Si bemolle maggiore settima stretto", (53, 57, 62), 34), ("Sol minore con la nona", (58, 62, 69), 43),
    ("Sol minore sesta", (58, 62, 64), 43), ("Mi semidiminuito", (55, 58, 62), 40), ("Si bemolle lidio", (62, 64, 69), 34),
    # dominante: battute 4 e 7
    ("La minore settima", (55, 60, 64), 33), ("La settima sospesa", (55, 62, 64), 33), ("Do settima", (58, 64, 67), 36),
    ("La settima", (55, 61, 64), 33), ("La settima con la nona minore", (55, 58, 61), 33), ("Do diesis diminuito", (55, 58, 64), 37),
    # riserva, indice 24: si sente solo alzando a mano Index
    ("Re vuoto con la nona", (57, 62, 64), 38),
]
# ChordKey vuole, accordo per accordo, le voci 1, 2, 3 e 4: ottava (4 = quella del Do centrale, MIDI 60) e tasto da 0 a 11.
VOCI = [n for _nome, alte, basso in ACCORDI for n in (*alte, basso)]
OTTAVE, TASTI = [n // 12 - 1 for n in VOCI], [n % 12 for n in VOCI]

# IL GIRO ARMONICO, otto battute. CV 1: la funzione, sei accordi sono mezzo volt. CV 2: quanta probabilità togliere alla
# melodia in quella battuta, 10 V la fanno tacere. CV 3: l'arco della frase, volt aggiunti alla passeggiata.
FUNZIONE = [0.0, 0.5, 1.0, 1.5, 0.0, 0.5, 1.5, 0.0]
# Battute 6 e 8 mute: lì si sente la campana che risponde alle battute 5 e 7. Se manca anche lei resta il solo accordo.
RESPIRO = [0.0, -1.0, 0.0, -1.0, 1.0, -10.0, 1.0, -10.0]
ARCO = [0.0, 0.08, 0.17, 0.25, 0.17, 0.0, 0.08, 0.0]
# IL PESO DEGLI OTTAVI, otto per battuta. CV 1: probabilità della melodia, 10 V vogliono dire sempre. CV 2: del basso. CV 3: accento.
PESO_MELODIA = [6.5, 1.0, 4.0, 1.5, 5.5, 1.5, 5.0, 0.5]
PESO_BASSO = [10.0, 0.0, 1.0, 2.5, 4.0, 1.0, 3.0, 2.0]
ACCENTO = [9.0, 5.0, 7.0, 5.0, 8.0, 5.0, 7.0, 4.0]

IMPROMPTU = {"panelTheme": 0, "panelContrast": 220.0}

GUIDA = """\
10 Passeggiata fra gli accordi.vcv
Due passeggiate casuali che si incontrano: una lenta fra i colori degli accordi, una svelta fra le note della melodia.
Un giro di otto battute in Re minore ha le funzioni fisse, tonica, sottodominante, predominante, dominante, ma gli accordi cambiano poco per volta.
Sopra, la melodia cade sempre sulle note dell'accordo del momento, una campana la imita, il basso tiene la fondamentale e ogni tanto resta l'accordo solo.
Posizioni in griglia (6x4):
- A4 Orologio: Clocked a 72 BPM; battito, ottavi (per 2) e battuta (diviso 4)
- B4 Giro armonico: SEQ 3, un passo per battuta; CV 1 la funzione dell'accordo, CV 2 il respiro della melodia, CV 3 l'arco della frase
- C4 Dado della forma: Branches; il canale 1 decide se ripetere la frase, il canale 2 se cambiare colore all'accordo
- D4 Colore dell'accordo: Variations con l'uscita collegata al proprio ingresso, cioè una passeggiata a passi piccoli
- E4 Libro degli accordi: ChordKey con 25 accordi già scritti, scelti dalla tensione sull'ingresso Index
- F4 Intonazione sull'accordo: l'espansore di ChordKey, che quantizza melodia e campana; deve stare attaccato a destra di E4
- A3 Peso degli ottavi: SEQ 3, un passo per ottavo; CV 1 probabilità della melodia, CV 2 del basso, CV 3 accento
- B3 Dado delle note: Branches; il canale 1 accende le note della melodia, il canale 2 quelle del basso
- C3 Passeggiata: Walk di Bogaudio, l'altezza della melodia prima di essere intonata
- D3 Memoria di frase: NoteLoop, ripete le ultime due battute quando il dado lo dice
- E3 Imitazione: NoteEcho, la stessa frase una battuta dopo e un'ottava sopra
- F3 Umore: Walk lentissimo, che in alcuni minuti porta la melodia da rada a fitta e ritorno
- A2 Onda della melodia: VCO, onda quadra stretta
- B2 Filtro della melodia: VCF, aperto dall'inviluppo e dall'accento
- C2 Inviluppo della melodia: ADSR; l'accento allunga la coda della nota
- D2 Campana che imita: Plaits, modello FM a due operatori
- E2 Basso: Plaits, modello coppia di onde classiche
- F2 Bilancia delle voci: Mix4 di Bogaudio, volume e posizione stereo delle quattro voci
- A1 Onde del tappeto: VCO a tre voci, dente di sega
- B1 Filtro del tappeto: VCF
- C1 Respiro del tappeto: ADSR lento, un respiro per battuta
- D1 Appunti: Notes, il promemoria della patch
- E1 Sala: Reverb2 di Surge XT, stereo
- F1 Uscita: Audio 2
Come nasce la melodia:
1. A ogni battuta il Giro armonico dà 0, 0.5, 1 o 1.5 V: la funzione, un gruppo di sei accordi. L'ordine: tonica, sottodominante, predominante, dominante, tonica, sottodominante, dominante, tonica.
2. Sei volte su dieci il Colore dell'accordo fa un passo casuale di circa 0.05 V. Su Index sposta da 0 a 5 accordi dentro il gruppo: 0 è il più semplice, 5 il più teso.
3. La Passeggiata vaga di continuo fra -0.5 e 1.5 V, due ottave: in un ottavo si sposta di due o tre semitoni, quindi la nota nuova è quasi sempre vicina alla vecchia.
4. A ogni ottavo il Dado delle note somma tre tensioni, peso dell'ottavo, respiro della battuta e Umore, e le legge come probabilità: 10 V vuol dire sempre, 0 V mai.
5. Se esce la nota, la Memoria di frase prende l'altezza e l'accento di quell'istante. Ogni due battute, 85 volte su 100, passa da frase nuova a frase ripetuta o viceversa.
6. L'Intonazione porta tutto sulla nota più vicina dell'accordo che suona adesso. La memoria tiene l'altezza grezza: la frase ripetuta ha ritmo e disegno uguali, ma le note del nuovo accordo.
7. L'Imitazione ripete la frase dopo quattro battiti, perdendo una nota su quattro.
8. Nelle battute 6 e 8 la melodia di solito tace e la campana risponde. Quando l'Umore scende tacciono tutte e due, e resta l'accordo col basso.
Collegamenti principali:
- Orologio Clock 2, la battuta, verso Giro armonico, Dado della forma e Respiro del tappeto; Orologio Clock 1, gli ottavi, verso Peso degli ottavi
- Giro armonico CV 1 e Colore dell'accordo CV verso Libro degli accordi Index, sommati nello stesso ingresso
- Colore dell'accordo CV verso il suo stesso ingresso CV: è questo cavo a farne una passeggiata
- Peso degli ottavi CV 1, Giro armonico CV 2 e Umore verso Dado delle note, Channel 1 probability, sommati
- Passeggiata e Giro armonico CV 3 verso Memoria di frase CV; Dado delle note Channel 1 B verso Memoria di frase Gate
- Memoria di frase CV verso Intonazione CV 1 e poi Onda della melodia; Memoria di frase verso Imitazione, Intonazione CV 2 e Campana
- Libro degli accordi CV 1, tre voci insieme, verso Onde del tappeto; Libro degli accordi CV 4, la fondamentale, verso Basso
- Le quattro voci verso Bilancia, poi Sala, poi Uscita
Cosa studiare e provare:
- Colore dell'accordo, Spread da 6% a 0: il giro si congela, sempre gli stessi otto accordi. A 30% salta dal colore più semplice al più teso da una battuta all'altra.
- Umore, Offset da 0 a -5 V: dopo le ultime note resta quasi sempre solo l'accordo col basso. A 4 V la melodia diventa fitta e continua.
- Passeggiata, Rate da 34% a 25%: la melodia cammina appena, con molte note ribattute. A 50% ogni nota è un salto a caso, e si capisce a che cosa serve camminare.
- Dado della forma, Channel 1 probability da 85% a 0 mentre una frase si ripete: quella frase torna per sempre, e si sentono solo gli accordi che la cambiano. Riportala a 85% per liberarla.
- Imitazione, Tap 1 delay da 4 a 2: la risposta si accavalla alla domanda, come in un canone stretto. Tap 1 semitone offset da 12 a -12: la campana scende sotto la melodia.
- Giro armonico, CV 2 step 6 e step 8 da -10 V a 0: spariscono i respiri. CV 1 step 7 da 1.5 a 0.5 V: senza dominante il ritorno alla tonica perde la spinta.
- Peso degli ottavi, CV 1 step 2 e step 4 da 1 e 1.5 V a 8 V: gli accenti cadono fuori dal battito e la melodia diventa sincopata.
""".strip().split("\n")

ESEMPIO = {
    "nome": "10 Passeggiata fra gli accordi",
    "misura": (6, 4),
    "oggetti": {
        # riga 4: il tempo, la forma e l'armonia
        "A4": ("ImpromptuModular", "Clocked", {0: 72.0, 1: 2.0, 2: -5.0, 3: 0.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0, 8: 0.5, 9: 0.6, 10: 0.7, 11: 0.5}),
        "B4": ("Fundamental", "SEQ3", {3: 8.0, **{4 + i: v for i, v in enumerate(FUNZIONE)}, **{12 + i: v for i, v in enumerate(RESPIRO)},
                                       **{20 + i: v for i, v in enumerate(ARCO)}, 36: 1.0, 37: 1.0}),
        "C4": ("AudibleInstruments", "Branches", {0: 0.85, 1: 0.6}),
        # Spread 0.06: passi di 0.06 V di deviazione, sette decimi di accordo a ogni mossa
        "D4": ("ImpromptuModular", "Variations", {0: 0.0, 1: 0.06, 2: 0.0}),
        "E4": ("ImpromptuModular", "Chord-Key", {8: 0.0, 9: 0.0}),
        "F4": ("ImpromptuModular", "Chord-Key-Expander", {0: 0.0, 1: 0.0, 2: 0.0, 3: 0.0}),
        # riga 3: la melodia, dal dado alla memoria
        "A3": ("Fundamental", "SEQ3", {3: 8.0, **{4 + i: v for i, v in enumerate(PESO_MELODIA)}, **{12 + i: v for i, v in enumerate(PESO_BASSO)},
                                       **{20 + i: v for i, v in enumerate(ACCENTO)}, 36: 1.0, 37: 1.0}),
        "B3": ("AudibleInstruments", "Branches", {0: 0.0, 1: 0.0}),
        # Offset 0.1 e Scale 0.2: da -0.5 a 1.5 V, due ottave, da Fa#3 a Fa#5; l'arco del giro aggiunge fino a 0.25 V
        "C3": ("Bogaudio", "Bogaudio-Walk", {0: 0.34, 1: 0.1, 2: 0.2}),
        "D3": ("ImpromptuModular", "NoteLoop", {0: 0.0, 1: 8.0, 2: 0.0, 3: 0.0}),
        "E3": ("ImpromptuModular", "NoteEcho", {0: 4.0, 1: 0.0, 2: 0.0, 3: 0.0, 4: 12.0, 8: 0.8, 12: 0.75, 16: 1.0, 17: 0.0, 18: 1.0, 19: 0.0, 20: 0.0, 21: 0.0, 22: 0.0}),
        # fra -5 e 5 V: sommato ai pesi, toglie o aggiunge fino a metà della probabilità
        "F3": ("Bogaudio", "Bogaudio-Walk", {0: 0.15, 1: 0.0, 2: 1.0}),
        # riga 2: la voce della melodia, l'imitazione, il basso, il mixer
        "A2": ("Fundamental", "VCO", {1: 1.0, 2: 0.0, 4: 0.0, 5: 0.35, 6: 0.2, 7: 0.0}),
        # da 350 Hz, con inviluppo (fino a 10 V) e accento (fino a 9 V) a 0.17 ottave per volt: fino a 3300 Hz
        "B2": ("Fundamental", "VCF", {0: taglio(350), 2: 0.15, 3: 0.17, 4: 0.0, 5: 0.0, 6: 0.0}),
        # Release: 120 ms, che l'accento moltiplica per 10 alla (4 * 0.15 * volt / 10): 210 ms con 4 V, 420 ms con 9 V
        "C2": ("Fundamental", "ADSR", {0: tempo(12), 1: tempo(500), 2: 0.55, 3: tempo(120), 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.15}),
        # modello 2, FM a due operatori: Harmonics 0.75 è il gradino 24.0 di lut_fm_frequency_quantizer, rapporto 4 a 1
        "D2": ("AudibleInstruments", "Plaits", {2: 0.0, 3: 0.75, 4: 0.3, 5: 0.5, 6: 0.25, 7: 0.0, 8: 0.0, 9: 0.5, 10: 0.78}),
        # modello 0, coppia d'onde: Harmonics 0.5 le tiene all'unisono
        "E2": ("AudibleInstruments", "Plaits", {2: 0.0, 3: 0.5, 4: 0.3, 5: 0.35, 6: 0.2, 7: 0.0, 8: 0.0, 9: 0.35, 10: 0.82}),
        # canali: 1 tappeto, 2 melodia, 3 basso, 4 imitazione. Picchi stimati dopo i livelli: 1.9, 2.3, 2.1 e 1.8 V; con la
        # legge del pan, tutte insieme, circa 5 V per lato. Col Master a 0 dB la Sala, misurata in Rack con poche note, arrivava
        # a 2.9 V di picco, sotto i 3 V voluti: a +4 dB sono 4.6 V, e con tutte le voci insieme se ne stimano 7
        "F2": ("Bogaudio", "Bogaudio-Mix4", {0: livello(-13), 1: 0.0, 2: 0.0, 3: livello(-8), 4: -0.3, 5: 0.0, 6: livello(-5), 7: 0.0, 8: 0.0,
                                             9: livello(0), 10: 0.45, 11: 0.0, 12: livello(4), 13: 0.0, 14: 0.0}),
        # riga 1: il tappeto, il riverbero, l'uscita
        "A1": ("Fundamental", "VCO", {1: 1.0, 2: 0.0, 4: 0.0, 5: 0.5, 6: 0.0, 7: 0.0}),
        # da 420 Hz, con l'inviluppo a 0.12 ottave per volt fino a 960 Hz, e l'umore più o meno 0.6 ottave
        "B1": ("Fundamental", "VCF", {0: taglio(420), 2: 0.1, 3: 0.12, 4: 0.0, 5: 0.0, 6: 0.0}),
        "C1": ("Fundamental", "ADSR", {0: tempo(220), 1: tempo(1500), 2: 0.7, 3: tempo(1400), 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0}),
        "D1": ("Core", "Notes", {}),
        # Pre-Delay in secondi = 2 alla (9 * valore - 8): 30 ms. Decay = 2 alla (10 * valore - 4): 3.2 s. Mix 25%
        "E1": ("SurgeXTRack", "SurgeXTFXReverb2", {0: 0.33, 1: 0.6, 2: 0.57, 3: 0.9, 4: 0.8, 5: 0.4, 6: 0.3, 7: 0.45, 8: 0.5, 9: 0.25}),
        "F1": ("Core", "AudioInterface2", {0: 0.8}),
    },
    "nomi": {
        "A4": "Orologio", "B4": "Giro armonico", "C4": "Dado della forma", "D4": "Colore dell'accordo", "E4": "Libro degli accordi", "F4": "Intonazione sull'accordo",
        "A3": "Peso degli ottavi", "B3": "Dado delle note", "C3": "Passeggiata", "D3": "Memoria di frase", "E3": "Imitazione", "F3": "Umore",
        "A2": "Onda della melodia", "B2": "Filtro della melodia", "C2": "Inviluppo della melodia", "D2": "Campana che imita", "E2": "Basso", "F2": "Bilancia delle voci",
        "A1": "Onde del tappeto", "B1": "Filtro del tappeto", "C1": "Respiro del tappeto", "D1": "Appunti", "E1": "Sala", "F1": "Uscita",
    },
    "dati": {
        "A4": {**IMPROMPTU, "running": True, "displayDelayNoteMode": True, "bpmDetectionMode": False, "resetOnStartStop": 0, "ppqn": 4, "resetClockOutputsHigh": True,
               "momentaryRunInput": True, "forceCvOnBpmOut": False, "bpmInputScale": 1.0, "bpmInputOffset": 0.0, "clockMaster": False},
        # il Trigger scatta solo alle battute dispari: è lì che il Dado della forma decide se ripetere la frase
        "B4": {"running": True, "gates": [1, 0, 1, 0, 1, 0, 1, 0], "clockPassthrough": False},
        "C4": {"modes": [False, False]},
        # -0.03 e 0.45 V: per 12 fa da -0.36 a 5.4, che arrotondato resta fra 0 e 5, i sei colori
        "D4": {**IMPROMPTU, "cvHold": [0.0] * 16, "lowClamp": -0.03, "highClamp": 0.45, "lowRangeSpread": False, "lowRangeOffset": False},
        "E4": {**IMPROMPTU, "octs": OTTAVE, "keys": TASTI, "mergeOutputs": 2, "keypressEmitGate": 1, "autostepPaste": 0},
        "A3": {"running": True, "gates": [1] * 8, "clockPassthrough": True},
        "B3": {"modes": [False, False]},
        "C3": {"poly_input": 0, "jump_mode": "jump"},
        "D3": {**IMPROMPTU, "cv2NormalledVoltage": 0.0, "clockPeriod": 36750, "ecoMode": 1, "delMult": 3},
        "E3": {**IMPROMPTU, "wetOnly": True, "clockPeriod": 36750, "ecoMode": 1, "delMult": 3},
        "F3": {"poly_input": 0, "jump_mode": "jump"},
        "D2": {"lowCpu": False, "model": 2},
        "E2": {"lowCpu": False, "model": 0},
        "F2": {"linear_cv": True, "dim_decibels": 12.0, "poly_channel_offset": -1},
        "D1": {"text": "Passeggiata fra gli accordi. Un giro di otto battute in Re minore: la funzione è fissa,\n"
                       "il colore di ogni accordo cambia a caso, un poco per volta.\n"
                       "La melodia passeggia e cade sempre sulle note dell'accordo del momento; "
                       "la campana la imita una battuta dopo, il basso tiene la fondamentale.\n"
                       "Prova: Spread in Colore dell'accordo, a zero il giro non cambia più;\n"
                       "Scale in Passeggiata, per una melodia più stretta o più larga;\n"
                       "Offset in Umore, in alto più note, in basso silenzio."},
    },
    "cavi": [
        # tempo e forma
        ("A4", 2, "B4", 1), ("A4", 1, "A3", 1), ("A4", 2, "A3", 2),
        ("B4", 0, "C4", 0), ("A4", 2, "C4", 1),
        # armonia: funzione più colore sommati su Index; l'uscita di Variations rientra nel suo ingresso
        ("C4", 3, "D4", 1), ("D4", 1, "D4", 0), ("B4", 1, "E4", 0), ("D4", 1, "E4", 0),
        # il dado delle note: peso dell'ottavo, respiro della battuta e umore si sommano nella probabilità
        ("A3", 0, "B3", 0), ("A3", 0, "B3", 1), ("A3", 1, "B3", 2), ("B4", 2, "B3", 2), ("F3", 0, "B3", 2), ("A3", 2, "B3", 3),
        # la memoria di frase: passeggiata più arco, gate, accento, battito, giro acceso o spento
        ("C3", 0, "D3", 0), ("B4", 3, "D3", 0), ("B3", 2, "D3", 1), ("A3", 3, "D3", 2), ("A4", 0, "D3", 3), ("C4", 2, "D3", 5),
        # l'imitazione, una battuta dopo
        ("D3", 0, "E3", 0), ("D3", 1, "E3", 1), ("D3", 2, "E3", 2), ("A4", 0, "E3", 3),
        # l'intonazione sull'accordo del momento
        ("D3", 0, "F4", 0), ("E3", 0, "F4", 1),
        # la voce della melodia
        ("F4", 0, "A2", 0), ("F3", 0, "A2", 3), ("A2", 3, "B2", 3), ("D3", 1, "C2", 4), ("D3", 2, "C2", 3), ("C2", 0, "B2", 0), ("D3", 2, "B2", 0),
        # la campana e il basso
        ("F4", 1, "D2", 7), ("E3", 1, "D2", 5), ("E4", 3, "E2", 7), ("B3", 3, "E2", 5),
        # il tappeto
        ("E4", 0, "A1", 0), ("A1", 2, "B1", 3), ("A4", 2, "C1", 4), ("C1", 0, "B1", 0), ("F3", 0, "B1", 0),
        # la bilancia: un ingresso e un CV di livello per voce, il basso si spegne da solo
        ("B1", 0, "F2", 2), ("C1", 0, "F2", 0), ("B2", 0, "F2", 5), ("C2", 0, "F2", 3), ("E2", 0, "F2", 8), ("D2", 0, "F2", 11), ("E3", 2, "F2", 9),
        ("F2", 0, "E1", 0), ("F2", 1, "E1", 1), ("E1", 0, "F1", 0), ("E1", 1, "F1", 1),
    ],
    "ascolta": "E1",
    "prove": [
        ("Colore dell'accordo, uscita CV: la passeggiata armonica", ["D4"], 40,
         "tensione a gradini fra -0.03 e 0.45 V; cambia solo a inizio battuta, ogni 3.33 s, circa 6 volte su 10, di 0.05 V in media"),
        ("Libro degli accordi: uscita CV 4, la fondamentale", ["E4"], 30,
         "gradini ogni 3.33 s fra -2.25 V (La, 55 Hz) e -1.417 V (Sol, 98 Hz); l'uscita CV 1 ha 3 canali fra -0.583 e 0.75 V"),
        ("Passeggiata: uscita Signal", ["C3"], 40, "curva continua fra -0.5 e 1.5 V, senza salti; in un ottavo, 0.417 s, si sposta in media di 0.2 V"),
        ("Dado delle note: uscita 1B melodia e 2B basso", ["B3"], 27, "gate di 10 V lunghi 0.25 s; in otto battute da 3 a 25 della melodia, secondo l'umore, e circa 19 del basso, sempre sul battere"),
        ("Memoria di frase: CV e Gate", ["D3"], 27, "CV ferma fra una nota e l'altra; gate di 10 V; spesso le battute 3 e 4 ripetono identiche le tensioni delle battute 1 e 2"),
        ("Intonazione sull'accordo: uscite CV 1 e CV 2", ["F4"], 30, "solo multipli di 1/12 di volt e solo note dell'accordo del momento; CV 1 fra -0.6 e 1.9 V, CV 2 circa un'ottava sopra"),
        ("Umore: uscita Signal", ["F3"], 60, "deriva lentissima dentro più o meno 5 V, in 13 secondi si sposta in media di circa 1 V"),
        ("Sala e uscita: livello finale", ["E1"], 60, "picco fra 3 e 8 V, mai oltre 10 V"),
    ],
    "note_per_casa": {"F4": 0, "E4": 3},
    # le classi d'altezza delle quattro note di tutti i 24 accordi raggiungibili: Re minore più la sensibile, Do diesis
    "scala": sorted({n % 12 for n in VOCI}),
    "moduli_nuovi": {},
    "guida": GUIDA,
}
