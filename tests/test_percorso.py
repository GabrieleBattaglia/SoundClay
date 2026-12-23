"""Prove del racconto del percorso del segnale.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import griglia as g
import nomi_personali
import percorso


def _o(nome, ingressi=(), uscite=()):
    return g.Oggetto("Prova", nome, nome, ingressi=[{"indice": i, "nome": n} for i, n in enumerate(ingressi)],
                     uscite=[{"indice": i, "nome": n} for i, n in enumerate(uscite)])


def _sintetizzatore():
    """La patch dell'esempio 08, Pronto da suonare, ridotta alle prese che servono."""
    griglia = g.Griglia(7, 2)
    midi = _o("MIDI to CV", uscite=("Pitch", "Gate"))
    vco1, vco2 = _o("VCO", ("Pitch",), ("Saw",)), _o("VCO", ("Pitch",), ("Saw",))
    mix = _o("Mix", ("Ch 1", "Ch 2"), ("Mix",))
    vcf = _o("VCF", ("Frequency", "Audio"), ("Lowpass",))
    adsr = _o("ADSR", ("Gate",), ("Envelope",))
    vca = _o("VCA", ("CV", "Channel"), ("Channel",))
    delay = _o("Delay", ("Audio",), ("Mix",))
    audio = _o("Audio 2", ("Left", "Right"))
    for casa, oggetto in (((0, 0), midi), ((1, 0), vco1), ((1, 1), vco2), ((2, 0), mix), ((3, 0), vcf), ((3, 1), adsr),
                          ((4, 0), vca), ((5, 0), delay), ((6, 0), audio)):
        griglia.metti(*casa, oggetto)
    for da, uscita, a, ingresso in ((midi, 0, vco1, 0), (midi, 0, vco2, 0), (midi, 1, adsr, 0), (vco1, 0, mix, 0), (vco2, 0, mix, 1),
                                    (mix, 0, vcf, 1), (adsr, 0, vcf, 0), (adsr, 0, vca, 0), (vcf, 0, vca, 1), (vca, 0, delay, 0),
                                    (delay, 0, audio, 0), (delay, 0, audio, 1)):
        griglia.collega(da, uscita, a, ingresso)
    griglia.ricolora()
    return griglia


def test_dalle_partenze_agli_arrivi():
    righe = percorso.racconto(_sintetizzatore(), nomi_personali.vuoti())
    assert righe == [
        "Elenco dei cavi: 12.",
        "A1-B1, cavo rosso: MIDI to CV (Out Pitch) verso VCO (In Pitch).",
        "A1-B2, cavo rosso: MIDI to CV (Out Pitch) verso VCO (In Pitch).",
        "A1-D2, cavo nero: MIDI to CV (Out Gate) verso ADSR (In Gate).",
        "B1-C1, cavo nero: VCO (Out Saw) verso Mix (In Ch 1).",
        "B2-C1, cavo nero: VCO (Out Saw) verso Mix (In Ch 2).",
        "C1-D1, cavo nero: Mix (Out Mix) verso VCF (In Audio).",
        "D2-D1, cavo rosso: ADSR (Out Envelope) verso VCF (In Frequency).",
        "D2-E1, cavo rosso: ADSR (Out Envelope) verso VCA (In CV).",
        "D1-E1, cavo nero: VCF (Out Lowpass) verso VCA (In Channel).",
        "E1-F1, cavo nero: VCA (Out Channel) verso Delay (In Audio).",
        "F1-G1, cavo rosso: Delay (Out Mix) verso Audio 2 (In Left).",
        "F1-G1, cavo rosso: Delay (Out Mix) verso Audio 2 (In Right).",
        "Percorso del segnale: 9 oggetti collegati, 12 cavi.",
        "Partenze: A1 MIDI to CV.",
        "A1 MIDI to CV, Out Pitch si divide in 2: a B1 VCO, In Pitch, cavo rosso; a B2 VCO, In Pitch, cavo rosso.",
        "A1 MIDI to CV, Out Gate va a D2 ADSR, In Gate, cavo nero.",
        "B1 VCO, Out Saw va a C1 Mix, In Ch 1, cavo nero.",
        "B2 VCO, Out Saw va a C1 Mix, In Ch 2, cavo nero.",
        "C1 Mix, Out Mix va a D1 VCF, In Audio, cavo nero.",
        "D2 ADSR, Out Envelope si divide in 2: a D1 VCF, In Frequency, cavo rosso; a E1 VCA, In CV, cavo rosso.",
        "D1 VCF, Out Lowpass va a E1 VCA, In Channel, cavo nero.",
        "E1 VCA, Out Channel va a F1 Delay, In Audio, cavo nero.",
        "F1 Delay, Out Mix va a G1 Audio 2, In Left, cavo rosso, e In Right, cavo rosso.",
        "Arrivi: G1 Audio 2.",
    ]


