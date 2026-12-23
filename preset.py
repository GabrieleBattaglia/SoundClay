"""I preset di Gabriele: salvarli, aprirli, rifarne la griglia.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la 0.9.0.

I preset stanno nella cartella My SoundClay Presets dei Documenti. Dalla 2.2.0 ha tre
sottocartelle, che SoundClay crea se mancano: Creati da me, coi preset di Gabriele; Patches
scaricate, per le patch prese da internet; In lavorazione, per il lavoro che lui non ha ancora
salvato, Senza nome e le patch prese da fuori e cambiate. Un preset è un file:
- nome.vcv, la patch standard di Rack 2, senza il ponte: si apre con qualunque Rack.
- nome.json, a richiesta, dal tipo di file di Salva con nome: la stessa patch.json in chiaro,
  rientrata con un tab, con righe di commento che dicono oggetti e cavi, da leggere a occhio o a
  orecchio. Il JSON non prevede commenti: le righe che cominciano con // sono quelle del JSON con
  commenti, JSONC, e SoundClay le salta leggendo. Se c'è già, ogni salvataggio lo aggiorna. Fino
  alla 2.1.0 si scriveva sempre: alla lunga faceva troppi file, e Gabriele il 21 dicembre 2026
  l'ha voluto a richiesta.
La griglia viaggia nella patch, sotto la chiave "soundclay", che Rack ignora: la misura e la
casa di ogni modulo, per id, e dalla 1.19.0 il nome dato con F2. Una patch che non l'ha, come quelle di Rack, si dispone dalle
posizioni: la fila di Rack diventa la riga, l'ordine da sinistra la colonna.
"""

import contextlib
import copy
import itertools
import json
import os
import re

import file_json
import griglia as g
import mappature
import menu_modulo
import patch_vcv
from cache_nomi import cerca_modello
from dal_vivo import disposizione
from lingua import _

CHIAVE = "soundclay"
CARTELLA = "My SoundClay Presets"
# Dalla 2.2.0 le tre sottocartelle della cartella dei preset: nomi di Gabriele, non si traducono.
MIEI = "Creati da me"
SCARICATE = "Patches scaricate"
IN_LAVORAZIONE = "In lavorazione"
SOTTOCARTELLE = (MIEI, SCARICATE, IN_LAVORAZIONE)
ESTENSIONI = (".vcv", ".json")
_VIETATI = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RISERVATI = {"CON", "PRN", "AUX", "NUL"} | {f"COM{n}" for n in range(1, 10)} | {f"LPT{n}" for n in range(1, 10)}


def nome_valido(nome):
    """Il nome pulito, se va bene per un file di Windows; altrimenti None."""
    nome = (nome or "").strip().rstrip(".").strip()
    if not nome or _VIETATI.search(nome) or nome.split(".")[0].upper() in _RISERVATI:
        return None
    return nome


def file_del_preset(cartella, nome):
    """I due file del preset: (nome.vcv, nome.json)."""
    return tuple(os.path.join(cartella, nome + estensione) for estensione in ESTENSIONI)


def esiste(cartella, nome):
    return any(os.path.exists(percorso) for percorso in file_del_preset(cartella, nome))


def prepara(radice):
    """Crea, se mancano, la cartella dei preset e le sue tre sottocartelle."""
    for nome in SOTTOCARTELLE:
        os.makedirs(os.path.join(radice, nome), exist_ok=True)


def dentro(percorso, cartella):
    """Vero se percorso sta nella cartella o in una delle sue sottocartelle."""
    percorso, cartella = (os.path.normcase(os.path.abspath(voce)) for voce in (percorso, cartella))
    try:
        return os.path.commonpath([percorso, cartella]) == cartella
    except ValueError:
        # Su due dischi diversi.
        return False


def togli(cartella, nome):
    """Toglie i file del preset, se ci sono: il lavoro che lascia In lavorazione non ci resta."""
    for percorso in file_del_preset(cartella, nome):
        with contextlib.suppress(OSError):
            os.remove(percorso)


# Comporre la patch da salvare


