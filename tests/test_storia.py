"""Prove della cronologia di annulla e ripeti, senza finestre.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import griglia as g
import storia


class VivoCheAnnota:
    """Rack finto: annota le chiamate, col nome e gli argomenti che contano."""

    def __init__(self):
        self.chiamate = []

    def aggiungi(self, oggetto, griglia):
        self.chiamate.append(("aggiungi", oggetto.nome, griglia.dove(oggetto)))

    def togli(self, oggetto, griglia):
        self.chiamate.append(("togli", oggetto.nome))

    def disponi(self, griglia):
        self.chiamate.append(("disponi",))

    def collega(self, cavo):
        self.chiamate.append(("collega", cavo.da.nome, cavo.a.nome, cavo.colore))

    def scollega(self, cavo):
        self.chiamate.append(("scollega", cavo.da.nome, cavo.a.nome))

    def colora(self, cavo):
        self.chiamate.append(("colora", cavo.colore))

    def param(self, oggetto, indice, richiamo, valore=None):
        self.chiamate.append(("param", oggetto.nome, indice, valore))

    def opzioni(self, oggetto, scelte, richiamo, ricorda=True):
        self.chiamate.append(("opzioni", oggetto.nome, scelte))

    def rimetti_porta(self, oggetto, indice, scelte):
        self.chiamate.append(("porta", oggetto.nome, indice, scelte))

    def spegni(self, oggetto, spento):
        self.chiamate.append(("spegni", oggetto.nome, spento))


def _griglia():
    griglia = g.Griglia(3, 2)
    vco, vcf, audio = (g.Oggetto("Fundamental", modello, modello) for modello in ("VCO", "VCF", "Audio"))
    griglia.metti(0, 0, vco)
    griglia.metti(1, 0, vcf)
    griglia.metti(2, 0, audio)
    return griglia, vco, vcf, audio


def test_registra_annulla_e_ripeti():
    griglia, *_oggetti = _griglia()
    cronologia = storia.Storia(limite=3)
    assert cronologia.annulla(griglia) is None and cronologia.ripeti(griglia) is None
    for numero in range(5):
        cronologia.registra(f"passo {numero}", storia.istantanea(griglia), (0, 0), (1, 0))
    # I passi più vecchi se ne vanno.
    assert [p.nome for p in cronologia.indietro] == ["passo 2", "passo 3", "passo 4"]
    passo = cronologia.annulla(griglia)
    assert passo.nome == "passo 4" and passo.casa == (0, 0)
    # Fra quelli da ripetere va l'istantanea di adesso, con le case scambiate.
    assert cronologia.prossimo(ripeti=True).casa == (1, 0) and cronologia.prossimo(ripeti=True).casa_altro == (0, 0)
    assert cronologia.ripeti(griglia).nome == "passo 4"
    assert cronologia.prossimo().casa == (0, 0)
    # Un'azione nuova manda via quelle da ripetere.
    cronologia.annulla(griglia)
    cronologia.registra("nuovo", storia.istantanea(griglia), (0, 0), (0, 0))
    assert cronologia.avanti == [] and cronologia.prossimo().nome == "nuovo"
    cronologia.svuota()
    assert cronologia.prossimo() is None and cronologia.prossimo(ripeti=True) is None


def test_una_serie_e_un_passo_solo():
    griglia, *_oggetti = _griglia()
    cronologia = storia.Storia()
    primo = storia.istantanea(griglia)
    cronologia.registra("Frequency 1", primo, (0, 0), (0, 0), chiave=("parametro", 1))
    cronologia.registra("Frequency 2", storia.istantanea(griglia), (0, 0), (1, 0), chiave=("parametro", 1))
    # Si tiene l'istantanea di prima della serie, col nome e la casa d'arrivo dell'ultima.
    assert len(cronologia.indietro) == 1
    assert cronologia.prossimo().stato is primo and cronologia.prossimo().nome == "Frequency 2" and cronologia.prossimo().casa_altro == (1, 0)
    # Un'altra chiave, o un'azione senza, interrompe la serie.
    cronologia.registra("Sync", storia.istantanea(griglia), (0, 0), (0, 0), chiave=("parametro", 2))
    cronologia.registra("Frequency 3", storia.istantanea(griglia), (0, 0), (0, 0), chiave=("parametro", 1))
    assert len(cronologia.indietro) == 3
    # Anche chiudere la finestra dell'oggetto, e annullare.
    cronologia.chiudi_serie()
    cronologia.registra("Frequency 4", storia.istantanea(griglia), (0, 0), (0, 0), chiave=("parametro", 1))
    cronologia.annulla(griglia)
    cronologia.registra("Frequency 5", storia.istantanea(griglia), (0, 0), (0, 0), chiave=("parametro", 1))
    assert [p.nome for p in cronologia.indietro] == ["Frequency 2", "Sync", "Frequency 3", "Frequency 5"]


def test_oggetto_tolto_torna_coi_suoi_cavi():
    griglia, vco, vcf, audio = _griglia()
    vco.valori[2] = 0.5
    cavo, _altri = griglia.collega(vco, 0, vcf, 0)
    uscita, _altri = griglia.collega(vcf, 0, audio, 0)
    cavo.id = 11
    prima = storia.istantanea(griglia)
    griglia.togli(0, 0)
    vivo = VivoCheAnnota()
    assert storia.ripristina(griglia, prima, vivo) == 3
    # Lo stesso oggetto, nella stessa casa, col suo stato; Rack lo ricrea, poi rifà il cavo.
    assert griglia.oggetto(0, 0) is vco and vco.valori == {2: 0.5}
    assert griglia.cavi == [cavo, uscita] and cavo.id is None
    assert vivo.chiamate == [("aggiungi", "VCO", (0, 0)), ("collega", "VCO", "VCF", cavo.colore)]
    # Ripetere lo toglie di nuovo: il cavo se ne va col modulo, senza scollegarlo a parte.
    dopo = storia.Istantanea({(1, 0): vcf, (2, 0): audio}, 3, 2, [(uscita, uscita.colore, uscita.a_mano)],
                             {k: v for k, v in prima.stati.items() if v[0] is not vco})
    vivo.chiamate.clear()
    storia.ripristina(griglia, dopo, vivo)
    assert griglia.oggetto(0, 0) is None and griglia.cavi == [uscita]
    assert vivo.chiamate == [("togli", "VCO")]


def test_cavo_aggiunto_e_colore():
    griglia, vco, vcf, audio = _griglia()
    vecchio, _altri = griglia.collega(vco, 0, audio, 0)
    prima = storia.istantanea(griglia)
    nuovo, altri = griglia.collega(vcf, 0, audio, 0)
    assert altri == [vecchio] and griglia.cavi == [vecchio, nuovo]
    vivo = VivoCheAnnota()
    storia.ripristina(griglia, prima, vivo)
    # Dalla 2.5.0 annullare toglie soltanto il cavo aggiunto: l'altro non si è mai mosso.
    assert griglia.cavi == [vecchio]
    assert vivo.chiamate == [("scollega", "VCF", "Audio")]
    # Il colore torna com'era, e in Rack si colora soltanto.
    prima = storia.istantanea(griglia)
    colore = vecchio.colore
    vecchio.colore = "#3695ef"
    vivo.chiamate.clear()
    assert storia.ripristina(griglia, prima, vivo) == 1
    assert vecchio.colore == colore and vivo.chiamate == [("colora", colore)]


def test_spostamento_e_misura():
    griglia, vco, _vcf, _audio = _griglia()
    prima = storia.istantanea(griglia)
    griglia.allarga(g.SU)
    griglia.sposta(0, 0, g.SU)
    vivo = VivoCheAnnota()
    storia.ripristina(griglia, prima, vivo)
    assert (griglia.colonne, griglia.righe) == (3, 2) and griglia.dove(vco) == (0, 0)
    assert vivo.chiamate == [("disponi",)]
    # Niente di diverso: niente a Rack.
    vivo.chiamate.clear()
    assert storia.ripristina(griglia, storia.istantanea(griglia), vivo) == 0
    assert vivo.chiamate == []


def test_valori_scelte_e_porte():
    griglia, vco, _vcf, audio = _griglia()
    vco.valori.update({1: 0.0, 2: 0.5})
    vco.opzioni["oversampling"] = 2
    audio.periferiche[0] = {"driver": 1, "nome_driver": "WASAPI"}
    valori = vco.valori
    prima = storia.istantanea(griglia)
    vco.valori[2] = 0.75
    vco.opzioni["oversampling"] = 8
    audio.periferiche[0] = {"driver": 2, "nome_driver": "ASIO"}
    vivo = VivoCheAnnota()
    assert storia.ripristina(griglia, prima, vivo) == 3
    # Solo quello che è cambiato, negli stessi dizionari.
    assert vco.valori is valori and vco.valori == {1: 0.0, 2: 0.5} and vco.opzioni == {"oversampling": 2}
    assert audio.periferiche == {0: {"driver": 1, "nome_driver": "WASAPI"}}
    assert vivo.chiamate == [("param", "VCO", 2, 0.5), ("opzioni", "VCO", {"oversampling": 2}),
                             ("porta", "Audio", 0, {"driver": 1, "nome_driver": "WASAPI"})]
    # L'istantanea è una copia: cambiare l'oggetto non la tocca.
    vco.opzioni["oversampling"] = 4
    assert prima.stato(vco).opzioni == {"oversampling": 2}
    assert prima.stato(g.Oggetto("Fundamental", "VCO", "VCO")) is None


def test_completa_dal_modulo():
    """Una scelta del menu fa ricordare all'oggetto chiavi e parametri nuovi: lo Stato di prima
    li prende dal modulo com'era."""
    griglia, vco, _vcf, _audio = _griglia()
    prima = storia.istantanea(griglia)
    vco.opzioni["oversampling"] = 8
    vco.valori[3] = 1.0
    modulo = {"data": {"oversampling": 4, "altro": True}, "params": [{"id": 3, "value": 0.25}, {"id": 4, "value": 0.0}]}
    storia.completa_dal_modulo(prima.stato(vco), vco, modulo)
    assert prima.stato(vco).opzioni == {"oversampling": 4} and prima.stato(vco).valori == {3: 0.25}
    storia.completa_dal_modulo(None, vco, modulo)
    storia.completa_dal_modulo(prima.stato(vco), vco, None)
    vivo = VivoCheAnnota()
    storia.ripristina(griglia, prima, vivo)
    assert vco.opzioni == {"oversampling": 4} and vco.valori == {3: 0.25}
    assert vivo.chiamate == [("param", "VCO", 3, 0.25), ("opzioni", "VCO", {"oversampling": 4})]


def test_nome_dato_con_f2_si_annulla():
    """Dalla 1.19.0: il nome sta solo nella griglia, e annullarlo non chiede niente a Rack."""
    griglia, vco, _vcf, _audio = _griglia()
    prima = storia.istantanea(griglia)
    vco.proprio = "Basso"
    vivo = VivoCheAnnota()
    assert storia.ripristina(griglia, prima, vivo) == 1
    assert vco.proprio == "" and vivo.chiamate == []
    assert storia.ripristina(griglia, prima, vivo) == 0


def test_spento_si_annulla():
    griglia, vco, _vcf, _audio = _griglia()
    prima = storia.istantanea(griglia)
    vco.spento = True
    vivo = VivoCheAnnota()
    assert storia.ripristina(griglia, prima, vivo) == 1
    assert not vco.spento and vivo.chiamate == [("spegni", "VCO", False)]
    assert storia.ripristina(griglia, prima, vivo) == 0
