"""Prove del modello della griglia.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import pytest

import griglia as g


def _o(nome, ingressi=2, uscite=1):
    return g.Oggetto("P", nome, nome, ingressi=["i"] * ingressi, uscite=["u"] * uscite)


def test_righe_di_testo_un_calcolo_per_casa(monkeypatch):
    """Rilievo B10: il testo di ogni casa si calcola una volta sola, e le righe sono quelle di prima."""
    griglia = g.Griglia(3, 2)
    attese = [griglia.testo_casa(c, r) for r in (1, 0) for c in range(3)]
    chiamate = []
    vera = g.Griglia.testo_casa

    def contata(self, colonna, riga):
        chiamate.append((colonna, riga))
        return vera(self, colonna, riga)
    monkeypatch.setattr(g.Griglia, "testo_casa", contata)
    righe, inizi = griglia.righe_di_testo()
    assert sorted(chiamate) == sorted((c, r) for c in range(3) for r in range(2))
    assert [pezzo.strip() for riga in righe for pezzo in riga.split("  ") if pezzo.strip()] == attese
    assert inizi[(0, 1)] == (0, 0) and inizi[(1, 0)] == (1, griglia.larghezze()[0] + 2)


def test_coordinate():
    assert [g.nome_colonna(n) for n in (0, 25, 26, 27, 51, 52, 701)] == ["A", "Z", "AA", "AB", "AZ", "BA", "ZZ"]
    assert g.coordinata(5, 11) == "F12"
    assert g.leggi_coordinata("f12") == (5, 11)
    assert g.leggi_coordinata("AA1") == (26, 0)
    for sbagliata in ("", "12", "A", "A0", "Ä1"):
        with pytest.raises(ValueError):
            g.leggi_coordinata(sbagliata)


def test_testo_e_allineamento():
    griglia = g.Griglia()
    assert griglia.testo_casa(0, 0) == "A1 (vuota)"
    vco, lfo = _o("VCO", 8, 2), _o("LFO", 0, 3)
    griglia.metti(1, 1, vco)
    griglia.metti(0, 0, lfo)
    griglia.collega(lfo, 0, vco, 1)
    griglia.collega(lfo, 0, vco, 2)
    assert griglia.testo_casa(1, 1) == "B2 VCO In 2/8 Out 0/2"
    assert griglia.testo_casa(0, 0) == "A1 LFO In 0/0 Out 1/3"
    # Togliendo l'LFO se ne vanno anche i suoi cavi.
    griglia.togli(0, 0)
    righe, inizi = griglia.righe_di_testo()
    assert righe[0] == "A2 (vuota)  B2 VCO In 0/8 Out 0/2  C2 (vuota)"
    assert righe[1] == "A1 (vuota)  B1 (vuota)             C1 (vuota)"
    assert inizi[(2, 0)] == (1, righe[1].index("C1"))
    assert inizi[(2, 1)][1] == inizi[(2, 0)][1]


def test_spinta_e_allargamento():
    griglia = g.Griglia()
    a, b, c = _o("a"), _o("b"), _o("c")
    griglia.metti(0, 0, a)
    griglia.metti(1, 0, b)
    griglia.metti(2, 0, c)
    # a verso destra spinge b e c: non c'è buco fino al bordo, la griglia si allarga.
    colonna, riga, spinti, allargata = griglia.sposta(0, 0, g.DESTRA)
    assert (colonna, riga, allargata) == (1, 0, True)
    assert spinti == [c, b]
    assert griglia.colonne == 4
    assert [griglia.oggetto(x, 0) for x in range(4)] == [None, a, b, c]
    # a verso sinistra trova il buco subito.
    assert griglia.sposta(1, 0, g.SINISTRA)[:3] == (0, 0, [])
    # a verso sinistra dal bordo: la griglia cresce a sinistra e tutto scorre di uno.
    colonna, riga, spinti, allargata = griglia.sposta(0, 0, g.SINISTRA)
    assert (colonna, riga, allargata) == (0, 0, True)
    assert griglia.colonne == 5
    assert griglia.dove(b) == (3, 0)
    # c verso l'alto, poi in basso dal bordo: cresce in basso, e c resta in riga 0.
    griglia.sposta(4, 0, g.SU)
    assert griglia.dove(c) == (4, 1)
    griglia.sposta(0, 0, g.GIU)
    assert griglia.righe == 3
    assert griglia.dove(a) == (0, 0)
    assert griglia.dove(c) == (4, 2)


def test_spinta_si_ferma_al_primo_buco():
    griglia = g.Griglia(5, 1)
    a, b, c = _o("a"), _o("b"), _o("c")
    for x, o in ((0, a), (1, b), (3, c)):
        griglia.metti(x, 0, o)
    griglia.sposta(0, 0, g.DESTRA)
    assert [griglia.oggetto(x, 0) for x in range(5)] == [None, a, b, c, None]
    assert griglia.colonne == 5


def test_solleva_e_posa():
    griglia = g.Griglia()
    a, b = _o("a"), _o("b")
    griglia.metti(0, 0, a)
    griglia.metti(2, 1, b)
    assert griglia.posa((0, 0), 1, 1, g.DESTRA)[:3] == (1, 1, [])
    assert griglia.oggetto(0, 0) is None
    # Posata su b, che va spinto a destra: la griglia si allarga.
    colonna, riga, spinti, allargata = griglia.posa((1, 1), 2, 1, g.DESTRA)
    assert (colonna, riga, spinti, allargata) == (2, 1, [b], True)
    assert griglia.dove(b) == (3, 1)
    # Posata sulla propria casa: resta lì.
    assert griglia.posa((2, 1), 2, 1, g.SU)[:3] == (2, 1, [])


def test_limite(monkeypatch):
    monkeypatch.setattr(g, "MASSIMO_COLONNE", 3)
    griglia = g.Griglia()
    a = _o("a")
    griglia.metti(2, 0, a)
    with pytest.raises(g.FuoriGriglia):
        griglia.sposta(2, 0, g.DESTRA)
    assert griglia.dove(a) == (2, 0)
    with pytest.raises(g.FuoriGriglia):
        griglia.allarga(g.SINISTRA)
    griglia.allarga(g.SU)
    assert griglia.righe == 3


def test_metti_e_togli():
    griglia = g.Griglia()
    a = _o("a")
    griglia.metti(0, 0, a)
    with pytest.raises(ValueError):
        griglia.metti(0, 0, _o("b"))
    with pytest.raises(g.FuoriGriglia):
        griglia.metti(9, 9, _o("c"))
    assert griglia.togli(0, 0) is a
    assert griglia.togli(0, 0) is None
    assert griglia.quanti() == 0


def test_cavi():
    griglia = g.Griglia()
    vco, vco2, uscita = _o("VCO", 2, 2), _o("VCO", 2, 2), _o("Audio", 2, 0)
    for x, o in enumerate((vco, vco2, uscita)):
        griglia.metti(x, 0, o)
    assert vco != vco2
    cavo, altri = griglia.collega(vco, 1, uscita, 0)
    assert altri == []
    assert (cavo.da, cavo.uscita, cavo.a, cavo.ingresso) == (vco, 1, uscita, 0)
    # Un'uscita ne accetta più d'uno e, dalla 2.5.0, anche un ingresso: il vecchio resta.
    griglia.collega(vco, 1, uscita, 1)
    nuovo, altri = griglia.collega(vco2, 0, uscita, 0)
    assert altri == [cavo]
    assert [(c.da, c.ingresso) for c in griglia.cavi_in(uscita)] == [(vco, 0), (vco2, 0), (vco, 1)]
    assert griglia.cavi_nell_ingresso(uscita, 0) == [cavo, nuovo]
    assert griglia.cavo_fra(vco2, 0, uscita, 0) is nuovo and griglia.cavo_fra(vco2, 1, uscita, 0) is None
    assert len(griglia.cavi_out(vco)) == 2
    # La stessa uscita sullo stesso ingresso è già collegata: resta il cavo che c'è, col suo colore.
    assert griglia.collega(vco2, 0, uscita, 0, colore="#3695ef", a_mano=True) == (nuovo, [cavo])
    assert len(griglia.cavi) == 3 and not nuovo.a_mano
    # La casa conta gli ingressi collegati, non i cavi.
    assert griglia.testo_casa(2, 0).endswith("In 2/2 Out 0/0")
    # Spostare non tocca i cavi; togliere un oggetto toglie anche i suoi.
    griglia.sposta(0, 0, g.SU)
    assert len(griglia.cavi) == 3
    assert griglia.scollega(nuovo) is True
    assert griglia.scollega(nuovo) is False
    griglia.togli(*griglia.dove(vco))
    assert griglia.cavi == []
    with pytest.raises(ValueError):
        griglia.collega(vco, 0, uscita, 0)


def test_testo_parlato():
    assert g.testo_parlato("B12 VCO In 2/8 Out 0/2", 3, 12) == "Bravo 12: VCO. In 2/8. Out 0/2"
    assert g.testo_parlato("Collegato. Da A1 LFO, Out Sine. A C2 VCO, In FM.", 3, 2) == "Collegato. Da Alfa 1: LFO, Out Sine. A Charlie 2: VCO, In FM."
    assert g.testo_parlato("AA1 (vuota)", 27, 1) == "Alfa Alfa 1: vuota"
    assert g.testo_parlato("VCO posato in B1", 3, 2) == "VCO posato in Bravo 1"
    assert g.testo_parlato("VCO in B1. Spinto 1 oggetto", 3, 2) == "VCO in Bravo 1. Spinto 1 oggetto"
    # Fuori dalla griglia, attaccate ad altro o in minuscolo restano come sono.
    assert g.testo_parlato("MS20 in D1, #2, b1, XA1", 3, 2) == "MS20 in D1, #2, b1, XA1"
    assert g.testo_parlato("Griglia 3 per 2", 3, 2) == "Griglia 3 per 2"


def _griglia_sparsa():
    """7 per 5, con tre oggetti e due cavi: lfo in B2, vco in D2, uscita in D4."""
    griglia = g.Griglia(7, 5)
    lfo, vco, uscita = _o("LFO"), _o("VCO"), _o("Audio")
    griglia.metti(1, 1, lfo)
    griglia.metti(3, 1, vco)
    griglia.metti(3, 3, uscita)
    griglia.collega(lfo, 0, vco, 1)
    griglia.collega(vco, 0, uscita, 0)
    return griglia, lfo, vco, uscita


def test_nome_dato_con_f2():
    """Dalla 1.19.0: il nome dato con F2 viene prima del nome del modulo, e il gemello lo tiene."""
    griglia = g.Griglia(3, 2)
    vco = _o("VCO")
    griglia.metti(1, 0, vco)
    assert vco.detto == "VCO"
    vco.proprio = "Basso"
    assert vco.detto == "Basso, VCO" and vco.nome == "VCO"
    assert griglia.testo_casa(1, 0) == "B1 Basso, VCO In 0/2 Out 0/1"
    assert g.testo_parlato(griglia.testo_casa(1, 0), 3, 2) == "Bravo 1: Basso, VCO. In 0/2. Out 0/1"
    assert vco.gemello().detto == "Basso, VCO"


def test_stringi_i_bordi():
    griglia, lfo, vco, uscita = _griglia_sparsa()
    cavi = list(griglia.cavi)
    assert griglia.stringi() == ([1, 2, 3], [1, 2, 3])
    assert (griglia.colonne, griglia.righe) == (3, 3)
    # Le file vuote in mezzo restano: fra LFO e VCO c'è ancora una colonna.
    assert griglia.dove(lfo) == (0, 0) and griglia.dove(vco) == (2, 0) and griglia.dove(uscita) == (2, 2)
    assert griglia.cavi == cavi and griglia.cavi_in(vco)[0].da is lfo
    # Già stretta: non cambia niente.
    assert griglia.stringi() == ([0, 1, 2], [0, 1, 2])
    assert griglia.dove(uscita) == (2, 2)


def test_stringi_anche_in_mezzo():
    griglia, lfo, vco, uscita = _griglia_sparsa()
    cavi = list(griglia.cavi)
    assert griglia.stringi(anche_in_mezzo=True) == ([1, 3], [1, 3])
    assert (griglia.colonne, griglia.righe) == (2, 2)
    # Chi stava nella stessa riga o colonna ci resta, nello stesso ordine.
    assert griglia.dove(lfo) == (0, 0) and griglia.dove(vco) == (1, 0) and griglia.dove(uscita) == (1, 1)
    assert griglia.cavi == cavi
    assert griglia.testo_casa(1, 0) == "B1 VCO In 1/2 Out 1/1"
    assert griglia.testo_casa(0, 1) == "A2 (vuota)"


def test_stringi_la_griglia_vuota_e_fila_dopo():
    griglia = g.Griglia(4, 3)
    assert griglia.stringi(anche_in_mezzo=True) == ([0, 1, 2, 3], [0, 1, 2])
    assert (griglia.colonne, griglia.righe) == (4, 3)
    # Una fila rimasta prende il posto nuovo; una tolta va sulla prima rimasta dopo, o sull'ultima.
    assert g.fila_dopo([1, 3], 3) == 1
    assert g.fila_dopo([1, 3], 0) == 0
    assert g.fila_dopo([1, 3], 2) == 1
    assert g.fila_dopo([1, 3], 6) == 1


def test_inserisci_e_spento():
    griglia = g.Griglia(2, 1)
    vco, vcf, lfo = _o("VCO"), _o("VCF"), _o("LFO")
    griglia.metti(0, 0, vco)
    griglia.metti(1, 0, vcf)
    # Come Ctrl+Destra: chi c'è viene spinto, e la griglia si allarga se serve.
    assert griglia.inserisci(1, 0, lfo) == (1, 0, [vcf], True)
    assert griglia.oggetto(1, 0) is lfo and griglia.oggetto(2, 0) is vcf and griglia.colonne == 3
    # Spento: lo dice la casa, cambia l'impronta, e il gemello lo eredita.
    impronta = griglia.impronta()
    lfo.spento = True
    assert griglia.testo_casa(1, 0) == "B1 LFO In 0/2 Out 0/1 spento"
    assert griglia.impronta() != impronta and lfo.gemello().spento
    # Dalla 1.19.0 cambiano l'impronta anche il nome dato con F2, il colore di un cavo e le mappature.
    impronta = griglia.impronta()
    vcf.proprio = "Filtro"
    assert griglia.impronta() != impronta
    cavo, _vecchio = griglia.collega(lfo, 0, vcf, 0)
    impronta = griglia.impronta()
    cavo.colore = "blu" if cavo.colore != "blu" else "rosso"
    assert griglia.impronta() != impronta
    impronta = griglia.impronta()
    griglia.mappe.append(g.Mappa(lfo, 7, vcf, 0))
    assert griglia.impronta() != impronta
    impronta = griglia.impronta()
    griglia.mappe[0] = g.Mappa(lfo, 8, vcf, 0)
    assert griglia.impronta() != impronta
    impronta = griglia.impronta()
    griglia.mappe[0] = g.Mappa(lfo, 8, vcf, 0)
    assert griglia.impronta() == impronta


def test_selezione_e_gruppo():
    griglia = g.Griglia(3, 2)
    lfo, vco, vcf, vca = (g.Oggetto("Fundamental", m, m) for m in ("LFO", "VCO", "VCF", "VCA"))
    for (colonna, riga), oggetto in {(0, 0): lfo, (1, 0): vco, (2, 0): vcf, (1, 1): vca}.items():
        griglia.metti(colonna, riga, oggetto)
    interno, _altri = griglia.collega(vco, 0, vcf, 0)
    griglia.collega(lfo, 0, vco, 1)
    for oggetto in (vca, vcf, vco):
        griglia.seleziona(oggetto)
    # Dalla riga 1 in su, da sinistra; la casa lo dice in fondo.
    assert griglia.selezione() == [vco, vcf, vca]
    assert griglia.testo_casa(1, 0) == "B1 VCO In 1/0 Out 1/0 selezionato" and griglia.testo_casa(0, 0) == "A1 LFO In 0/0 Out 1/0"
    gruppo = griglia.gruppo(griglia.selezione())
    assert [(dc, dr, o.modello) for dc, dr, o in gruppo.oggetti] == [(0, 0, "VCO"), (1, 0, "VCF"), (0, 1, "VCA")]
    assert gruppo.cavi == [(0, 0, 1, 0, interno.colore, False)]
    # Posato su A1, spinge a destra chi c'è, riga per riga, e rifà solo il cavo interno.
    posati, cavi, spinti, allargata = griglia.posa_gruppo(gruppo, 0, 0)
    assert [griglia.oggetto(c, 0).modello for c in range(5)] == ["VCO", "VCF", "LFO", "VCO", "VCF"]
    assert [griglia.oggetto(c, 1).modello for c in range(2)] == ["VCA", "VCA"]
    assert posati == [griglia.oggetto(0, 0), griglia.oggetto(1, 0), griglia.oggetto(0, 1)] and allargata and griglia.colonne == 5
    assert len(spinti) == 3 and {id(o) for o in spinti} == {id(lfo), id(vco), id(vcf)} and len(cavi) == 1 and (cavi[0].da, cavi[0].a, cavi[0].colore) == (posati[0], posati[1], interno.colore)
    # In alto la griglia si allarga quanto serve; le coordinate non cambiano.
    griglia.posa_gruppo(gruppo, 4, 1)
    assert griglia.righe == 3 and griglia.oggetto(4, 2).modello == "VCA" and griglia.oggetto(5, 1).modello == "VCF"
    # Togliere un oggetto lo toglie anche dalla selezione.
    griglia.togli(*griglia.dove(vco))
    assert griglia.selezione() == [vcf, vca]
    # Oltre il limite la griglia resta com'era.
    stretta = g.Griglia(g.MASSIMO_COLONNE, 1)
    with pytest.raises(g.FuoriGriglia):
        stretta.posa_gruppo(gruppo, g.MASSIMO_COLONNE - 1, 0)
    assert stretta.case == {} and (stretta.colonne, stretta.righe) == (g.MASSIMO_COLONNE, 1)


def test_sposta_capo():
    griglia = g.Griglia(3, 1)
    a, b, c = (g.Oggetto("Fundamental", "VCO", "VCO") for _i in range(3))
    for colonna, oggetto in enumerate((a, b, c)):
        griglia.metti(colonna, 0, oggetto)
    primo, _s = griglia.collega(a, 0, c, 0)
    secondo, _s = griglia.collega(b, 0, c, 1)
    terzo, _s = griglia.collega(a, 0, b, 0)
    # Il cavo rifatto sta al posto del vecchio, già col colore della regola: B1 manda due cavi, rossi.
    nuovo, altri = griglia.sposta_capo(primo, b, 0, c, 0)
    assert altri == [] and griglia.cavi == [nuovo, secondo, terzo] and nuovo.colore == "#f3374b"
    # Gli altri cavi dei suoi capi li rifà ricolora: A1 ne manda uno solo, nero.
    assert griglia.ricolora() == [secondo, terzo]
    assert [c.colore for c in griglia.cavi] == ["#f3374b", "#f3374b", "#000000"]
    # Su un ingresso occupato, il cavo di prima resta; due cavi uguali invece no.
    with pytest.raises(ValueError):
        griglia.sposta_capo(nuovo, b, 0, c, 1)
    nuovo, altri = griglia.sposta_capo(nuovo, a, 0, c, 1)
    assert altri == [secondo] and griglia.cavi == [nuovo, secondo, terzo]
    assert griglia.cavi_nell_ingresso(c, 1) == [nuovo, secondo]
    griglia.togli(0, 0)
    with pytest.raises(ValueError):
        griglia.sposta_capo(nuovo, a, 0, c, 1)


def test_il_gemello_non_ha_il_numero():
    """Dalla 2.5.1: numero è l'id da riprendere in Rack; una copia è un altro modulo."""
    vco = _o("VCO", 2, 2)
    vco.id = vco.numero = 40
    assert vco.gemello().numero is None and vco.gemello().id is None


