"""Il menu del modulo, cioè le voci che lo sviluppatore aggiunge al menu del tasto destro, come
righe del Fronte.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026, nella 1.9.0, dalla voce 3 del piano preso da RackAccess.

Il ponte, dalla 2.13.0, legge il menu di qualunque modulo con il comando menu: una lista di voci,
ognuna con tipo (voce, sottomenu, etichetta, separatore, cursore, campo), testo, posto nel suo
menu e, secondo il tipo, spuntata, disabilitata, destra, voci e valore. Qui le voci diventano
righe:
- un sottomenu di voci semplici con una spuntata, o che dice la scelta a destra, è una scelta,
  come "Oversampling: x4"; così anche un'etichetta seguita da voci semplici con al più una
  spuntata, come i modelli di Plaits, divisi in due gruppi;
- un sottomenu con dentro altro è un sottomenu, che Invio apre;
- una voce semplice è una voce, che Invio esegue; se è spuntata, la riga dice attiva;
- un cursore e un campo dicono il loro valore, e Invio lo fa scrivere.
Le righe che il Fronte ha già, scritte a mano in opzioni_moduli, non si ripetono.

Una scelta fatta col menu cambia il modulo in Rack: ricorda() confronta il modulo prima e dopo,
e mette nell'oggetto quello che è cambiato, i dati fra le opzioni e i parametri fra i valori,
così il cambio va nei preset e torna quando Rack riparte.
"""

from lingua import _, plurale
from patch_vcv import SORGENTE_APP

# Dalla 2.14.0, issue 15: i moduli col menu che cambia da solo, come i programmi che suonano della
# Sorgente app. Si rilegge da Rack prima di aprirlo o di scorrerlo.
MENU_CHE_CAMBIANO = (SORGENTE_APP,)
# Le voci che non sono righe e non si scelgono.
DIVISORI = ("separatore", "etichetta")


def con_percorsi(voci, base=()):
    """Le voci con il loro percorso, la lista dei posti dal menu del modulo fino alla voce, che
    il ponte vuole per sceglierla. Restituisce una copia."""
    risultato = []
    for voce in voci or []:
        voce = dict(voce)
        voce["percorso"] = [*base, voce.get("posto", 0)]
        if voce.get("tipo") == "sottomenu":
            voce["voci"] = con_percorsi(voce.get("voci"), voce["percorso"])
        risultato.append(voce)
    return risultato


def _e_una_scelta(figli, destra="", anche_senza_spunta=False):
    """Voci semplici, almeno due, con una spuntata: le alternative di una scelta. Un sottomenu che
    dice la scelta a destra, come fa Rack, è una scelta comunque. Per un'etichetta basta al più
    una spuntata: Plaits divide i suoi modelli in due gruppi, e la spunta sta in uno solo. Un
    sottomenu senza spunte, come Copy mixer e Paste mixer di MixMaster, ha azioni o interruttori."""
    semplici = [v for v in figli if v.get("tipo") not in DIVISORI]
    if not semplici or any(v.get("tipo") != "voce" for v in semplici):
        return False
    if destra:
        return True
    spuntate = sum(1 for v in semplici if v.get("spuntata"))
    return len(semplici) >= 2 and (spuntate == 1 or (anche_senza_spunta and spuntate == 0))


def attuale(riga):
    """Il testo della scelta in uso: quello che il menu dice a destra, o la voce spuntata."""
    if riga.get("destra"):
        return riga["destra"]
    spuntate = [v.get("testo", "") for v in riga.get("voci", []) if v.get("spuntata")]
    return ", ".join(spuntate)


def righe(voci, esclusi=()):
    """Le righe del Fronte dalle voci del menu del modulo. Ogni riga ha tipo (scelta, sottomenu,
    voce, cursore, campo), nome e voce o voci, coi percorsi; esclusi sono i nomi delle righe che
    il Fronte ha già."""
    voci = con_percorsi(voci)
    risultato = []
    i = 0
    while i < len(voci):
        voce = voci[i]
        tipo = voce.get("tipo")
        if tipo == "etichetta":
            # Un'etichetta seguita da voci semplici, fino al divisore seguente, le raccoglie in
            # una scelta col suo nome, come Panel style di Plateau.
            fine = i + 1
            while fine < len(voci) and voci[fine].get("tipo") == "voce":
                fine += 1
            gruppo = voci[i + 1:fine]
            if _e_una_scelta(gruppo, anche_senza_spunta=True):
                risultato.append({"tipo": "scelta", "nome": voce.get("testo", ""), "voci": gruppo})
                i = fine
                continue
            i += 1
            continue
        if tipo == "sottomenu":
            figli = voce.get("voci", [])
            if _e_una_scelta(figli, voce.get("destra", "")):
                risultato.append({"tipo": "scelta", "nome": voce.get("testo", ""), "voci": figli, "destra": voce.get("destra", ""),
                                  "voce": voce})
            else:
                risultato.append({"tipo": "sottomenu", "nome": voce.get("testo", ""), "voci": figli, "voce": voce})
        elif tipo in ("voce", "cursore", "campo"):
            risultato.append({"tipo": tipo, "nome": voce.get("testo", ""), "voce": voce})
        i += 1
    esclusi = set(esclusi)
    return [r for r in risultato if r["nome"] not in esclusi]


