"""Gli espansori: i moduli che ne ampliano un altro, e funzionano solo se lo toccano.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026 con la 2.16.0, per la issue 22 di Gabriele: chi vede si accorge se un espansore
è attaccato guardando i pannelli; qui lo dicono la casa, la voce e il Retro.

In SoundClay due oggetti in case vicine della stessa riga, in Rack, si toccano sempre: quindi per sapere
se un espansore è attaccato basta la griglia, anche con Rack fermo.

Chi è un espansore e di chi lo dicono, nell'ordine:
- NOTI, i moduli controllati nei sorgenti dei plugin, col lato da cui vanno attaccati. Il lato non si
  ricava da nessun testo, e sbagliarlo vorrebbe dire un espansore muto.
- Per gli altri la regola: l'etichetta Expander, o la parola nel nome o nella descrizione, e i nomi dei
  moduli dello stesso plugin che la descrizione cita. Provata sui 40 espansori di questo computer, li
  riconosce tutti e sbaglia il modulo in uno: dove non è sicura, SoundClay non dà giudizi.
"""

import re
from typing import NamedTuple

import griglia as g
from lingua import _, plurale

SINISTRA, DESTRA, DA_TUTTE_E_DUE, NON_SI_SA = -1, 1, 0, None

SAPPHIRE, BOGAUDIO, IMPROMPTU, MINDMELD = "CosineKitty-Sapphire", "Bogaudio", "ImpromptuModular", "MindMeldModular"
SQUINKY = "squinkylabs-plug1"
_CAOTICI = ("Frolic", "Glee", "Lark", "Zoo")
_VETTORI = (*_CAOTICI, "Tin", "Tout", "Elastika", "Nucleus", "Pivot", "Polynucleus", "Rotini", "SplitAddMerge", "Tricorder")


class Espansore(NamedTuple):
    """Di chi è un espansore: i modelli dei suoi moduli, e da che lato gli va attaccato."""

    madri: tuple
    lato: int | None


def _noti():
    noti = {
        ("Befaco", "Mex"): (("Muxlicer",), DESTRA),
        (SAPPHIRE, "Chaops"): (_CAOTICI, SINISTRA),
        (SAPPHIRE, "EchoOut"): (("Echo",), DESTRA),
        (SAPPHIRE, "EchoTap"): (("Echo",), DESTRA),
        (SAPPHIRE, "EmpathFilter"): (("Empath",), DESTRA),
        # Attaccato a Empath, senza un filtro in mezzo, resta muto: provato nel Rack 2.6.6.
        (SAPPHIRE, "EmpathOutput"): (("EmpathFilter",), DESTRA),
        (SAPPHIRE, "Tricorder"): (tuple(m for m in _VETTORI if m != "Tricorder"), DESTRA),
        (SAPPHIRE, "Tout"): (tuple(m for m in _VETTORI if m != "Tout"), DESTRA),
        (SAPPHIRE, "Tin"): (("Tricorder", "Tout"), SINISTRA),
        (IMPROMPTU, "Phrase-Seq-Expander"): (("Phrase-Seq-16", "Phrase-Seq-32"), DESTRA),
        (MINDMELD, "EqExpander"): (("EqMaster",), DA_TUTTE_E_DUE),
        (MINDMELD, "AuxExpander"): (("MixMaster",), DESTRA),
        (MINDMELD, "AuxExpanderJr"): (("MixMasterJr",), DESTRA),
        (SQUINKY, "squinkylabs-mixStereo"): (("squinkylabs-mixm",), SINISTRA),
        (SQUINKY, "squinkylabs-mix4"): (("squinkylabs-mixm",), SINISTRA),
        ("SeasideModular", "ProteusX"): (("Proteus",), DESTRA),
        ("SurgeXTRack", "SurgeXTUnisonHelperCVExpander"): (("SurgeXTUnisonHelper",), DESTRA),
        ("voxglitch", "GrainEngineMK2Expander"): (("GrainEngineMK2",), DESTRA),
        ("voxglitch", "GrooveBoxExpander"): (("groovebox",), SINISTRA),
    }
    for espansore, madre in (("PEQ6XF", "PEQ6"), ("PEQ14XF", "PEQ14"), ("Mix8x", "Mix8"), ("Mix4x", "Mix4"), ("Matrix44Cvm", "Matrix44"),
                             ("Matrix88Cv", "Matrix88"), ("Matrix88M", "Matrix88"), ("AddrSeqX", "AddrSeq"), ("PgmrX", "Pgmr")):
        noti[BOGAUDIO, f"Bogaudio-{espansore}"] = ((f"Bogaudio-{madre}",), DESTRA)
    for madre in ("Chord-Key", "Clocked", "Foundry", "Gate-Seq-64"):
        noti[IMPROMPTU, f"{madre}-Expander"] = ((madre,), DESTRA)
    return {chi: Espansore(*cosa) for chi, cosa in noti.items()}