def test_il_foglietto_si_legge_dalla_casa():
    """Dalla 2.13.0, issue 16: la voce dice nota e l'inizio del testo di un Notes; la riga della griglia,
    e quindi il braille, non cambia."""
    griglia = g.Griglia(3, 2)
    vco, nota = _o("VCO", 2, 2), g.Oggetto("Core", "Notes", "Notes")
    griglia.metti(0, 0, vco)
    griglia.metti(2, 1, nota)
    assert griglia.voce_della_casa(0, 0) == (griglia.testo_casa(0, 0), "") and g.testo_del_foglietto(vco) is None
    assert griglia.voce_della_casa(1, 0) == ("B1 (vuota)", "")
    # Mai scritto, o fatto di spazi: nota vuota.
    assert griglia.voce_della_casa(2, 1) == ("C2, nota vuota", "")
    nota.salvato = {"data": {"text": " \n "}}
    assert griglia.voce_della_casa(2, 1) == ("C2, nota vuota", "")
    # Dal preset, poi quello cambiato nel Fronte, che sta fra le opzioni; anche svuotato vale lui.
    nota.salvato = {"data": {"text": "Basso acido,\n  si suona con la tastiera"}}
    assert griglia.voce_della_casa(2, 1) == ("C2, nota:", "Basso acido, si suona con la tastiera")
    nota.opzioni["text"] = "x" * 49 + " fine"
    assert griglia.voce_della_casa(2, 1) == ("C2, nota:", "x" * 49)
    nota.opzioni["text"] = "y" * 80
    assert griglia.voce_della_casa(2, 1)[1] == "y" * 50
    nota.proprio, nota.spento = "Istruzioni", True
    griglia.seleziona(nota)
    assert griglia.voce_della_casa(2, 1)[0] == "C2, Istruzioni, nota, spento, selezionato:"
    assert griglia.testo_casa(2, 1) == "C2 Istruzioni, Notes In 0/0 Out 0/0 spento selezionato"
    assert g.testo_parlato("C2, Istruzioni, nota:", 3, 2) == "Charlie 2, Istruzioni, nota:"
    nota.opzioni["text"] = ""
    assert griglia.voce_della_casa(2, 1) == ("C2, Istruzioni, nota vuota, spento, selezionato", "")
    # Le patch di Rack 0.x tenevano il testo fuori dai dati.
    vecchia = g.Oggetto("Core", "Notes", "Notes", salvato={"text": "Vecchia"})
    assert g.testo_del_foglietto(vecchia) == "Vecchia"