def titolo(quante):
    """La riga che apre il menu del modulo nel Fronte; Invio su di lei lo apre tutto."""
    return plurale(quante, "Menu del modulo, {n} voce", "Menu del modulo, {n} voci")


def testo_riga(riga):
    """Il testo della riga nel Fronte."""
    tipo, nome = riga["tipo"], riga["nome"]
    voce = riga.get("voce") or {}
    if tipo == "scelta":
        testo = f"{nome}: {attuale(riga) or _('nessuna')}"
    elif tipo == "sottomenu":
        testo = _("{nome}, sottomenu").format(nome=nome)
    elif tipo == "cursore":
        testo = voce.get("completo") or f"{nome}: {voce.get('valore', '')}"
    elif tipo == "campo":
        testo = f"{nome}: {voce.get('valore') or _('vuoto')}"
    else:
        testo = nome
        if voce.get("spuntata"):
            testo += ", " + _("attiva")
        if voce.get("destra"):
            testo += ", " + voce["destra"]
    if voce.get("disabilitata"):
        testo += ", " + _("non disponibile")
    return testo


def chiave(riga):
    """Ciò che riconosce una riga quando il menu si rilegge: il tipo e il nome."""
    return (riga["tipo"], riga["nome"])


def riga_della_voce(righe_, percorso):
    """La riga a cui appartiene la voce col percorso dato, o None."""
    for riga in righe_:
        voci = [riga["voce"]] if riga.get("voce") else []
        voci += riga.get("voci", [])
        if any(v.get("percorso", [None])[0] == percorso[0] for v in voci):
            return riga
    return None


def passo(riga, avanti):
    """La voce che segue la scelta in uso, o che la precede; None se è già l'ultima o la prima.
    Senza una scelta in uso si parte dalla prima, o dall'ultima."""
    alternative = [v for v in riga.get("voci", []) if v.get("tipo") == "voce"]
    if not alternative:
        return None
    in_uso = attuale(riga)
    posto = next((i for i, v in enumerate(alternative) if v.get("spuntata") or v.get("testo") == in_uso), None)
    if posto is None:
        return alternative[0] if avanti else alternative[-1]
    nuovo = posto + (1 if avanti else -1)
    return alternative[nuovo] if 0 <= nuovo < len(alternative) else None


def estremo(riga, ultimo):
    """La prima voce della scelta, o l'ultima."""
    alternative = [v for v in riga.get("voci", []) if v.get("tipo") == "voce"]
    if not alternative:
        return None
    return alternative[-1] if ultimo else alternative[0]


# Le chiavi dei dati con le porte MIDI e audio dei moduli di Core: le tiene Oggetto.periferiche,
# e riscriverle fra le opzioni riaprirebbe le porte coi numeri di adesso.
CHIAVI_DELLE_PORTE = ("midi", "audio")


def ricorda(oggetto, prima, dopo):
    """Mette nell'oggetto quello che una scelta del menu ha cambiato nel modulo: le chiavi dei
    dati fra le opzioni, i parametri fra i valori. prima e dopo sono il modulo come Rack lo
    scrive nella patch. Le porte MIDI e audio restano fuori: riscriverle le riaprirebbe.
    Restituisce quante cose ha ricordato."""
    if not isinstance(prima, dict) or not isinstance(dopo, dict):
        return 0
    ricordate = 0
    dati_prima, dati_dopo = prima.get("data"), dopo.get("data")
    if isinstance(dati_prima, dict) and isinstance(dati_dopo, dict):
        # Le mappature di un MIDI-Map le tiene la griglia, dalla 1.15.0.
        from mappature import e_mappatore
        esclusi = CHIAVI_DELLE_PORTE + (("maps",) if e_mappatore(oggetto) else ())
        for chiave_dati, valore in dati_dopo.items():
            if chiave_dati not in esclusi and dati_prima.get(chiave_dati) != valore:
                oggetto.opzioni[chiave_dati] = valore
                ricordate += 1
    valori_prima = {p.get("id"): p.get("value") for p in prima.get("params", []) if isinstance(p, dict)}
    for parametro in dopo.get("params", []):
        if not isinstance(parametro, dict) or parametro.get("id") is None:
            continue
        if parametro.get("value") != valori_prima.get(parametro["id"]):
            oggetto.valori[parametro["id"]] = parametro["value"]
            ricordate += 1
    return ricordate


