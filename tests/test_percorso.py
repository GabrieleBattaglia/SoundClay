"""Prove del racconto del percorso del segnale.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import random
import re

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
        "Charlie 1 Mix riunisce 2 strade: In Ch 1 da Bravo 1 VCO, Out Saw; In Ch 2 da Bravo 2 VCO, Out Saw.",
        "Charlie 1 Mix, Out Mix va a Delta 1 VCF, In Audio, cavo nero.",
        "Delta 2 ADSR, Out Envelope si divide in 2: a Delta 1 VCF, In Frequency, cavo rosso; a Echo 1 VCA, In CV, cavo rosso.",
        "Delta 1 VCF riunisce 2 strade: In Frequency da Delta 2 ADSR, Out Envelope; In Audio da Charlie 1 Mix, Out Mix.",
        "Delta 1 VCF, Out Lowpass va a Echo 1 VCA, In Channel, cavo nero.",
        "Echo 1 VCA riunisce 2 strade: In CV da Delta 2 ADSR, Out Envelope; In Channel da Delta 1 VCF, Out Lowpass.",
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
        "Nessuna partenza: il percorso comincia da un anello fra Alfa 1 VCO e Bravo 1 VCF.",
        "Alfa 1 VCO, Out Sine va a Bravo 1 VCF, In Audio, cavo nero.",
        "Bravo 1 VCF, Out Lowpass va ad Alfa 1 VCO, In FM, cavo nero, anello di ritorno.",
        "Nessun arrivo: il percorso finisce in un anello fra Alfa 1 VCO e Bravo 1 VCF.",
        "Percorso 2: 2 oggetti, 2 cavi.",
        "Partenze: Alfa 2 LFO.",
        "Alfa 2 LFO, Out Tri va a Bravo 2 Eco, In In, cavo nero.",
        "Bravo 2 Eco riunisce 2 strade: In In da Alfa 2 LFO, Out Tri; In Feedback da Bravo 2 Eco, Out Wet, anello di ritorno.",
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
        "Foxtrot 1 Delay, Out Mix va a Golf 1 Audio 2, In Left, cavo rosso, e In Right, cavo rosso.",
        "Foxtrot 1 Delay, In Audio riceve da Echo 1 VCA, Out Channel, cavo nero.",
        "Echo 1 VCA riunisce 2 strade.",
        "Echo 1 VCA, In CV riceve da Delta 2 ADSR, Out Envelope, cavo rosso.",
        "Echo 1 VCA, In Channel riceve da Delta 1 VCF, Out Lowpass, cavo nero.",
        "Delta 1 VCF riunisce 2 strade.",
        "Delta 1 VCF, In Frequency riceve da Delta 2 ADSR, Out Envelope, cavo rosso.",
        "Delta 1 VCF, In Audio riceve da Charlie 1 Mix, Out Mix, cavo nero.",
        "Charlie 1 Mix riunisce 2 strade.",
        "Charlie 1 Mix, In Ch 1 riceve da Bravo 1 VCO, Out Saw, cavo nero.",
        "Charlie 1 Mix, In Ch 2 riceve da Bravo 2 VCO, Out Saw, cavo nero.",
        "Bravo 1 VCO, In Pitch riceve da Alfa 1 MIDI to CV, Out Pitch, cavo rosso.",
        "Bravo 2 VCO, In Pitch riceve da Alfa 1 MIDI to CV, Out Pitch, cavo rosso.",
        "Delta 2 ADSR, Out Envelope si divide in 2: a Delta 1 VCF, In Frequency, cavo rosso; a Echo 1 VCA, In CV, cavo rosso.",
        "Delta 2 ADSR, In Gate riceve da Alfa 1 MIDI to CV, Out Gate, cavo nero.",
        "Alfa 1 MIDI to CV, Out Pitch si divide in 2: a Bravo 1 VCO, In Pitch, cavo rosso; a Bravo 2 VCO, In Pitch, cavo rosso.",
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
        "Alfa 1-Bravo 1, cavo nero: VCO (Out Sine) verso VCF (In Audio).",
        "Bravo 1-Alfa 1, cavo nero: VCF (Out Lowpass) verso VCO (In FM).",
        "Alfa 2-Bravo 2, cavo nero: LFO (Out Tri) verso Eco (In In).",
        "Bravo 2-Bravo 2, cavo nero: Eco (Out Wet) verso Eco (In Feedback).",
        "Percorso del segnale, dall'uscita alle sorgenti: 4 oggetti collegati, 4 cavi.",
        "I percorsi sono 2, separati fra loro.",
        "Percorso 1: 2 oggetti, 2 cavi.",
        "Nessun arrivo: il percorso finisce in un anello fra Alfa 1 VCO e Bravo 1 VCF.",
        "Bravo 1 VCF, In Audio riceve da Alfa 1 VCO, Out Sine, cavo nero.",
        "Alfa 1 VCO, In FM riceve da Bravo 1 VCF, Out Lowpass, cavo nero, anello di ritorno.",
        "Nessuna partenza: il percorso comincia da un anello fra Alfa 1 VCO e Bravo 1 VCF.",
        "Percorso 2: 2 oggetti, 2 cavi.",
        "Arrivi: Bravo 2 Eco.",
        "Bravo 2 Eco riunisce 2 strade.",
        "Bravo 2 Eco, In In riceve da Alfa 2 LFO, Out Tri, cavo nero.",
        "Bravo 2 Eco, In Feedback riceve da Bravo 2 Eco, Out Wet, cavo nero, anello di ritorno.",
        "Partenze: Alfa 2 LFO.",
    ]


def test_un_anello_solo_dove_c_e():
    """Il VCF riceve dall'anello fra VCO e LFO, ma non gli rimanda niente: fino alla 3.0.1, stando prima nella griglia, il
    suo cavo passava per un anello di ritorno."""
    griglia = g.Griglia(3, 1)
    vcf, vco, lfo = _o("VCF", ("Audio",), ("Lowpass",)), _o("VCO", ("FM",), ("Sine",)), _o("LFO", ("FM",), ("Tri",))
    for colonna, oggetto in enumerate((vcf, vco, lfo)):
        griglia.metti(colonna, 0, oggetto)
    for da, a in ((vco, lfo), (lfo, vco), (vco, vcf)):
        griglia.collega(da, 0, a, 0)
    righe = percorso.racconto(griglia, nomi_personali.vuoti())
    assert righe[4:] == [
        "Percorso del segnale: 3 oggetti collegati, 3 cavi.",
        "Nessuna partenza: il percorso comincia da un anello fra Bravo 1 VCO e Charlie 1 LFO.",
        "Bravo 1 VCO, Out Sine si divide in 2: ad Alfa 1 VCF, In Audio, cavo rosso; a Charlie 1 LFO, In FM, cavo nero.",
        "Charlie 1 LFO, Out Tri va a Bravo 1 VCO, In FM, cavo nero, anello di ritorno.",
        "Arrivi: Alfa 1 VCF."]


def test_l_anello_e_lo_stesso_cavo_nei_due_versi():
    """Un Delay che rientra nel VCF: il ritorno è il cavo dal Delay al VCF, da staccare per togliere il feedback. Decidendolo
    da capo, a ritroso era detto anello quello di mandata."""
    griglia = g.Griglia(4, 1)
    vco, vcf = _o("VCO", uscite=("Sine",)), _o("VCF", ("Audio",), ("Lowpass",))
    delay, audio = _o("Delay", ("Audio",), ("Mix",)), _o("Audio 2", ("Left", "Right"))
    for colonna, oggetto in enumerate((vco, vcf, delay, audio)):
        griglia.metti(colonna, 0, oggetto)
    for da, a, ingresso in ((vco, vcf, 0), (vcf, delay, 0), (delay, vcf, 0), (vcf, audio, 0), (delay, audio, 1)):
        griglia.collega(da, 0, a, ingresso)
    avanti, indietro = ([re.sub(r", cavo \w+", "", r) for r in percorso.racconto(griglia, nomi_personali.vuoti(), a_ritroso=v)[8:-1]] for v in (False, True))
    assert avanti == [
        "Alfa 1 VCO, Out Sine va a Bravo 1 VCF, In Audio.",
        "Bravo 1 VCF riunisce 2 strade: In Audio da Alfa 1 VCO, Out Sine; In Audio da Charlie 1 Delay, Out Mix, anello di ritorno.",
        "Bravo 1 VCF, Out Lowpass si divide in 2: a Charlie 1 Delay, In Audio; a Delta 1 Audio 2, In Left.",
        "Charlie 1 Delay, Out Mix si divide in 2: a Bravo 1 VCF, In Audio, anello di ritorno; a Delta 1 Audio 2, In Right.",
        "Delta 1 Audio 2 riunisce 2 strade: In Left da Bravo 1 VCF, Out Lowpass; In Right da Charlie 1 Delay, Out Mix."]
    assert indietro == [
        "Delta 1 Audio 2 riunisce 2 strade.",
        "Delta 1 Audio 2, In Left riceve da Bravo 1 VCF, Out Lowpass.",
        "Delta 1 Audio 2, In Right riceve da Charlie 1 Delay, Out Mix.",
        "Charlie 1 Delay, Out Mix si divide in 2: a Bravo 1 VCF, In Audio, anello di ritorno; a Delta 1 Audio 2, In Right.",
        "Charlie 1 Delay, In Audio riceve da Bravo 1 VCF, Out Lowpass.",
        "Bravo 1 VCF, Out Lowpass si divide in 2: a Charlie 1 Delay, In Audio; a Delta 1 Audio 2, In Left.",
        "Bravo 1 VCF riunisce 2 strade.",
        "Bravo 1 VCF, In Audio riceve 2 cavi: da Alfa 1 VCO, Out Sine; da Charlie 1 Delay, Out Mix, anello di ritorno."]


def test_a_ritroso_si_comincia_dall_uscita():
    """Mandata e ritorno: il Delay torna soltanto nel Mix, e sta prima dell'Audio 2 nella griglia. Si comincia lo stesso
    dall'uscita, e il ritorno è il cavo dal Delay al Mix."""
    griglia = g.Griglia(4, 1)
    vco, mix = _o("VCO", uscite=("Sine",)), _o("Mix", ("Ch 1", "Ch 2"), ("Mix", "Mandata"))
    delay, audio = _o("Delay", ("Audio",), ("Wet",)), _o("Audio 2", ("Left",))
    for colonna, oggetto in enumerate((vco, mix, delay, audio)):
        griglia.metti(colonna, 0, oggetto)
    for da, uscita, a, ingresso in ((vco, 0, mix, 0), (mix, 1, delay, 0), (delay, 0, mix, 1), (mix, 0, audio, 0)):
        griglia.collega(da, uscita, a, ingresso)
    righe = [re.sub(r", cavo \w+", "", r) for r in percorso.racconto(griglia, nomi_personali.vuoti(), a_ritroso=True)]
    assert righe[1].startswith("Bravo 1-Delta 1") and righe[6:] == [
        "Arrivi: Delta 1 Audio 2.",
        "Delta 1 Audio 2, In Left riceve da Bravo 1 Mix, Out Mix.",
        "Charlie 1 Delay, In Audio riceve da Bravo 1 Mix, Out Mandata.",
        "Bravo 1 Mix riunisce 2 strade.",
        "Bravo 1 Mix, In Ch 1 riceve da Alfa 1 VCO, Out Sine.",
        "Bravo 1 Mix, In Ch 2 riceve da Charlie 1 Delay, Out Wet, anello di ritorno.",
        "Partenze: Alfa 1 VCO."]


