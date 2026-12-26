"""I preset dei moduli: i file .vcvm, cioè lo stato di un modulo solo, da provare e da salvare.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026 con la 2.18.0, per la issue 21 di Gabriele: in Rack stanno nel menu del tasto
destro, sotto Preset. In SoundClay preset vuol dire già la patch intera, e questi si chiamano sempre
preset del modulo.

Ce ne sono di tre provenienze, come in Rack e uno in più:
- miei, nei Documenti, in My SoundClay Presets, Preset dei moduli: li salva SoundClay, ed è la scelta di
  Gabriele, che lì ha gli altri suoi lavori;
- di Rack, salvati col Rack normale, che si leggono soltanto;
- di fabbrica, dentro la cartella del plugin.
Un .vcvm è un JSON con plugin, model, version, params e data. Non contiene i file del modulo, come i
campioni. Il file template.vcvm è lo stato con cui il modulo nasce, e Rack non lo elenca.
"""

import json
import os
import re
from typing import NamedTuple

import file_json
import mappature
import menu_modulo
import opzioni_moduli
import percorsi
import preset
from lingua import _

ESTENSIONE = ".vcvm"
CARTELLA = "Preset dei moduli"
MIEI, DI_RACK, DI_FABBRICA = "miei", "di rack", "di fabbrica"
# Quello che in un modulo salvato è suo, e non del preset: chi è, dove sta, a chi è attaccato, se è spento.
_DEL_MODULO = ("id", "pos", "bypass", "leftModuleId", "rightModuleId")


class PresetDelModulo(NamedTuple):
    """Un preset di un modulo: nome come si legge, con le sottocartelle davanti, e da dove viene."""

    nome: str
    percorso: str
    provenienza: str


class PresetSbagliato(Exception):
    """Un file che non è un preset di quel modulo: il testo è già da dire."""


def cartella_mia(plugin, modello):
    return os.path.join(percorsi.cartella_preset(), CARTELLA, plugin, modello)


def cartelle(plugin, modello):
    """Le tre cartelle, nell'ordine in cui si mostrano."""
    return [(MIEI, cartella_mia(plugin, modello)),
            (DI_RACK, os.path.join(percorsi.cartella_rack_normale(), "presets", plugin, modello)),
            (DI_FABBRICA, os.path.join(percorsi.cartella_plugin(), plugin, "presets", modello))]


def titoli():
    return {MIEI: _("I miei"), DI_RACK: _("Salvati col Rack normale"), DI_FABBRICA: _("Di fabbrica")}


def _nome_mostrato(nome):
    """Come Rack: senza il numero che serve solo a ordinarli, come in 001_Basso."""
    return re.sub(r"^\d+_", "", nome) or nome


def _ordine(nome):
    """L'ordine che ci si aspetta: Basso 2 prima di Basso 10."""
    return [(0, int(pezzo), "") if pezzo.isdecimal() else (1, 0, pezzo) for pezzo in re.split(r"(\d+)", nome.casefold()) if pezzo]


def elenco(plugin, modello):
    """Tutti i preset di quel modulo, i miei per primi. Le cartelle che mancano o non si leggono si saltano. Quello
    che Rack fa coi nomi, togliere il numero davanti e saltare template, coi miei non si fa: un 808_Cassa salvato da
    Gabriele si chiama così."""
    trovati = []
    for provenienza, radice in cartelle(plugin, modello):
        suoi, mostrato = [], (str if provenienza == MIEI else _nome_mostrato)
        for cartella, _sotto, file in os.walk(radice):
            sopra = os.path.relpath(cartella, radice)
            pezzi = [] if sopra == "." else sopra.split(os.sep)
            for nome in file:
                if nome.casefold().endswith(ESTENSIONE) and (provenienza == MIEI or nome.casefold() != "template" + ESTENSIONE):
                    nome_intero = ", ".join(mostrato(p) for p in [*pezzi, nome[:-len(ESTENSIONE)]])
                    suoi.append((_ordine("/".join([*pezzi, nome])), PresetDelModulo(nome_intero, os.path.join(cartella, nome), provenienza)))
        trovati += [p for _chiave, p in sorted(suoi, key=lambda voce: voce[0])]
    return trovati


def pulito(oggetto, modulo):
    """Il modulo com'è in una patch o in un file, senza quello che resta di chi lo riceve: posto, spento,
    porte audio e MIDI, come ha scelto Gabriele per Incolla, e le mappature di un mappatore."""
    modulo = mappature.senza_mappe(oggetto, modulo)
    modulo = {chiave: valore for chiave, valore in modulo.items() if chiave not in _DEL_MODULO}
    dati = modulo.get("data")
    if isinstance(dati, dict):
        porte = (*menu_modulo.CHIAVI_DELLE_PORTE, *opzioni_moduli.porte_nei_dati(oggetto.plugin, oggetto.modello))
        modulo["data"] = {chiave: valore for chiave, valore in dati.items() if chiave not in porte}
    return modulo


def leggi(percorso, oggetto):
    """Lo stato da incollare sull'oggetto. PresetSbagliato se il file è guasto o di un altro modulo; gli errori
    del disco passano a chi chiama."""
    with open(percorso, encoding="utf-8-sig") as f:
        try:
            modulo = json.load(f)
        except (ValueError, RecursionError):
            raise PresetSbagliato(_("Il file è guasto, e non si legge")) from None
    if not isinstance(modulo, dict) or not isinstance(modulo.get("model"), str) or not isinstance(modulo.get("params", []), list):
        raise PresetSbagliato(_("Non è un preset di un modulo"))
    if (modulo.get("plugin"), modulo["model"]) != (oggetto.plugin, oggetto.modello):
        if modulo["model"] == oggetto.modello:
            # Tanti plugin hanno un VCO: qui conta di chi è.
            raise PresetSbagliato(_("È del {nome} di {altro}, non di {plugin}").format(nome=oggetto.nome, altro=modulo.get("plugin"), plugin=oggetto.plugin))
        raise PresetSbagliato(_("È di {altro}, non di {nome}").format(altro=modulo["model"], nome=oggetto.nome))
    return pulito(oggetto, modulo)


def senza_rack(oggetto, parametri):
    """Il modulo come lo conosce SoundClay da solo: i valori con cui nasce, dai parametri della cache, e sopra quelli
    che l'oggetto ricorda. I dati che solo Rack conosce mancano. In qualche modulo, come Elastika di Sapphire, il
    valore con cui nasce non è quello iniziale di Rack: nella cache sono valore e predefinito."""
    modulo = preset.stato_del_modulo(oggetto)
    valori = {}
    for p in parametri:
        nasce = next((p[chiave] for chiave in ("valore", "predefinito", "min") if p.get(chiave) is not None), None)
        if nasce is not None:
            valori[p["indice"]] = nasce
    valori.update({p["id"]: p.get("value") for p in modulo.get("params", []) if isinstance(p, dict) and p.get("id") is not None})
    modulo["params"] = [{"id": indice, "value": valore} for indice, valore in sorted(valori.items())]
    return pulito(oggetto, modulo)


def file_mio(oggetto, nome):
    """Dove va un preset col nome dato, o None se quel nome Windows non lo accetta."""
    nome = preset.nome_valido(nome)
    return os.path.join(cartella_mia(oggetto.plugin, oggetto.modello), nome + ESTENSIONE) if nome is not None else None


def scrivi(percorso, oggetto, modulo):
    """Scrive il preset, come lo scrive Rack: si apre anche dal Rack normale."""
    file_json.scrivi(percorso, {"plugin": oggetto.plugin, "model": oggetto.modello, **pulito(oggetto, modulo)})
