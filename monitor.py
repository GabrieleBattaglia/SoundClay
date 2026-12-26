"""I monitor nati con la 2.19.0, che riempiono la fila dei tasti funzione fino a F12: che cosa dicono.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 26 dicembre 2026, chiesto da Gabriele: tutti i comandi che dicono come vanno le cose, senza cambiare
niente, stanno in fila sui tasti funzione, F10 compreso, e quelli in più sugli stessi tasti coi modificatori.
Qui ci sono i testi di F10, i valori cambiati di un oggetto, e di F11, la scheda audio e gli apparecchi MIDI;
quelli di F8, i segnali, stanno in segnali.py. Senza wx.
"""

from lingua import _, plurale


def _cambiato(p):
    """Se il parametro non è al suo valore di partenza. Uno senza controllo sul pannello non conta. La soglia sta sotto
    il passo più fine del Fronte, un decimillesimo dell'intervallo, e sopra l'errore dei numeri di Rack."""
    valore, partenza = p.get("valore"), p.get("predefinito")
    if valore is None or partenza is None or p.get("sul_pannello") is False:
        return False
    minimo, massimo = p.get("min"), p.get("max")
    larga = massimo - minimo if minimo is not None and massimo is not None else 1.0
    return abs(valore - partenza) > max(1e-7, abs(larga) * 1e-5)


def testo_dei_valori(parametri, nome):
    """"2 valori cambiati. Frequency: 440 Hz. Pulse width: 30%.": nome(parametro) dà il nome da dire."""
    cambiati = [p for p in parametri if _cambiato(p)]
    if not cambiati:
        return _("Tutti i valori sono quelli iniziali.") if parametri else _("Non ha parametri.")
    righe = [f"{nome(p)}: {p.get('testo', '')}{p.get('unita', '')}." for p in cambiati]
    return " ".join([plurale(len(cambiati), "{n} valore cambiato.", "{n} valori cambiati."), *righe])


def testo_dell_audio(porta):
    """La scheda di una porta audio: "Altoparlanti, 48000 Hz, blocchi da 256 campioni"."""
    if not porta.get("nome_dispositivo"):
        return _("nessuna scheda audio")
    pezzi = [porta["nome_dispositivo"]]
    if porta.get("frequenza"):
        pezzi.append(f"{porta['frequenza']:g} Hz")
    if porta.get("blocco"):
        pezzi.append(plurale(porta["blocco"], "blocchi da {n} campione", "blocchi da {n} campioni"))
    return ", ".join(pezzi)


def testo_degli_apparecchi(audio, midi):
    """audio è un elenco di (oggetto detto con la casa, porta); midi quello degli apparecchi, coi campi nome e stato."""
    frasi = [f"{chi}: {testo_dell_audio(porta)}" for chi, porta in audio] or [_("Nella griglia non c'è una scheda audio")]
    for stato, frase in (("tastiera", _("Tastiera MIDI: {nomi}")), ("aperto", _("Per le mappature: {nomi}")),
                         ("occupato", _("Usati da un altro programma: {nomi}")), ("escluso", _("Lasciati agli altri programmi: {nomi}")), ("chiuso", _("Collegati, adesso non servono: {nomi}"))):
        nomi = list(dict.fromkeys(a["nome"] for a in midi if a["stato"] == stato))
        if nomi:
            frasi.append(frase.format(nomi=", ".join(nomi)))
    if not midi:
        frasi.append(_("Nessun apparecchio MIDI collegato"))
    return ". ".join(frasi) + "."