def test_anello_di_ritorno_e_percorsi_separati():
    griglia = g.Griglia(4, 2)
    vco = _o("VCO", ("FM",), ("Sine",))
    vcf = _o("VCF", ("Audio",), ("Lowpass",))
    lfo, eco, solo = _o("LFO", uscite=("Tri",)), _o("Eco", ("In", "Feedback"), ("Wet",)), _o("Noise", uscite=("White",))
    for casa, oggetto in (((0, 0), vco), ((1, 0), vcf), ((0, 1), lfo), ((1, 1), eco), ((3, 1), solo)):
        griglia.metti(*casa, oggetto)
    griglia.collega(vco, 0, vcf, 0)
    griglia.collega(vcf, 0, vco, 0)
    griglia.collega(lfo, 0, eco, 0)
    griglia.collega(eco, 0, eco, 1)
    righe = percorso.racconto(griglia, nomi_personali.vuoti())
    assert righe == [
        "Elenco dei cavi: 4.",
        "A1-B1, cavo nero: VCO (Out Sine) verso VCF (In Audio).",
        "B1-A1, cavo nero: VCF (Out Lowpass) verso VCO (In FM).",
        "A2-B2, cavo nero: LFO (Out Tri) verso Eco (In In).",
        "B2-B2, cavo nero: Eco (Out Wet) verso Eco (In Feedback).",
        "Percorso del segnale: 4 oggetti collegati, 4 cavi.",
        "I percorsi sono 2, separati fra loro.",
        "Percorso 1: 2 oggetti, 2 cavi.",
        "Nessuna partenza: il percorso è un anello.",
        "A1 VCO, Out Sine va a B1 VCF, In Audio, cavo nero.",
        "B1 VCF, Out Lowpass va a A1 VCO, In FM, cavo nero, anello di ritorno.",
        "Percorso 2: 2 oggetti, 2 cavi.",
        "Partenze: A2 LFO.",
        "A2 LFO, Out Tri va a B2 Eco, In In, cavo nero.",
        "B2 Eco, Out Wet va a B2 Eco, In Feedback, cavo nero, anello di ritorno.",
        "Arrivi: B2 Eco.",
        "Senza cavi: D2 Noise.",
    ]


def test_senza_cavi():
    griglia = g.Griglia(2, 1)
    griglia.metti(0, 0, _o("VCO", uscite=("Sine",)))
    assert percorso.racconto(griglia, nomi_personali.vuoti()) == [
        "Nessun cavo: il segnale non ha ancora un percorso. I cavi si fanno con Ctrl+Invio e Shift+Invio.",
        "Senza cavi: A1 VCO."]


def test_dall_uscita_alle_sorgenti():
    """Dalla 1.25.0, issue 10: lo stesso sintetizzatore raccontato a ritroso."""
    righe = percorso.racconto(_sintetizzatore(), nomi_personali.vuoti(), a_ritroso=True)
    assert righe == [
        "Elenco dei cavi: 12.",
        "F1-G1, cavo rosso: Delay (Out Mix) verso Audio 2 (In Left).",
        "F1-G1, cavo rosso: Delay (Out Mix) verso Audio 2 (In Right).",
        "E1-F1, cavo nero: VCA (Out Channel) verso Delay (In Audio).",
        "D2-E1, cavo rosso: ADSR (Out Envelope) verso VCA (In CV).",
        "D1-E1, cavo nero: VCF (Out Lowpass) verso VCA (In Channel).",
        "D2-D1, cavo rosso: ADSR (Out Envelope) verso VCF (In Frequency).",
        "C1-D1, cavo nero: Mix (Out Mix) verso VCF (In Audio).",
        "B1-C1, cavo nero: VCO (Out Saw) verso Mix (In Ch 1).",
        "B2-C1, cavo nero: VCO (Out Saw) verso Mix (In Ch 2).",
        "A1-B1, cavo rosso: MIDI to CV (Out Pitch) verso VCO (In Pitch).",
        "A1-B2, cavo rosso: MIDI to CV (Out Pitch) verso VCO (In Pitch).",
        "A1-D2, cavo nero: MIDI to CV (Out Gate) verso ADSR (In Gate).",
        "Percorso del segnale, dall'uscita alle sorgenti: 9 oggetti collegati, 12 cavi.",
        "Arrivi: G1 Audio 2.",
        "G1 Audio 2, In Left riceve da F1 Delay, Out Mix, cavo rosso.",
        "G1 Audio 2, In Right riceve da F1 Delay, Out Mix, cavo rosso.",
        "F1 Delay, In Audio riceve da E1 VCA, Out Channel, cavo nero.",
        "E1 VCA, In CV riceve da D2 ADSR, Out Envelope, cavo rosso.",
        "E1 VCA, In Channel riceve da D1 VCF, Out Lowpass, cavo nero.",
        "D1 VCF, In Frequency riceve da D2 ADSR, Out Envelope, cavo rosso.",
        "D1 VCF, In Audio riceve da C1 Mix, Out Mix, cavo nero.",
        "C1 Mix, In Ch 1 riceve da B1 VCO, Out Saw, cavo nero.",
        "C1 Mix, In Ch 2 riceve da B2 VCO, Out Saw, cavo nero.",
        "B1 VCO, In Pitch riceve da A1 MIDI to CV, Out Pitch, cavo rosso.",
        "B2 VCO, In Pitch riceve da A1 MIDI to CV, Out Pitch, cavo rosso.",
        "D2 ADSR, In Gate riceve da A1 MIDI to CV, Out Gate, cavo nero.",
        "Partenze: A1 MIDI to CV.",
    ]


