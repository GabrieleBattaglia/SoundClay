"""La ricerca nella griglia: un testo cercato fra gli oggetti, livello per livello.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 21 dicembre 2026 con la 1.26.0, issue 11 di Gabriele.

La barra rovesciata, nella griglia, apre un campo: una casa scritta porta lì il cursore, ogni
altro testo si cerca negli oggetti, in tre livelli. Il primo è il nome, quello del modulo e quello
dato con F2; il secondo il plugin, la marca, la descrizione e le etichette del modulo, come
Oscillator; il terzo i nomi dei parametri e delle prese, anche quelli rinominati con F2. Si
guardano tutti e tre, scelta di Gabriele, ma ogni oggetto si dice una volta sola, al primo livello
che lo trova. Il testo si cerca dentro le parole, senza badare a maiuscole e accenti.
"""

import unicodedata

import cache_nomi
import cavi as c
import griglia as g
import nomi_personali
from lingua import _

NOME, DESCRIZIONE, PARAMETRI = "nome", "descrizione", "parametri"


def livelli():
    """I tre livelli, in ordine, col titolo del loro ramo nell'elenco dei risultati."""
    return ((NOME, _("Nel nome")), (DESCRIZIONE, _("Nella descrizione")), (PARAMETRI, _("Nei parametri e nelle prese")))


def piano(testo):
    """Il testo senza maiuscole e senza accenti, per confrontarlo."""
    scomposto = unicodedata.normalize("NFKD", (testo or "").casefold())
    return "".join(carattere for carattere in scomposto if not unicodedata.combining(carattere))


def _nel_nome(oggetto, cercato):
    dove = []
    if cercato in piano(oggetto.proprio):
        dove.append(_("nel nome dato con F2"))
    if cercato in piano(oggetto.nome):
        dove.append(_("nel nome del modulo"))
    return dove


def _nella_descrizione(cache, oggetto, cercato):
    plugin = cache["plugin"].get(oggetto.plugin) or {}
    descrizione = cache_nomi.cerca_modello(cache, oggetto.plugin, oggetto.modello) or {}
    dove = []
    if cercato in piano(plugin.get("nome") or oggetto.plugin):
        dove.append(_("plugin {nome}").format(nome=plugin.get("nome") or oggetto.plugin))
    if plugin.get("marca") and cercato in piano(plugin["marca"]):
        dove.append(_("marca {nome}").format(nome=plugin["marca"]))
    if cercato in piano(descrizione.get("descrizione")):
        dove.append(_("nella descrizione"))
    dove.extend(_("etichetta {nome}").format(nome=etichetta) for etichetta in descrizione.get("etichette") or [] if cercato in piano(etichetta))
    return dove


def _nei_parametri(cache, nomi, oggetto, cercato):
    descrizione = cache_nomi.cerca_modello(cache, oggetto.plugin, oggetto.modello) or {}
    dove = []
    for p in descrizione.get("parametri") or []:
        nome = nomi_personali.nome_da_mostrare(nomi, oggetto.plugin, oggetto.modello, "parametri", p["indice"], p.get("nome", ""))
        if nome and cercato in piano(nome):
            dove.append(_("parametro {nome}").format(nome=nome))
    for tipo, verso in (("ingressi", _("In")), ("uscite", _("Out"))):
        for presa in getattr(oggetto, tipo):
            nome = c.nome_porta(nomi, oggetto, tipo, presa["indice"])
            if cercato in piano(nome):
                dove.append(_("presa {verso} {nome}").format(verso=verso, nome=nome))
    return dove


def cerca(griglia, cache, nomi, testo):
    """Gli oggetti che hanno il testo, in ordine di livello e poi di griglia, per colonna e per
    riga: un elenco di (livello, casa, dove), con dove l'elenco dei posti in cui l'ha trovato."""
    cercato = piano(testo.strip())
    if not cercato:
        return []
    per_livello = {livello: [] for livello, _titolo in livelli()}
    for casa, oggetto in sorted(griglia.case.items(), key=lambda voce: voce[0]):
        for livello, trova in ((NOME, lambda o: _nel_nome(o, cercato)), (DESCRIZIONE, lambda o: _nella_descrizione(cache, o, cercato)),
                               (PARAMETRI, lambda o: _nei_parametri(cache, nomi, o, cercato))):
            dove = trova(oggetto)
            if dove:
                per_livello[livello].append((livello, casa, dove))
                break
    return [risultato for livello, _titolo in livelli() for risultato in per_livello[livello]]


def testo_del_risultato(griglia, casa, dove):
    """"B1 Basso, VCO: nel nome dato con F2.", "C1 VCF: parametro Cutoff, presa In Frequency."."""
    return _("{casa} {oggetto}: {dove}.").format(casa=g.coordinata(*casa), oggetto=griglia.oggetto(*casa).detto, dove=", ".join(dove))