NOTI = _noti()
# Le file: ogni espansore, oltre che al suo modulo, si può attaccare a questi, che gli passano la parola. Come
# nei sorgenti, conta un anello alla volta: MX88CV va dietro MX88M e MX88M dietro MX88CV, ma non dietro sé stessi.
DIETRO = {
    (BOGAUDIO, "Bogaudio-AddrSeqX"): ("Bogaudio-AddrSeqX",),
    (BOGAUDIO, "Bogaudio-PgmrX"): ("Bogaudio-PgmrX",),
    (BOGAUDIO, "Bogaudio-PEQ14XF"): ("Bogaudio-PEQ14XF",),
    (BOGAUDIO, "Bogaudio-Matrix88Cv"): ("Bogaudio-Matrix88M",),
    (BOGAUDIO, "Bogaudio-Matrix88M"): ("Bogaudio-Matrix88Cv",),
    ("Befaco", "Mex"): ("Mex",),
    (SAPPHIRE, "EchoTap"): ("EchoTap",),
    (SAPPHIRE, "EchoOut"): ("EchoTap",),
    (SAPPHIRE, "EmpathFilter"): ("EmpathFilter",),
    (SQUINKY, "squinkylabs-mixStereo"): ("squinkylabs-mixStereo", "squinkylabs-mix4"),
    (SQUINKY, "squinkylabs-mix4"): ("squinkylabs-mixStereo", "squinkylabs-mix4"),
    ("SurgeXTRack", "SurgeXTUnisonHelperCVExpander"): ("SurgeXTUnisonHelperCVExpander",),
}
# I moduli che da soli non hanno un'uscita audio: suonano dall'ultimo di questi, in fila alla loro destra.
# Nel Rack con la finestra nascono da soli, in un passo del pannello che senza finestra nessuno fa.
USCITE = {(SAPPHIRE, "Echo"): ("EchoOut",), (SAPPHIRE, "Empath"): ("EmpathFilter", "EmpathOutput")}
# Le voci di menu che aggiungono un modulo a Rack di nascosto: la griglia non lo vedrebbe, e salvando si
# perderebbe. SoundClay le toglie: gli espansori si posano dalla libreria.
_PLUGIN_CHE_POSANO = {SAPPHIRE, IMPROMPTU, "Instruo"}
_VOCE_CHE_POSA = re.compile(r"(insert\b.*\bon (the )?(left|right)|add expander\b.*)", re.IGNORECASE)

_MEMORIA = {}


# Chi è un espansore


def _norma(testo):
    return re.sub(r"[\W_]", "", testo.casefold())


def _sembra_un_espansore(descrizione):
    return ("Expander" in (descrizione.get("etichette") or [])
            or re.search(r"\bexpander\b", f"{descrizione.get('nome') or ''} . {descrizione.get('descrizione') or ''}", re.IGNORECASE) is not None)


def _nominati(testo, altri):
    """I modelli il cui nome è un gruppo di parole di fila del testo, i gruppi più lunghi prima."""
    parole = re.findall(r"[\w\-']+", testo)
    nomi = {}
    for modello, descrizione in altri.items():
        nomi.setdefault(_norma(descrizione.get("nome") or modello), []).append(modello)
    usate, trovati = set(), []
    for quante in (4, 3, 2, 1):
        for inizio in range(len(parole) - quante + 1):
            posti = set(range(inizio, inizio + quante))
            if posti & usate:
                continue
            gruppo = _norma("".join(parole[inizio:inizio + quante]))
            forma = next((f for f in (gruppo, gruppo.removesuffix("s")) if len(f) > 2 and f in nomi), None)
            if forma is not None:
                trovati += [m for m in nomi[forma] if m not in trovati]
                usate |= posti
    return trovati