def nome_libero(cartella, nome):
    """Il primo nome che nella cartella non c'è: nome, poi nome 2, nome 3 e così via."""
    libero, numero = nome, 1
    while esiste(cartella, libero):
        numero += 1
        libero = f"{nome} {numero}"
    return libero


def _modulo_senza_rack(oggetto, numero, posto):
    """Il modulo scritto da SoundClay: lo stato aperto dal preset o dell'ultimo salvataggio con
    Rack, se c'era, coi valori cambiati e con le voci di menu scelte nel Fronte, scritte sopra i
    dati del modulo come fa il collegamento dal vivo."""
    modulo = copy.deepcopy(oggetto.salvato) if oggetto.salvato else {}
    for chiave in ("leftModuleId", "rightModuleId"):
        modulo.pop(chiave, None)
    modulo.update({"id": numero, "plugin": oggetto.plugin, "model": oggetto.modello})
    parametri = {p["id"]: p for p in modulo.get("params", []) if isinstance(p, dict) and isinstance(p.get("id"), int)}
    for indice, valore in oggetto.valori.items():
        parametri[indice] = {"value": valore, "id": indice}
    modulo["params"] = [parametri[indice] for indice in sorted(parametri)]
    if oggetto.opzioni:
        dati = modulo.get("data")
        modulo["data"] = {**(dati if isinstance(dati, dict) else {}), **copy.deepcopy(oggetto.opzioni)}
    # Come Rack, che scrive bypass solo per un modulo spento.
    if oggetto.spento:
        modulo["bypass"] = True
    else:
        modulo.pop("bypass", None)
    modulo["pos"] = list(posto)
    return modulo


def stato_del_modulo(oggetto):
    """Il modulo dell'oggetto come lo scrive la patch, per incollarlo su un altro dello stesso
    tipo: lo stato dell'ultimo salvataggio con Rack, se c'è, coi valori e le voci di menu sopra.
    Senza id, posizione e bypass, e senza le porte audio e MIDI, che restano quelle dell'altro."""
    # Le mappature di un mappatore restano sue: tengono i parametri della griglia.
    modulo = mappature.senza_mappe(oggetto, _modulo_senza_rack(oggetto, 0, (0, 0)))
    for chiave in ("id", "pos", "bypass"):
        modulo.pop(chiave, None)
    dati = modulo.get("data")
    if isinstance(dati, dict):
        modulo["data"] = {chiave: valore for chiave, valore in dati.items() if chiave not in menu_modulo.CHIAVI_DELLE_PORTE}
    return modulo


