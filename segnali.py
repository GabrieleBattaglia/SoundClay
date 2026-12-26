"""I segnali che passano nelle prese, detti a parole: "In Gate: acceso, 10 V".

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026 con la 2.19.0, per la issue 19 di Gabriele: F8, nella griglia e nella finestra
dell'oggetto. Il Display del Fronte dice i segnali con le stesse parole.

In Rack il tipo di un segnale non esiste: ci sono soltanto volt. Qui si dice quello che il ponte ha misurato
nell'ultimo mezzo secondo al massimo, e la parola acceso si usa solo per le prese che nel nome hanno gate,
trigger, clock o reset, da 2 V in su, com'è nei moduli di Rack; spento fino a 0.1 V. In mezzo restano i volt.
"""

import re

import nomi_personali
from lingua import _, plurale
from numeri import leggibile

ACCESO = 2.0
SPENTO = 0.1
# Sotto quest'escursione un segnale è fermo.
FERMO = 0.01
# Un clock più veloce di così si dice come un suono, con la sua frequenza: acceso o spento, lì, è il caso.
VELOCE = 20.0
_DA_GATE = re.compile(r"\b(gates?|trig|triggers?|clock|clk|reset|rst)\b", re.IGNORECASE)


def volt(valore):
    return leggibile(f"{valore:.2f}") + " V"


def hertz(frequenza):
    return leggibile(f"{frequenza:.1f}" if frequenza < 1000 else f"{frequenza:.0f}") + " Hz"


def da_gate(nome):
    """Se il nome della presa, in Rack o dato con F2, dice che porta un gate, un trigger, un clock o un reset."""
    return bool(_DA_GATE.search(nome or ""))


def testo_misura(m, gate=False):
    """Un canale misurato: "fissa a 1.25 V", "da -5 a 5 V, 261.6 Hz", "acceso, 10 V". Un canale che manda
    valori che non sono numeri, come un filtro andato in pezzi, arriva dal ponte con le misure a null."""
    if any(m.get(chiave) is None for chiave in ("min", "max", "adesso")):
        return _("segnale non valido")
    adesso, minimo, massimo, frequenza = m["adesso"], m["min"], m["max"], m.get("frequenza")
    fermo = massimo - minimo < FERMO
    if gate and not (frequenza and frequenza >= VELOCE) and (adesso >= ACCESO or abs(adesso) <= SPENTO):
        testo = (_("acceso, {valore}") if adesso >= ACCESO else _("spento, {valore}")).format(valore=volt(adesso))
        # Un trigger dura un millesimo di secondo: adesso è già spento, ma nella finestra c'è stato.
        impulsi = m.get("salite") or 0
        return testo + ", " + plurale(impulsi, "{n} impulso", "{n} impulsi") if impulsi and not fermo else testo
    if fermo:
        return _("fissa a {valore}").format(valore=volt(adesso))
    if frequenza:
        return _("da {minimo} a {massimo}, {hertz}").format(minimo=leggibile(f"{minimo:.2f}"), massimo=volt(massimo), hertz=hertz(frequenza))
    if m.get("due_livelli"):
        return _("a due livelli, {minimo} e {massimo}, ora {valore}").format(minimo=leggibile(f"{minimo:.2f}"), massimo=volt(massimo), valore=volt(adesso))
    return _("ora {valore}, fra {minimo} e {massimo}").format(valore=volt(adesso), minimo=leggibile(f"{minimo:.2f}"), massimo=volt(massimo))


def _capo(presa, nome):
    """"In FM", "Out Sine"; un'uscita misurata col cavo di SoundClay dice che di suoi non ne ha."""
    capo = (_("In {nome}") if presa["tipo"] == "ingresso" else _("Out {nome}")).format(nome=nome)
    return _("{capo}, senza cavo").format(capo=capo) if presa.get("attaccato") else capo


def testo_presa(presa, nome):
    """Una presa in una riga: "In FM: da -2 a 2 V, 5.1 Hz", e per una polifonica i canali e il primo di loro."""
    capo = _capo(presa, nome)
    canali = presa.get("misure") or []
    gate = da_gate(nome) or da_gate(presa.get("nome"))
    if not presa.get("collegato") and not presa.get("attaccato"):
        return _senza_cavo(presa, capo, canali, gate)
    if not canali:
        return _("{capo}: nessun segnale").format(capo=capo)
    quanti = max(presa.get("canali") or 1, len(canali))
    if quanti == 1:
        return f"{capo}: {testo_misura(canali[0], gate)}"
    if gate and all(m.get("adesso") is not None for m in canali):
        accesi = sum(m["adesso"] >= ACCESO for m in canali)
        stato = _("tutti spenti") if not accesi else _("tutti accesi") if accesi == len(canali) else plurale(accesi, "{n} acceso", "{n} accesi")
        impulsi = sum(m.get("salite") or 0 for m in canali)
        return _("{capo}: {n} canali, {stato}").format(capo=capo, n=quanti, stato=stato) + (", " + plurale(impulsi, "{n} impulso", "{n} impulsi") if impulsi else "")
    return _("{capo}: {n} canali, il primo: {misura}").format(capo=capo, n=quanti, misura=testo_misura(canali[0], gate))