def _madri(modelli, modello):
    """I moduli di un espansore che non è fra i NOTI, dai testi del suo plugin; vuoto se non si capisce."""
    descrizione = modelli[modello]
    altri = {m: d for m, d in modelli.items() if m != modello}
    testo, nome = descrizione.get("descrizione") or "", descrizione.get("nome") or modello
    senza = [re.sub(r"\bexpander\b", "", t, count=1, flags=re.IGNORECASE) for t in (nome, testo)]
    # Quello che segue "for", fino alla prima pausa: "Expander for MIX8, adds EQs and sends".
    dopo = re.search(r"\b(?:for|into|of)\b(.*)", testo, re.IGNORECASE)
    if dopo:
        trovati = _nominati(re.split(r"[,;] (?=adds|which|that|with|provid)|\bthat\b|\bwhich\b", dopo.group(1))[0], altri)
        if len(trovati) > 1:
            return trovati
        if trovati:
            return _meglio_i_moduli(trovati, modelli)
    for pezzo in (senza[0], testo):
        trovati = _nominati(pezzo, altri)
        if trovati:
            return _meglio_i_moduli(trovati, modelli)
    # La stessa descrizione del modulo, con expander in più; poi l'inizio del nome.
    uguale = _norma(senza[1])
    trovati = [m for m, d in altri.items() if uguale and _norma(d.get("descrizione") or "") == uguale]
    if trovati:
        return trovati
    mio = _norma(senza[0])
    lunghi = {m: len(_norma(d.get("nome") or m)) for m, d in altri.items() if mio.startswith(_norma(d.get("nome") or m)) and len(_norma(d.get("nome") or m)) >= 4}
    return [m for m, quanto in lunghi.items() if quanto == max(lunghi.values())]


def _meglio_i_moduli(trovati, modelli):
    """Un altro espansore vale come modulo solo se non c'è di meglio."""
    return [m for m in trovati if not _sembra_un_espansore(modelli[m])] or trovati


def espansore(cache, plugin, modello):
    """L'Espansore di quel modello, o None se non lo è. La cache è quella dei nomi."""
    if (plugin, modello) in NOTI:
        return NOTI[plugin, modello]
    voce = (cache or {}).get("plugin", {}).get(plugin)
    descrizione = (voce or {}).get("modelli", {}).get(modello)
    if descrizione is None:
        return None
    chiave = plugin, voce.get("versione"), modello, descrizione.get("nome"), descrizione.get("descrizione"), tuple(descrizione.get("etichette") or ()), len(voce["modelli"])
    if chiave not in _MEMORIA:
        _MEMORIA[chiave] = Espansore(tuple(_madri(voce["modelli"], modello)), NON_SI_SA) if _sembra_un_espansore(descrizione) else None
    return _MEMORIA[chiave]


def si_mostra(plugin, modello):
    """Un modulo che il suo plugin nasconde, ma che nella libreria di SoundClay ci vuole."""
    return (plugin, modello) in NOTI


# Attaccato o no

ATTACCATO, SOLO, LATO_SBAGLIATO, ACCANTO, INCERTO = "attaccato", "solo", "lato", "accanto", "incerto"


class Legame(NamedTuple):
    """Come sta un espansore: attaccato ad altro, che è il suo modulo, anche in fila dietro altri espansori;
    solo; dal lato sbagliato di altro. Per quelli di cui il lato non si sa: accanto ad altro, che è un suo
    modulo, ma se è la parte giusta non si sa; o incerto, accanto ad altro, che forse non c'entra."""

    stato: str
    altro: object = None


def _vicino(case, casa, passo, plugin):
    accanto = case.get((casa[0] + passo, casa[1]))
    return accanto if accanto is not None and accanto.plugin == plugin else None


