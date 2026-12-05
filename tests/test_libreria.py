"""Prove del gestore della libreria, senza rete.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import io
import json
import os
import tarfile

import pytest

import file_json
import libreria


def _pacchetto(percorso, cartella_radice, versione="2.1.0", extra=None):
    with tarfile.open(percorso, "w:zst") as tar:
        contenuto = json.dumps({"slug": cartella_radice, "version": versione, "name": cartella_radice}).encode()
        voce = tarfile.TarInfo(f"{cartella_radice}/plugin.json")
        voce.size = len(contenuto)
        tar.addfile(voce, io.BytesIO(contenuto))
        for nome in extra or ():
            dati = b"x"
            voce = tarfile.TarInfo(nome)
            voce.size = len(dati)
            tar.addfile(voce, io.BytesIO(dati))


def _plugin(cartella, slug, versione):
    os.makedirs(os.path.join(cartella, slug))
    with open(os.path.join(cartella, slug, "plugin.json"), "w", encoding="utf-8") as f:
        json.dump({"slug": slug, "version": versione, "name": slug.upper()}, f)


def test_versioni():
    assert libreria.piu_nuova("2.10.0", "2.9.9")
    assert not libreria.piu_nuova("2.1.0", "2.1.0")
    assert libreria.piu_nuova("2.1.0", "2.0.12")
    assert libreria.piu_nuova("2.6.4", "2.6")


def test_installati_e_stati(tmp_path):
    _plugin(tmp_path, "Vecchio", "2.0.0")
    _plugin(tmp_path, "Pari", "2.3.0")
    _plugin(tmp_path, "Locale", "2.0.0")
    os.makedirs(tmp_path / ".soundclay_nuovo_Vecchio" / "Vecchio")
    os.makedirs(tmp_path / "Vuota")
    presenti = libreria.installati(str(tmp_path))
    assert sorted(presenti) == ["Locale", "Pari", "Vecchio"]
    catalogo = {
        "Vecchio": {"name": "Vecchio", "version": "2.1.0", "arches": ["win-x64"]},
        "Pari": {"name": "Pari", "version": "2.3.0", "arches": ["win-x64"]},
        "Libero": {"name": "Libero", "version": "2.0.0", "arches": ["win-x64"]},
        "Caro": {"name": "Caro", "version": "2.0.0", "arches": ["win-x64"], "premium": True},
        "Mio": {"name": "Mio", "version": "2.0.0", "arches": ["win-x64"], "premium": True},
        "Mac": {"name": "Mac", "version": "2.0.0", "arches": ["mac-arm64"]},
        "Futuro": {"name": "Futuro", "version": "2.0.0", "arches": ["win-x64"], "minRackVersion": "2.9.0"},
        "SoundClay": {"name": "SoundClay", "version": "2.1.0", "arches": ["win-x64"]},
    }
    voci = {v.slug: v for v in libreria.elenco(catalogo, presenti, {"Mio": True, "Vecchio": True})}
    assert "SoundClay" not in voci
    assert voci["Vecchio"].stato == libreria.AGGIORNABILE
    assert voci["Pari"].stato == libreria.INSTALLATO
    assert voci["Locale"].stato == libreria.SOLO_QUI
    assert voci["Libero"].stato == libreria.GRATUITO
    assert voci["Caro"].stato == libreria.A_PAGAMENTO
    assert voci["Mio"].stato == libreria.DA_SCARICARE
    assert voci["Mac"].stato == libreria.NON_PER_WINDOWS
    assert voci["Futuro"].stato == libreria.RACK_TROPPO_VECCHIO
    senza_account = {v.slug: v for v in libreria.elenco(catalogo, presenti)}
    assert senza_account["Libero"].posseduto is None
    assert libreria.riepilogo(voci.values())[libreria.INSTALLATO] == 1


def test_estrai_sostituisce_il_vecchio(tmp_path):
    _plugin(tmp_path, "Bogaudio", "2.0.0")
    (tmp_path / "Bogaudio" / "orfano.txt").write_text("vecchio")
    pacchetto = tmp_path / "p.vcvplugin"
    _pacchetto(pacchetto, "Bogaudio", "2.1.0", ["Bogaudio/res/pannello.svg"])
    finale = libreria.estrai_pacchetto(str(pacchetto), str(tmp_path), "Bogaudio")
    assert libreria.installati(str(tmp_path))["Bogaudio"]["versione"] == "2.1.0"
    assert not os.path.exists(os.path.join(finale, "orfano.txt"))
    assert os.path.isfile(os.path.join(finale, "res", "pannello.svg"))
    assert sorted(os.listdir(tmp_path)) == ["Bogaudio", "p.vcvplugin"]


def test_estrai_riprova_se_windows_nega_l_accesso(tmp_path, monkeypatch):
    """Rilievo B23: la cartella appena estratta, per un momento, Windows non la lascia rinominare,
    finché l'antivirus la legge. Si riprova, e l'installazione riesce; se il rifiuto dura, come con
    Rack aperto, l'errore arriva e il plugin vecchio torna al suo posto."""
    _plugin(tmp_path, "Bogaudio", "2.0.0")
    pacchetto = tmp_path / "p.vcvplugin"
    _pacchetto(pacchetto, "Bogaudio", "2.1.0", ["Bogaudio/res/pannello.svg"])
    vera, rifiuti, pause, sonno = os.replace, [3], [], file_json.time.sleep

    def negata(da, a):
        # Si nega solo l'arrivo della cartella nuova al posto del plugin.
        if os.path.basename(os.path.dirname(da)).startswith(".soundclay_nuovo_") and rifiuti[0] > 0:
            rifiuti[0] -= 1
            raise PermissionError(5, "Accesso negato", da)
        vera(da, a)

    def pausa(secondi):
        # Finiti i rifiuti finti, Windows può negare davvero lo spostamento, finché l'antivirus
        # legge la cartella appena estratta: una pausa vera, breve, gli dà il tempo di finire.
        pause.append(secondi)
        sonno(0.05)
    monkeypatch.setattr(file_json.os, "replace", negata)
    monkeypatch.setattr(file_json.time, "sleep", pausa)
    libreria.estrai_pacchetto(str(pacchetto), str(tmp_path), "Bogaudio")
    assert libreria.installati(str(tmp_path))["Bogaudio"]["versione"] == "2.1.0"
    # Almeno le tre dei rifiuti finti; di più, se Windows ci ha messo del suo.
    assert len(pause) >= 3 and set(pause) == {file_json.PAUSA_FRA_I_TENTATIVI}
    assert sorted(os.listdir(tmp_path)) == ["Bogaudio", "p.vcvplugin"]
    # Un rifiuto che non passa: l'errore, e la 2.1.0 di prima resta dov'era.
    _pacchetto(pacchetto, "Bogaudio", "2.2.0", ["Bogaudio/res/pannello.svg"])
    rifiuti[0], pause[:] = 1000, []
    with pytest.raises(libreria.ErroreLibreria, match="non si sostituisce"):
        libreria.estrai_pacchetto(str(pacchetto), str(tmp_path), "Bogaudio")
    assert len(pause) == file_json.TENTATIVI_DI_SPOSTAMENTO - 1
    assert libreria.installati(str(tmp_path))["Bogaudio"]["versione"] == "2.1.0"
    assert sorted(os.listdir(tmp_path)) == ["Bogaudio", "p.vcvplugin"]