def componi(foto, patch_rack=None, versione_rack="", versione_app="", vivi=None):
    """La patch del preset, dalla fotografia della griglia e, se c'è, dalla patch esportata da Rack.

    Dalla patch di Rack si prendono i moduli vivi, col loro stato intero, e i cavi; il ponte se
    ne va, e così un modulo o un cavo che la griglia non ha. Un oggetto che in Rack non c'è, per
    esempio di un plugin mancante, o tutti quando Rack è fermo, si scrive dallo stato aperto col
    preset e dai valori cambiati, dalla 2.5.1 col suo numero, l'id che aveva: gli altri moduli
    possono nominarlo. Restituisce (patch, numeri, numeri_cavi): numeri dà l'id nella
    patch di ogni oggetto, numeri_cavi quello di ogni cavo.

    Gli id di Rack sono quelli della fotografia, sotto "id" e "id_cavi", presi dal filo del
    collegamento insieme alla patch: quelli degli oggetti possono cambiare prima che la finestra
    componga il file, per esempio se intanto si carica un altro preset. Senza, valgono quelli
    degli oggetti. Un oggetto che Rack non ha mai visto, senza stato salvato, porta "nuovo" nella
    sua casa: riaprendo nasce come un oggetto appena posato, in ascolto della tastiera virtuale.
    Se vivi è un dizionario, riceve per ogni oggetto il modulo preso da Rack.
    """
    ids, ids_cavi = foto.get("id"), foto.get("id_cavi")

    def id_di(cosa, presi):
        return presi.get(cosa) if presi is not None else cosa.id
    if patch_rack is not None:
        patch = copy.deepcopy(patch_rack)
    else:
        patch = {"version": versione_rack, "modules": [], "cables": []}
    moduli_rack = {m.get("id"): m for m in patch.get("modules", []) if not patch_vcv.e_il_ponte(m)}
    cavi_rack = {c.get("id"): c for c in patch.get("cables", [])}
    posti = {oggetto: (hp, fila) for oggetto, hp, fila in disposizione(foto)}
    voluti = [oggetto.numero for oggetto, _colonna, _riga in foto["case"]]
    prossimo = max([n for n in [*moduli_rack, *cavi_rack, *voluti] if isinstance(n, int)] + [0]) + 1
    presi = set(moduli_rack)
    numeri, moduli, case = {}, [], []
    for oggetto, colonna, riga in foto["case"]:
        casa = {"colonna": colonna, "riga": riga}
        in_rack = id_di(oggetto, ids)
        if in_rack is not None and in_rack in moduli_rack:
            numero = in_rack
            moduli.append(moduli_rack[numero])
            if vivi is not None:
                vivi[oggetto] = moduli_rack[numero]
        else:
            numero = oggetto.numero
            if numero is None or numero in presi:
                numero, prossimo = prossimo, prossimo + 1
            presi.add(numero)
            moduli.append(_modulo_senza_rack(oggetto, numero, posti[oggetto]))
            if not oggetto.salvato:
                casa["nuovo"] = True
        # Dalla 1.19.0 il nome dato con F2, che Rack non conosce.
        if oggetto.proprio:
            casa["nome"] = oggetto.proprio
        numeri[oggetto] = numero
        case.append({"id": numero, **casa})
    numeri_cavi, cavi = {}, []
    # Dalla 1.15.0 le mappature dei mappatori, con gli id del file: quelle di Rack hanno gli id
    # del momento, che riaprendo non valgono più.
    for oggetto, numero in numeri.items():
        if mappature.e_mappatore(oggetto):
            modulo = next(m for m in moduli if m.get("id") == numero)
            dati = modulo.get("data") if isinstance(modulo.get("data"), dict) else {}
            modulo["data"] = {**dati, "maps": mappature.maps_per_rack(foto.get("mappe") or [], oggetto, numeri.get)}
    for cavo in foto["cavi"]:
        if cavo.da not in numeri or cavo.a not in numeri:
            continue
        da, a = numeri[cavo.da], numeri[cavo.a]
        in_rack = id_di(cavo, ids_cavi)
        dal_rack = cavi_rack.get(in_rack) if in_rack is not None else None
        if dal_rack is not None and (dal_rack.get("outputModuleId"), dal_rack.get("outputId"), dal_rack.get("inputModuleId"), dal_rack.get("inputId")) == (da, cavo.uscita, a, cavo.ingresso):
            numero = in_rack
            # Il colore è quello della griglia, che Rack segue: vale anche se Rack non c'è più.
            cavi.append({**dal_rack, "color": cavo.colore})
        else:
            numero, prossimo = prossimo, prossimo + 1
            cavi.append({"id": numero, "outputModuleId": da, "outputId": cavo.uscita, "inputModuleId": a, "inputId": cavo.ingresso, "color": cavo.colore})
        numeri_cavi[cavo] = numero
    patch["modules"], patch["cables"] = moduli, cavi
    # I vicini, per gli espansori, valgono solo se sono nel preset: il ponte, per esempio, no.
    tenuti = {m["id"] for m in moduli}
    for modulo in moduli:
        for chiave in ("leftModuleId", "rightModuleId"):
            if chiave in modulo and modulo[chiave] not in tenuti:
                del modulo[chiave]
    # Il percorso è quello della sessione di SoundClay, in Rack: nel preset non serve.
    patch.pop("path", None)
    if patch.get("masterModuleId") not in {m["id"] for m in moduli}:
        patch.pop("masterModuleId", None)
    patch[CHIAVE] = {"versione": versione_app, "colonne": foto["colonne"], "righe": foto["righe"], "case": case}
    # Dalla 1.23.0 i cavi col colore scelto da Gabriele, per id: riaprendo la regola non li tocca.
    a_mano = [numeri_cavi[cavo] for cavo in foto["cavi"] if cavo.a_mano and cavo in numeri_cavi]
    if a_mano:
        patch[CHIAVE]["cavi_a_mano"] = a_mano
    return patch, numeri, numeri_cavi


