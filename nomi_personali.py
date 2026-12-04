"""I nomi che Gabriele dà con F2 a parametri e prese.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 con la tappa 3.

Rack chiama #3 il terzo parametro o la terza presa che il plugin non ha nominato: succede a un
terzo delle prese e a un sesto dei parametri. F2 dà un nome a qualunque parametro o presa, con
o senza nome di Rack, e SoundClay lo ricorda per quel modello: vale in tutte le patch, per ogni
copia del modulo. Un nome vuoto torna a quello di Rack.

Forma del file, nomi_personali.json nella cartella dei dati di SoundClay:
    {"versione": 1,
     "plugin": {slug: {modello: {"parametri": {"3": "Cutoff"}, "ingressi": {}, "uscite": {},
                                 "nascosti_mostrati": [0, 3]}}}}
Dalla tappa 6 il file ricorda anche quali parametri senza controllo sul pannello mostrare.

Dalla 0.17.1, chiesto da Gabriele, le prese dei moduli Audio, che Rack chiama in inglese, come
To "device output 1" e From "device input 1", si mostrano in italiano: Canale 1 verso la scheda,
Canale 1 dalla scheda. Lo fa in_italiano, per ogni presa senza un nome dato con F2.
"""

import re

import file_json

VERSIONE = 1
TIPI = ("parametri", "ingressi", "uscite")
# Accanto ai nomi, per modello, i parametri senza controllo sul pannello da mostrare.
MOSTRATI = "nascosti_mostrati"
_SENZA_NOME = re.compile(r"#\d+")
# Le prese degli Audio del Core: verso la scheda gli ingressi, dalla scheda le uscite.
_VERSO_LA_SCHEDA = re.compile(r'To "device output (\d+)"')
_DALLA_SCHEDA = re.compile(r'From "device input (\d+)"')
_VERSO = re.compile(r'To "(.+)"')
_DA = re.compile(r'From "(.+)"')


def vuoti():
    return {"versione": VERSIONE, "plugin": {}}


def carica(percorso):
    """I nomi su disco, e la copia messa da parte se il file era guasto.

    Restituisce (nomi, copia). Un file che manca, guasto o di un'altra versione dà nomi vuoti;
    quello guasto non si perde, resta da parte con la data nel nome.
    """
    dati, copia = file_json.leggi(percorso)
    if not isinstance(dati, dict) or dati.get("versione") != VERSIONE or not isinstance(dati.get("plugin"), dict):
        if dati is not None:
            copia = file_json.metti_da_parte(percorso)
        return vuoti(), copia
    return dati, copia


def salva(percorso, nomi):
    file_json.scrivi(percorso, nomi)


def _controlla_tipo(tipo):
    if tipo not in TIPI:
        raise ValueError(f"tipo sconosciuto: {tipo}, sono ammessi {', '.join(TIPI)}")


def nome(nomi, plugin, modello, tipo, indice):
    """Il nome dato da Gabriele, o None."""
    _controlla_tipo(tipo)
    return nomi["plugin"].get(plugin, {}).get(modello, {}).get(tipo, {}).get(str(indice))


def rinomina(nomi, plugin, modello, tipo, indice, nuovo):
    """Dà il nome nuovo; vuoto o di soli spazi lo toglie. Restituisce il nome di prima, o None."""
    _controlla_tipo(tipo)
    nuovo = (nuovo or "").strip()
    voci_plugin = nomi["plugin"].setdefault(plugin, {})
    voci_modello = voci_plugin.setdefault(modello, {})
    voci = voci_modello.setdefault(tipo, {})
    prima = voci.get(str(indice))
    if nuovo:
        voci[str(indice)] = nuovo
    else:
        voci.pop(str(indice), None)
    # Niente rami vuoti nel file: un modello senza nomi sparisce, e così il plugin.
    if not voci:
        del voci_modello[tipo]
    if not voci_modello:
        del voci_plugin[modello]
    if not voci_plugin:
        del nomi["plugin"][plugin]
    return prima


def senza_nome(nome_rack):
    """Vero per i nomi che Rack inventa quando il plugin non ne dà, come #3."""
    return not nome_rack or _SENZA_NOME.fullmatch(nome_rack) is not None


def in_italiano(nome_rack):
    """I nomi delle prese che Rack scrive con To e From, in italiano; gli altri come sono."""
    from lingua import _
    for modello, testo in ((_VERSO_LA_SCHEDA, _("Canale {x} verso la scheda")), (_DALLA_SCHEDA, _("Canale {x} dalla scheda")),
                           (_VERSO, _("Verso {x}")), (_DA, _("Da {x}"))):
        trovato = modello.fullmatch(nome_rack)
        if trovato:
            return testo.format(x=trovato.group(1))
    return nome_rack


def nome_da_mostrare(nomi, plugin, modello, tipo, indice, nome_rack):
    """Il nome dato da Gabriele, se c'è; altrimenti quello di Rack."""
    return nome(nomi, plugin, modello, tipo, indice) or nome_rack


def nome_presa(nomi, plugin, modello, tipo, indice, nome_rack):
    """Come nome_da_mostrare, ma una presa senza nome diventa "Ingresso 3" o "Uscita 2",
    contando da 1 come Rack (decisione di Gabriele del 4 dicembre 2026)."""
    from lingua import _
    dato = nome(nomi, plugin, modello, tipo, indice)
    if dato:
        return dato
    if not senza_nome(nome_rack):
        return in_italiano(nome_rack)
    if tipo == "ingressi":
        return _("Ingresso {n}").format(n=indice + 1)
    return _("Uscita {n}").format(n=indice + 1)


def mostrati(nomi, plugin, modello):
    """Gli indici dei parametri senza controllo sul pannello che Gabriele vuole vedere."""
    return set(nomi["plugin"].get(plugin, {}).get(modello, {}).get(MOSTRATI, []))


def mostra(nomi, plugin, modello, indici):
    """Ricorda quali parametri nascosti mostrare per il modello; un insieme vuoto li nasconde tutti."""
    voci_plugin = nomi["plugin"].setdefault(plugin, {})
    voci_modello = voci_plugin.setdefault(modello, {})
    if indici:
        voci_modello[MOSTRATI] = sorted(indici)
    else:
        voci_modello.pop(MOSTRATI, None)
    if not voci_modello:
        del voci_plugin[modello]
    if not voci_plugin:
        del nomi["plugin"][plugin]


def conta(nomi):
    """Quanti nomi ci sono, per tipo, per le statistiche."""
    totali = dict.fromkeys(TIPI, 0)
    for modelli in nomi["plugin"].values():
        for voci in modelli.values():
            for tipo, elenco in voci.items():
                if tipo in totali:
                    totali[tipo] += len(elenco)
    return totali
