"""Prove del componente di NVDA per SoundClay: il pacchetto, e il codice del componente caricato
con dei moduli di NVDA finti. Rilievo M14 della revisione 1.

Il componente gira dentro NVDA, e i suoi import, api, braille, NVDAObjects e gli altri, fuori da
NVDA non ci sono: qui si mettono al loro posto dei moduli finti, quanto basta per caricarlo, e
le chiamate a Windows si sostituiscono con un dizionario. Quello che fa con NVDA vero, la voce
che tace e la barra che segue, resta al collaudo.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Fable 5.2).
"""

import importlib.util
import os
import sys
import types
import zipfile

import pytest

import componente_nvda
import percorsi

MODULI_DI_NVDA = ("api", "braille", "globalPluginHandler", "globalVars", "review", "logHandler", "NVDAObjects", "NVDAObjects.behaviors")


@pytest.fixture
def plugin(monkeypatch):
    """Il modulo del componente, caricato con NVDA finto e con le proprietà di finestra in un dizionario."""
    chiamate = []
    finti = {nome: types.ModuleType(nome) for nome in MODULI_DI_NVDA}

    class NVDAObject:
        def _caretScriptPostMovedHelper(self, speakUnit, *args, **kwargs):
            chiamate.append(("cursore", speakUnit, args))

    class EditableTextWithAutoSelectDetection(NVDAObject):
        pass

    class PluginDiBase:
        def terminate(self):
            chiamate.append(("terminate",))

    class Gestore:
        def handleUpdate(self, oggetto):
            chiamate.append(("barra", oggetto))

        def handleCaretMove(self, oggetto):
            chiamate.append(("barra_al_cursore", oggetto))
    finti["NVDAObjects"].NVDAObject = NVDAObject
    finti["NVDAObjects.behaviors"].EditableTextWithAutoSelectDetection = EditableTextWithAutoSelectDetection
    finti["globalPluginHandler"].GlobalPlugin = PluginDiBase
    finti["globalVars"].appArgs = types.SimpleNamespace(secure=False)
    finti["logHandler"].log = types.SimpleNamespace(debugWarning=lambda *a, **k: chiamate.append(("registro", a[0])))
    finti["braille"].handler = Gestore()
    finti["api"].getFocusObject = lambda: None
    finti["review"].handleCaretMove = lambda oggetto: chiamate.append(("esplorazione_al_cursore", oggetto))
    for nome, modulo in finti.items():
        monkeypatch.setitem(sys.modules, nome, modulo)
    percorso = os.path.join(percorsi.cartella_componente_nvda(), "globalPlugins", "soundclay.py")
    specifica = importlib.util.spec_from_file_location("soundclay_componente_in_prova", percorso)
    modulo = importlib.util.module_from_spec(specifica)
    specifica.loader.exec_module(modulo)
    proprieta = {}
    monkeypatch.setattr(modulo, "_GetPropW", lambda finestra, nome: proprieta.get((finestra, nome)))
    monkeypatch.setattr(modulo, "_SetPropW", lambda finestra, nome, valore: proprieta.__setitem__((finestra, nome), valore) or True)
    monkeypatch.setattr(modulo, "_RemovePropW", lambda finestra, nome: proprieta.pop((finestra, nome), None))
    monkeypatch.setattr(modulo, "_IsWindow", lambda finestra: finestra != 999)
    modulo.proprieta, modulo.chiamate, modulo.finti = proprieta, chiamate, finti
    return modulo


def _controllo(finestra=10, classe="RICHEDIT50W", applicazione="soundclay"):
    return types.SimpleNamespace(windowClassName=classe, windowHandle=finestra, appModule=types.SimpleNamespace(appName=applicazione))


def test_il_pacchetto_del_componente(tmp_path):
    componente = componente_nvda.componente()
    pacchetto = componente.crea_il_pacchetto(str(tmp_path))
    versione = componente.versione()
    assert os.path.basename(pacchetto) == f"soundclay-{versione}.nvda-addon"
    with zipfile.ZipFile(pacchetto) as archivio:
        nomi = archivio.namelist()
        manifesto = archivio.read("manifest.ini").decode("utf-8")
        codice = archivio.read("globalPlugins/soundclay.py").decode("utf-8")
    assert sorted(nomi) == ["COPYING.txt", "globalPlugins/soundclay.py", "manifest.ini"]
    assert "name = soundclay" in manifesto and f"version = {versione}" in manifesto
    # I segni del componente sono quelli che SoundClay scrive sulle sue aree.
    for segno in ("SoundClay.area", "SoundClay.nvda"):
        assert f'"{segno}"' in codice
    compile(codice, "globalPlugins/soundclay.py", "exec")


def test_i_valori_delle_aree_sono_gli_stessi(plugin):
    assert (plugin.GRIGLIA, plugin.DISPLAY) == (componente_nvda.GRIGLIA, componente_nvda.DISPLAY)


