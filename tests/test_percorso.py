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
    """La patch dell'esempio Pronto da suonare, ridotta alle prese che servono."""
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
        "Alfa 1-Bravo 1, cavo rosso: MIDI to CV (Out Pitch) verso VCO (In Pitch).",
        "Alfa 1-Bravo 2, cavo rosso: MIDI to CV (Out Pitch) verso VCO (In Pitch).",
        "Alfa 1-Delta 2, cavo nero: MIDI to CV (Out Gate) verso ADSR (In Gate).",
        "Bravo 1-Charlie 1, cavo nero: VCO (Out Saw) verso Mix (In Ch 1).",
        "Bravo 2-Charlie 1, cavo nero: VCO (Out Saw) verso Mix (In Ch 2).",
        "Charlie 1-Delta 1, cavo nero: Mix (Out Mix) verso VCF (In Audio).",
        "Delta 2-Delta 1, cavo rosso: ADSR (Out Envelope) verso VCF (In Frequency).",
        "Delta 2-Echo 1, cavo rosso: ADSR (Out Envelope) verso VCA (In CV).",
        "Delta 1-Echo 1, cavo nero: VCF (Out Lowpass) verso VCA (In Channel).",
        "Echo 1-Foxtrot 1, cavo nero: VCA (Out Channel) verso Delay (In Audio).",
        "Foxtrot 1-Golf 1, cavo rosso: Delay (Out Mix) verso Audio 2 (In Left).",
        "Foxtrot 1-Golf 1, cavo rosso: Delay (Out Mix) verso Audio 2 (In Right).",
        "Percorso del segnale: 9 oggetti collegati, 12 cavi.",
        "Partenze: Alfa 1 MIDI to CV.",
        "Alfa 1 MIDI to CV, Out Pitch si divide in 2: a Bravo 1 VCO, In Pitch, cavo rosso; a Bravo 2 VCO, In Pitch, cavo rosso.",
        "Alfa 1 MIDI to CV, Out Gate va a Delta 2 ADSR, In Gate, cavo nero.",
        "Bravo 1 VCO, Out Saw va a Charlie 1 Mix, In Ch 1, cavo nero.",
        "Bravo 2 VCO, Out Saw va a Charlie 1 Mix, In Ch 2, cavo nero.",
        "Charlie 1 Mix, Out Mix va a Delta 1 VCF, In Audio, cavo nero.",
        "Delta 2 ADSR, Out Envelope si divide in 2: a Delta 1 VCF, In Frequency, cavo rosso; a Echo 1 VCA, In CV, cavo rosso.",
        "Delta 1 VCF, Out Lowpass va a Echo 1 VCA, In Channel, cavo nero.",
        "Echo 1 VCA, Out Channel va a Foxtrot 1 Delay, In Audio, cavo nero.",
        "Foxtrot 1 Delay, Out Mix va a Golf 1 Audio 2, In Left, cavo rosso, e In Right, cavo rosso.",
        "Arrivi: Golf 1 Audio 2.",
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
        "Alfa 1-Bravo 1, cavo nero: VCO (Out Sine) verso VCF (In Audio).",
        "Bravo 1-Alfa 1, cavo nero: VCF (Out Lowpass) verso VCO (In FM).",
        "Alfa 2-Bravo 2, cavo nero: LFO (Out Tri) verso Eco (In In).",
        "Bravo 2-Bravo 2, cavo nero: Eco (Out Wet) verso Eco (In Feedback).",
        "Percorso del segnale: 4 oggetti collegati, 4 cavi.",
        "I percorsi sono 2, separati fra loro.",
        "Percorso 1: 2 oggetti, 2 cavi.",
        "Nessuna partenza: il percorso è un anello.",
        "Alfa 1 VCO, Out Sine va a Bravo 1 VCF, In Audio, cavo nero.",
        "Bravo 1 VCF, Out Lowpass va a Alfa 1 VCO, In FM, cavo nero, anello di ritorno.",
        "Percorso 2: 2 oggetti, 2 cavi.",
        "Partenze: Alfa 2 LFO.",
        "Alfa 2 LFO, Out Tri va a Bravo 2 Eco, In In, cavo nero.",
        "Bravo 2 Eco, Out Wet va a Bravo 2 Eco, In Feedback, cavo nero, anello di ritorno.",
        "Arrivi: Bravo 2 Eco.",
        "Senza cavi: Delta 2 Noise.",
    ]


def test_senza_cavi():
    griglia = g.Griglia(2, 1)
    griglia.metti(0, 0, _o("VCO", uscite=("Sine",)))
    assert percorso.racconto(griglia, nomi_personali.vuoti()) == [
        "Nessun cavo: il segnale non ha ancora un percorso. I cavi si fanno con Ctrl+Invio e Shift+Invio.",
        "Senza cavi: Alfa 1 VCO."]