def _modulo_della_fila(case, casa, oggetto, chi, verso, cache):
    """Il modulo a cui l'espansore arriva andando verso di lui, un anello alla volta, o None."""
    colonna, riga = casa
    while (accanto := _vicino(case, (colonna, riga), verso, oggetto.plugin)) is not None:
        if accanto.modello in chi.madri:
            return accanto
        if accanto.modello not in DIETRO.get((oggetto.plugin, oggetto.modello), ()):
            return None
        oggetto, colonna = accanto, colonna + verso
        chi = espansore(cache, oggetto.plugin, oggetto.modello)
    return None


def _legame(case, casa, oggetto, chi, cache):
    vicini = [accanto for passo in (-1, 1) if (accanto := _vicino(case, casa, passo, oggetto.plugin)) is not None]
    if chi.lato is NON_SI_SA:
        madre = next((v for v in vicini if v.modello in chi.madri), None)
        if madre is not None:
            return Legame(ACCANTO, madre)
        return Legame(INCERTO, vicini[0]) if vicini else Legame(SOLO)
    for verso in (-chi.lato,) if chi.lato else (-1, 1):
        madre = _modulo_della_fila(case, casa, oggetto, chi, verso, cache)
        if madre is None:
            continue
        # EqMaster legge un EqSpander solo, e se ce n'è uno per parte vale quello di destra.
        doppio = _vicino(case, (casa[0] + 1, casa[1]), 1, oggetto.plugin) if chi.lato == DA_TUTTE_E_DUE and verso == 1 else None
        if doppio is None or doppio.modello != oggetto.modello:
            return Legame(ATTACCATO, madre)
    if chi.lato:
        accanto = _vicino(case, casa, chi.lato, oggetto.plugin)
        if accanto is not None and accanto.modello in chi.madri:
            return Legame(LATO_SBAGLIATO, accanto)
    return Legame(SOLO)


def legami(case, cache):
    """Gli espansori fra le case, {(colonna, riga): oggetto}, e come stanno: {id: (oggetto, casa, Legame)}."""
    trovati = {}
    for casa, oggetto in case.items():
        chi = espansore(cache, oggetto.plugin, oggetto.modello)
        if chi is not None:
            trovati[id(oggetto)] = oggetto, casa, _legame(case, casa, oggetto, chi, cache)
    return trovati


def soli(case, cache):
    """Gli id degli oggetti che in fondo alla casa dicono da solo."""
    return {numero for numero, (_oggetto, _casa, legame) in legami(case, cache).items() if legame.stato in (SOLO, LATO_SBAGLIATO)}


def attaccati_a(case, cache, oggetto):
    """Gli espansori attaccati a quell'oggetto, con la casa, da sinistra."""
    return sorted(((o, casa) for o, casa, legame in legami(case, cache).values() if legame.stato in (ATTACCATO, ACCANTO) and legame.altro is oggetto),
                  key=lambda voce: voce[1])


# A parole


def _nome(cache, plugin, modello):
    return ((cache or {}).get("plugin", {}).get(plugin, {}).get("modelli", {}).get(modello) or {}).get("nome") or modello


def _elenco(nomi):
    return nomi[0] if len(nomi) == 1 else _("{primi} o {ultimo}").format(primi=", ".join(nomi[:-1]), ultimo=nomi[-1])


def _nomi_delle_madri(cache, plugin, chi):
    """I nomi dei suoi moduli, quelli installati: al massimo quattro, perché Tricorder ne ha tredici."""
    nomi = sorted((_nome(cache, plugin, m) for m in chi.madri), key=str.casefold)
    if len(nomi) > 4:
        return _("{nomi} e altri {n} moduli di {plugin}").format(nomi=", ".join(nomi[:3]), n=len(nomi) - 3, plugin=(cache or {}).get("plugin", {}).get(plugin, {}).get("nome") or plugin)
    return _elenco(nomi) if nomi else ""


def testo_del_lato(lato):
    return {SINISTRA: _("va alla sua sinistra"), DESTRA: _("va alla sua destra"), DA_TUTTE_E_DUE: _("va alla sua destra o alla sua sinistra")}.get(lato, "")


