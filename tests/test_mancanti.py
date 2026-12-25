"""Prove dei plugin mancanti di una patch, issue 9: quali si installano da soli e la domanda.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nate il 21 dicembre 2026 con la 1.27.0."""

import mancanti

CATALOGO = {
    "Libero": {"name": "Libero", "version": "2.0.0", "arches": ["win-x64"]},
    "Mio": {"name": "Mio", "version": "2.0.0", "arches": ["win-x64"], "premium": True},
    "Caro": {"name": "Caro", "version": "2.0.0", "arches": ["win-x64"], "premium": True},
    "Mac": {"name": "Mac", "version": "2.0.0", "arches": ["mac-arm64"]},
    "Futuro": {"name": "Futuro", "version": "2.0.0", "arches": ["win-x64"], "minRackVersion": "2.9.0"},
    "Vecchio": {"name": "Vecchio", "version": "2.1.0", "arches": ["win-x64"]},
    "Pari": {"name": "Pari", "version": "2.3.0", "arches": ["win-x64"]},
}
PRESENTI = {"Vecchio": {"versione": "2.0.5", "nome": "Vecchio", "cartella": "v"}, "Pari": {"versione": "2.3.0", "nome": "Pari", "cartella": "p"}}


def test_i_plugin_dei_moduli():
    assert mancanti.plugin_dei_moduli(["Libero Osc", "Caro Eco", "Libero Lfo", "Solo"]) == ["Libero", "Caro", "Solo"]


def test_la_proposta_e_la_domanda():
    moduli = ["Libero Osc", "Mio Filtro", "Caro Eco", "Mac Rumore", "Futuro Tempo", "Vecchio Nuovo", "Pari Sparito", "Ignoto Cosa", "Libero Lfo"]
    proposta = mancanti.proposta(moduli, CATALOGO, PRESENTI, account={"Mio": True}, versione_rack="2.6.6")
    assert [v.slug for v in proposta.da_installare] == ["Libero", "Mio"]
    assert [v.slug for v in proposta.da_aggiornare] == ["Vecchio"]
    assert proposta.altri == [("Caro", "a pagamento"), ("Mac", "non per Windows"), ("Futuro", "richiede un Rack più nuovo"),
                              ("Pari", "installato, ma senza questo modulo"), ("Ignoto", "fuori dal catalogo")]
    assert proposta.slug == ["Libero", "Mio", "Vecchio"]
    assert mancanti.testo(proposta).split("\n") == [
        "La patch usa moduli di plugin che non sono installati.",
        "Da installare: Libero, Mio.",
        "Da aggiornare: Vecchio, dalla 2.0.5 alla 2.1.0.",
        "Non si installano da soli: Caro, a pagamento; Mac, non per Windows; Futuro, richiede un Rack più nuovo; "
        "Pari, installato, ma senza questo modulo; Ignoto, fuori dal catalogo.",
        "Li installo adesso?"]


def test_core_non_si_cerca_nel_catalogo():
    """Dalla 2.11.1, issue 13: Core è dentro Rack, e nel catalogo di VCV risulta non per Windows."""
    catalogo = {**CATALOGO, "Core": {"name": "VCV Core", "version": "2.6.6", "arches": []}}
    proposta = mancanti.proposta(["Core Futuro", "Libero Osc"], catalogo, PRESENTI, None, "2.6.6")
    assert [v.slug for v in proposta.da_installare] == ["Libero"]
    assert proposta.altri == [("Core", "fa parte di Rack, e il Rack installato non ha questo modulo")]
    # Dalla 2.14.0 anche SoundClay ha un modulo suo, che il catalogo non conosce.
    proposta = mancanti.proposta(["SoundClay Futuro"], catalogo, PRESENTI, None, "2.6.6")
    assert proposta.slug == [] and proposta.altri == [("SoundClay", "la patch usa un modulo di un SoundClay più nuovo")]


def test_senza_account_e_senza_niente_da_installare():
    # Senza account, Mio è a pagamento come gli altri: niente domanda, solo l'avviso.
    proposta = mancanti.proposta(["Mio Filtro", "Caro Eco"], CATALOGO, {}, None, "2.6.6")
    assert proposta.slug == []
    assert mancanti.testo(proposta).split("\n") == ["La patch usa moduli di plugin che non sono installati.",
                                                    "Non si installano da soli: Mio, a pagamento; Caro, a pagamento."]
    proposta = mancanti.proposta(["Libero Osc"], CATALOGO, {}, None, "2.6.6")
    assert mancanti.testo(proposta).split("\n")[-1] == "Lo installo adesso?"