def _senza_cavo(presa, capo, canali, gate):
    """Un ingresso senza cavo non porta niente. Un'uscita sì, ma tanti moduli non la calcolano, e Rack le lascia
    l'ultimo valore che aveva: se è ferma lo si dice."""
    if presa["tipo"] == "ingresso" or not canali:
        return _("{capo}: nessun cavo").format(capo=capo)
    m = canali[0]
    if m.get("min") is None or m["max"] - m["min"] >= FERMO:
        return _("{capo}, senza cavo: {misura}").format(capo=capo, misura=testo_misura(m, gate))
    return _("{capo}, senza cavo: ferma a {valore}, può non essere calcolata").format(capo=capo, valore=volt(m["adesso"]))


def testo_canali(presa, nome):
    """Una presa coi canali uno per uno: "Out Pitch, 3 canali. 1: fissa a 0 V. 2: fissa a 0.33 V.". Quelli di seguito
    che dicono la stessa cosa stanno insieme: "Da 1 a 8: fissa a 0 V.". """
    canali = presa.get("misure") or []
    if not (presa.get("collegato") or presa.get("attaccato")) or len(canali) < 2:
        return testo_presa(presa, nome) + "."
    gate = da_gate(nome) or da_gate(presa.get("nome"))
    inizio = _("{capo}, {n} canali").format(capo=_capo(presa, nome), n=max(presa.get("canali") or 1, len(canali)))
    gruppi = []
    for numero, m in enumerate(canali, 1):
        testo = testo_misura(m, gate)
        if gruppi and gruppi[-1][2] == testo:
            gruppi[-1][1] = numero
        else:
            gruppi.append([numero, numero, testo])
    return " ".join([inizio + ".", *((f"{da}" if da == a else _("Da {da} a {a}").format(da=da, a=a)) + f": {testo}." for da, a, testo in gruppi)])


def unisci(prima, dopo):
    """Le prese di due misure di seguito, come una sola più lunga: per un'onda lenta mezzo secondo è poco, e gli estremi
    di uno solo sono un pezzo dell'onda. La frequenza, se una delle due ce l'ha, resta."""
    di_prima, unite = {(p["tipo"], p["indice"]): p.get("misure") or [] for p in prima}, []
    for presa in dopo:
        misure, vecchie = [], di_prima.get((presa["tipo"], presa["indice"]), [])
        # Una lettura può restare senza misure, se intanto il ponte ha ricominciato: valgono quelle di prima.
        for numero, m in enumerate(presa.get("misure") or vecchie):
            v = vecchie[numero] if numero < len(vecchie) else m
            if v.get("min") is None or m.get("min") is None:
                misure.append(m)
                continue
            uguali = abs(v["min"] - m["min"]) < FERMO and abs(v["max"] - m["max"]) < FERMO
            misure.append({**m, "min": min(v["min"], m["min"]), "max": max(v["max"], m["max"]), "frequenza": m.get("frequenza") or v.get("frequenza"),
                           # Il più grande, e non la somma: due letture vicine possono vedere lo stesso impulso.
                           "salite": max(v.get("salite") or 0, m.get("salite") or 0),
                           "due_livelli": bool(m.get("due_livelli") and (uguali or v["min"] == v["max"]))})
        unite.append({**presa, "misure": misure})
    return unite


def con_i_nomi(nomi, oggetto):
    """La funzione nome(tipo, indice, nome di Rack) che dà alle prese dell'oggetto, e dalla 2.24.0 ai parametri, i nomi
    dati con F2."""
    def nome(tipo, indice, nome_rack):
        if tipo == "parametro":
            return nomi_personali.nome_da_mostrare(nomi, oggetto.plugin, oggetto.modello, "parametri", indice, nome_rack)
        return nomi_personali.nome_presa(nomi, oggetto.plugin, oggetto.modello, "ingressi" if tipo == "ingresso" else "uscite", indice, nome_rack)
    return nome


def frasi(prese, nome, canali=False):
    """Quello che dice F8 delle prese, una frase per una; con canali, Shift+F8, un canale per volta."""
    if not prese:
        return _("Nessuna presa collegata") + "."
    if canali:
        return " ".join(testo_canali(p, nome(p["tipo"], p["indice"], p.get("nome", ""))) for p in prese)
    return " ".join(testo_presa(p, nome(p["tipo"], p["indice"], p.get("nome", ""))) + "." for p in prese)
