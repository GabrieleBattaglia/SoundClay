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

Dalla 1.22.0, l'11 dicembre 2026, un suono per ogni evento che parlava soltanto: 43 nuovi, scelti
da ClaudIA nella collezione, o fatti a specchio di un preset che c'era, e approvati da Gabriele
all'ascolto alla cieca, uno alla volta. Due li ha voluti corretti: la tripletta di Ctrl+A più
morbida, senza scatti, e lo scintillio del colore di un cavo più lungo e meno acuto, perché si
perdeva. Restano muti le letture e i movimenti, come I, O, F3 o i passi di un parametro: il suono
dice che qualcosa è cambiato, la voce dice che cosa. Se un comando non riesce suona
azione_impossibile, NON_RIUSCITO: chi chiama annulla, o un comando sul modulo, riconosce così
l'esito che non è andato.

Dalla 1.24.0, il 14 dicembre 2026, i tre suoni della casa scritta con le lettere e le cifre, fatti
apposta e approvati da Gabriele al primo ascolto: il bip della prima lettera, le due note della
casa trovata e le tre note dell'errore. Dalla 3.4.0, chiesto da Gabriele, il bip e le due note dicono anche l'inizio e
la fine dell'attesa di F9, che guarda i LED per qualche secondo.

Dalla 2.0.0, il 21 dicembre 2026, i tre suoni di Chiedi alla AI, fatti apposta e approvati da
Gabriele al primo ascolto: la domanda partita mentre la AI pensa, la risposta arrivata e Configura
AI salvata. I cambi che fa la AI suonano come la stessa azione fatta a mano.

Dalla 2.9.0, il 23 dicembre 2026, i due bip di fine corsa della rotella di modulazione, basso a zero e
alto al massimo, molto morbidi perché arrivano mentre si suona: Gabriele li ha scelti all'ascolto fra
due coppie, il basso dell'una e l'alto dell'altra. Prima suonava il limite dei parametri.