def test_dall_uscita_alle_sorgenti():
    """Dalla 1.25.0, issue 10: lo stesso sintetizzatore raccontato a ritroso."""
    righe = percorso.racconto(_sintetizzatore(), nomi_personali.vuoti(), a_ritroso=True)
    assert righe == [
        "Elenco dei cavi: 12.",
        "Foxtrot 1-Golf 1, cavo rosso: Delay (Out Mix) verso Audio 2 (In Left).",
        "Foxtrot 1-Golf 1, cavo rosso: Delay (Out Mix) verso Audio 2 (In Right).",
        "Echo 1-Foxtrot 1, cavo nero: VCA (Out Channel) verso Delay (In Audio).",
        "Delta 2-Echo 1, cavo rosso: ADSR (Out Envelope) verso VCA (In CV).",
        "Delta 1-Echo 1, cavo nero: VCF (Out Lowpass) verso VCA (In Channel).",
        "Delta 2-Delta 1, cavo rosso: ADSR (Out Envelope) verso VCF (In Frequency).",
        "Charlie 1-Delta 1, cavo nero: Mix (Out Mix) verso VCF (In Audio).",
        "Bravo 1-Charlie 1, cavo nero: VCO (Out Saw) verso Mix (In Ch 1).",
        "Bravo 2-Charlie 1, cavo nero: VCO (Out Saw) verso Mix (In Ch 2).",
        "Alfa 1-Bravo 1, cavo rosso: MIDI to CV (Out Pitch) verso VCO (In Pitch).",
        "Alfa 1-Bravo 2, cavo rosso: MIDI to CV (Out Pitch) verso VCO (In Pitch).",
        "Alfa 1-Delta 2, cavo nero: MIDI to CV (Out Gate) verso ADSR (In Gate).",
        "Percorso del segnale, dall'uscita alle sorgenti: 9 oggetti collegati, 12 cavi.",
        "Arrivi: Golf 1 Audio 2.",
        "Golf 1 Audio 2, In Left riceve da Foxtrot 1 Delay, Out Mix, cavo rosso.",
        "Golf 1 Audio 2, In Right riceve da Foxtrot 1 Delay, Out Mix, cavo rosso.",
        "Foxtrot 1 Delay, In Audio riceve da Echo 1 VCA, Out Channel, cavo nero.",
        "Echo 1 VCA, In CV riceve da Delta 2 ADSR, Out Envelope, cavo rosso.",
        "Echo 1 VCA, In Channel riceve da Delta 1 VCF, Out Lowpass, cavo nero.",
        "Delta 1 VCF, In Frequency riceve da Delta 2 ADSR, Out Envelope, cavo rosso.",
        "Delta 1 VCF, In Audio riceve da Charlie 1 Mix, Out Mix, cavo nero.",
        "Charlie 1 Mix, In Ch 1 riceve da Bravo 1 VCO, Out Saw, cavo nero.",
        "Charlie 1 Mix, In Ch 2 riceve da Bravo 2 VCO, Out Saw, cavo nero.",
        "Bravo 1 VCO, In Pitch riceve da Alfa 1 MIDI to CV, Out Pitch, cavo rosso.",
        "Bravo 2 VCO, In Pitch riceve da Alfa 1 MIDI to CV, Out Pitch, cavo rosso.",
        "Delta 2 ADSR, In Gate riceve da Alfa 1 MIDI to CV, Out Gate, cavo nero.",
        "Partenze: Alfa 1 MIDI to CV.",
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
        "Bravo 1-Alfa 1, cavo nero: VCF (Out Lowpass) verso VCO (In FM).",
        "Alfa 1-Bravo 1, cavo nero: VCO (Out Sine) verso VCF (In Audio).",
        "Alfa 2-Bravo 2, cavo nero: LFO (Out Tri) verso Eco (In In).",
        "Bravo 2-Bravo 2, cavo nero: Eco (Out Wet) verso Eco (In Feedback).",
        "Percorso del segnale, dall'uscita alle sorgenti: 4 oggetti collegati, 4 cavi.",
        "I percorsi sono 2, separati fra loro.",
        "Percorso 1: 2 oggetti, 2 cavi.",
        "Nessun arrivo: il percorso è un anello.",
        "Alfa 1 VCO, In FM riceve da Bravo 1 VCF, Out Lowpass, cavo nero.",
        "Bravo 1 VCF, In Audio riceve da Alfa 1 VCO, Out Sine, cavo nero, anello di ritorno.",
        "Percorso 2: 2 oggetti, 2 cavi.",
        "Arrivi: Bravo 2 Eco.",
        "Bravo 2 Eco, In In riceve da Alfa 2 LFO, Out Tri, cavo nero.",
        "Bravo 2 Eco, In Feedback riceve da Bravo 2 Eco, Out Wet, cavo nero, anello di ritorno.",
        "Partenze: Alfa 2 LFO.",
    ]


def test_solo_le_case_in_alfabeto_fonetico():
    """Dalla 3.1.0. Una presa, un modulo o un nome di F2 che somigliano a una casa restano com'erano, e le colonne con due
    lettere le dicono tutte e due."""
    griglia = g.Griglia(28, 2)
    vco, mix = _o("B2", uscite=("A1",)), _o("Mix", ("B2",))
    vco.proprio = "C1"
    griglia.metti(1, 1, vco)
    griglia.metti(26, 0, mix)
    griglia.collega(vco, 0, mix, 0)
    assert percorso.racconto(griglia, nomi_personali.vuoti()) == [
        "Elenco dei cavi: 1.",
        "Bravo 2-Alfa Alfa 1, cavo nero: C1, B2 (Out A1) verso Mix (In B2).",
        "Percorso del segnale: 2 oggetti collegati, 1 cavo.",
        "Partenze: Bravo 2 C1, B2.",
        "Bravo 2 C1, B2, Out A1 va a Alfa Alfa 1 Mix, In B2, cavo nero.",
        "Arrivi: Alfa Alfa 1 Mix."]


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
        "Alfa 1-Charlie 1, cavo rosso: VCO (Out Sine) verso Audio 2 (In Left).",
        "Bravo 1-Charlie 1, cavo rosso: LFO (Out Tri) verso Audio 2 (In Left).",
        "Percorso del segnale, dall'uscita alle sorgenti: 3 oggetti collegati, 2 cavi.",
        "Arrivi: Charlie 1 Audio 2.",
        "Charlie 1 Audio 2, In Left riceve 2 cavi: da Alfa 1 VCO, Out Sine, cavo rosso; da Bravo 1 LFO, Out Tri, cavo rosso.",
        "Partenze: Alfa 1 VCO; Bravo 1 LFO."]