def test_a_ritroso_anelli_e_percorsi_separati():
    griglia = g.Griglia(4, 2)
    vco = _o("VCO", ("FM",), ("Sine",))
    vcf = _o("VCF", ("Audio",), ("Lowpass",))
    lfo, eco = _o("LFO", uscite=("Tri",)), _o("Eco", ("In", "Feedback"), ("Wet",))
    for casa, oggetto in (((0, 0), vco), ((1, 0), vcf), ((0, 1), lfo), ((1, 1), eco)):
        griglia.metti(*casa, oggetto)
    griglia.collega(vco, 0, vcf, 0)
    griglia.collega(vcf, 0, vco, 0)
    griglia.collega(lfo, 0, eco, 0)
    griglia.collega(eco, 0, eco, 1)
    assert percorso.racconto(griglia, nomi_personali.vuoti(), a_ritroso=True) == [
        "Elenco dei cavi: 4.",
        "B1-A1, cavo nero: VCF (Out Lowpass) verso VCO (In FM).",
        "A1-B1, cavo nero: VCO (Out Sine) verso VCF (In Audio).",
        "A2-B2, cavo nero: LFO (Out Tri) verso Eco (In In).",
        "B2-B2, cavo nero: Eco (Out Wet) verso Eco (In Feedback).",
        "Percorso del segnale, dall'uscita alle sorgenti: 4 oggetti collegati, 4 cavi.",
        "I percorsi sono 2, separati fra loro.",
        "Percorso 1: 2 oggetti, 2 cavi.",
        "Nessun arrivo: il percorso è un anello.",
        "A1 VCO, In FM riceve da B1 VCF, Out Lowpass, cavo nero.",
        "B1 VCF, In Audio riceve da A1 VCO, Out Sine, cavo nero, anello di ritorno.",
        "Percorso 2: 2 oggetti, 2 cavi.",
        "Arrivi: B2 Eco.",
        "B2 Eco, In In riceve da A2 LFO, Out Tri, cavo nero.",
        "B2 Eco, In Feedback riceve da B2 Eco, Out Wet, cavo nero, anello di ritorno.",
        "Partenze: A2 LFO.",
    ]


def test_piu_cavi_su_un_ingresso():
    """Dalla 2.5.0 un ingresso somma più cavi: a ritroso la sua riga dice quanti sono e li elenca."""
    griglia = g.Griglia(3, 1)
    vco, lfo, audio = _o("VCO", uscite=("Sine",)), _o("LFO", uscite=("Tri",)), _o("Audio 2", ("Left", "Right"))
    for colonna, oggetto in enumerate((vco, lfo, audio)):
        griglia.metti(colonna, 0, oggetto)
    griglia.collega(vco, 0, audio, 0)
    griglia.collega(lfo, 0, audio, 0)
    griglia.ricolora()
    assert percorso.racconto(griglia, nomi_personali.vuoti(), a_ritroso=True) == [
        "Elenco dei cavi: 2.",
        "A1-C1, cavo rosso: VCO (Out Sine) verso Audio 2 (In Left).",
        "B1-C1, cavo rosso: LFO (Out Tri) verso Audio 2 (In Left).",
        "Percorso del segnale, dall'uscita alle sorgenti: 3 oggetti collegati, 2 cavi.",
        "Arrivi: C1 Audio 2.",
        "C1 Audio 2, In Left riceve 2 cavi: da A1 VCO, Out Sine, cavo rosso; da B1 LFO, Out Tri, cavo rosso.",
        "Partenze: A1 VCO; B1 LFO."]