Dalla 2.22.0, il 26 dicembre 2026, chiesti da Gabriele e scelti da lui all'ascolto: il cavo che si stacca è quello che
si collega, rovesciato, e il capo spostato è lo stacco e poi l'aggancio. Prima erano due suoni che non c'entravano.
"""

import sys

# I gruppi, nell'ordine dell'ascolto: per ogni evento il preset e l'azione detta a parole.
GRUPPI = (
    ("Rack e preset", {
        "rack_pronto": ("partenza", "Rack è partito e la griglia suona"),
        "rack_non_avviato": ("rifiuto", "Rack non parte"),
        "rack_caduto": ("soffio_che_si_ferma", "Rack è caduto mentre lavorava"),
        "rack_in_riavvio": ("soffio_che_riparte", "Riavvia Rack, nel menu Rack: Rack si chiude e riparte"),
        "rack_tarda": ("arpeggio_pensoso", "Rack tarda a partire, la prima volta dopo l'accensione"),
        "processore_sovraccarico": ("Mancano_10_secondi", "il processore sopra il 100%: l'audio gracchia"),
        "finestra_di_rack": ("mostra", "Rack ha aperto una finestra sua, per esempio per scegliere un file"),
        "nomi_in_aggiornamento": ("meteora_ramo_aggiornato", "Aggiorna i nomi dei moduli: comincia la rilettura"),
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
        "oggetto_sollevato": ("carta_pescata", "Spazio o Ctrl+X, l'oggetto sollevato o tagliato per spostarlo"),
        "sollevamento_annullato": ("scendi", "Esc, l'oggetto sollevato o tagliato resta dov'era"),
        "oggetto_spinto": ("grosse_biglie", "Ctrl+frecce, l'oggetto spostato spinge quelli attaccati"),
        "bordo": ("Coccodrillino", "le frecce arrivano al bordo della griglia"),
        "griglia_allargata": ("banda_che_si_allarga", "la griglia si allarga da una parte"),
        "griglia_compattata": ("soundclay_griglia_compattata", "Backspace, la griglia compattata"),
        "bordi_puliti": ("soundclay_bordi_puliti", "Ctrl+Backspace, le file vuote tolte dai bordi"),
        "oggetto_copiato": ("soundclay_oggetto_copiato", "Ctrl+C o Ctrl+Shift+C, l'oggetto copiato"),
        "oggetto_duplicato": ("doppio_tic_conferma", "Ctrl+D, l'oggetto duplicato a destra"),
        "oggetto_duplicato_coi_cavi": ("soundclay_duplicato_coi_cavi", "Ctrl+Shift+D, l'oggetto duplicato coi cavi in entrata"),
        "impostazioni_incollate": ("meteora_impostazione_cambiata", "Ctrl+V su un oggetto uguale, le impostazioni incollate"),
        "oggetto_selezionato": ("notifica_tramite_interfaccia_utente_3", "Ctrl+Spazio, l'oggetto entra nella selezione"),
        "oggetto_deselezionato": ("notifica_tramite_interfaccia_utente_2", "Ctrl+Spazio, l'oggetto esce dalla selezione"),
        "tutti_selezionati": ("soundclay_tutti_selezionati", "Ctrl+A, tutti gli oggetti selezionati"),
        "tutti_deselezionati": ("menu_triplicato_verso_il_basso_3", "Ctrl+Shift+A, la selezione svuotata"),
        "nome_dato": ("meteora_file_rinominato", "F2, l'oggetto prende un nome tuo"),
        "nome_tolto": ("soundclay_nome_tolto", "F2 col campo vuoto, l'oggetto torna al nome del modulo"),
        "casa_in_scrittura": ("soundclay_casa_in_scrittura", "una lettera comincia a scrivere una casa, come B3, o F9 comincia a guardare il Display"),
        "casa_raggiunta": ("soundclay_casa_raggiunta", "la casa scritta c'è, e il cursore ci va, o il Display chiesto con F9 è arrivato"),
        "casa_sbagliata": ("soundclay_casa_sbagliata", "la casa scritta non c'è, o è fuori dalla griglia"),
    }),
    ("Comandi sul modulo", {
        "oggetto_inizializzato": ("meteora_statistiche_azzerate", "Ctrl+Shift+T, l'oggetto inizializzato"),
        "valori_casuali": ("meteora_playlist_mescolata", "Ctrl+Alt+T, valori casuali all'oggetto"),
        "oggetto_spento": ("meteora_sottotitoli_spenti", "Ctrl+E, l'oggetto spento"),
        "oggetto_riacceso": ("meteora_sottotitoli_accesi", "Ctrl+E, l'oggetto riacceso"),
        "cavi_staccati": ("scudisciata", "Ctrl+U, staccati i cavi dell'oggetto"),
        "tutti_i_cavi_tolti": ("spugna", "Ctrl+Shift+U, tolti tutti i cavi della griglia"),
        "azione_annullata": ("tornello_time_machine", "Ctrl+Z, l'ultima azione annullata"),
        "azione_ripetuta": ("soffio_che_prende_velocita", "Ctrl+Y, l'azione annullata ripetuta"),
    }),
    ("I cavi", {
        "capo_in_mano": ("folata_verso_destra", "Ctrl+Invio, il capo di un cavo nuovo preso in mano"),
        "cavo_collegato": ("controllo_ok", "Shift+Invio o Ctrl+Shift+V, il cavo collegato"),
        "cavo_aggiunto": ("cambio_direzione", "un cavo arriva a un ingresso che ne aveva già altri, e si aggiunge"),
        "cavo_tolto": ("soundclay_cavo_staccato", "un cavo tolto, con Canc o Shift+Canc, o un suo capo tagliato con Ctrl+Shift+X"),
        "capo_lasciato": ("soffio_che_rallenta", "Esc, il capo in mano lasciato"),
        "cavo_gia_presente": ("sonar_con_due_echi", "le due porte erano già collegate, e non cambia niente"),
        "capo_spostato": ("soundclay_cavo_sostituito", "Shift+Invio o Ctrl+Shift+V, il capo di un cavo spostato su una porta libera"),
        "colore_cambiato": ("soundclay_colore_cambiato", "Colore, nel menu del cavo: il cavo cambia colore"),
    }),
    ("Le mappature", {
        "controllo_mappato": ("meteora_segnalibro_messo", "Ctrl+M, un parametro mappato a un controllo del controller"),
        "mappatura_tolta": ("meteora_segnalibro_tolto", "Ctrl+Shift+M o Canc sullo slot, la mappatura tolta"),
        "modulo_mappato": ("perfect_bonus", "Mappa un modulo intero, nel Fronte di MIDI-CAT o CV-MAP"),
        "cella_impostata": ("meteora_aggancio", "Invio su una cella di MIDI-CC o MIDI-Gate: il CC o la nota imparati"),
        "apprendimento_annullato": ("meteora_annullamento", "Esc mentre SoundClay aspetta il controller: niente mappato"),
    }),
    ("Il Fronte", {
        "pulsante_premuto": ("Digitazione", "Spazio, un pulsante del modulo premuto"),
        "valore_scritto": ("campanellino", "Invio, si apre la scrittura a mano di un valore"),
        "valore_iniziale": ("filtri_azzerati", "Alt+Invio, il parametro torna al valore iniziale"),
        "limite_parametro": ("colpo_d_impatto_5", "il parametro arriva al minimo o al massimo"),
        "voce_cambiata": ("il_gioco_spunta_a_met", "una scelta cambiata: porta, canale o voce del menu del modulo"),
        "testo_confermato": ("meteora_tag_cambiato", "Ctrl+Invio o Invio, il testo di un campo, come quello di Notes, confermato"),
    }),
    ("Suonare", {
        "registrazione_accesa": ("spia_che_si_accende", "Ctrl+Shift+R o F10, la registrazione parte"),
        "registrazione_spenta": ("spia_che_si_spegne", "Ctrl+Shift+R o F10, la registrazione si ferma"),
        "registrazione_non_riuscita": ("spia_che_si_affievolisce", "la registrazione non parte, per esempio senza file"),
        "latch_acceso": ("salita_ideale", "F9, il latch acceso"),
        "latch_spento": ("discesa_ideale", "F9, il latch spento"),
        "ottava_su": ("salto_del_gioco_1", "nella tastiera virtuale, l'ottava base sale"),
        "ottava_giu": ("soundclay_ottava_giu", "nella tastiera virtuale, l'ottava base scende"),
        "trasposizione_su": ("meteora_tono_su", "nella tastiera virtuale, la trasposizione sale di un semitono"),
        "trasposizione_giu": ("meteora_tono_giu", "nella tastiera virtuale, la trasposizione scende di un semitono"),
        "modulazione_a_zero": ("soundclay_modulazione_a_zero", "nella tastiera virtuale, la modulazione o una manopola arriva a zero, o una manopola alla velocità più bassa"),
        "modulazione_al_massimo": ("soundclay_modulazione_al_massimo", "nella tastiera virtuale, la modulazione o una manopola arriva al massimo, o una manopola alla velocità più alta"),
        "note_spente": ("meteora_bande_azzerate", "nella tastiera virtuale, tutte le note spente"),
        "tastiera_midi_scelta": ("meteora_scheda_tornata", "Tastiera MIDI, nel menu: la tastiera vera collegata"),
        "tastiera_midi_assente": ("meteora_scheda_sparita", "Tastiera MIDI, nel menu: nessuna tastiera vera, suona solo la virtuale"),
    }),
    ("Il menu Rack e l'aiuto", {
        "frequenza_del_motore": ("radio_fuori_sintonia", "Frequenza del motore, nel menu Rack: scelta una frequenza"),
        "fili_di_calcolo": ("quattro_passi_a_destra", "Fili di calcolo, nel menu Rack: scelto il numero di fili"),
        "cartella_rack_aperta": ("meteora_cartella_delle_registrazioni", "Apri la cartella utente di Rack, in Esplora risorse"),
        "rack_aggiornato": ("in_linea_ideale", "Cerca un aggiornamento di Rack: hai già l'ultima versione"),
        "rack_nuovo": ("jingle_scoperta", "Cerca un aggiornamento di Rack: c'è una versione nuova"),
        "manuale_aperto": ("meditimer_manuale", "Ctrl+F1, il manuale del modulo aperto nel browser"),
    }),
    ("Chiedi alla AI", {
        "ai_al_lavoro": ("soundclay_ai_al_lavoro", "la domanda è partita, dal campo o da un pulsante, e la AI pensa"),
        "ai_ha_risposto": ("soundclay_ai_ha_risposto", "la risposta della AI è arrivata nella finestra del dialogo"),
        "ai_configurata": ("soundclay_ai_configurata", "Configura AI, nel menu AI: la chiave e il modello salvati"),
    }),
)

# Il suono dei comandi che non riescono: chi riceve un esito lo confronta con questo.
NON_RIUSCITO = "azione_impossibile"

# Evento e preset, e evento e azione, senza i gruppi.
EVENTI = {evento: preset for _titolo, voci in GRUPPI for evento, (preset, _azione) in voci.items()}
AZIONI = {evento: azione for _titolo, voci in GRUPPI for evento, (_preset, azione) in voci.items()}


# Dalla 2.22.0, chiesto da Gabriele: il volume di tutti gli effetti, in percentuale, dalle Impostazioni. Al 100% suonano
# come sono stati approvati, a zero tacciono.
VOLUME_MASSIMO = 200
VOLUME_DI_PARTENZA = 100
_volume = VOLUME_DI_PARTENZA


def volume_valido(valore):
    """Il volume letto dalle impostazioni, o quello di partenza se manca o non è un numero buono."""
    buono = isinstance(valore, (int, float)) and not isinstance(valore, bool) and 0 <= valore <= VOLUME_MASSIMO
    return round(valore) if buono else VOLUME_DI_PARTENZA


def metti_il_volume(valore):
    global _volume
    _volume = volume_valido(valore)


def _scala(volume, quanto):
    """Il volume di una nota, un numero o una scivolata da un numero a un altro, per quanto; il motore arriva a 1."""
    if isinstance(volume, (tuple, list)):
        return type(volume)(_scala(v, quanto) for v in volume)
    return min(1.0, volume * quanto)


def _riproduci(preset, sync, volume=VOLUME_DI_PARTENZA):
    """Il preset ad Acusticator. Le prove lo sostituiscono: lì non suona niente. Il volume di play sposta la base a cui
    si sommano quelli delle note, e a volumi bassi le note più deboli sparirebbero: qui si scalano tutte insieme."""
    from GBUtils import Acusticator
    if volume == VOLUME_DI_PARTENZA:
        return Acusticator.play(preset, sync=sync)
    score, kind, adsr = Acusticator.preset(preset)
    if not score:
        return False
    # Ogni nota sono quattro valori: la nota, la durata, il panorama e il volume.
    score = [_scala(valore, volume / 100) if posto % 4 == 3 else valore for posto, valore in enumerate(score)]
    Acusticator(score, kind=kind, adsr=adsr, sync=sync)
    return True


def suona(evento, sync=False, volume=None):
    """Suona il preset dell'evento. Vero se è partito. Un evento sconosciuto, un preset che manca o
    una scheda audio che non risponde non fermano il programma. volume, in percentuale, serve a provarne uno; senza,
    vale quello delle Impostazioni."""
    preset = EVENTI.get(evento)
    if preset is None:
        print(f"SoundClay: evento sonoro sconosciuto, {evento}", file=sys.stderr)
        return False
    volume = _volume if volume is None else volume
    if not volume:
        return False
    try:
        return bool(_riproduci(preset, sync) if volume == VOLUME_DI_PARTENZA else _riproduci(preset, sync, volume))
    except Exception as errore:  # noqa: BLE001 - un suono che non parte non deve far cadere un comando
        print(f"SoundClay: il suono {evento} non è partito: {errore}", file=sys.stderr)
        return False


def della_registrazione(dati, problema):
    """L'evento della risposta di registra: accesa, spenta, o non riuscita se c'è un problema o
    se nessun Recorder ha cambiato stato."""
    if problema is not None or not dati or not dati.get("quanti"):
        return "registrazione_non_riuscita"
    return "registrazione_accesa" if dati.get("accesa") else "registrazione_spenta"
