"""Gli effetti sonori di SoundClay: un suono per ogni evento, con Acusticator di GBUtils.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 4 dicembre 2026, per la decisione della tappa 6: suoni brevi di conferma e di errore,
dalla collezione comune, distinti per evento, che Gabriele ascolta prima che entrino nel programma.

La mappa serve all'ascolto, strumenti/ascolta_suoni.py, e dalla 0.20.0 al programma: la finestra
principale, il Fronte e la tastiera virtuale suonano l'evento appena succede, prima della voce.
Ogni evento ha il suo preset, e nessun preset serve due eventi; nessuno è un'onda quadra. I preset
vengono tutti dalla collezione condivisa di GBUtils, e dalla V326 hanno la firma di SoundClay, in
usato_da. La registrazione ha la sua coppia, acceso e
spento, chiesta da Gabriele: la spia rossa che si accende e quella che si spegne.

Dopo il primo ascolto, il 4 dicembre 2026, Gabriele ha scartato tre suoni: spugna per il preset
nuovo, annullato per l'oggetto rimesso a posto, troppo aggressivo, e campanellino per la scheda
assente, che ha voluto invece per Invio che apre la scrittura di un valore, al posto di concluso.
I tre nuovi li ha approvati al secondo ascolto, lo stesso giorno.
"""

import sys

# I gruppi, nell'ordine dell'ascolto: per ogni evento il preset e l'azione detta a parole.
GRUPPI = (
    ("Rack e preset", {
        "rack_pronto": ("partenza", "Rack è partito e la griglia suona"),
        "rack_non_avviato": ("rifiuto", "Rack non parte"),
        "rack_caduto": ("soffio_che_si_ferma", "Rack è caduto mentre lavorava"),
        "scheda_assente": ("orecchio_che_cerca", "la scheda audio ricordata non c'è"),
        "azione_impossibile": ("avviso_di_sistema", "un comando che ora non si può fare, come la tastiera senza Rack"),
        "preset_nuovo": ("nastro_che_riparte", "Ctrl+N, la griglia pulita di un preset nuovo"),
        "preset_aperto": ("due_ante_che_si_aprono", "Ctrl+O, un preset o un esempio aperto"),
        "preset_salvato": ("written_ok", "Ctrl+S, il preset salvato"),
        "preset_non_salvato": ("mess_salvataggio_non_riuscito", "il preset non si è salvato"),
    }),
    ("La griglia", {
        "oggetto_posato": ("carta_giocata", "un modulo posato in una casa"),
        "oggetto_tolto": ("espelli", "Canc, l'oggetto tolto dalla griglia"),
        "oggetto_sollevato": ("carta_pescata", "Spazio, l'oggetto sollevato per spostarlo"),
        "sollevamento_annullato": ("scendi", "Esc, l'oggetto sollevato rimesso dov'era"),
        "oggetto_spinto": ("grosse_biglie", "Ctrl+frecce, l'oggetto spostato spinge quelli attaccati"),
        "bordo": ("Coccodrillino", "le frecce arrivano al bordo della griglia"),
        "griglia_allargata": ("banda_che_si_allarga", "la griglia si allarga da una parte"),
        "griglia_compattata": ("soundclay_griglia_compattata", "Backspace, la griglia compattata"),
        "bordi_puliti": ("soundclay_bordi_puliti", "Ctrl+Backspace, le file vuote tolte dai bordi"),
        "oggetto_copiato": ("soundclay_oggetto_copiato", "Ctrl+C, l'oggetto copiato"),
    }),
    ("I cavi", {
        "capo_in_mano": ("folata_verso_destra", "Ctrl+Invio, il capo di un cavo preso in mano"),
        "cavo_collegato": ("controllo_ok", "Shift+Invio, il cavo collegato"),
        "cavo_sostituito": ("cambio_direzione", "il cavo nuovo prende il posto di uno vecchio"),
        "cavo_tolto": ("due_cadute_di_quinta", "un cavo tolto, con Canc o Ctrl+Canc"),
        "capo_lasciato": ("soffio_che_rallenta", "Esc, il capo in mano lasciato"),
        "cavo_gia_presente": ("sonar_con_due_echi", "le due porte erano già collegate, e non cambia niente"),
    }),
    ("Il Fronte", {
        "pulsante_premuto": ("Digitazione", "Spazio, un pulsante del modulo premuto"),
        "valore_scritto": ("campanellino", "Invio, si apre la scrittura a mano di un valore"),
        "valore_iniziale": ("filtri_azzerati", "Alt+Invio, il parametro torna al valore iniziale"),
        "limite_parametro": ("colpo_d_impatto_5", "il parametro arriva al minimo o al massimo"),
        "voce_cambiata": ("il_gioco_spunta_a_met", "una scelta cambiata: porta, canale o voce del menu del modulo"),
    }),
    ("Suonare", {
        "registrazione_accesa": ("spia_che_si_accende", "Ctrl+Shift+R o F10, la registrazione parte"),
        "registrazione_spenta": ("spia_che_si_spegne", "Ctrl+Shift+R o F10, la registrazione si ferma"),
        "registrazione_non_riuscita": ("spia_che_si_affievolisce", "la registrazione non parte, per esempio senza file"),
        "latch_acceso": ("salita_ideale", "F9, il latch acceso"),
        "latch_spento": ("discesa_ideale", "F9, il latch spento"),
    }),
)

# Evento e preset, e evento e azione, senza i gruppi.
EVENTI = {evento: preset for _titolo, voci in GRUPPI for evento, (preset, _azione) in voci.items()}
AZIONI = {evento: azione for _titolo, voci in GRUPPI for evento, (_preset, azione) in voci.items()}


def _riproduci(preset, sync):
    """Il preset ad Acusticator. Le prove lo sostituiscono: lì non suona niente."""
    from GBUtils import Acusticator
    return Acusticator.play(preset, sync=sync)


def suona(evento, sync=False):
    """Suona il preset dell'evento. Vero se è partito. Un evento sconosciuto, un preset che manca o
    una scheda audio che non risponde non fermano il programma."""
    preset = EVENTI.get(evento)
    if preset is None:
        print(f"SoundClay: evento sonoro sconosciuto, {evento}", file=sys.stderr)
        return False
    try:
        return bool(_riproduci(preset, sync))
    except Exception as errore:  # noqa: BLE001 - un suono che non parte non deve far cadere un comando
        print(f"SoundClay: il suono {evento} non è partito: {errore}", file=sys.stderr)
        return False


def della_registrazione(dati, problema):
    """L'evento della risposta di registra: accesa, spenta, o non riuscita se c'è un problema o
    se nessun Recorder ha cambiato stato."""
    if problema is not None or not dati or not dati.get("quanti"):
        return "registrazione_non_riuscita"
    return "registrazione_accesa" if dati.get("accesa") else "registrazione_spenta"