def test_area_riconosciuta_solo_dove_soundclay_la_segna(plugin):
    assert plugin._area_di(_controllo()) == 0
    plugin.proprieta[(10, plugin.PROPRIETA)] = plugin.GRIGLIA
    assert plugin._area_di(_controllo()) == plugin.GRIGLIA
    plugin.proprieta[(10, plugin.PROPRIETA)] = plugin.DISPLAY
    assert plugin._area_di(_controllo(applicazione="python")) == plugin.DISPLAY
    # Un altro tipo di controllo, un altro programma, un valore che non è un'area, nessuna finestra.
    assert plugin._area_di(_controllo(classe="Edit")) == 0
    assert plugin._area_di(_controllo(applicazione="notepad")) == 0
    plugin.proprieta[(10, plugin.PROPRIETA)] = 7
    assert plugin._area_di(_controllo()) == 0
    assert plugin._area_di(_controllo(finestra=0)) == 0
    # Un controllo che inciampa mentre lo si guarda non ferma NVDA: va nel registro.
    plugin.proprieta[(10, plugin.PROPRIETA)] = plugin.GRIGLIA
    rotto = types.SimpleNamespace(windowClassName="RICHEDIT50W", windowHandle=10)
    assert plugin._area_di(rotto) == 0
    assert plugin.chiamate[-1] == ("registro", "SoundClay: area non letta")


def test_classi_sovrapposte_e_segno_di_presenza(plugin):
    componente = plugin.GlobalPlugin()
    plugin.proprieta[(10, plugin.PROPRIETA)] = plugin.GRIGLIA
    plugin.proprieta[(11, plugin.PROPRIETA)] = plugin.DISPLAY
    classi = ["base"]
    componente.chooseNVDAObjectOverlayClasses(_controllo(10), classi)
    assert classi == [plugin.GrigliaDiSoundClay, "base"]
    classi = ["base"]
    componente.chooseNVDAObjectOverlayClasses(_controllo(11), classi)
    assert classi == [plugin.AreaDiSoundClay, "base"]
    # Il segno di presenza porta il processo di NVDA, qui questo.
    assert plugin.proprieta[(10, plugin.PRESENZA)] == os.getpid()
    assert plugin.proprieta[(11, plugin.PRESENZA)] == os.getpid()
    # Un controllo che non è di SoundClay resta com'è, senza segno.
    classi = ["base"]
    componente.chooseNVDAObjectOverlayClasses(_controllo(12), classi)
    assert classi == ["base"] and (12, plugin.PRESENZA) not in plugin.proprieta
    # Alla chiusura di NVDA i segni si tolgono, e SoundClay torna a fare da sé.
    componente.terminate()
    assert (10, plugin.PRESENZA) not in plugin.proprieta and (11, plugin.PRESENZA) not in plugin.proprieta
    assert plugin.chiamate[-1] == ("terminate",)


def test_niente_nelle_schermate_protette(plugin):
    plugin.finti["globalVars"].appArgs.secure = True
    plugin.proprieta[(10, plugin.PROPRIETA)] = plugin.GRIGLIA
    classi = ["base"]
    plugin.GlobalPlugin().chooseNVDAObjectOverlayClasses(_controllo(10), classi)
    assert classi == ["base"] and (10, plugin.PRESENZA) not in plugin.proprieta


def test_le_aree_chiuse_escono_dall_elenco(plugin):
    componente = plugin.GlobalPlugin()
    # 999 è la finestra che _IsWindow non riconosce più.
    for finestra in (999, 10):
        plugin.proprieta[(finestra, plugin.PROPRIETA)] = plugin.DISPLAY
        componente.chooseNVDAObjectOverlayClasses(_controllo(finestra), [])
    assert componente._segnate == {10}


def test_la_griglia_tace_e_segue_il_cursore(plugin):
    griglia = plugin.GrigliaDiSoundClay()
    griglia._caretScriptPostMovedHelper("riga", "altro")
    # NVDA aggiorna barra e cursore di esplorazione, ma senza un'unità da leggere non parla.
    assert plugin.chiamate[-1] == ("cursore", None, ("altro",))
    plugin.chiamate.clear()
    # Il testo cambia mentre la griglia ha il fuoco: barra ed esplorazione tornano al cursore.
    plugin.finti["api"].getFocusObject = lambda: griglia
    griglia.event_valueChange()
    assert plugin.chiamate == [("barra_al_cursore", griglia), ("esplorazione_al_cursore", griglia), ("barra", griglia)]
    # Senza il fuoco, solo la barra rilegge.
    plugin.chiamate.clear()
    plugin.finti["api"].getFocusObject = lambda: None
    griglia.event_valueChange()
    assert plugin.chiamate == [("barra", griglia)]


def test_il_display_rilegge_la_barra_senza_spostare(plugin):
    display = plugin.AreaDiSoundClay()
    display.event_valueChange()
    assert plugin.chiamate == [("barra", display)]

    def inciampa(oggetto):
        raise RuntimeError("barra spenta")
    plugin.finti["braille"].handler.handleUpdate = inciampa
    display.event_valueChange()
    assert plugin.chiamate[-1] == ("registro", "SoundClay: barra non aggiornata")