def descrivi(cache, plugin, modello):
    """La riga per la libreria dei moduli, o "" se non è un espansore e suona da sé."""
    fuori = USCITE.get((plugin, modello))
    if fuori is not None:
        nomi = _(" ed ").join(_nome(cache, plugin, m) for m in fuori)
        return (_("Da solo non suona: l'audio esce da {nomi}, un espansore che va alla sua destra.") if len(fuori) == 1
                else _("Da solo non suona: l'audio esce passando per {nomi}, espansori che vanno alla sua destra, in quest'ordine.")).format(nomi=nomi)
    chi = espansore(cache, plugin, modello)
    if chi is None:
        return ""
    if not chi.madri:
        return _("È un espansore: di quale modulo, e da che lato va, lo dice il suo manuale, con Ctrl+F1.")
    nomi = _nomi_delle_madri(cache, plugin, chi)
    if chi.lato is NON_SI_SA:
        return _("Espansore di {nomi}. Da che lato va lo dice il suo manuale, con Ctrl+F1.").format(nomi=nomi)
    return _("Espansore di {nomi}, {lato}.").format(nomi=nomi, lato=testo_del_lato(chi.lato))


def testo_del_legame(oggetto, legame, cache, casa=None):
    """Come sta un espansore, per il Retro; casa è quella dell'altro, già scritta."""
    if legame.altro is None:
        return _("Da solo. {dove}").format(dove=descrivi(cache, oggetto.plugin, oggetto.modello))
    dove = _("{nome} in {casa}").format(nome=legame.altro.detto, casa=casa)
    if legame.stato == ATTACCATO:
        return _("Attaccato a {dove}").format(dove=dove)
    if legame.stato == ACCANTO:
        return _("Accanto a {dove}, che è il suo modulo. Se è il lato giusto lo dice il suo manuale, con Ctrl+F1.").format(dove=dove)
    if legame.stato == INCERTO:
        return _("Accanto a {dove}, che non so se è il suo modulo").format(dove=dove)
    return _("Dal lato sbagliato di {dove}. {descrizione}").format(dove=dove, descrizione=descrivi(cache, oggetto.plugin, oggetto.modello))


def _dove_va(oggetto, dove, chi, legame, cache):
    """Per un espansore che non funziona: che cosa gli manca."""
    if legame.stato == LATO_SBAGLIATO:
        lato = _("a sinistra") if chi.lato == SINISTRA else _("a destra")
        return _("{nome}, in {casa}, va {lato} di {altro}: qui non funziona.").format(nome=oggetto.detto, casa=dove, lato=lato, altro=legame.altro.detto)
    return _("{nome}, in {casa}, è da solo. {dove}").format(nome=oggetto.detto, casa=dove, dove=descrivi(cache, oggetto.plugin, oggetto.modello))


def novita(prima, dopo, cache):
    """Le frasi da dire dopo un'azione, dalle case di prima e di dopo: chi si è staccato dal suo modulo, chi
    si è attaccato, e chi è arrivato e non funziona. Vuoto se per gli espansori non è cambiato niente."""
    erano, sono = legami(prima, cache), legami(dopo, cache)
    staccati, frasi = [], []
    for numero, (oggetto, casa, legame) in sorted(sono.items(), key=lambda voce: (voce[1][1][1], voce[1][1][0])):
        nome, dove = oggetto.detto, g.coordinata(*casa)
        vecchio = erano[numero][2] if numero in erano else None
        aveva = vecchio.altro if vecchio is not None and vecchio.stato in (ATTACCATO, ACCANTO) else None
        if legame.stato in (ATTACCATO, ACCANTO):
            if aveva is legame.altro:
                continue
            altro = legame.altro.detto
            if legame.stato == ACCANTO:
                frasi.append(_("{nome}, in {casa}, è accanto a {altro}: se è il lato giusto lo dice il suo manuale, con Ctrl+F1.").format(nome=nome, casa=dove, altro=altro))
            elif aveva is not None:
                frasi.append(_("{nome}, in {casa}, è attaccato a {altro}, e non più a {vecchio}.").format(nome=nome, casa=dove, altro=altro, vecchio=aveva.detto))
            else:
                frasi.append(_("{nome}, in {casa}, è attaccato a {altro}.").format(nome=nome, casa=dove, altro=altro))
        elif aveva is not None:
            staccati.append((nome, dove, aveva.detto))
        elif legame.stato != INCERTO and (vecchio is None or (legame.stato == LATO_SBAGLIATO and vecchio.stato != LATO_SBAGLIATO)):
            frasi.append(_dove_va(oggetto, dove, espansore(cache, oggetto.plugin, oggetto.modello), legame, cache))
    if len(staccati) > 3:
        elenco = ", ".join(_("{nome} in {casa}").format(nome=nome, casa=dove) for nome, dove, _altro in staccati)
        return [plurale(len(staccati), "{n} espansore non è più attaccato", "{n} espansori non sono più attaccati") + f": {elenco}.", *frasi]
    return [*(_("{nome}, in {casa}, non è più attaccato a {altro}.").format(nome=nome, casa=dove, altro=altro) for nome, dove, altro in staccati), *frasi]


