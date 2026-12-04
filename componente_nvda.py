"""Il componente di NVDA per SoundClay: qui il lato di SoundClay.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026, nella 0.17.0, chiesto da Gabriele.

Il componente sta nella cartella nvda_addon e viaggia col programma: la voce Installa il componente
per NVDA, nel menu Aiuto, ne fa il pacchetto e lo apre, e NVDA chiede se installarlo. Il dialogo
col componente è ComponenteNVDA di GBUtils, comune ai programmi di Gabriele: SoundClay segna le
sue aree con la proprietà di finestra SoundClay.area, GRIGLIA o DISPLAY, e il componente, quando
le prende, ci scrive SoundClay.nvda. Con il componente attivo la griglia annuncia la casa subito,
perché NVDA tace dopo le frecce, e l'area Display non manda più la riga alla barra come messaggio:
l'avviso di testo cambiato basta perché la barra la rilegga.
"""

import percorsi

GRIGLIA = 1
DISPLAY = 2


def componente():
    """Il ComponenteNVDA di SoundClay, con la cartella calcolata ora."""
    from GBUtils import ComponenteNVDA
    return ComponenteNVDA("SoundClay", percorsi.cartella_componente_nvda())
