"""Prove della cache dei nomi, con un Rack finto.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import cache_nomi
from rack import PonteCaduto


def descrizione(nome):
    return {"ok": True, "nome": nome, "descrizione": "", "etichette": [], "nascosto": False, "parametri": [{"nome": "Freq"}], "ingressi": [], "uscite": []}


class PonteFinto:
    def __init__(self, rack):
        self.rack = rack

    def esigi(self, cmd, **argomenti):
        if cmd == "ping":
            return {"ok": True, "rack": "VCV Rack 2.6.4"}
        if cmd == "catalogo":
            return {"ok": True, "plugin": self.rack.catalogo}
        raise AssertionError(cmd)

    def chiedi(self, cmd, plugin, modello, pannello=True):
        assert cmd == "descrivi"
        self.rack.pannelli.append(pannello)
        if pannello:
            self.rack.descritti.append((plugin, modello))
        if (plugin, modello) in self.rack.cadute:
            self.rack.cadute.remove((plugin, modello))
            raise PonteCaduto("il ponte ha chiuso il canale")
        if modello == "Rotto":
            return {"ok": False, "errore": "eccezione nel costruttore"}
        return descrizione(modello)


class RackFinto:
    def __init__(self, catalogo, cadute=()):
        self.catalogo = catalogo
        self.cadute = list(cadute)
        self.descritti = []
        self.pannelli = []
        self.avvii = 0
        self.chiusure = 0

    def avvia(self, patch):
        self.avvii += 1
        return PonteFinto(self)

    def chiudi(self):
        self.chiusure += 1


def plugin(slug, versione, *modelli):
    return {"slug": slug, "nome": slug, "marca": slug, "versione": versione, "modelli": [{"slug": m} for m in modelli]}


def test_descrive_tutto_e_salta_il_ponte():
    rack = RackFinto([plugin("Fundamental", "2.6.2", "VCO", "VCF"), plugin("SoundClay", "2.1.0", "Bridge")])
    cache, resoconto = cache_nomi.aggiorna(rack, "p.vcv", cache_nomi.vuota())
    assert sorted(cache["plugin"]) == ["Fundamental"]
    assert sorted(cache["plugin"]["Fundamental"]["modelli"]) == ["VCF", "VCO"]
    assert cache_nomi.cerca_modello(cache, "Fundamental", "VCO")["parametri"] == [{"nome": "Freq"}]
    assert resoconto["descritti"] == ["Fundamental"]
    assert rack.chiusure == 1


def test_quelli_solo_da_guardare_non_stanno_nella_libreria(monkeypatch):
    """Dalla 2.23.0: chi è solo da guardare lo dice il ponte. Resta nella cache, perché una patch può averlo; e un
    plugin descritto da una versione di prima, che non lo sapeva, si descrive di nuovo una volta."""
    vera = descrizione
    monkeypatch.setitem(globals(), "descrizione", lambda modello: {**vera(modello), "nome": modello, "da_guardare": modello == "Spectre"})
    catalogo = [plugin("NYSTHI", "2.4.23", "Spectre", "Logan")]
    cache, _resoconto = cache_nomi.aggiorna(RackFinto(catalogo), "p.vcv", cache_nomi.vuota())
    assert [m["modello"] for m in cache_nomi.elenco_moduli(cache)] == ["Logan"] and [m["nome"] for m in cache_nomi.solo_da_guardare(cache)] == ["Spectre"]
    assert cache_nomi.cerca_modello(cache, "NYSTHI", "Spectre") is not None
    rack = RackFinto(catalogo)
    assert cache_nomi.aggiorna(rack, "p.vcv", cache)[1]["tenuti"] == ["NYSTHI"] and rack.descritti == []
    for modello in cache["plugin"]["NYSTHI"]["modelli"].values():
        del modello["da_guardare"]
    assert cache_nomi.da_rileggere_tutta(cache)
    # Con anche_visivi, dalla 2.24.0, ci sono tutti, e quello solo visivo è segnato.
    cache["plugin"]["NYSTHI"]["modelli"]["Spectre"]["da_guardare"] = cache_nomi.REGOLA_DEI_VISIVI
    assert [(m["modello"], m.get("visivo", False)) for m in cache_nomi.elenco_moduli(cache, anche_visivi=True)] == [("Logan", False), ("Spectre", True)]
    # La 2.23.0 scriveva vero e falso: si rilegge solo il plugin con un modulo giudicato con la regola di allora.
    for visivo, da_rileggere in ((True, True), (False, False)):
        cache["plugin"]["NYSTHI"]["modelli"]["Spectre"]["da_guardare"] = visivo
        cache["plugin"]["NYSTHI"]["modelli"]["Logan"]["da_guardare"] = False
        assert cache_nomi.da_rileggere_tutta(cache) is da_rileggere
    for modello in cache["plugin"]["NYSTHI"]["modelli"].values():
        del modello["da_guardare"]
    # Finché non si rileggono, nel dubbio ci sono tutti.
    assert len(cache_nomi.elenco_moduli(cache)) == 2
    cache, resoconto = cache_nomi.aggiorna(rack, "p.vcv", cache)
    assert resoconto["descritti"] == ["NYSTHI"] and [m["nome"] for m in cache_nomi.solo_da_guardare(cache)] == ["Spectre"] and not cache_nomi.da_rileggere_tutta(cache)


def test_la_sorgente_app_sta_nella_cache_e_nella_libreria():
    """Dalla 2.14.0, issue 15: del plugin di SoundClay resta fuori solo il ponte."""
    rack = RackFinto([plugin("Fundamental", "2.6.2", "VCO"), plugin("SoundClay", "2.22.0", "Bridge", "SorgenteApp")])
    cache, resoconto = cache_nomi.aggiorna(rack, "p.vcv", cache_nomi.vuota())
    assert rack.descritti == [("Fundamental", "VCO"), ("SoundClay", "SorgenteApp")] and resoconto["descritti"] == ["Fundamental", "SoundClay"]
    assert [(m["plugin"], m["modello"]) for m in cache_nomi.elenco_moduli(cache)].count(("SoundClay", "SorgenteApp")) == 1
    # Il ponte, che le cache vecchie di prova hanno, nella libreria non si vede.
    cache["plugin"]["SoundClay"]["modelli"]["Bridge"] = {"nome": "Bridge"}
    assert all(m["modello"] != "Bridge" for m in cache_nomi.elenco_moduli(cache))
    # Una cache scritta da una versione di prima non ha i moduli del ponte di adesso.
    assert not cache_nomi.senza_i_moduli_di_soundclay(cache, "2.22.0") and not cache_nomi.senza_i_moduli_di_soundclay(cache, None)
    assert cache_nomi.senza_i_moduli_di_soundclay(cache, "2.23.0") and cache_nomi.senza_i_moduli_di_soundclay(cache_nomi.vuota(), "2.22.0")


def test_tiene_i_plugin_invariati_e_toglie_i_disinstallati():
    primo = RackFinto([plugin("Fundamental", "2.6.2", "VCO"), plugin("Befaco", "2.1", "EvenVCO")])
    cache, _ = cache_nomi.aggiorna(primo, "p.vcv", cache_nomi.vuota())
    secondo = RackFinto([plugin("Fundamental", "2.6.2", "VCO"), plugin("Bogaudio", "2.6", "LFO")])
    cache, resoconto = cache_nomi.aggiorna(secondo, "p.vcv", cache)
    assert secondo.descritti == [("Bogaudio", "LFO")]
    assert resoconto == {"tenuti": ["Fundamental"], "descritti": ["Bogaudio"], "tolti": ["Befaco"]}
    assert sorted(cache["plugin"]) == ["Bogaudio", "Fundamental"]


def test_versione_nuova_si_descrive_di_nuovo():
    cache, _ = cache_nomi.aggiorna(RackFinto([plugin("Fundamental", "2.6.2", "VCO")]), "p.vcv", cache_nomi.vuota())
    rack = RackFinto([plugin("Fundamental", "2.6.3", "VCO", "LFO")])
    cache, _ = cache_nomi.aggiorna(rack, "p.vcv", cache)
    assert rack.descritti == [("Fundamental", "VCO"), ("Fundamental", "LFO")]
    assert cache["plugin"]["Fundamental"]["versione"] == "2.6.3"


def test_caduta_col_pannello_riprova_senza():
    rack = RackFinto([plugin("Strano", "1.0", "A", "Crash", "B")], cadute=[("Strano", "Crash")])
    cache, _ = cache_nomi.aggiorna(rack, "p.vcv", cache_nomi.vuota())
    assert sorted(cache["plugin"]["Strano"]["modelli"]) == ["A", "B", "Crash"]
    assert cache["scartati"] == []
    assert rack.pannelli == [True, True, False, True]
    assert rack.avvii == 2


def test_caduta_scarta_il_modulo_riavvia_e_prosegue():
    rack = RackFinto([plugin("Strano", "1.0", "A", "Crash", "B")], cadute=[("Strano", "Crash"), ("Strano", "Crash")])
    cache, _ = cache_nomi.aggiorna(rack, "p.vcv", cache_nomi.vuota())
    assert sorted(cache["plugin"]["Strano"]["modelli"]) == ["A", "B"]
    assert [s["modello"] for s in cache["scartati"]] == ["Crash"]
    assert "caduto" in cache["scartati"][0]["motivo"]
    assert rack.avvii == 3
    assert rack.chiusure == 3


def test_errore_del_costruttore_scarta_con_il_motivo():
    cache, _ = cache_nomi.aggiorna(RackFinto([plugin("Strano", "1.0", "Rotto", "A")]), "p.vcv", cache_nomi.vuota())
    assert cache["scartati"] == [{"plugin": "Strano", "modello": "Rotto", "motivo": "eccezione nel costruttore"}]
    # Gli scartati di un plugin tenuto restano scartati, senza descriverlo di nuovo.
    rack = RackFinto([plugin("Strano", "1.0", "Rotto", "A")])
    cache, _ = cache_nomi.aggiorna(rack, "p.vcv", cache)
    assert rack.descritti == []
    assert len(cache["scartati"]) == 1


def test_salva_e_carica(tmp_path):
    cache, _ = cache_nomi.aggiorna(RackFinto([plugin("Fundamental", "2.6.2", "VCO")]), "p.vcv", cache_nomi.vuota())
    percorso = str(tmp_path / cache_nomi.NOME_FILE)
    cache_nomi.salva(percorso, cache)
    assert cache_nomi.carica(percorso) == cache and not cache_nomi.e_vuota(cache)
    with open(percorso, "w", encoding="utf-8") as f:
        f.write("{rotto")
    assert cache_nomi.carica(percorso) == cache_nomi.vuota() and cache_nomi.e_vuota(cache_nomi.vuota())