def test_estrai_rifiuta_pacchetti_strani(tmp_path):
    _plugin(tmp_path, "Bogaudio", "2.0.0")
    altro = tmp_path / "altro.vcvplugin"
    _pacchetto(altro, "Altro")
    with pytest.raises(libreria.ErroreLibreria):
        libreria.estrai_pacchetto(str(altro), str(tmp_path), "Bogaudio")
    fuga = tmp_path / "fuga.vcvplugin"
    _pacchetto(fuga, "Bogaudio", extra=["Bogaudio/../../fuori.txt"])
    with pytest.raises(libreria.ErroreLibreria):
        libreria.estrai_pacchetto(str(fuga), str(tmp_path), "Bogaudio")
    assert not (tmp_path.parent / "fuori.txt").exists()
    assert libreria.installati(str(tmp_path))["Bogaudio"]["versione"] == "2.0.0"
    assert not [n for n in os.listdir(tmp_path) if n.startswith(".soundclay_")]


def test_token(tmp_path):
    segreti = str(tmp_path / "settings" / "secrets.json")
    assert libreria.carica_token(segreti) == ""
    libreria.salva_token(segreti, "abc")
    assert libreria.carica_token(segreti) == "abc"
    (tmp_path / "settings" / "secrets.json.danneggiato-20261203-120000").write_text("{}")
    (tmp_path / "settings" / "secrets.json.x1.tmp").write_text("{}")
    libreria.salva_token(segreti, "")
    assert libreria.carica_token(segreti) == ""
    assert libreria.togli_copie_dei_segreti(segreti) == 2
    assert os.listdir(tmp_path / "settings") == ["secrets.json"]