def riletta(voce, voci):
    """La stessa voce nel menu riletto dopo averla scelta, o None se non c'è più."""
    elenco, trovata = con_percorsi(voci), None
    for posto in voce["percorso"]:
        trovata = next((v for v in elenco if v["percorso"][-1] == posto), None)
        elenco = (trovata or {}).get("voci") or []
    return trovata if trovata is not None and (trovata.get("tipo"), trovata.get("testo")) == (voce.get("tipo"), voce.get("testo")) else None


def testo_dopo(voce, voci):
    """Che cosa dire dopo aver scelto una voce di una manopola o di una presa: come sta adesso, se è cambiata,
    altrimenti che è fatto. voci è il menu riletto dopo la scelta."""
    adesso, testo = riletta(voce, voci), voce.get("testo", "")
    if adesso is not None and adesso["tipo"] in ("cursore", "campo"):
        return testo_riga({"tipo": adesso["tipo"], "nome": testo, "voce": adesso})
    if adesso is None or bool(adesso.get("spuntata")) == bool(voce.get("spuntata")):
        return _("{voce}, fatto").format(voce=testo)
    return _("{voce}, attiva").format(voce=testo) if adesso.get("spuntata") else _("{voce}, non attiva").format(voce=testo)


def _spunte(voci):
    """Le voci spuntate, sottomenu compresi, coi loro percorsi."""
    trovate = set()
    for v in con_percorsi(voci):
        if v.get("spuntata"):
            trovate.add(tuple(v["percorso"]))
        trovate |= {(v["percorso"][0], *p) for p in _spunte(v.get("voci"))}
    return trovate


def e_un_interruttore(voce, prima, dopo):
    """Se sceglierla di nuovo la rimette com'era: fra il menu di prima e quello di dopo è cambiata la sua spunta, e
    nessun'altra. In un gruppo di alternative la spunta passa da una voce all'altra, e per tornare serve lo stato."""
    return _spunte(prima) ^ _spunte(dopo) == {tuple(voce["percorso"])}


def costruisci_menu(voci, menu=None):
    """Un menu di Windows con le voci, coi sottomenu e le spunte: restituisce (menu, voci per id).
    Le voci di tipo cursore e campo dicono il valore, e finiscono coi puntini. Con menu, le aggiunge in fondo a
    quello."""
    import wx
    mappa = {}

    def riempi(menu, elenco):
        for voce in elenco:
            tipo = voce.get("tipo")
            testo = voce.get("testo", "").replace("&", "&&").replace("\t", " ")
            if tipo == "separatore":
                menu.AppendSeparator()
            elif tipo == "etichetta":
                elemento = menu.Append(wx.ID_ANY, testo)
                elemento.Enable(False)
            elif tipo == "sottomenu":
                figlio = wx.Menu()
                riempi(figlio, voce.get("voci", []))
                elemento = menu.AppendSubMenu(figlio, testo)
                if voce.get("disabilitata"):
                    elemento.Enable(False)
            elif tipo in ("cursore", "campo"):
                valore = voce.get("valore") or _("vuoto")
                elemento = menu.Append(wx.ID_ANY, f"{testo}: {str(valore).replace('&', '&&')}...")
                mappa[elemento.GetId()] = voce
            else:
                if voce.get("spuntata"):
                    elemento = menu.AppendCheckItem(wx.ID_ANY, testo)
                    elemento.Check(True)
                else:
                    elemento = menu.Append(wx.ID_ANY, testo)
                if voce.get("disabilitata"):
                    elemento.Enable(False)
                mappa[elemento.GetId()] = voce

    if menu is None:
        menu = wx.Menu()
    riempi(menu, voci)
    return menu, mappa