# Posare


def posto_accanto(griglia, cache, plugin, modello):
    """Dove posare un espansore di cui si sa il lato: (modulo, casa), accanto a un suo modulo che non ne ha già
    uno uguale, o in fondo alla fila. None se non c'è, o se il lato non si sa."""
    chi, dietro = espansore(cache, plugin, modello), DIETRO.get((plugin, modello), ())
    if chi is None or chi.lato is NON_SI_SA:
        return None
    lato, case = chi.lato or DESTRA, griglia.case
    attaccati = legami(case, cache)
    for casa, madre in sorted(case.items(), key=lambda voce: (voce[0][1], voce[0][0])):
        if madre.plugin != plugin or madre.modello not in chi.madri:
            continue
        # Infilarsi fra il modulo e quello a cui è attaccato lui romperebbe un legame che funziona.
        suo = attaccati.get(id(madre))
        if suo is not None and suo[2].stato == ATTACCATO and lato == SINISTRA:
            continue
        if chi.lato == DA_TUTTE_E_DUE and any(v is not None and v.modello == modello for v in (_vicino(case, casa, passo, plugin) for passo in (-1, 1))):
            continue
        x, riga = casa[0] + lato, casa[1]
        while (accanto := _vicino(case, (x - lato, riga), lato, plugin)) is not None and accanto.modello in dietro:
            x += lato
        if accanto is not None and accanto.modello == modello:
            continue
        if lato == DESTRA or (x >= 0 and case.get((x, riga)) is None):
            return madre, (x, riga)
        # A sinistra, dove c'è già qualcuno o finisce la griglia: prende il posto dell'ultimo della fila, che
        # va a destra con tutti gli altri.
        return madre, (x + 1, riga)
    return None


def compagni_mancanti(case, casa, plugin, modello, cache):
    """Per Echo ed Empath, posati in casa: i modelli che mancano perché suonino, coi passi verso destra a cui
    vanno messi, nell'ordine in cui posarli. Quelli che ci sono già, anche in fila, si tengono."""
    mancano, vecchio, passo = [], 1, 1
    for serve in USCITE.get((plugin, modello), ()):
        prima = {*DIETRO.get((plugin, serve), ()), *espansore(cache, plugin, serve).madri} - {modello}
        while (accanto := _vicino(case, (casa[0] + vecchio - 1, casa[1]), 1, plugin)) is not None and accanto.modello in prima and accanto.modello != serve:
            vecchio, passo = vecchio + 1, passo + 1
        if accanto is not None and accanto.modello == serve:
            vecchio += 1
        else:
            mancano.append((serve, passo))
        passo += 1
    return mancano


def senza_le_voci_che_posano(plugin, voci):
    """Il menu del modulo senza le voci che aggiungono un altro modulo di nascosto alla griglia."""
    if plugin not in _PLUGIN_CHE_POSANO:
        return voci
    return [voce for voce in voci or [] if not (voce.get("tipo") == "voce" and _VOCE_CHE_POSA.fullmatch((voce.get("testo") or "").strip()))]