def test_token_del_rack_normale(tmp_path):
    assert libreria.token_del_rack_normale(str(tmp_path)) == ""
    (tmp_path / "settings.json").write_text('{"token": "t1"}', encoding="utf-8")
    assert libreria.token_del_rack_normale(str(tmp_path)) == "t1"
    (tmp_path / "settings.json").write_text("guasto", encoding="utf-8")
    assert libreria.token_del_rack_normale(str(tmp_path)) == ""
    assert os.listdir(tmp_path) == ["settings.json"]


def test_nome_utente():
    assert libreria.nome_utente({"user": {"name": "Gab"}}) == "Gab"
    assert libreria.nome_utente({"email": "x@y"}) == "x@y"
    assert libreria.nome_utente(None) == ""


def test_pulisci_lavori(tmp_path):
    os.makedirs(tmp_path / ".soundclay_nuovo_A")
    (tmp_path / ".soundclay_A-2.0.0-win-x64.vcvplugin").write_bytes(b"")
    _plugin(tmp_path, "A", "2.0.0")
    assert libreria.pulisci_lavori(str(tmp_path)) == 2
    assert os.listdir(tmp_path) == ["A"]


def test_nomi_sicuri():
    """Rilievo B6: slug e versioni arrivano dal server ed entrano nei percorsi."""
    for buono in ("Fundamental", "SurgeXTRack", "Bidoo", "dbRackModules", "AS", "2.6.4", "2.0.0-beta.1", "a_b-c"):
        assert libreria.nome_sicuro(buono), buono
    for cattivo in ("", "..", "../Altro", "a/b", "a\b", "C:", ".nascosto", "a..b", "nome con spazi", "x" * 101, None, 7):
        assert not libreria.nome_sicuro(cattivo), cattivo


def test_installare_rifiuta_slug_e_versioni_che_escono_dalla_cartella(tmp_path, monkeypatch):
    scaricati = []
    monkeypatch.setattr(libreria, "scarica_pacchetto", lambda *a, **o: scaricati.append(a))
    for slug, versione in (("../Fuori", "2.0.0"), ("Buono", "../../2.0.0"), ("a/b", "2.0.0")):
        with pytest.raises(libreria.ErroreLibreria, match="non validi"):
            libreria.installa("gettone", slug, versione, str(tmp_path / "plugin"))
    assert scaricati == [] and not (tmp_path / "plugin").exists()
    with pytest.raises(libreria.ErroreLibreria, match="non validi"):
        libreria.estrai_pacchetto(str(tmp_path / "x.vcvplugin"), str(tmp_path), "..")


def test_risposte_del_server_con_la_forma_sbagliata(monkeypatch):
    """Rilievo B6: una risposta che non ha la forma attesa è un errore della libreria, detto, e
    una voce guasta del catalogo si salta."""
    risposte = iter([["non", "un", "oggetto"], {"manifests": "testo"},
                     {"manifests": {"Buono": {"name": "Buono"}, "../Fuori": {"name": "x"}, "Guasto": "non un manifesto"}},
                     {"modules": ["lista"]},
                     {"modules": {"Tutto": True, "Scelti": ["A", "B"], "Strano": 7, "../Fuori": True}},
                     {}])
    monkeypatch.setattr(libreria, "richiesta", lambda *a, **o: next(risposte))
    for _giro in range(2):
        with pytest.raises(libreria.ErroreLibreria, match="non capisce"):
            libreria.manifesti()
    assert libreria.manifesti() == {"Buono": {"name": "Buono"}}
    with pytest.raises(libreria.ErroreLibreria, match="non capisce"):
        libreria.posseduti("gettone")
    assert libreria.posseduti("gettone") == {"Tutto": True, "Scelti": {"A", "B"}, "Strano": set()}
    assert libreria.posseduti("gettone") == {}