def test_partenze_e_arrivi_da_un_anello():
    """Un anello che non riceve da fuori è una partenza anche se ce ne sono altre, e lo stesso per gli arrivi. Un cavo verso
    sé stesso non è un percorso che comincia da un anello."""
    griglia = g.Griglia(6, 1)
    a, b, mix, lfo, e, h = (_o(nome, ("In", "Altro"), ("Out",)) for nome in ("A", "B", "Mix", "LFO", "E", "H"))
    for colonna, oggetto in enumerate((a, b, mix, lfo, e, h)):
        griglia.metti(colonna, 0, oggetto)
    for da, verso in ((a, b), (b, a), (b, mix), (lfo, mix), (lfo, e), (e, h), (h, e)):
        griglia.collega(da, 0, verso, 0)
    partenze = ["Partenze: Delta 1 LFO.", "Il percorso comincia anche da un anello fra Alfa 1 A e Bravo 1 B."]
    arrivi = ["Arrivi: Charlie 1 Mix.", "Il percorso finisce anche in un anello fra Echo 1 E e Foxtrot 1 H."]
    avanti, indietro = (percorso.racconto(griglia, nomi_personali.vuoti(), a_ritroso=v) for v in (False, True))
    assert avanti[9:11] == partenze and avanti[-2:] == arrivi and indietro[9:11] == arrivi and indietro[-2:] == partenze
    eco = g.Griglia(1, 1)
    eco.metti(0, 0, a)
    eco.collega(a, 0, a, 0)
    assert percorso.racconto(eco, nomi_personali.vuoti())[2:] == [
        "Percorso del segnale: 1 oggetto collegato, 1 cavo.", "Partenze: Alfa 1 A.", "Alfa 1 A, Out Out va ad Alfa 1 A, In In, cavo nero, anello di ritorno.", "Arrivi: Alfa 1 A."]