def test_sposta_gruppo():
    """Dalla 2.15.0, issue 18: gli stessi oggetti si spostano con la loro disposizione, anche su case che
    occupavano loro; chi c'è va a destra, e oltre il limite non cambia niente."""
    griglia = g.Griglia(4, 2)
    a, b, altro = _o("VCO", 2, 2), _o("VCF", 2, 2), _o("LFO", 0, 2)
    griglia.metti(0, 0, a)
    griglia.metti(1, 1, b)
    griglia.metti(2, 0, altro)
    cavo, _altri = griglia.collega(altro, 0, a, 0)
    griglia.seleziona(a)
    # Di una casa a destra: b libera la sua, e a prende quella accanto.
    assert griglia.sposta_gruppo([a, b], 1, 0) == ([], False)
    assert (griglia.dove(a), griglia.dove(b), griglia.dove(altro)) == ((1, 0), (2, 1), (2, 0))
    # Sopra l'altro: lui va a destra; in alto e a destra la griglia si allarga.
    assert griglia.sposta_gruppo([a, b], 2, 0) == ([altro], False)
    assert (griglia.dove(a), griglia.dove(b), griglia.dove(altro)) == ((2, 0), (3, 1), (3, 0))
    assert griglia.sposta_gruppo([a, b], 3, 1) == ([], True) and (griglia.colonne, griglia.righe) == (5, 3)
    assert griglia.dove(b) == (4, 2) and griglia.cavi == [cavo] and griglia.selezione() == [a]
    prima, misura = dict(griglia.case), (griglia.colonne, griglia.righe)
    with pytest.raises(g.FuoriGriglia):
        griglia.sposta_gruppo([a, b], g.MASSIMO_COLONNE - 1, 0)
    assert griglia.case == prima and (griglia.colonne, griglia.righe) == misura