# Scrivere


# Un valore semplice, senza oggetti dentro, sta su una riga se non supera questa lunghezza:
# un parametro è {"value": 0.5, "id": 2}, un cavo una riga sola.
RIGA_BREVE = 160
# Quanto si crede largo, al massimo, un modulo che Rack non conosce, in HP.
MASSIMA_LARGHEZZA_IGNOTA = 60


def _commento(testo, rientro):
    return f"{rientro}// " + " ".join(str(testo).split())


def _breve(valore):
    """Il valore su una riga, se è semplice e corto; altrimenti None."""
    if isinstance(valore, dict):
        dentro = valore.values()
    elif isinstance(valore, list):
        dentro = valore
    else:
        return json.dumps(valore, ensure_ascii=False)
    if any(isinstance(v, (dict, list)) for v in dentro):
        return None
    testo = json.dumps(valore, ensure_ascii=False)
    return testo if len(testo) <= RIGA_BREVE else None


def _righe(valore, rientro, commenti=None):
    """Le righe del valore, la prima senza rientro. commenti dà, per una chiave che porta una
    lista, la funzione che fa il commento di ogni elemento: va sulla riga sopra."""
    commenti = commenti or {}
    breve = _breve(valore)
    if breve is not None:
        return [breve]
    interno = rientro + "\t"
    if isinstance(valore, dict):
        righe, voci = ["{"], list(valore.items())
        for numero, (chiave, figlio) in enumerate(voci):
            commenta = commenti.get(chiave)
            if commenta is not None and isinstance(figlio, list) and figlio:
                pezzi = ["["]
                for posto, elemento in enumerate(figlio):
                    testo = commenta(elemento)
                    if testo:
                        pezzi.append(_commento(testo, interno + "\t"))
                    sotto = _righe(elemento, interno + "\t")
                    sotto[0] = interno + "\t" + sotto[0]
                    sotto[-1] += "," if posto < len(figlio) - 1 else ""
                    pezzi.extend(sotto)
                pezzi.append(interno + "]")
            else:
                pezzi = _righe(figlio, interno)
            pezzi[0] = f"{interno}{json.dumps(chiave, ensure_ascii=False)}: {pezzi[0]}"
            pezzi[-1] += "," if numero < len(voci) - 1 else ""
            righe.extend(pezzi)
        righe.append(rientro + "}")
        return righe
    righe = ["["]
    for numero, elemento in enumerate(valore):
        pezzi = _righe(elemento, interno)
        pezzi[0] = interno + pezzi[0]
        pezzi[-1] += "," if numero < len(valore) - 1 else ""
        righe.extend(pezzi)
    righe.append(rientro + "]")
    return righe


def testo_json(patch, intestazione=(), commenti_moduli=None, commenti_cavi=None, nomi_parametri=None):
    """La patch in JSON, rientrata con un tab, con le righe di commento: l'intestazione in cima,
    sopra ogni modulo e ogni cavo il suo commento, per id, e sopra ogni parametro il suo nome.
    nomi_parametri è {id del modulo: {indice: nome}}."""
    commenti_moduli, commenti_cavi, nomi_parametri = commenti_moduli or {}, commenti_cavi or {}, nomi_parametri or {}

    def per_id(commenti):
        return lambda elemento: commenti.get(elemento.get("id")) if isinstance(elemento, dict) else None

    def modulo(elemento):
        return {"params": per_id(nomi_parametri.get(elemento.get("id"), {}))} if isinstance(elemento, dict) else {}

    righe = [_commento(riga, "") for riga in intestazione]
    righe.append("{")
    chiavi = list(patch)
    for posizione, chiave in enumerate(chiavi):
        valore = patch[chiave]
        if chiave in ("modules", "cables") and isinstance(valore, list) and valore:
            commenta = per_id(commenti_moduli if chiave == "modules" else commenti_cavi)
            pezzi = ["["]
            for numero, elemento in enumerate(valore):
                testo = commenta(elemento)
                if testo:
                    pezzi.append(_commento(testo, "\t\t"))
                sotto = _righe(elemento, "\t\t", modulo(elemento) if chiave == "modules" else None)
                sotto[0] = "\t\t" + sotto[0]
                sotto[-1] += "," if numero < len(valore) - 1 else ""
                pezzi.extend(sotto)
            pezzi.append("\t]")
        else:
            pezzi = _righe(valore, "\t")
        pezzi[0] = f"\t{json.dumps(chiave, ensure_ascii=False)}: {pezzi[0]}"
        pezzi[-1] += "," if posizione < len(chiavi) - 1 else ""
        righe.extend(pezzi)
    righe.append("}")
    return "\n".join(righe) + "\n"


