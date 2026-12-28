"""Le prove con le finestre nascono su un desktop di Windows nascosto.

Sul modello di tests/conftest.py di Tornello: Windows dà il primo piano anche a una finestra mai
mostrata quando riceve il fuoco, e NVDA ne leggerebbe il titolo sullo schermo di Gabriele.
Prima che wx crei qualunque finestra, il filo principale passa su un desktop tutto suo. Se il
passaggio non riesce la suite non parte. Gli avvisi modali, che lì nessuno chiuderebbe, fanno
fallire la prova invece di fermarla per sempre.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import sys

import pytest

NOME_DEL_DESKTOP = "soundclay_prove"
GENERIC_ALL = 0x10000000
_DESKTOP = {}


def pytest_configure(config):
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.CreateDesktopW.restype = wintypes.HANDLE
    user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    user32.SetThreadDesktop.restype = wintypes.BOOL
    user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
    desktop = user32.CreateDesktopW(f"{NOME_DEL_DESKTOP}_{__import__('os').getpid()}", None, None, 0, GENERIC_ALL, None)
    if not desktop or not user32.SetThreadDesktop(desktop):
        raise pytest.UsageError(f"Le prove non partono: il desktop nascosto non si crea (errore {ctypes.get_last_error()}).")
    # La maniglia resta aperta finché il processo vive: chiusa, il desktop sparirebbe.
    _DESKTOP["maniglia"] = desktop


@pytest.fixture(scope="session")
def app_wx():
    import wx

    app = wx.App()
    yield app


@pytest.fixture
def senza_avvisi(monkeypatch):
    import wx

    def avviso(testo, *argomenti, **opzioni):
        pytest.fail(f"avviso modale inatteso: {testo}")
    monkeypatch.setattr(wx, "MessageBox", avviso)


@pytest.fixture(autouse=True)
def niente_browser(monkeypatch):
    """Una prova non apre mai il browser vero di chi la lancia."""
    import webbrowser

    def apre(url, *_argomenti, **_opzioni):
        pytest.fail(f"la prova apriva il browser: {url}")
    for nome in ("open", "open_new", "open_new_tab"):
        monkeypatch.setattr(webbrowser, nome, apre)
    # Nemmeno il manuale di SoundClay, che ha una strada sua, e non chiede alla rete se le pagine degli altri ci sono ancora.
    import manuali
    monkeypatch.setattr(manuali, "_apri_un_file", apre)
    monkeypatch.setattr(manuali, "_c_e_ancora", lambda url: pytest.fail(f"la prova andava in rete: {url}"))


@pytest.fixture(autouse=True)
def suonati(monkeypatch):
    """Nelle prove non suona niente: gli eventi che il programma suonerebbe si raccolgono in
    ordine, e una prova li può controllare chiedendo questa fixture."""
    import suoni

    eventi = []
    evento_del_preset = {preset: evento for evento, preset in suoni.EVENTI.items()}
    monkeypatch.setattr(suoni, "_riproduci", lambda preset, sync: eventi.append(evento_del_preset[preset]) or True)
    return eventi
