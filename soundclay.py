"""SoundClay, un'interfaccia accessibile per VCV Rack: il programma.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026 con la tappa 4.
"""

import wx

from finestra import Finestra


def main():
    app = wx.App()
    finestra = Finestra()
    finestra.Maximize()
    finestra.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