def scrivi(cartella, nome, patch, testo, con_json=None, file=None):
    """Scrive il .vcv del preset, dalla 2.6.0 coi file dei moduli, per id; testo è quello del JSON
    commentato. Dalla 2.2.0 il .json si scrive se con_json è vero, o se c'è già e con_json è None:
    così resta allineato al .vcv."""
    os.makedirs(cartella, exist_ok=True)
    vcv, chiaro = file_del_preset(cartella, nome)
    file_json.scrivi_sicuro(vcv, lambda percorso: patch_vcv.scrivi(percorso, patch, file))
    if not (con_json or (con_json is None and os.path.exists(chiaro))):
        return

    def scrivi_testo(percorso):
        with open(percorso, "w", encoding="utf-8", newline="\n") as f:
            f.write(testo)
    file_json.scrivi_sicuro(chiaro, scrivi_testo)


def salva(cartella, nome, foto, patch_rack, cache, nomi, versione_app, descrizione=(), con_json=None):
    """Compone il preset e lo scrive: il .vcv, e il .json se con_json lo chiede o se c'è già, come
    dice scrivi. Il .json porta in cima nome, data e misura
    della griglia, poi le righe di descrizione, se ci sono, come negli esempi; sopra ogni modulo
    la casa, il nome e i cavi, sopra ogni cavo i due capi, sopra ogni parametro il nome, con
    quelli dati da Gabriele con F2. patch_rack è la patch esportata da Rack, o None. Restituisce,
    per ogni oggetto vivo in Rack, il modulo col suo stato intero com'è andato nel file."""
    import datetime

    import cavi as testi_cavi
    import nomi_personali
    from lingua import plurale
    from rack import versione_installata
    versione_rack = versione_installata() if patch_rack is None else ""
    vivi = {}
    patch, numeri, numeri_cavi = componi(foto, patch_rack, versione_rack, versione_app, vivi)
    case = {oggetto: (colonna, riga) for oggetto, colonna, riga in foto["case"]}

    def capo(oggetto, tipo, indice):
        verso = _("In") if tipo == "ingressi" else _("Out")
        return f"{g.coordinata(*case[oggetto])} {oggetto.detto}, {verso} {testi_cavi.nome_porta(nomi, oggetto, tipo, indice)}"
    commenti_moduli, nomi_parametri = {}, {}
    for oggetto, numero in numeri.items():
        entrata = sum(1 for c in foto["cavi"] if c.a is oggetto)
        uscita = sum(1 for c in foto["cavi"] if c.da is oggetto)
        commenti_moduli[numero] = _("{casa}: {nome}, {plugin} {modello}. Cavi: {entrata} in entrata, {uscita} in uscita.").format(
            casa=g.coordinata(*case[oggetto]), nome=oggetto.detto, plugin=oggetto.plugin, modello=oggetto.modello,
            entrata=entrata, uscita=uscita)
        modello = cerca_modello(cache, oggetto.plugin, oggetto.modello) or {}
        nomi_parametri[numero] = {
            p["indice"]: nomi_personali.nome_da_mostrare(nomi, oggetto.plugin, oggetto.modello, "parametri", p["indice"], p.get("nome", ""))
            for p in modello.get("parametri") or [] if isinstance(p, dict) and "indice" in p}
    commenti_cavi = {numero: _("Cavo da {da}, a {a}.").format(da=capo(cavo.da, "uscite", cavo.uscita), a=capo(cavo.a, "ingressi", cavo.ingresso))
                     for cavo, numero in numeri_cavi.items()}
    adesso = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    intestazione = [
        _("SoundClay {versione}, preset {nome}, salvato il {data}.").format(versione=versione_app, nome=nome, data=adesso),
        _("Griglia {colonne} per {righe}, {oggetti}, {cavi}.").format(
            colonne=foto["colonne"], righe=foto["righe"], oggetti=plurale(len(numeri), "{n} oggetto", "{n} oggetti"),
            cavi=plurale(len(numeri_cavi), "{n} cavo", "{n} cavi")),
        *descrizione,
        _("Le righe che cominciano con // sono commenti: sopra ogni modulo e ogni cavo dicono casa, nome e porte."),
        _("La stessa patch, per Rack, sta in {file}.").format(file=nome + ".vcv"),
    ]
    # Dalla 2.6.0 i file dei moduli: quelli che Rack ha adesso, presi insieme alla patch; per un
    # oggetto che in Rack non c'è, quelli con cui si è aperto o salvato.
    di_rack = foto.get("file") or {}
    file = {numero: di_rack.get(oggetto, oggetto.file) for oggetto, numero in numeri.items()}
    scrivi(cartella, nome, patch, testo_json(patch, intestazione, commenti_moduli, commenti_cavi, nomi_parametri), con_json, file)
    return vivi