def _in_un_anello(archi, da, a):
    """Vero se da a si può tornare a da: la definizione, senza guardare percorso.py."""
    visti, pila = {a}, [a]
    while pila:
        qui = pila.pop()
        for partenza, arrivo in archi:
            if partenza == qui and arrivo not in visti:
                visti.add(arrivo)
                pila.append(arrivo)
    return da in visti


def _patch_a_caso(caso):
    quanti = caso.randint(2, 8)
    griglia = g.Griglia(4, 2)
    oggetti = [_o(f"M{chr(97 + i)}m", (f"i{i}x", f"j{i}x"), (f"u{i}x", f"v{i}x")) for i in range(quanti)]
    for casa, oggetto in zip(caso.sample([(c, r) for c in range(4) for r in range(2)], quanti), oggetti, strict=True):
        griglia.metti(*casa, oggetto)
    for cavo in sorted({(caso.randrange(quanti), caso.randrange(2), caso.randrange(quanti), caso.randrange(2)) for _i in range(2 * quanti)}):
        griglia.collega(oggetti[cavo[0]], cavo[1], oggetti[cavo[2]], cavo[3])
    return griglia


def test_dal_racconto_si_rifa_la_patch():
    """Dalla 3.1.0, chiesto da Gabriele: su patch a caso, con biforcazioni, strade parallele e anelli, i cavi rifatti dal
    testo sono quelli veri nei due versi, ogni divisione e ogni riunione c'è, e gli anelli sono tutti e soli quelli veri."""
    for seme in range(400):
        griglia = _patch_a_caso(random.Random(seme))  # noqa: S311 - patch di prova, sempre le stesse
        veri = sorted((c.da.nome, c.da.uscite[c.uscita]["nome"], c.a.nome, c.a.ingressi[c.ingresso]["nome"]) for c in griglia.cavi)
        archi = {(da, a) for da, _u, a, _i in veri}
        prima = None
        for a_ritroso in (False, True):
            uscite, ingressi, ritorni, riuniti = [], [], set(), {}
            for riga in percorso.racconto(griglia, nomi_personali.vuoti(), a_ritroso=a_ritroso):
                if trovata := USCITA.match(riga):
                    pezzi = [(trovata[1], trovata[2], NOME.search(meta)[0], re.findall(r"In (\w+)", meta), meta) for meta in trovata[4].split("; ")]
                    assert int(trovata[3] or 1) == len(pezzi)
                    uscite += [(da, uscita, a, porta) for da, uscita, a, porte, _meta in pezzi for porta in porte]
                    ritorni |= {(da, a) for da, _u, a, _p, meta in pezzi if "anello" in meta}
                elif trovata := RIUNISCE_BREVE.match(riga):
                    riuniti[trovata[1]] = int(trovata[2])
                elif trovata := RIUNISCE.match(riga):
                    riuniti[trovata[1]] = int(trovata[2])
                    pezzi = [(NOME.search(strada)[0], re.search(r"Out (\w+)", strada)[1], re.findall(r"In (\w+)", strada), strada) for strada in trovata[3].split("; ")]
                    assert int(trovata[2]) == len(pezzi) > 1
                    ingressi += [(da, uscita, trovata[1], porta) for da, uscita, porte, _s in pezzi for porta in porte]
                    ritorni |= {(da, trovata[1]) for da, _u, _p, strada in pezzi if "anello" in strada}
                elif trovata := INGRESSO.match(riga):
                    pezzi = trovata[4].split("; ")
                    assert int(trovata[3] or 1) == len(pezzi)
                    ingressi += [(NOME.search(da)[0], re.search(r"Out (\w+)", da)[1], trovata[1], trovata[2]) for da in pezzi]
                    ritorni |= {(NOME.search(da)[0], trovata[1]) for da in pezzi if "anello" in da}
            divise = [c for c in veri if sum(altro[:2] == c[:2] for altro in veri) > 1]
            strade = {arrivo: len({(da, u) for da, u, a, _i in veri if a == arrivo}) for _da, _u, arrivo, _i in veri}
            riunite = [c for c in veri if strade[c[2]] > 1]
            assert riuniti == {arrivo: n for arrivo, n in strade.items() if n > 1}, seme
            assert sorted(uscite) == (divise if a_ritroso else veri) and sorted(ingressi) == (veri if a_ritroso else riunite), seme
            assert all(_in_un_anello(archi, *cavo) for cavo in ritorni), seme
            assert not any(_in_un_anello(archi - ritorni, *cavo) for cavo in archi - ritorni), seme
            assert prima is None or prima == ritorni, seme
            prima = ritorni


NOME = re.compile(r"M\wm")
USCITA = re.compile(r"\w+ \d (M\wm), Out (\w+) (?:va|si divide in (\d):) (.*)\.$")
RIUNISCE = re.compile(r"\w+ \d (M\wm) riunisce (\d+) strade: (.*)\.$")
RIUNISCE_BREVE = re.compile(r"\w+ \d (M\wm) riunisce (\d+) strade\.$")
INGRESSO = re.compile(r"\w+ \d (M\wm), In (\w+) riceve (?:(\d+) cavi: )?(.*)\.$")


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
        "Bravo 2 C1, B2, Out A1 va ad Alfa Alfa 1 Mix, In B2, cavo nero.",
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
        "Charlie 1 Audio 2 riunisce 2 strade.",
        "Charlie 1 Audio 2, In Left riceve 2 cavi: da Alfa 1 VCO, Out Sine, cavo rosso; da Bravo 1 LFO, Out Tri, cavo rosso.",
        "Partenze: Alfa 1 VCO; Bravo 1 LFO."]