# Leggere


def leggi(percorso):
    """La patch di un .vcv, o di un .json, anche coi commenti di SoundClay."""
    if percorso.lower().endswith(".json"):
        with open(percorso, encoding="utf-8-sig") as f:
            righe = [riga for riga in f if not riga.lstrip().startswith("//")]
        return json.loads("".join(righe))
    return patch_vcv.leggi(percorso)


def leggi_tutto(percorso):
    """Dalla 2.6.0: la patch e i file dei moduli, per id. Un .json non li ha: si prendono dal .vcv
    che gli sta accanto, se c'è e si legge, o risalvando il .vcv li perderebbe."""
    if not percorso.lower().endswith(".json"):
        return patch_vcv.leggi_tutto(percorso)
    file = {}
    with contextlib.suppress(Exception):
        file = patch_vcv.leggi_tutto(os.path.splitext(percorso)[0] + ".vcv")[1]
    return leggi(percorso), file


class PresetIllegibile(ValueError):
    """Un file che non è un preset leggibile: archivio guasto, JSON rotto o di forma inattesa."""


def apri(percorso, cache):
    """Legge un file e ne rifà la griglia: (griglia, mancanti), come griglia_da_patch. Il file può
    venire da chiunque: qualunque guasto del contenuto diventa PresetIllegibile, così chi apre ha
    una sola eccezione da prendere; gli errori del disco restano OSError."""
    try:
        patch, file = leggi_tutto(percorso)
        if not isinstance(patch, dict):
            raise PresetIllegibile(_("il file non contiene una patch di Rack"))
        return griglia_da_patch(patch, cache, file)
    except (OSError, PresetIllegibile):
        raise
    except Exception as problema:
        raise PresetIllegibile(_("il file è guasto o non è una patch di Rack ({dettaglio})").format(dettaglio=f"{type(problema).__name__}: {problema}")) from problema


def _case_salvate(patch, moduli):
    """Misura e case scritte da SoundClay, se sono buone: (colonne, righe, {id: (colonna, riga)})."""
    dati = patch.get(CHIAVE)
    if not isinstance(dati, dict):
        return None
    try:
        colonne, righe = int(dati["colonne"]), int(dati["righe"])
        case = {voce["id"]: (int(voce["colonna"]), int(voce["riga"])) for voce in dati["case"]}
    except (KeyError, TypeError, ValueError):
        return None
    if not (1 <= colonne <= g.MASSIMO_COLONNE and 1 <= righe <= g.MASSIMO_RIGHE):
        return None
    if any(m.get("id") not in case for m in moduli) or len(set(case.values())) != len(case):
        return None
    if any(not (0 <= c < colonne and 0 <= r < righe) for c, r in case.values()):
        return None
    return colonne, righe, case


def _case_dalle_posizioni(moduli):
    """Le case ricavate dalle posizioni in Rack: la fila più alta è la riga più alta."""
    def posizione(modulo):
        pos = modulo.get("pos") or [0, 0]
        return float(pos[0]), round(float(pos[1]))
    file = sorted({posizione(m)[1] for m in moduli})
    case, larghezza = {}, 0
    for numero, fila in enumerate(file):
        nella_fila = sorted((m for m in moduli if posizione(m)[1] == fila), key=lambda m: posizione(m)[0])
        larghezza = max(larghezza, len(nella_fila))
        for colonna, modulo in enumerate(nella_fila):
            case[modulo.get("id")] = (colonna, len(file) - 1 - numero)
    colonne = max(larghezza, g.COLONNE_INIZIALI)
    righe = max(len(file), g.RIGHE_INIZIALI)
    if colonne > g.MASSIMO_COLONNE or righe > g.MASSIMO_RIGHE:
        raise ValueError(_("la patch è troppo grande per la griglia: {colonne} colonne, {righe} righe").format(colonne=colonne, righe=righe))
    return colonne, righe, case


def _senza_la_scheda_dell_autore(modulo):
    """Dalla 2.6.2, per una patch fatta altrove: toglie a un modulo Audio del Core la scheda di chi l'ha
    fatta, che qui non c'è, o è un'altra cosa, come una ASIO che non manda niente alle cuffie. Con lei
    se ne vanno la frequenza, il blocco e i canali da cui si parte, che in due patch scaricate sono
    numeri senza senso, e Rack li tiene anche cambiando scheda. Un Audio senza scheda, nascendo,
    prende quella ricordata: dal_vivo._prepara_le_porte."""
    dati = modulo.get("data")
    if modulo.get("plugin") == "Core" and str(modulo.get("model")).startswith("AudioInterface") and isinstance(dati, dict):
        dati.pop("audio", None)
    return modulo


def _larghezze_dai_posti(moduli):
    """Quanto può essere largo ogni modulo che ne ha un altro alla sua destra: la distanza fra i due."""
    larghezze, file = {}, {}
    for modulo in moduli:
        pos = modulo.get("pos")
        if isinstance(pos, list) and len(pos) == 2 and all(isinstance(n, (int, float)) for n in pos):
            file.setdefault(pos[1], []).append((pos[0], modulo.get("id")))
    for fila in file.values():
        fila.sort(key=lambda posto: posto[0])
        for (hp, numero), (dopo, _altro) in itertools.pairwise(fila):
            larghezze[numero] = min(MASSIMA_LARGHEZZA_IGNOTA, max(1, round(dopo - hp)))
    return larghezze


def griglia_da_patch(patch, cache, file=None):
    """La griglia di una patch: restituisce (griglia, mancanti), dove mancanti sono i nomi dei
    moduli che la cache non conosce, cioè di plugin non installati. Gli oggetti tengono in
    salvato il modulo della patch, da cui Rack li ricrea col loro stato, e dalla 2.6.0 i loro file,
    presi da file, per id."""
    moduli = [m for m in patch.get("modules", []) if isinstance(m, dict) and not patch_vcv.e_il_ponte(m)]
    ids = [m.get("id") for m in moduli]
    if len(set(ids)) != len(ids):
        raise ValueError(_("nella patch ci sono moduli con lo stesso id"))
    salvate = _case_salvate(patch, moduli)
    colonne, righe, case = salvate or _case_dalle_posizioni(moduli)
    # Gli oggetti che Rack non aveva mai visto al salvataggio: rinascono come appena posati.
    nuovi = {voce["id"] for voce in patch[CHIAVE]["case"] if voce.get("nuovo")} if salvate else set()
    # Dalla 1.19.0 i nomi dati con F2.
    propri = {voce["id"]: " ".join(voce["nome"].split()) for voce in patch[CHIAVE]["case"]
              if isinstance(voce.get("nome"), str)} if salvate else {}
    # Dalla 1.23.0 i cavi col colore scelto a mano; gli altri, e tutti quelli delle patch di Rack e
    # dei preset di prima, prendono il colore della regola.
    a_mano = patch[CHIAVE].get("cavi_a_mano") if salvate else None
    a_mano = {n for n in a_mano if isinstance(n, int)} if isinstance(a_mano, list) else set()
    nuova = g.Griglia(colonne, righe)
    oggetti, mancanti = {}, []
    larghezze = _larghezze_dai_posti(moduli)
    # Le patch che SoundClay ha scritto portano la sua chiave, e tengono la scheda scelta dall'utente.
    fatta_altrove = CHIAVE not in patch
    for modulo in moduli:
        plugin, modello = str(modulo.get("plugin", "")), str(modulo.get("model", ""))
        descrizione = cerca_modello(cache, plugin, modello)
        modello_ignoto = descrizione is None
        if modello_ignoto:
            mancanti.append(f"{plugin} {modello}")
            descrizione = {}
        if modulo.get("id") in nuovi:
            valori = {p["id"]: p["value"] for p in modulo.get("params") or []
                      if isinstance(p, dict) and isinstance(p.get("id"), int) and isinstance(p.get("value"), (int, float))}
            dati = modulo.get("data")
            stato = {"valori": valori, "opzioni": copy.deepcopy(dati) if isinstance(dati, dict) else {}}
        else:
            stato = {"salvato": copy.deepcopy(modulo)}
            if fatta_altrove:
                _senza_la_scheda_dell_autore(stato["salvato"])
        stato["spento"] = modulo.get("bypass") is True
        stato["proprio"] = propri.get(modulo.get("id"), "")
        # Dalla 2.5.1 il modulo tiene in Rack l'id della patch: altri moduli possono nominarlo.
        stato["numero"] = modulo.get("id") if isinstance(modulo.get("id"), int) else None
        stato["file"] = dict((file or {}).get(modulo.get("id"), {}))
        oggetto = g.Oggetto(plugin, modello, descrizione.get("nome") or modello, ingressi=descrizione.get("ingressi") or [],
                            uscite=descrizione.get("uscite") or [], **stato)
        # Dalla 2.6.1: quanto è largo un modulo lo dice Rack, ma quello di un plugin mancante non lo
        # crea; con la misura di prima, risalvando, chi gli sta accanto non gli finisce sopra.
        if modello_ignoto:
            oggetto.larghezza = larghezze.get(modulo.get("id"), 0)
        nuova.metti(*case[modulo.get("id")], oggetto)
        oggetti[modulo.get("id")] = oggetto
    for cavo in patch.get("cables", []):
        da, a = oggetti.get(cavo.get("outputModuleId")), oggetti.get(cavo.get("inputModuleId"))
        if da is None or a is None or not isinstance(cavo.get("outputId"), int) or not isinstance(cavo.get("inputId"), int):
            continue
        nuova.collega(da, cavo["outputId"], a, cavo["inputId"], colore=cavo.get("color"), a_mano=cavo.get("id") in a_mano)
    nuova.ricolora()
    # Dalla 1.15.0 le mappature dei mappatori passano nella griglia, che le tiene coi riferimenti
    # agli oggetti; lo stato salvato non le porta più. Un parametro ne ha una sola: vale la prima.
    # Dalla 1.16.0 anche quelle di MIDI-CAT, CV-MAP, CV-PAM e µMAP, con le loro impostazioni.
    for modulo in moduli:
        mappatore = oggetti.get(modulo.get("id"))
        if mappatore is None or not mappature.e_mappatore(mappatore):
            continue
        for numero, parametro, campi in mappature.maps_dai_dati(modulo.get("data"), mappatore):
            bersaglio = oggetti.get(numero)
            if bersaglio is None or bersaglio is mappatore or nuova.mappa_del_controllo(bersaglio, parametro) is not None:
                continue
            nuova.mappe.append(g.Mappa(mappatore, bersaglio=bersaglio, parametro=parametro, **campi))
        mappatore.salvato = mappature.senza_mappe(mappatore, mappatore.salvato)
        mappatore.opzioni.pop("maps", None)
    return nuova, mancanti
