"""La finestra dell'oggetto: Fronte e Retro.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nata il 4 dicembre 2026 con la tappa 6.

Si apre con Invio su un oggetto della griglia. La scheda Fronte: pannello, scelta all'apertura, è una lista nativa, una riga
per parametro, come "Frequency: 261.63 Hz". Destra e Sinistra cambiano di un passo, un centesimo
dell'intervallo, Shift di dieci passi, Ctrl di un decimo, Ctrl+Shift di un centesimo dalla 1.18.0;
Pagina su e Pagina giù di un decimo dell'intervallo; Home e Fine vanno al massimo e al minimo.
Invio fa scrivere il valore, Alt+Invio
rimette quello iniziale, Spazio preme i pulsanti, F2 dà un nome. Esc chiude. I parametri a scatti
e gli interruttori vanno di una posizione. Decisioni di Gabriele del 4 dicembre 2026. Dalla 1.4.6, issue 7,
i due tasti in alto, Home e Pagina su, alzano, e i due in basso abbassano: prima Home andava al
minimo, al contrario di Pagina su. È il verso della tastiera virtuale.

I parametri senza un controllo sul pannello non si vedono: Parametri nascosti, pulsante e voce del
menu contestuale, li elenca con una casella ciascuno, e la scelta si ricorda per quel modello.

Sotto i parametri, nel Fronte, l'area Display, in sola lettura, mostra quello che Rack sa dei
display del modulo, due volte al secondo: i testi delle caselle e delle etichette del pannello, le
luci col loro nome e, per le uscite collegate, il livello e la frequenza misurati dal modulo Bridge.
NVDA non legge da solo una riga che cambia e la barra braille la mostra solo dopo un tasto: quando
il cursore è su una riga cambiata, la riga va al braille come messaggio. Decisioni di Gabriele del
4 dicembre 2026; il componente di NVDA, come quello di Orologic, verrà dopo.

La scheda Retro: cavi è un albero nativo con Ingressi e Uscite e, sotto, le prese con i loro cavi;
F2 rinomina le prese, Canc toglie il cavo. I nomi delle schede li ha scelti Gabriele il 4 dicembre 2026.

Con Rack in funzione i parametri si leggono e si cambiano dal vivo, e il testo del valore lo
scrive Rack. Senza Rack la finestra lavora sui dati della cache dei nomi: i valori cambiati si
ricordano nell'oggetto e Rack li riceve quando riparte; il testo lo calcola SoundClay con la
formula predefinita di Rack, che per qualche modulo particolare può essere un po' diverso.

Dalla 0.10.0, nella tappa 9, i moduli con porte audio o MIDI, come Audio e MIDI-CV del Core, hanno
nel Fronte, dopo i parametri, una riga per ogni scelta: "Audio, driver: WASAPI", "Audio,
dispositivo: Altoparlanti", "MIDI in, canale: All channels". Invio apre il pop-up con le scelte
possibili; Destra e Sinistra passano alla seguente e alla precedente, Home e Fine alla prima e
all'ultima. Le scelte si leggono e si cambiano solo con Rack in funzione, col ponte 2.7.0; Rack le
tiene nei dati del modulo, e così vanno nei preset.

Dalla 1.2.0, chiesti da Gabriele il 6 dicembre 2026, tre tasti rapidi valgono in tutta la finestra,
sul Fronte come sul Retro, e parlano con la voce senza spostare il fuoco: I dice i cavi in entrata
e O quelli in uscita, solo le porte collegate, con la casa, l'oggetto e la porta dall'altra parte,
come nella griglia; D dice il Display. Si prendono nel gancio dei tasti, prima dei controlli: per
questo nell'elenco dei parametri e nell'albero delle prese le tre lettere non cercano più le voci
che cominciano così.

Dalla 1.9.0, voce 3 del piano preso da RackAccess, decisa con Gabriele il 10 dicembre 2026: in
fondo al Fronte c'è il menu del modulo, le voci che lo sviluppatore aggiunge al menu del tasto
destro, lette da Rack col ponte 2.13.0. Una riga di titolo, "Menu del modulo, 12 voci", apre con
Invio tutto il menu come un menu di Windows; seguono le righe, fatte da menu_modulo: le scelte,
che Destra e Sinistra scorrono, i sottomenu, le voci, i cursori e i campi. Le voci che il Fronte
ha già, scritte a mano in opzioni_moduli, non si ripetono. Una voce può aprire un dialogo di
Windows, che apre Rack: se la risposta tarda, la finestra avvisa.

Dalla 1.15.0, voce 9 del piano preso da RackAccess, decisa con Gabriele il 10 dicembre 2026: le
mappature MIDI. Ctrl+M su un parametro lo mappa a un CC col MIDI-Map della griglia, imparato
muovendo il controller o scritto, e Ctrl+Shift+M toglie la mappatura; la riga del parametro
mappato dice il CC, sempre. Il Fronte di MIDI-Map ha i suoi slot, dopo le righe del MIDI: Invio
sceglie il parametro e il CC, Canc lo toglie, e Mappa nuova ne aggiunge uno. MIDI-CC, MIDI-Gate,
CV-CC e CV-Gate hanno le loro sedici celle, che Invio fa imparare o scrivere.

Dalla 1.16.0 anche i mappatori di stoermelder: MIDI-CAT, che impara il CC o la nota, CV-MAP e
CV-PAM, che prendono il primo canale libero, e µMAP. Ctrl+M sceglie fra tutti i mappatori della
griglia, e su uno slot impara di nuovo il CC o la nota. Il menu dello slot ha le sue
impostazioni, come in Rack, tranne i LED e il CLK; il Fronte di MIDI-CAT e di CV-MAP mappa anche
un modulo intero, un parametro per slot.

Dalla 1.17.0, voce 10 del piano preso da RackAccess, decisa con Gabriele il 10 dicembre 2026: i
campi di testo del pannello, come quello del modulo Notes, letti col ponte 2.17.0. Ogni campo è
una riga dopo quelle delle porte audio e MIDI, che dice il nome e la prima riga del testo, come
"Testo: Basso acido, 3 righe"; Invio apre il testo intero, da leggere e da cambiare, in un
dialogo dove, nei campi a più righe, Ctrl+Invio conferma. Il Display li mostra ancora.
"""

import copy
import math
import re
import sys
import time

import wx

import campi_testo
import cavi as testi_cavi
import componente_nvda
import espansori
import espressioni
import griglia as g
import led
import manopole
import mappature
import menu_modulo
import nomi_personali
import opzioni_moduli
import playlist
import preset_moduli
import segnali
import storia
import suoni
from dal_vivo import IN_FUNZIONE, scelte_della_porta, testo_del_carico
from lingua import _, plurale
from numeri import leggibile

# Ogni quanto si rileggono i display, in millisecondi: due volte al secondo, scelto da Gabriele.
INTERVALLO_DISPLAY = 500
# Quanto si aspetta la misura delle prese, quando il Bridge ha appena cominciato a osservare.
ATTESA_DISPLAY = 400
ATTESE_DEI_LED = 25
# Aspettando che Rack crei un modulo appena posato: ogni quanti millisecondi si guarda, e per quante volte.
ATTESA_NASCITA, VOLTE_NASCITA = 100, 100
# La riga di titolo del menu del modulo, come riga scelta.
TITOLO_MENU = {"tipo": "titolo", "nome": ""}
# Dopo quanti millisecondi senza risposta a una voce del menu si avvisa che Rack ha aperto un
# dialogo.
AVVISO_DIALOGO = 2000

CENTESIMI = 100
DECIMI = 10
# Una manopola senza fine corsa, come il selettore dei programmi di Noise Plethora o le manopole
# delle sequenze di Impromptu, non ha minimo né massimo: i passi si misurano su questo intervallo,
# 0.1 con la freccia, 1 con Shift o con Pagina, 0.01 con Ctrl.
INTERVALLO_SENZA_LIMITI = 10
# I tasti rapidi della finestra, sul Fronte e sul Retro: i cavi in entrata, quelli in uscita e il
# Display, alla voce.
TASTI_RAPIDI = (ord("I"), ord("O"), ord("D"))
# Dalla 2.15.0, issue 18: la fila dei monitor, la stessa della griglia.
# Dalla 2.19.0 arriva a F12, e Shift+F8 dice i canali uno per uno.
MONITOR = tuple(range(wx.WXK_F3, wx.WXK_F12 + 1))
# Ogni quanti millisecondi si guarda se il brano chiesto al Player è partito.
ATTESA_DEL_BRANO = 150
# I comandi sul modulo, con Ctrl: per (tasto, Alt, Shift), come nella griglia.
COMANDI_SUL_MODULO = {(ord("T"), False, True): "inizializza", (ord("T"), True, False): "casuali", (ord("E"), False, False): "spegni",
                      (ord("U"), False, False): "stacca"}
# Una riga che finisce così ha già la sua pausa, e alla voce va senza il punto in più.
FINE_DI_FRASE = (".", "!", "?", ":", ";", "…")


def senza_etichette(parametro):
    """Un interruttore a due posizioni senza etichette, come Invert dell'LFO o i mute di Mutes:
    Rack non ne scrive il valore, e SoundClay dice acceso e spento. Chiesto da Gabriele il 9
    dicembre 2026, nella 1.6.1. I pulsanti, che tornano su da soli, hanno già la loro riga."""
    return ("posizioni" in parametro and not parametro["posizioni"] and (parametro.get("min") or 0) == 0
            and parametro.get("max") == 1)


def testo_del_valore(parametro, valore):
    """Il testo del valore come lo scriverebbe Rack, con la sua formula predefinita."""
    posizioni = parametro.get("posizioni") or []
    if posizioni:
        indice = math.floor(valore - (parametro.get("min") or 0))
        if 0 <= indice < len(posizioni):
            return posizioni[indice]
    if senza_etichette(parametro):
        return _("acceso") if valore >= 0.5 else _("spento")
    v = valore
    base = parametro.get("base") or 0
    try:
        if base < 0:
            # Il logaritmo di zero, come in Rack, è meno infinito: un livello chiuso è a -inf dB, non a 0.
            v = (math.log(v) if v else -math.inf) / math.log(-base)
        elif base > 0:
            v = base ** v
    except (ValueError, OverflowError, ZeroDivisionError):
        return str(valore)
    v = v * (parametro.get("moltiplicatore", 1) or 1) + (parametro.get("scarto") or 0)
    precisione = parametro.get("precisione", 5) or 5
    return f"{v + 0.0:.{precisione}g}"


def valore_dal_mostrato(parametro, mostrato):
    """Il contrario di testo_del_valore: dal numero nell'unità che si legge, 440 per gli hertz, a quello del parametro, con
    la formula di Rack. None se non esiste, come una frequenza negativa. I limiti non li guarda."""
    v = (mostrato - (parametro.get("scarto") or 0)) / (parametro.get("moltiplicatore", 1) or 1)
    base = parametro.get("base") or 0
    try:
        if base < 0:
            v = math.pow(-base, v)
        elif base > 0:
            # Zero, come in Rack, è il minimo: chi chiama lo porta nei limiti.
            v = (math.log(v) if v else -math.inf) / math.log(base)
    except (ValueError, OverflowError, ZeroDivisionError):
        return None
    return v


def valore_scritto(parametro, testo):
    """Il valore del parametro da un testo scritto a mano, senza Rack: il nome di una posizione, un numero, una nota o un
    conto. None se non si capisce."""
    posizioni = parametro.get("posizioni") or []
    for indice, nome in enumerate(posizioni):
        if nome.casefold() == testo.strip().casefold():
            return (parametro.get("min") or 0) + indice
    if posizioni:
        # Come in Rack: solo i nomi. Un c0 fra le ottave da C1 a C7 sarebbe preso per una nota.
        return None
    mostrato = espressioni.calcola(espressioni.preparata(testo, parametro.get("unita", "")))
    return None if mostrato is None else valore_dal_mostrato(parametro, mostrato)


_NUMERO = re.compile(r"-?\d+(?:\.\d+)?")


def lo_stesso_testo(parametro, testo):
    """Vero se quello scritto è, parola per parola, il valore che si legge, con l'unità o senza: è quello che il dialogo
    propone, confermato con Invio. Gli zeri in più e gli spazi non contano."""
    letto = str(parametro.get("testo") or testo_del_valore(parametro, parametro["valore"]))
    return leggibile(testo).strip().casefold() in (leggibile(t).strip().casefold() for t in (letto, letto + (parametro.get("unita") or "")))


def e_gia_cosi(parametro, testo):
    """Vero se quello che si è scritto è il valore che il parametro ha già, anche se detto in un altro modo: 220*2 per 440.
    Si guarda il testo che si legge, "Hard" o "440 Hz (~A4)": qualche modulo, come quelli di Bogaudio, ha una formula sua."""
    if lo_stesso_testo(parametro, testo):
        return True
    if parametro.get("posizioni"):
        return False
    letto, unita = str(parametro.get("testo") or testo_del_valore(parametro, parametro["valore"])), parametro.get("unita") or ""
    adesso = espressioni.calcola(letto)
    if adesso is None and (numero := _NUMERO.search(letto)):
        # "440 Hz (~A4)": l'unità sta nel testo, fra il numero e la parentesi.
        adesso, unita = float(numero[0]), unita or letto[numero.end():].split("(")[0]
    scritto = espressioni.calcola(espressioni.preparata(testo, unita))
    return None not in (scritto, adesso) and math.isclose(scritto, adesso, rel_tol=1e-4, abs_tol=1e-9)


def con_una_formula_sua(nato):
    """Vero se il modulo scrive il valore con una formula che SoundClay non conosce, come gli hertz di Bogaudio e quasi
    tutto Surge XT: lo si vede dal testo che Rack ha dato col valore di nascita, nella cache dei nomi. Senza Rack un numero
    scritto lì finirebbe a caso, quasi sempre a fondo corsa."""
    if nato.get("posizioni") or nato.get("base") or senza_etichette(nato):
        return False
    letto = _NUMERO.search(str(nato.get("testo") or ""))
    return letto is not None and not math.isclose(float(letto[0]), float(testo_del_valore(nato, nato.get("valore") or 0.0)), rel_tol=0.02, abs_tol=0.01)


def solo_a_parole(nato):
    """Vero se il modulo dice quel valore con una parola sua, senza cifre, come la nota di noteDetector: una nota scritta
    lì, senza Rack, sarebbe presa per una frequenza."""
    testo = str(nato.get("testo") or "").strip()
    return (bool(testo) and not re.search(r"\d", testo) and not nato.get("posizioni") and not senza_etichette(nato)
            and testo != testo_del_valore(nato, nato.get("valore") or 0.0))


def completa_testo(parametro):
    """Dove Rack non scrive niente, come negli interruttori senza etichette, il testo lo fa
    SoundClay: altrimenti la riga resta senza valore, e le frecce cambiano in silenzio."""
    if not str(parametro.get("testo") or "").strip():
        parametro["testo"] = testo_del_valore(parametro, parametro.get("valore", 0.0))
    return parametro


def discreto(parametro):
    return bool(parametro.get("scatti") or parametro.get("posizioni"))


def limiti(parametro):
    """Minimo e massimo del parametro. Dove Rack non mette un limite il ponte manda null, e una
    cache dei nomi scritta prima della 1.0.17 non ha la chiave: lì il limite è l'infinito."""
    minimo, massimo = parametro.get("min"), parametro.get("max")
    return (-math.inf if minimo is None else minimo), (math.inf if massimo is None else massimo)


def nuovo_valore(parametro, codice, shift=False, ctrl=False):
    """Il valore dopo un tasto: frecce, Pagina su e giù, Home e Fine. None se il tasto non c'entra.
    I tasti in alto alzano: Home va al massimo e Pagina su sale, Fine va al minimo e Pagina giù
    scende. Senza un limite, Home e Fine lasciano il valore dov'è. Dalla 1.18.0, voce 11 del piano
    preso da RackAccess, Ctrl+Shift va di un centesimo di passo, un decimillesimo dell'intervallo,
    come trascinare con Ctrl+Shift in Rack; prima faceva come Shift. Un parametro a scatti, con
    Ctrl, va sempre di uno."""
    minimo, massimo = limiti(parametro)
    valore = parametro["valore"]
    intervallo = massimo - minimo if math.isfinite(massimo - minimo) else INTERVALLO_SENZA_LIMITI
    if codice == wx.WXK_HOME:
        return massimo if math.isfinite(massimo) else valore
    if codice == wx.WXK_END:
        return minimo if math.isfinite(minimo) else valore
    if codice in (wx.WXK_RIGHT, wx.WXK_LEFT):
        if discreto(parametro):
            passo = 10 if shift and not ctrl and not parametro.get("posizioni") else 1
        else:
            passo = intervallo / CENTESIMI * (0.01 if ctrl and shift else 10 if shift else 0.1 if ctrl else 1)
        verso = 1 if codice == wx.WXK_RIGHT else -1
    elif codice in (wx.WXK_PAGEUP, wx.WXK_PAGEDOWN):
        passo = max(1, round(intervallo / DECIMI)) if discreto(parametro) else intervallo / DECIMI
        verso = 1 if codice == wx.WXK_PAGEUP else -1
    else:
        return None
    nuovo = valore + verso * passo
    if discreto(parametro):
        nuovo = round(nuovo)
    # Qualche modulo dichiara i limiti scambiati, come PWM di Octaves: Rack li raddrizza, e così qui.
    basso, alto = sorted((minimo, massimo))
    return min(alto, max(basso, nuovo))


def togli_carattere_di_sistema(controllo):
    """Toglie dalla coda il carattere di sistema che Windows ha appena fatto da Alt+Invio.

    Alt+Invio si serve alla pressione, ma il ciclo di wx l'ha già tradotto: in coda aspetta un
    WM_SYSCHAR. Quando arriva, wx lo passa a IsDialogMessage di Windows prima di consegnarlo
    alla lista, e IsDialogMessage cerca una scorciatoia, non la trova e suona l'avviso: Gabriele
    lo ha sentito nella 0.6.0. wx non lo trasforma in un evento e non passa Alt+Invio dal gancio
    CHAR_HOOK; lo ha mostrato un banco col ciclo vero e la tastiera simulata. Si toglie qui, dalla
    coda del controllo, prima che arrivi.
    """
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes
    wm_syschar, pm_remove = 0x0106, 0x0001
    user32 = ctypes.WinDLL("user32")
    user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
    messaggio = wintypes.MSG()
    user32.PeekMessageW(ctypes.byref(messaggio), controllo.GetHandle(), wm_syschar, wm_syschar, pm_remove)


def righe_display(dati, nome, alla_voce=False):
    """Le righe dell'area Display dalla risposta di letture: i testi, i LED, i segnali delle uscite collegate e,
    dalla 2.19.0, quelli degli ingressi. nome(tipo, indice, nome di Rack) dà il nome da mostrare, con quelli di F2. Una
    presa non ancora misurata aspetta la lettura dopo. alla_voce dice i LED in breve: prima quelli che lampeggiano, poi
    quelli accesi, e degli spenti soltanto quanti sono."""
    righe = []
    for testo in dati.get("testi", []):
        righe.extend(riga.strip() for riga in testo.splitlines() if riga.strip())
    righe.extend(led.frasi(dati, nome) if alla_voce else led.righe(dati, nome))
    misurate = [p for p in dati.get("prese", []) if p.get("misure")]
    righe.extend(segnali.testo_presa(p, nome(p["tipo"], p["indice"], p.get("nome", ""))) for tipo in ("uscita", "ingresso")
                 for p in misurate if p["tipo"] == tipo)
    return righe or [_("Nessun display e nessun LED da leggere")]


def frasi_del_display(righe):
    """Le righe del Display come le dice la voce: una frase per riga, chiusa dal punto, che mette
    la pausa fra una e l'altra."""
    return " ".join(riga if riga.endswith(FINE_DI_FRASE) else riga + "." for riga in righe)


# Le periferiche: le porte audio e MIDI dei moduli, come Audio e MIDI-CV del Core.


def nomi_dei_campi():
    return {"driver": _("driver"), "dispositivo": _("dispositivo"), "frequenza": _("frequenza"),
            "blocco": _("blocco"), "canale": _("canale")}


def opzioni_periferica(porta, campo):
    """Le scelte possibili di un campo della porta, come coppie (testo, valore)."""
    if campo == "driver":
        return [(d["nome"], d["id"]) for d in porta.get("drivers", [])]
    if campo == "dispositivo":
        return [(_("nessun dispositivo"), -1)] + [(d["nome"], d["id"]) for d in porta.get("dispositivi", [])]
    if campo == "frequenza":
        return [(f"{f:g} Hz", f) for f in porta.get("frequenze", [])]
    if campo == "blocco":
        return [(plurale(b, "{n} campione", "{n} campioni"), b) for b in porta.get("blocchi", [])]
    if campo == "canale":
        return [(c["nome"], c["id"]) for c in porta.get("canali", [])]
    return []


def testo_periferica(porta, campo):
    """Il valore del campo come si legge: il nome del driver, del dispositivo, del canale."""
    attuale = porta.get(campo)
    trovato = next((testo for testo, valore in opzioni_periferica(porta, campo) if valore == attuale), None)
    if trovato is not None:
        return trovato
    if campo == "driver":
        return porta.get("nome_driver") or str(attuale)
    if campo == "dispositivo":
        return porta.get("nome_dispositivo") or _("nessun dispositivo")
    if campo == "canale":
        return porta.get("nome_canale") or str(attuale)
    return str(attuale)


def scelte_periferiche(porte):
    """Le righe delle periferiche, in ordine: per ogni porta driver e dispositivo, poi frequenza
    e blocco per l'audio, se il dispositivo li offre, e il canale per il MIDI. Ogni riga è un
    dizionario con porta, la posizione nell'elenco, campo ed etichetta, come "Audio" o "MIDI in";
    due porte con la stessa etichetta si numerano."""
    def etichetta(porta):
        if porta.get("tipo") == "audio":
            return _("Audio")
        return _("MIDI in") if porta.get("ingresso") else _("MIDI out")
    etichette = [etichetta(porta) for porta in porte]
    contate = {}
    scelte = []
    for posizione, porta in enumerate(porte):
        base = etichette[posizione]
        contate[base] = contate.get(base, 0) + 1
        nome = f"{base} {contate[base]}" if etichette.count(base) > 1 else base
        campi = ["driver", "dispositivo"]
        if porta.get("tipo") == "audio":
            campi += [campo for campo, elenco in (("frequenza", "frequenze"), ("blocco", "blocchi")) if porta.get(elenco)]
        elif porta.get("canali"):
            campi.append("canale")
        scelte.extend({"porta": posizione, "campo": campo, "etichetta": nome} for campo in campi)
    return scelte


def titolo_finestra(oggetto, casa):
    """Il titolo della finestra dell'oggetto, che dice anche se il modulo è spento."""
    titolo = _("{nome} in {casa}").format(nome=oggetto.detto, casa=casa)
    return f"{titolo}, {_('spento')}" if oggetto.spento else titolo


def chiave_scelta(s):
    """Quello che distingue una riga di scelta: la voce del menu, o la porta e il campo; dalla
    1.15.0 anche la cella e lo slot del mappatore, dalla 1.16.0 Mappa un modulo intero, e dalla
    1.17.0 il campo di testo."""
    if "preset" in s:
        return ("preset",)
    if "playlist" in s:
        return ("playlist",)
    if "campo_testo" in s:
        return ("campo_testo", s["campo_testo"])
    if "opzione" in s:
        return ("opzione", s["opzione"]["chiave"])
    if "cella" in s:
        return ("cella", s["cella"])
    if "mappa" in s:
        return ("mappa", s["mappa"])
    if "intero" in s:
        return ("intero",)
    return (s["porta"], s["campo"])


class DialogoNascosti(wx.Dialog):
    """I parametri senza controllo sul pannello, con una casella ciascuno: quelli scelti si vedono."""

    def __init__(self, genitore, titolo, voci, scelti, spiegazione=None):
        from GBwx import STILE_ADATTABILE, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=titolo, style=STILE_ADATTABILE)
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(pannello, label=spiegazione or _("Segna i parametri da mostrare sul Fronte:")), 0, wx.ALL, 6)
        self.caselle = []
        for indice, etichetta in voci:
            casella = wx.CheckBox(pannello, label=etichetta)
            casella.SetValue(indice in scelti)
            sizer.Add(casella, 0, wx.ALL, 4)
            self.caselle.append((indice, casella))
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        ok = wx.Button(pannello, wx.ID_OK, label=_("OK"))
        annulla = wx.Button(pannello, wx.ID_CANCEL, label=_("Annulla"))
        pulsanti.Add(ok, 0, wx.ALL, 6)
        pulsanti.Add(annulla, 0, wx.ALL, 6)
        sizer.Add(pulsanti)
        pannello.SetSizer(sizer)
        adatta_finestra(self, pannello, (520, 400))
        self.Maximize()
        if self.caselle:
            self.caselle[0][1].SetFocus()

    def scelti(self):
        return {indice for indice, casella in self.caselle if casella.GetValue()}


class FinestraOggetto(wx.Dialog):
    """Fronte e Retro di un oggetto della griglia: il pannello e i cavi."""

    def __init__(self, genitore, oggetto, casa, descrizione, nomi, vivo=None, dici=None, salva_nomi=None, griglia=None, scollega=None,
                 braille=None, colora=None, annota=None, istantanea=None, annulla=None, comando=None, mappa=None, smappa=None, cache=None,
                 imposta=None, intero=None, principale=None):
        from GBwx import STILE_ADATTABILE, GuardiaInvio, adatta_finestra, pannello_scorrevole
        super().__init__(genitore, title=titolo_finestra(oggetto, casa), style=STILE_ADATTABILE)
        self.oggetto = oggetto
        self.casa = casa
        self.nomi = nomi
        self.collegamento = vivo
        self.vivo = vivo if self._rack_c_e() else None
        self.dici = dici or (lambda _testo, **_opzioni: None)
        self.salva_nomi = salva_nomi or (lambda: None)
        # La griglia, per i cavi della scheda Retro, e scollega(cavo), che toglie un cavo e
        # restituisce il testo da dire: li dà la finestra principale.
        self.griglia = griglia
        self.scollega = scollega
        # colora(cavi, colore) dà il colore e restituisce il testo da dire.
        self.colora = colora
        # La cronologia della finestra principale: istantanea() fotografa la griglia prima di un
        # cambio, annota(nome, prima, chiave=...) mette il passo, annulla(ripeti, tieni) rovescia
        # l'ultimo e restituisce il testo da dire e il suono.
        self.annota = annota or (lambda *_argomenti, **_opzioni: None)
        self.istantanea = istantanea or (lambda: None)
        self.annulla = annulla
        # comando(nome, oggetto, poi): i comandi sul modulo della finestra principale, con
        # Ctrl+Shift+T, Ctrl+Alt+T, Ctrl+E e Ctrl+U.
        self.comando = comando
        # Dalla 1.15.0: mappa(mappatore, cc, bersaglio, parametro, al_posto) e smappa(mappa)
        # cambiano le mappature nella griglia e in Rack, e restituiscono (testo, suono); la cache
        # dà i parametri degli altri oggetti, da mappare dagli slot di MIDI-Map.
        self.mappa_controllo = mappa
        self.smappa = smappa
        # Dalla 1.16.0: imposta(vecchia, nuova, descrizione) cambia le impostazioni di uno slot,
        # intero(mappatore, bersaglio) mappa un modulo intero; anche loro restituiscono (testo, suono).
        self.imposta = imposta
        self.intero = intero
        # Dalla 2.15.0, issue 18: la finestra principale, che tiene il capo di cavo in mano, da tagliare con
        # Ctrl+Shift+X e incollare con Ctrl+Shift+V, e i monitor da F4 a F6.
        self.principale = principale
        # Un parametro nascosto che in questa finestra si vede, perché ci si è arrivati dall'elenco delle mappature.
        self.mostrato_adesso = None
        # Dalla 2.18.0, issue 21: i preset del modulo, quello messo per ultimo e se si aspetta Rack.
        self.preset_moduli = preset_moduli.elenco(oggetto.plugin, oggetto.modello) if principale is not None else []
        self.preset_attuale, self._preset_in_attesa = None, False
        # L'ultimo provato, anche se non si è potuto mettere: Destra e Sinistra partono da lì. E Ctrl+Z, o Ctrl+Y,
        # chiesto mentre Rack ne mette uno: aspetta che ci sia.
        self.preset_provato, self._annulla_dopo = None, None
        # Dalla 2.20.0, le manopole e le prese con voci loro nel menu del tasto destro: (tipo, indice).
        self.con_voci = set()
        # Dalla 2.21.0, issue 17: le righe che stanno sopra i parametri, cioè la playlist di un Player, e lo stato dei
        # suoi brani, per id.
        self.sopra, self.stati_dei_brani, self._durate = [], {}, {}
        self._ancora_le_durate = None
        # Cresce a ogni comando dato al Player da qui: chi aspettava l'esito di quello di prima lascia perdere.
        self._comandi_al_player = 0
        # E le voci dell'ultima di cui si è aperto il menu, com'erano.
        self._sue_voci = []
        self.cache = cache or {}
        self.braille = braille or (lambda _testo: None)
        self.righe_display = []
        # Le stesse, come le dice la voce, coi LED in breve; e se i LED sono stati guardati abbastanza.
        self.frasi_display, self._led_completi = [], False
        # Dalla 3.4.0, issue 25: i LED visti accesi, per la riga braille in fondo al Display.
        self._memoria_dei_led = led.Memoria()
        self._letture_in_corso = False
        self._riga_al_tasto = None
        # Vero da quando D chiede il Display dal Retro a quando la lettura arriva e si dice.
        self._display_da_dire = False
        # Quante letture si sono già aspettate per dirlo coi segnali.
        self._attese_del_display = 0
        self._display_in_arrivo = False
        self.ultimo_annuncio = None
        # Il numero dell'ultima richiesta di cambio mandata a Rack, per indice di parametro.
        self._richieste = {}
        descrizione = descrizione or {}
        # I parametri come li conosce la cache, con il valore che l'oggetto ricorda; Rack, se c'è,
        # li sostituisce con quelli veri appena risponde.
        # Quelli della cache restano com'erano, col valore con cui il modulo nasce: i parametri del Fronte cambiano.
        self._della_cache = descrizione.get("parametri", [])
        self.parametri = [dict(p) for p in self._della_cache]
        self._valori_senza_rack()
        # Dove mostra_parametri ha lasciato il cursore, finché chi usa la finestra non lo sposta: None da allora.
        self._cursore_lasciato = 0
        self.prese = {"ingressi": list(descrizione.get("ingressi", oggetto.ingressi)),
                      "uscite": list(descrizione.get("uscite", oggetto.uscite))}
        self.visibili = []
        # Le porte audio e MIDI come le dice Rack, e le righe delle loro scelte dopo i parametri.
        self.porte_periferiche = []
        self.scelte = []
        # Dalla 1.17.0 i campi di testo del pannello, come quello di Notes, letti da Rack.
        self.campi_testo = []
        # Le voci del menu del modulo, come Polyphony channels del MIDI to CV, e i dati del modulo
        # letti da Rack, dove stanno i loro valori: le righe compaiono quando i dati arrivano.
        self.opzioni_menu = opzioni_moduli.opzioni_del_modello(oggetto.plugin, oggetto.modello)
        self.dati_modulo = None
        # Il menu del modulo letto da Rack, le righe che ne fa il Fronte e _testo_prima, il testo
        # della riga della voce scelta, per dire se è cambiato. _voce_in_attesa è il momento in
        # cui è partita una voce ancora senza risposta: l'orologio del Display, se tarda, avvisa
        # che Rack ha aperto un dialogo, senza bisogno di un orologio suo.
        self.voci_menu = None
        self.righe_menu = []
        self._testo_prima = None
        self._voce_in_attesa = None
        pannello = pannello_scorrevole(self)
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.schede = wx.Notebook(pannello)
        controlli = wx.Panel(self.schede)
        sizer_c = wx.BoxSizer(wx.VERTICAL)
        sizer_c.Add(wx.StaticText(controlli, label=_("Parametri:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        self.lista = wx.ListBox(controlli, style=wx.LB_SINGLE)
        self.lista.SetMinSize(self.FromDIP(wx.Size(600, 320)))
        sizer_c.Add(self.lista, 1, wx.EXPAND | wx.ALL, 6)
        sizer_c.Add(wx.StaticText(controlli, label=_("&Display:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        self.display = wx.TextCtrl(controlli, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.TE_DONTWRAP)
        self.display.SetMinSize(self.FromDIP(wx.Size(600, 120)))
        componente_nvda.componente().segna(self.display, componente_nvda.DISPLAY)
        sizer_c.Add(self.display, 0, wx.EXPAND | wx.ALL, 6)
        controlli.SetSizer(sizer_c)
        self.schede.AddPage(controlli, _("Fronte: pannello"))
        connessioni = wx.Panel(self.schede)
        sizer_n = wx.BoxSizer(wx.VERTICAL)
        sizer_n.Add(wx.StaticText(connessioni, label=_("Prese:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
        self.albero = wx.TreeCtrl(connessioni, style=wx.TR_HAS_BUTTONS | wx.TR_HIDE_ROOT | wx.TR_SINGLE | wx.TR_LINES_AT_ROOT)
        sizer_n.Add(self.albero, 1, wx.EXPAND | wx.ALL, 6)
        connessioni.SetSizer(sizer_n)
        self.schede.AddPage(connessioni, _("Retro: cavi"))
        sizer.Add(self.schede, 1, wx.EXPAND | wx.ALL, 6)
        pulsanti = wx.BoxSizer(wx.HORIZONTAL)
        nascosti = wx.Button(pannello, label=_("Parametri &nascosti..."))
        chiudi = wx.Button(pannello, wx.ID_CLOSE, label=_("&Chiudi"))
        pulsanti.Add(nascosti, 0, wx.ALL, 6)
        pulsanti.Add(chiudi, 0, wx.ALL, 6)
        sizer.Add(pulsanti)
        pannello.SetSizer(sizer)
        self.SetEscapeId(wx.ID_CLOSE)
        chiudi.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE))
        nascosti.Bind(wx.EVT_BUTTON, lambda _e: self.scegli_nascosti())
        self.lista.Bind(wx.EVT_KEY_DOWN, self.tasto_lista)
        # L'Invio su un elenco il dialogo lo tiene per sé, per il pulsante predefinito che qui non
        # c'è: all'elenco non arriverebbe mai. Lo si prende prima, come in Orologic.
        self.Bind(wx.EVT_CHAR_HOOK, self._gancio)
        self.lista.Bind(wx.EVT_CONTEXT_MENU, self.menu_lista)
        self.albero.Bind(wx.EVT_KEY_DOWN, self.tasto_albero)
        self.albero.Bind(wx.EVT_CONTEXT_MENU, self.menu_albero)
        self.display.Bind(wx.EVT_KEY_DOWN, self._tasto_display)
        self.display.Bind(wx.EVT_SET_FOCUS, self._tasto_display)
        self.orologio = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda _e: self._battito(), self.orologio)
        self._identificativo = self.GetId()
        self.Bind(wx.EVT_WINDOW_DESTROY, self._distrutta)
        self.schede.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self.scheda_cambiata)
        self._prese_da_rifare = True
        self.guardia = GuardiaInvio()
        adatta_finestra(self, pannello, (720, 560))
        self.Maximize()
        self.mostra_parametri()
        self.mostra_prese()
        self.schede.SetSelection(0)
        self.lista.SetFocus()
        if self.vivo is not None:
            self.vivo.info(oggetto, lambda dati, problema: wx.CallAfter(self._info_da_rack, dati, problema))
            self.vivo.periferiche(oggetto, lambda dati, problema: wx.CallAfter(self._periferiche_da_rack, dati, problema))
            self.vivo.campi(oggetto, lambda dati, problema: wx.CallAfter(self._campi_da_rack, dati, problema))
            self.vivo.menu(oggetto, lambda dati, problema: wx.CallAfter(self._menu_da_rack, dati, problema))
            self._chiedi_i_controlli()
            self.mostra_display([_("Leggo i display...")])
            self.frasi_display, self._led_completi = [], False
            self.chiedi_letture()
            self.orologio.Start(INTERVALLO_DISPLAY)
        else:
            self.mostra_display([_("{perche}: i display si leggono dal vivo.").format(perche=self._perche_no())])
            self.frasi_display = []
            self._aspetta_che_nasca(VOLTE_NASCITA)

    # Rack che va e torna

    def _valori_senza_rack(self):
        """I valori dei parametri come li conosce SoundClay da solo: quelli che l'oggetto ricorda, poi quelli della
        patch da cui viene, poi quelli con cui il modulo nasce. Un parametro che la cache non ha resta com'è."""
        ricordati = {p["id"]: p["value"] for p in preset_moduli.senza_rack(self.oggetto, self._della_cache)["params"]}
        for p in self.parametri:
            valore = ricordati.get(p["indice"])
            if valore is None:
                valore = p["valore"] if p.get("valore") is not None else 0
            if valore != p.get("valore", p.get("predefinito")):
                p["testo"] = testo_del_valore(p, valore)
            p["valore"] = valore
            completa_testo(p)

    def _perche_no(self):
        """Perché qui non si lavora dal vivo: Rack è fermo, o c'è ma non ha questo modulo, per esempio di un plugin
        che manca."""
        if getattr(self.collegamento, "stato_rack", "") == IN_FUNZIONE:
            return _("In Rack {nome} non c'è").format(nome=self.oggetto.detto)
        return _("Rack non è in funzione")

    def _aspetta_che_nasca(self, volte):
        """Dalla 2.16.0: aperta appena posato l'oggetto, quando Rack non ha ancora creato il modulo, la
        finestra prende a lavorare dal vivo appena nasce. Prima restava come con Rack fermo."""
        if not self or self.vivo is not None or getattr(self.collegamento, "stato_rack", "") != IN_FUNZIONE:
            return
        if self._rack_c_e():
            self.rack_e_tornato()
        elif volte:
            wx.CallLater(ATTESA_NASCITA, self._aspetta_che_nasca, volte - 1)

    def _rack_c_e(self):
        return self.collegamento is not None and getattr(self.collegamento, "stato_rack", "") == IN_FUNZIONE and self.oggetto.id is not None

    def rack_e_tornato(self):
        """Dalla 2.11.1: la finestra aperta mentre Rack era fermo, per esempio perché leggeva i nomi,
        riprende a lavorare con lui. I valori cambiati intanto vanno a Rack, che può averli persi; poi il
        Fronte si rilegge."""
        if self.vivo is not None or not self._rack_c_e():
            return
        self.vivo = self.collegamento
        for indice, valore in self.oggetto.valori.items():
            self.vivo.param(self.oggetto, indice, lambda _dati, _problema: None, valore=valore)
        self.ricarica()
        self._chiedi_i_controlli()
        self.chiedi_letture()
        self.orologio.Start(INTERVALLO_DISPLAY)

    # Annunci

    def annuncia(self, testo, suono=None, come_scritto=False):
        """Il testo alla voce, come dici della finestra principale; suono è l'evento di
        suoni.py, che parte subito. come_scritto è per i testi che non parlano di case, cioè il
        Display, i valori dei parametri e le scelte: alla voce vanno senza l'alfabeto NATO,
        perché lì "C4" è una nota. Senza, per i cavi, che le case le nominano."""
        if suono is not None:
            suoni.suona(suono)
        self.ultimo_annuncio = testo
        if come_scritto:
            self.dici(testo, come_scritto=True)
        else:
            self.dici(testo)

    # Tasti rapidi

    def tasto_rapido(self, codice):
        """I e O dicono i cavi in entrata e in uscita, come nella griglia; D dice il Display."""
        if codice == ord("D"):
            self.di_il_display()
        else:
            self.annuncia(testi_cavi.frase_dei_cavi(self.griglia, self.nomi, self.oggetto, "ingressi" if codice == ord("I") else "uscite"))

    def monitor(self, codice):
        """I monitor da F3 a F12, come nella griglia; F7 qui dice il Display, che resta anche su D, e F9 anche."""
        if codice == wx.WXK_F3:
            self.di_il_carico()
        elif codice in (wx.WXK_F7, wx.WXK_F9):
            self.di_il_display()
        elif codice == wx.WXK_F8:
            self.di_i_segnali()
        elif self.principale is None:
            self.annuncia(_("Questo comando si usa dalla griglia"), suono="azione_impossibile")
        elif codice == wx.WXK_F10:
            self.principale.valori_dell_oggetto(self.oggetto, self._annuncia_se_aperta)
        elif codice == wx.WXK_F11:
            self.principale.di_gli_apparecchi_in_uso()
        elif codice == wx.WXK_F12:
            self.principale.ripeti_l_annuncio()
        elif codice == wx.WXK_F4:
            self.principale.di_che_cosa_ho_in_mano()
        elif codice == wx.WXK_F5:
            self.principale.riepilogo()
        else:
            self.principale.chiedi_stato_rack()

    def _annuncia_se_aperta(self, testo, suono=None):
        if self:
            self.annuncia(testo, suono=suono, come_scritto=True)

    def di_i_segnali(self, canali=False):
        """F8, dalla 2.19.0, issue 19: i segnali delle prese. Sul Fronte tutte quelle collegate; sul Retro la presa sotto
        il cursore, o il cavo, che porta il segnale dell'uscita da cui parte, o tutto il ramo. Con canali, Shift+F8, un
        canale per volta. Un'uscita senza cavo, sul Retro, si misura davvero: il ponte le attacca un cavo suo."""
        if self.vivo is None:
            self.annuncia(self._perche_no(), suono="azione_impossibile")
            return
        oggetto, tipo, indice, attacca = self.oggetto, None, None, None
        dove = self._presa_del_retro()
        if dove is not None:
            cavo, tipo, indice = dove
            if cavo is not None:
                oggetto, tipo, indice = cavo.da, "uscite", cavo.uscita
            elif tipo == "uscite" and indice is not None and not self._cavi_della_presa(tipo, indice):
                attacca = indice
        self.vivo.segnali(oggetto, lambda prese, problema: wx.CallAfter(self._segnali_da_rack, oggetto, tipo, indice, canali, prese, problema),
                          tutte=canali or indice is not None, attacca=attacca)

    def _segnali_da_rack(self, oggetto, tipo, indice, canali, prese, problema):
        if not self:
            return
        if problema is not None or prese is None:
            self.annuncia(_("Segnali non letti: {problema}").format(problema=problema), suono="azione_impossibile")
            return
        if tipo is not None:
            prese = [p for p in prese if (p["tipo"] == "ingresso") == (tipo == "ingressi") and indice in (None, p["indice"])]
        testo = segnali.frasi(prese, segnali.con_i_nomi(self.nomi, oggetto), canali)
        self.annuncia(testo, come_scritto=True)
        if indice is not None:
            # Una presa sola sta sul display braille; un elenco lungo no, e lo dice la voce.
            self.braille(testo)

    def di_il_display(self):
        """Il Display alla voce, senza andarci col fuoco. Sul Fronte è quello letto da meno di
        mezzo secondo; sul Retro le letture sono ferme, e se ne chiede una apposta: si dice
        quando arriva. Così anche sul Fronte appena aperto, se i LED non sono stati guardati abbastanza."""
        if self.vivo is None or (self.schede.GetSelection() == 0 and self._led_completi):
            self.annuncia(frasi_del_display(self.frasi_display or self.righe_display), come_scritto=True)
            return
        if not self._display_da_dire:
            # Dalla 3.4.0, issue 24: chi aspetta sente l'inizio e la fine, coi suoni della casa scritta.
            suoni.suona("casa_in_scrittura")
        self._display_da_dire, self._attese_del_display = True, 0
        self.chiedi_letture(anche_dal_retro=True)

    # Display

    def chiedi_letture(self, anche_dal_retro=False):
        """Chiede a Rack i display, se la risposta di prima è arrivata e il Fronte è davanti; dal
        Retro solo per il tasto D."""
        if self.vivo is None or self._letture_in_corso or (self.schede.GetSelection() != 0 and not anche_dal_retro):
            return
        self._letture_in_corso = True
        self.vivo.letture(self.oggetto, lambda dati, problema: wx.CallAfter(self._letture_da_rack, dati, problema))

    def _richiedi_il_display(self):
        if self:
            self._display_in_arrivo = False
            self.chiedi_letture(anche_dal_retro=True)

    def _letture_da_rack(self, dati, problema):
        if not self:
            return
        self._letture_in_corso = False
        if problema is not None or dati is None:
            righe, self.frasi_display, self._led_completi = [_("Display non letti: {problema}").format(problema=problema)], [], True
        else:
            # Il Bridge può avere appena cominciato a osservare, aprendo la finestra o dopo F8 su un altro oggetto: le
            # prese collegate ci sono, ma non sono ancora misurate. Chi ha chiesto il Display alla voce aspetta la
            # lettura buona, e un modulo che non mostra altro aspetta la seconda.
            da_misurare = any(p.get("collegato") for p in dati.get("prese", [])) and not dati.get("completa")
            # I LED vogliono più di due secondi, e fino a quattro se uno ha appena cominciato a lampeggiare.
            self._led_completi = dati.get("led_completi", True)
            if self._display_da_dire and ((da_misurare and self._attese_del_display < 3)
                                          or (not self._led_completi and self._attese_del_display < ATTESE_DEI_LED)):
                self._attese_del_display += 1
                # Sul Fronte chiede anche l'orologio: di richieste così se ne tiene in coda una sola.
                if not self._display_in_arrivo:
                    self._display_in_arrivo = True
                    wx.CallLater(ATTESA_DISPLAY, self._richiedi_il_display)
                return
            if da_misurare and not (dati.get("testi") or dati.get("led") or any(p.get("misure") for p in dati["prese"])):
                return
            nome = segnali.con_i_nomi(self.nomi, self.oggetto)
            righe, self.frasi_display = righe_display(dati, nome), righe_display(dati, nome, alla_voce=True)
            # L'ultima riga è per la barra braille, un segno per LED: la voce di D e di F9 non la dice.
            per_il_braille = led.riga_braille(dati, nome, self._memoria_dei_led, time.monotonic())
            if per_il_braille:
                righe.append(per_il_braille)
        self.mostra_display(righe)
        self._braille_se_serve()
        if self._display_da_dire:
            self._display_da_dire = False
            self.annuncia(frasi_del_display(self.frasi_display or self.righe_display), come_scritto=True,
                          suono="casa_raggiunta" if problema is None and dati is not None else "azione_impossibile")

    def _riga_corrente(self):
        _ok, _colonna, riga = self.display.PositionToXY(self.display.GetInsertionPoint())
        return riga, self.display.GetLineText(riga)

    def mostra_display(self, righe):
        """Riscrive solo le righe cambiate e rimette il cursore dov'era: chi legge non perde il
        posto. Se cambia il numero delle righe si riscrive tutto, col cursore sulla sua riga."""
        if righe == self.righe_display:
            return
        _ok, colonna, riga = self.display.PositionToXY(self.display.GetInsertionPoint())
        vecchie = self.righe_display
        if len(righe) == len(vecchie) and vecchie:
            # Dal fondo, così le posizioni delle righe di sopra restano buone.
            for numero in range(len(righe) - 1, -1, -1):
                if righe[numero] != vecchie[numero]:
                    inizio = self.display.XYToPosition(0, numero)
                    self.display.Replace(inizio, inizio + len(vecchie[numero]), righe[numero])
        else:
            self.display.ChangeValue("\n".join(righe))
        self.righe_display = list(righe)
        riga = max(0, min(riga, len(righe) - 1))
        colonna = max(0, min(colonna, len(righe[riga])))
        self.display.SetInsertionPoint(self.display.XYToPosition(colonna, riga))
        # Col componente di NVDA la barra rilegge la riga da sé.
        componente_nvda.componente().avvisa(self.display)

    def _tasto_display(self, evento):
        """Dopo un tasto, o arrivando nell'area, NVDA mostra la riga com'è: si annota."""
        evento.Skip()
        wx.CallAfter(self._annota_riga)

    def _annota_riga(self):
        if self:
            self._riga_al_tasto = self._riga_corrente()

    def _braille_se_serve(self):
        """Col cursore su una riga cambiata dall'ultimo tasto, la riga va al braille: NVDA da
        solo terrebbe la vecchia. Il messaggio si rimanda a ogni giro, finché arriva un tasto."""
        if wx.Window.FindFocus() is not self.display or self._riga_al_tasto is None:
            return
        if componente_nvda.componente().attivo(self.display):
            return
        attuale = self._riga_corrente()
        if attuale != self._riga_al_tasto:
            self.braille(attuale[1])

    def smetti_display(self):
        self.orologio.Stop()
        if self.vivo is not None:
            self.vivo.smetti_di_osservare()

    def _distrutta(self, evento):
        # La distruzione dei controlli figli risale fin qui: conta solo quella della finestra.
        # Si confronta l'identificativo, non l'oggetto: quando wx distrugge davvero una finestra
        # di primo livello, GetEventObject dà un oggetto Python nuovo, e con "is self" l'orologio
        # restava acceso, col padrone già liberato. Dalla 1.16.0.
        evento.Skip()
        if evento.GetId() == self._identificativo:
            self.orologio.Stop()

    # Periferiche

    def testo_scelta(self, s):
        if "preset" in s:
            return self._testo_del_preset()
        if "playlist" in s:
            return playlist.testo_della_riga(self.brani(), self.stati_dei_brani)
        if "campo_testo" in s:
            return campi_testo.testo_riga(self.campi_testo[s["campo_testo"]])
        if "cella" in s:
            return self._testo_cella(s["cella"])
        if "mappa" in s:
            return self._testo_slot(s["mappa"])
        if "intero" in s:
            return _("Mappa un modulo intero")
        if "opzione" in s:
            return f"{s['etichetta']}: {self._testo_attuale(s)}"
        porta = self.porte_periferiche[s["porta"]]
        return f"{s['etichetta']}, {nomi_dei_campi()[s['campo']]}: {testo_periferica(porta, s['campo'])}"

    # Una riga di scelta è una periferica, con porta e campo, o una voce del menu, con opzione.

    def _voci(self, s):
        """Le scelte possibili della riga, come coppie (testo, valore)."""
        if "opzione" in s:
            return list(s["opzione"]["scelte"])
        return opzioni_periferica(self.porte_periferiche[s["porta"]], s["campo"])

    def _attuale(self, s):
        if "opzione" in s:
            return (self.dati_modulo or {}).get(s["opzione"]["chiave"])
        return self.porte_periferiche[s["porta"]].get(s["campo"])

    def _testo_attuale(self, s):
        if "opzione" in s:
            return opzioni_moduli.testo_opzione(s["opzione"], self._attuale(s))
        return testo_periferica(self.porte_periferiche[s["porta"]], s["campo"])

    def _titolo_scelta(self, s):
        if "preset" in s:
            return _("Preset del modulo")
        if "playlist" in s:
            return _("Playlist")
        if "campo_testo" in s:
            return campi_testo.nome_campo(self.campi_testo[s["campo_testo"]])
        if "cella" in s:
            return self._nome_cella(s["cella"])
        if "mappa" in s:
            return _("Mappa {numero}").format(numero=(s["mappa"] or 0) + 1)
        if "intero" in s:
            return _("Mappa un modulo intero")
        if "opzione" in s:
            return s["etichetta"]
        return _("{etichetta}, {campo}").format(etichetta=s["etichetta"], campo=nomi_dei_campi()[s["campo"]])

    def scelta_scelta(self):
        """La riga di periferica sotto la selezione, o None; e così le altre righe da scegliere, come la playlist di
        un Player, che sta sopra i parametri."""
        indice = self.lista.GetSelection()
        if 0 <= indice < len(self.sopra):
            return self.sopra[indice]
        indice -= len(self.sopra) + len(self.visibili)
        if 0 <= indice < len(self.scelte):
            return self.scelte[indice]
        return None

    def riga_menu_scelta(self):
        """La riga del menu del modulo sotto la selezione: TITOLO_MENU, una riga, o None."""
        if not self.righe_menu:
            return None
        indice = self.lista.GetSelection() - len(self.sopra) - len(self.visibili) - len(self.scelte)
        if indice == 0:
            return TITOLO_MENU
        if 1 <= indice <= len(self.righe_menu):
            return self.righe_menu[indice - 1]
        return None

    # Menu del modulo

    def _menu_da_rack(self, dati, problema):
        # Un modulo senza voci, o un errore: niente righe, senza avvisi.
        if not self or problema is not None or dati is None:
            return
        self.voci_menu = espansori.senza_le_voci_che_posano(self.oggetto.plugin, dati)
        self.mostra_parametri()

    def _chiedi_i_controlli(self):
        self.chiedi_al_player()
        self.vivo.menu_dei_controlli(self.oggetto, lambda dati, problema: wx.CallAfter(self._controlli_da_rack, dati, problema))

    def _controlli_da_rack(self, dati, _problema):
        if self and dati:
            self.con_voci = set(dati)

    def _con_le_sue_voci(self, controllo, poi):
        """Chiama poi con le voci che lo sviluppatore ha dato a quella manopola o a quella presa, (tipo, indice), lette
        adesso da Rack, perché le spunte cambiano; senza voci chiama subito, con un elenco vuoto. Se intanto il
        cursore è andato altrove, il menu non si apre più: sarebbe quello di un'altra riga."""
        if self.vivo is None or controllo not in self.con_voci:
            poi([])
            return

        def dove():
            scheda = self.schede.GetSelection()
            return scheda, self.lista.GetSelection() if scheda == 0 else self.albero.GetSelection()
        partenza = dove()

        def arrivate(voci, problema):
            if self and dove() == partenza:
                self._sue_voci = voci if problema is None else []
                poi(menu_modulo.con_percorsi(self._sue_voci))
        self.vivo.menu(self.oggetto, lambda voci, problema: wx.CallAfter(arrivate, voci, problema), controllo=controllo)

    def tasto_menu(self, riga, evento):
        """Invio apre la riga: il menu intero dal titolo, il pop-up di una scelta o di un
        sottomenu, o la voce; Spazio esegue una voce; Destra e Sinistra scorrono una scelta, Home
        e Fine vanno alla prima e all'ultima."""
        codice = evento.GetKeyCode()
        ctrl, alt, shift = evento.ControlDown(), evento.AltDown(), evento.ShiftDown()
        if codice in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and not (ctrl or alt or shift):
                self.apri_riga_menu(riga)
            return
        if codice == wx.WXK_SPACE and riga["tipo"] == "voce" and not (ctrl or alt):
            if not evento.IsAutoRepeat():
                self.apri_riga_menu(riga)
            return
        if codice in (wx.WXK_LEFT, wx.WXK_RIGHT, wx.WXK_HOME, wx.WXK_END) and not alt and riga["tipo"] == "scelta":
            self.passo_menu(riga, codice)
            return
        evento.Skip()

    def apri_riga_menu(self, riga, tutte_le_voci=False, fresco=False):
        """Con Invio: il menu intero, il pop-up di una scelta o di un sottomenu, o la voce stessa.
        Con tutte_le_voci, come dal tasto Applicazioni, anche una voce sola passa dal pop-up. Il menu
        che cambia da solo, dalla 2.14.0, si rilegge prima; fresco dice che è appena stato riletto."""
        if self.vivo is None:
            self.annuncia(_("Il menu del modulo si usa solo con Rack in funzione"), suono="azione_impossibile")
            return
        tipo = riga["tipo"]
        if not fresco and tipo in ("titolo", "scelta") and (self.oggetto.plugin, self.oggetto.modello) in menu_modulo.MENU_CHE_CAMBIANO:
            self._col_menu_fresco(riga, lambda fresca: self.apri_riga_menu(fresca, tutte_le_voci, fresco=True))
            return
        if tipo == "titolo":
            # Dalla 1.16.0 senza le voci dei mappatori che mappano in Rack di nascosto alla griglia.
            escluse = mappature.voci_escluse(self.oggetto)
            voce = self._pop_up_del_menu([v for v in menu_modulo.con_percorsi(self.voci_menu) if v.get("testo") not in escluse])
        elif tipo in ("scelta", "sottomenu"):
            voce = self._pop_up_del_menu(riga["voci"])
        elif tutte_le_voci:
            voce = self._pop_up_del_menu([riga["voce"]])
        else:
            voce = riga["voce"]
        if voce is not None:
            self.esegui_voce_menu(voce)

    def _col_menu_fresco(self, riga, poi):
        """Rilegge il menu da Rack e chiama poi con la stessa riga, com'è adesso."""
        def arrivato(dati, problema):
            if not self:
                return
            if problema is not None:
                self.annuncia(problema, suono="azione_impossibile")
                return
            self._menu_da_rack(dati, problema)
            fresca = riga
            if riga["tipo"] != "titolo":
                fresca = next((r for r in self.righe_menu if menu_modulo.chiave(r) == menu_modulo.chiave(riga)), None)
            if fresca is not None:
                poi(fresca)
        self.vivo.menu(self.oggetto, lambda dati, problema: wx.CallAfter(arrivato, dati, problema))

    def _pop_up_del_menu(self, voci):
        menu, mappa = menu_modulo.costruisci_menu(voci)
        try:
            scelto = self.lista.GetPopupMenuSelectionFromUser(menu)
        finally:
            menu.Destroy()
        self.lista.SetFocus()
        return mappa.get(scelto)

    def passo_menu(self, riga, codice, fresco=False):
        if not fresco and self.vivo is not None and (self.oggetto.plugin, self.oggetto.modello) in menu_modulo.MENU_CHE_CAMBIANO:
            self._col_menu_fresco(riga, lambda fresca: self.passo_menu(fresca, codice, fresco=True))
            return
        if codice in (wx.WXK_HOME, wx.WXK_END):
            voce = menu_modulo.estremo(riga, codice == wx.WXK_END)
            if voce is not None and voce.get("testo") == menu_modulo.attuale(riga):
                voce = None
        else:
            voce = menu_modulo.passo(riga, codice == wx.WXK_RIGHT)
        if voce is None:
            limite = _("Ultima scelta") if codice in (wx.WXK_RIGHT, wx.WXK_END) else _("Prima scelta")
            self.annuncia(f"{limite}. {menu_modulo.testo_riga(riga)}", suono="limite_parametro", come_scritto=True)
            return
        if self.vivo is None:
            self.annuncia(_("Il menu del modulo si usa solo con Rack in funzione"), suono="azione_impossibile")
            return
        self.esegui_voce_menu(voce)

    def esegui_voce_menu(self, voce, controllo=None):
        """Manda la voce a Rack; un cursore o un campo chiedono prima il valore. controllo è la manopola o la presa,
        (tipo, indice), se la voce è sua e non del menu del modulo."""
        if voce.get("disabilitata"):
            self.annuncia(_("{voce}: non disponibile").format(voce=voce.get("testo", "")), suono="azione_impossibile")
            return
        valore = scritto = None
        if voce.get("tipo") in ("cursore", "campo"):
            dialogo = wx.TextEntryDialog(self, _("Valore di {nome}:").format(nome=voce.get("testo", "")), _("Menu del modulo"),
                                         voce.get("valore", ""))
            try:
                if dialogo.ShowModal() != wx.ID_OK:
                    return
                valore = dialogo.GetValue().strip()
                if voce["tipo"] == "cursore":
                    scritto = valore
                    valore = espressioni.preparata(valore, voce.get("unita", ""))
            finally:
                dialogo.Destroy()
                (self.albero if self.schede.GetSelection() == 1 else self.lista).SetFocus()
        riga = menu_modulo.riga_della_voce(self.righe_menu, voce["percorso"]) if controllo is None else None
        self._testo_prima = menu_modulo.testo_riga(riga) if riga is not None else None
        # L'attesa comincia prima della richiesta: la risposta può arrivare subito, e la chiude.
        prima = self._istantanea()
        self._voce_in_attesa = time.monotonic()
        altro = {} if controllo is None else {"controllo": controllo}
        self.vivo.scegli_menu(self.oggetto, voce, lambda dati, problema: wx.CallAfter(self._voce_menu_da_rack, voce, dati, problema, prima, controllo, scritto),
                              valore=valore, **altro)

    def _battito(self):
        """Due volte al secondo: l'avviso del dialogo, se serve, e la lettura del Display."""
        if self._voce_in_attesa is not None and time.monotonic() - self._voce_in_attesa >= AVVISO_DIALOGO / 1000:
            self._voce_in_attesa = None
            self._avvisa_del_dialogo()
        self.chiedi_letture()

    def _avvisa_del_dialogo(self):
        if not self:
            return
        self.annuncia(_("Rack ha aperto una finestra, per esempio per scegliere un file: se non la senti, cercala con Alt+Tab."),
                      suono="finestra_di_rack")

    def _voce_menu_da_rack(self, voce, dati, problema, prima=None, controllo=None, scritto=None):
        if not self:
            return
        self._voce_in_attesa = None
        if problema is not None or dati is None:
            self.annuncia(_("La voce non è cambiata: {problema}").format(problema=problema), suono="azione_impossibile")
            # Il menu può essere cambiato da solo: si rilegge.
            if self.vivo is not None:
                self.vivo.menu(self.oggetto, lambda nuovi, errore: wx.CallAfter(self._menu_da_rack, nuovi, errore))
            return
        if controllo is None:
            self.voci_menu = espansori.senza_le_voci_che_posano(self.oggetto.plugin, dati.get("voci") or [])
        modulo = dati.get("modulo") or {}
        if isinstance(modulo.get("data"), dict):
            self.dati_modulo = modulo["data"]
        self.mostra_parametri()
        riga = menu_modulo.riga_della_voce(self.righe_menu, voce["percorso"]) if controllo is None else None
        testo = _("{voce}, fatto").format(voce=voce.get("testo", "")) if controllo is None else menu_modulo.testo_dopo(voce, dati.get("voci"))
        if riga is not None and menu_modulo.testo_riga(riga) != self._testo_prima:
            testo = menu_modulo.testo_riga(riga)
        adesso = menu_modulo.riletta(voce, dati.get("voci") or []) if scritto is not None else None
        if adesso is not None and adesso.get("valore") == voce.get("valore"):
            # Un cursore rimasto dov'era: lo scritto era già quel valore, o Rack non l'ha capito.
            letto = {"testo": adesso.get("valore", ""), "unita": adesso.get("unita", ""), "valore": 0.0}
            stati = [preset_moduli.pulito(self.oggetto, dati[m]) if dati.get(m) else None for m in ("prima", "modulo")]
            # Se il modulo è cambiato, il valore è stato preso, e il testo lo arrotonda soltanto.
            preso = None not in stati and stati[0] != stati[1]
            if not preso and not e_gia_cosi(letto, scritto):
                self.annuncia(_("{scritto} non accettato, resta {valore}").format(scritto=scritto, valore=letto["testo"] + letto["unita"]),
                              suono="azione_impossibile", come_scritto=True)
                return
            testo = menu_modulo.testo_riga({"tipo": "cursore", "nome": voce.get("testo", ""), "voce": adesso})
        if prima is not None and controllo is not None:
            self._annota_una_sua_voce(voce, controllo, dati, prima)
        elif prima is not None:
            # La scelta ha fatto ricordare all'oggetto chiavi e parametri nuovi: annullarla
            # li rimette come erano nel modulo di prima.
            storia.completa_dal_modulo(prima.stato(self.oggetto), self.oggetto, dati.get("prima"))
            nome = riga["nome"] if riga is not None and riga.get("nome") else voce.get("testo", "")
            self._annota(nome, prima, ("menu", id(self.oggetto), *menu_modulo.chiave(riga)) if riga is not None else None)
        self.annuncia(testo, suono="voce_cambiata", come_scritto=True)
        # Una voce può cambiare anche i parametri: si rileggono.
        if self.vivo is not None:
            self.vivo.info(self.oggetto, lambda nuovi, errore: wx.CallAfter(self._info_da_rack, nuovi, errore))

    def _annota_una_sua_voce(self, voce, controllo, dati, prima):
        """Il passo da annullare di una voce di una manopola o di una presa: l'interruttore si sceglierà di nuovo, il
        resto rimette il modulo intero. Una voce che non ha cambiato niente, come Copy, non è un passo: annullandola
        tornerebbero indietro le manopole mosse intanto da un controller, che la cronologia non vede."""
        stato, dopo = prima.stato(self.oggetto), dati.get("modulo")
        if menu_modulo.e_un_interruttore(voce, self._sue_voci, dati.get("voci")):
            if stato is not None:
                stato.interruttore = (voce, controllo, bool(voce.get("spuntata")))
        elif isinstance(dati.get("prima"), dict) and isinstance(dopo, dict):
            com_era, com_e = preset_moduli.pulito(self.oggetto, dati["prima"]), preset_moduli.pulito(self.oggetto, dopo)
            if com_era == com_e:
                return
            if stato is not None:
                stato.intero, stato.poi = com_era, com_e
        storia.completa_dal_modulo(stato, self.oggetto, dati.get("prima"))
        # Un modulo ha tanti attenuatori con la stessa voce: annullando si deve sentire di quale si parla.
        tipo, indice = controllo
        if tipo == "parametro":
            p = next((p for p in self.parametri if p["indice"] == indice), None)
            nome = self._nome_parametro(p) if p is not None else ""
        else:
            prese = "ingressi" if tipo == "ingresso" else "uscite"
            presa = next((p for p in self.prese[prese] if isinstance(p, dict) and p.get("indice") == indice), {})
            nome = manopole.nome_presa(self.nomi, self.oggetto, prese, indice, presa.get("nome", ""), self.dati_modulo)
        self._annota(_("{voce} di {controllo}").format(voce=voce.get("testo", ""), controllo=nome), prima)

    def _periferiche_da_rack(self, dati, problema):
        # Un ponte vecchio non conosce il comando: allora niente righe, senza avvisi.
        if not self or problema is not None or not dati:
            return
        self.porte_periferiche = list(dati)
        self.mostra_parametri()

    def tasto_scelta(self, s, evento):
        if "preset" in s:
            self._tasto_preset(evento)
            return
        if "campo_testo" in s:
            self._tasto_campo(s, evento)
            return
        if "cella" in s or "mappa" in s or "intero" in s:
            self._tasto_mappatura(s, evento)
            return
        if "playlist" in s:
            self._tasto_playlist(evento)
            return
        codice = evento.GetKeyCode()
        ctrl, alt, shift = evento.ControlDown(), evento.AltDown(), evento.ShiftDown()
        if codice in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and not (ctrl or alt or shift):
                self.scegli_periferica(s)
            return
        if codice in (wx.WXK_LEFT, wx.WXK_RIGHT, wx.WXK_HOME, wx.WXK_END) and not alt:
            self.passo_periferica(s, codice)
            return
        evento.Skip()

    def scegli_periferica(self, s):
        """Il pop-up con le scelte del campo; quella in uso lo dice. Una voce di tipo file, come
        il file del Recorder, apre invece il dialogo di Windows."""
        if s.get("opzione", {}).get("tipo") == "file":
            self.scegli_file(s)
            return
        attuale = self._attuale(s)
        voci = [(testo + (", " + _("in uso") if valore == attuale else ""), valore) for testo, valore in self._voci(s)]
        if not voci:
            self.annuncia(_("Nessuna scelta possibile"), suono="azione_impossibile")
            return
        ramo = s["etichetta"] if "opzione" in s else nomi_dei_campi()[s["campo"]].capitalize()
        valore = testi_cavi.scegli(self, self._titolo_scelta(s), [(ramo, voci)])
        self.lista.SetFocus()
        if valore is not None and valore != attuale:
            self.cambia_periferica(s, valore)

    def scegli_file(self, s):
        """Il file del Recorder: la cartella e il nome; l'estensione la mette il formato."""
        import os
        attuale = (self._attuale(s) or "").replace("/", os.sep)
        formato = (self.dati_modulo or {}).get("format", "wav")
        estensione = opzioni_moduli.ESTENSIONI_DEL_RECORDER.get(formato, "wav")
        filtro = _("File {formato} (*.{estensione})|*.{estensione}|Tutti i file (*.*)|*.*").format(formato=formato.upper(), estensione=estensione)
        with wx.FileDialog(self, s["etichetta"], defaultDir=os.path.dirname(attuale), defaultFile=os.path.basename(attuale),
                           wildcard=filtro, style=wx.FD_SAVE) as dialogo:
            scelto = dialogo.GetPath() if dialogo.ShowModal() == wx.ID_OK else None
        self.lista.SetFocus()
        if scelto and scelto != attuale:
            self.cambia_periferica(s, scelto)

    def passo_periferica(self, s, codice):
        """Destra e Sinistra passano alla scelta seguente e alla precedente, Home e Fine alla
        prima e all'ultima."""
        if s.get("opzione", {}).get("tipo") == "file":
            self.annuncia(_("Invio sceglie il file"), suono="azione_impossibile")
            return
        valori = [valore for _testo, valore in self._voci(s)]
        if not valori:
            self.annuncia(_("Nessuna scelta possibile"), suono="azione_impossibile")
            return
        attuale = valori.index(self._attuale(s)) if self._attuale(s) in valori else -1
        nuovo = {wx.WXK_LEFT: attuale - 1, wx.WXK_RIGHT: attuale + 1, wx.WXK_HOME: 0, wx.WXK_END: len(valori) - 1}[codice]
        nuovo = max(0, min(nuovo, len(valori) - 1))
        if nuovo == attuale:
            limite = _("Ultima scelta") if codice in (wx.WXK_RIGHT, wx.WXK_END) else _("Prima scelta")
            self.annuncia(f"{limite}. {self._testo_attuale(s)}", suono="limite_parametro", come_scritto=True)
            return
        self.cambia_periferica(s, valori[nuovo])

    def cambia_periferica(self, s, valore):
        if self.vivo is None:
            self.annuncia(_("Le periferiche si scelgono solo con Rack in funzione"), suono="azione_impossibile")
            return
        if "opzione" in s:
            chiave, attuale = s["opzione"]["chiave"], self._attuale(s)
            prima = self._istantanea(opzioni={chiave: attuale} if attuale is not None else {})
            self.vivo.opzioni(self.oggetto, {chiave: valore},
                              lambda dati, problema: wx.CallAfter(self._opzione_da_rack, s, dati, problema, prima))
            return
        porta = self.porte_periferiche[s["porta"]]
        indice = porta.get("indice", s["porta"])
        prima = self._istantanea(periferiche={indice: scelte_della_porta(porta)})
        self.vivo.periferica(self.oggetto, indice,
                             lambda dati, problema: wx.CallAfter(self._periferica_da_rack, s, dati, problema, prima), **{s["campo"]: valore})

    def _periferica_da_rack(self, s, dati, problema, prima=None):
        if not self:
            return
        if problema is not None or dati is None:
            if dati is not None:
                self.porte_periferiche[s["porta"]] = dati
                self.mostra_parametri()
            self.annuncia(_("La periferica non è cambiata: {problema}").format(problema=problema), suono="azione_impossibile")
            return
        self.porte_periferiche[s["porta"]] = dati
        self.mostra_parametri()
        self._annota(self._titolo_scelta(s), prima, ("scelta", id(self.oggetto), *chiave_scelta(s)))
        nuova = next((x for x in self.scelte if chiave_scelta(x) == chiave_scelta(s)), None)
        if nuova is not None:
            testo = testo_periferica(dati, s["campo"])
            if dati.get("problema"):
                testo += ". " + _("Problema: {problema}").format(problema=dati["problema"])
            self.annuncia(testo, suono="voce_cambiata", come_scritto=True)

    def _opzione_da_rack(self, s, dati, problema, prima=None):
        if not self:
            return
        if problema is not None or dati is None:
            self.annuncia(_("La voce non è cambiata: {problema}").format(problema=problema), suono="azione_impossibile")
            return
        self.dati_modulo = dati
        self.mostra_parametri()
        self._annota(self._titolo_scelta(s), prima, ("scelta", id(self.oggetto), *chiave_scelta(s)))
        self.annuncia(self._testo_attuale(s), suono="voce_cambiata", come_scritto=True)

    # Campi di testo, dalla 1.17.0

    def di_il_carico(self):
        """F3, dalla 1.20.0, voce 13 del piano: il carico del processore del motore di Rack, come
        nella griglia."""
        if self.vivo is None:
            self.annuncia(_("Rack non è in funzione"), suono="azione_impossibile")
            return
        self.vivo.carico(lambda dati, problema: wx.CallAfter(self._carico_da_rack, dati, problema))

    def _carico_da_rack(self, dati, problema):
        if not self:
            return
        if problema is not None:
            self.annuncia(problema, suono="azione_impossibile")
        else:
            self.annuncia(testo_del_carico(dati))

    def _campi_da_rack(self, dati, problema):
        # Un ponte vecchio, o un modulo senza campi: niente righe, senza avvisi.
        if not self or problema is not None or dati is None:
            return
        self.campi_testo = list(dati)
        self.mostra_parametri()

    def _tasto_campo(self, s, evento):
        if evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and not (evento.ControlDown() or evento.AltDown() or evento.ShiftDown()):
                self.modifica_campo(s)
            return
        evento.Skip()

    def modifica_campo(self, s):
        """Invio su un campo di testo: il dialogo col testo intero, da leggere e da cambiare. Il
        testo confermato va in Rack, e l'oggetto lo ricorda; Ctrl+Z lo rimette."""
        if self.vivo is None:
            self.annuncia(_("I campi di testo si cambiano solo con Rack in funzione"), suono="azione_impossibile")
            return
        campo = self.campi_testo[s["campo_testo"]]
        nome = campi_testo.nome_campo(campo)
        dialogo = campi_testo.DialogoCampo(self, _("{nome} di {oggetto}").format(nome=nome, oggetto=self.oggetto.detto), campo)
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            testo = dialogo.testo()
        finally:
            dialogo.Destroy()
            self.lista.SetFocus()
        if testo == campo.get("testo") and not campo.get("password"):
            self.annuncia(_("{nome}: invariato").format(nome=nome))
            return
        prima = self._istantanea()
        self.vivo.scrivi_campo(self.oggetto, campo, testo,
                               lambda dati, problema: wx.CallAfter(self._campo_da_rack, s, dati, problema, prima))

    def _campo_da_rack(self, s, dati, problema, prima=None):
        if not self:
            return
        if problema is not None or dati is None:
            self.annuncia(_("Il testo non è cambiato: {problema}").format(problema=problema), suono="azione_impossibile")
            # Il pannello può essere cambiato: si rilegge.
            if self.vivo is not None:
                self.vivo.campi(self.oggetto, lambda nuovi, errore: wx.CallAfter(self._campi_da_rack, nuovi, errore))
            return
        if s["campo_testo"] < len(self.campi_testo) and dati.get("campo"):
            self.campi_testo[s["campo_testo"]] = dati["campo"]
        modulo = dati.get("modulo") or {}
        if isinstance(modulo.get("data"), dict):
            self.dati_modulo = modulo["data"]
        self.mostra_parametri()
        if prima is not None:
            # Il testo ha fatto ricordare all'oggetto una chiave dei dati: annullare la rimette
            # com'era nel modulo di prima. Ogni testo confermato è un passo suo.
            storia.completa_dal_modulo(prima.stato(self.oggetto), self.oggetto, dati.get("prima"))
            self._annota(self._titolo_scelta(s), prima)
        # Dalla 1.22.0 il testo confermato ha il suo suono; la rilettura senza prima no.
        self.annuncia(self.testo_scelta(s), suono="testo_confermato" if prima is not None else None, come_scritto=True)

    # Parametri

    def _nome_parametro(self, p):
        return nomi_personali.nome_da_mostrare(self.nomi, self.oggetto.plugin, self.oggetto.modello, "parametri", p["indice"], p.get("nome", ""))

    def testo_riga(self, p):
        if p.get("pulsante"):
            testo = _("{nome}, pulsante").format(nome=self._nome_parametro(p))
        else:
            testo = f"{self._nome_parametro(p)}: {p.get('testo', '')}{p.get('unita', '')}"
        # Dalla 1.15.0 il parametro mappato dice il suo CC, sempre, come ha scelto Gabriele.
        mappa = self.griglia.mappa_del_controllo(self.oggetto, p["indice"]) if hasattr(self.griglia, "mappa_del_controllo") else None
        if mappa is not None:
            testo += ", " + mappature.testo_sul_controllo(mappa)
        if p.get("sul_pannello") is False:
            testo += ", " + _("nascosto")
        return testo

    def parti_dal_parametro(self, indice):
        """Dalla 2.17.0: il cursore del Fronte sul parametro, per chi ci arriva dall'elenco delle mappature. Se è
        fra i Parametri nascosti, in questa finestra si vede."""
        if any(p["indice"] == indice for p in self.parametri) and not any(p["indice"] == indice for p in self.visibili):
            self.mostrato_adesso = indice
            self.mostra_parametri()
        posizione = next((i for i, p in enumerate(self.visibili) if p["indice"] == indice), None)
        if posizione is not None:
            self._cursore_lasciato = None
            self.lista.SetSelection(len(self.sopra) + posizione)

    def mostra_parametri(self):
        """Riempie la lista, tenendo la selezione sul parametro che c'era."""
        scelto = self.parametro_scelto()
        scelta = self.scelta_scelta()
        riga_menu = self.riga_menu_scelta()
        mostrati = nomi_personali.mostrati(self.nomi, self.oggetto.plugin, self.oggetto.modello)
        self.visibili = [p for p in self.parametri if p.get("sul_pannello") is not False or p["indice"] in mostrati or p["indice"] == self.mostrato_adesso]
        campi = [{"campo_testo": indice} for indice in range(len(self.campi_testo))]
        self.scelte = scelte_periferiche(self.porte_periferiche) + campi + self._righe_mappature()
        if self.dati_modulo is not None:
            self.scelte += [{"opzione": o, "etichetta": o["nome"]} for o in self.opzioni_menu]
        if self.principale is not None:
            self.scelte.append({"preset": True})
        self.sopra = [{"playlist": True}] if self.principale is not None and playlist.e_il_player(self.oggetto) else []
        righe = [self.testo_scelta(s) for s in self.sopra] + [self.testo_riga(p) for p in self.visibili] + [self.testo_scelta(s) for s in self.scelte]
        esclusi = opzioni_moduli.nomi_nel_menu(self.opzioni_menu) | mappature.voci_escluse(self.oggetto)
        self.righe_menu = menu_modulo.righe(self.voci_menu, esclusi) if self.voci_menu else []
        if self.righe_menu:
            righe += [menu_modulo.titolo(len(self.righe_menu))] + [menu_modulo.testo_riga(r) for r in self.righe_menu]
        prima_c_era = max(0, self.lista.GetSelection())
        self.lista.Set(righe or [_("Nessun parametro")])
        posizione = 0
        if scelto is not None:
            posizione = len(self.sopra) + next((i for i, p in enumerate(self.visibili) if p["indice"] == scelto["indice"]), 0)
        elif scelta is not None:
            posizione = self._riga_della_scelta(chiave_scelta(scelta)) or 0
        elif riga_menu is not None and self.righe_menu:
            chiave = menu_modulo.chiave(riga_menu)
            tutte = [TITOLO_MENU, *self.righe_menu]
            posizione = len(self.sopra) + len(self.visibili) + len(self.scelte) + next((i for i, r in enumerate(tutte) if menu_modulo.chiave(r) == chiave), 0)
        if righe:
            # Aprendo la finestra le righe arrivano un po' per volta, e in un modulo senza parametri la prima a esserci
            # è quella del preset, che poi finisce in fondo: finché nessuno sposta il cursore, resta in cima.
            if self._cursore_lasciato is not None and self._cursore_lasciato == prima_c_era:
                posizione = 0
            elif self._cursore_lasciato is not None:
                self._cursore_lasciato = None
            self.lista.SetSelection(posizione)
            if self._cursore_lasciato is not None:
                self._cursore_lasciato = posizione

    def _riga_della_scelta(self, chiave):
        """La riga dell'elenco con quella chiave, sopra o sotto i parametri, o None."""
        for prima, scelte in ((0, self.sopra), (len(self.sopra) + len(self.visibili), self.scelte)):
            for i, s in enumerate(scelte):
                if chiave_scelta(s) == chiave:
                    return prima + i
        return None

    def parametro_scelto(self):
        indice = self.lista.GetSelection() - len(self.sopra)
        if 0 <= indice < len(self.visibili):
            return self.visibili[indice]
        return None

    def _rinfresca(self, p):
        if p in self.visibili:
            self.lista.SetString(len(self.sopra) + self.visibili.index(p), self.testo_riga(p))

    def _info_da_rack(self, dati, problema):
        if not self:
            return
        if problema is not None or dati is None:
            self.annuncia(_("Rack non risponde: {problema}").format(problema=problema))
            return
        conosciuti = {p["indice"]: p for p in self.parametri}
        nuovi = []
        for p in dati.get("parametri", []):
            vecchio = conosciuti.get(p["indice"], {})
            if "sul_pannello" not in p and "sul_pannello" in vecchio:
                p["sul_pannello"] = vecchio["sul_pannello"]
            nuovi.append(completa_testo(p))
        self.parametri = nuovi
        for tipo in ("ingressi", "uscite"):
            if dati.get(tipo) is not None:
                self.prese[tipo] = dati[tipo]
        if isinstance(dati.get("dati"), dict):
            self.dati_modulo = dati["dati"]
        self.mostra_parametri()
        self.mostra_prese()

    def cambia(self, p, valore=None, testo=None, cerca=None):
        """Manda il valore nuovo a Rack, o lo ricorda nell'oggetto se Rack non c'è. cerca è il
        passo con cui Rack prosegue se il testo non cambia."""
        # Acceso e spento li scrive SoundClay, non Rack: per un interruttore senza etichette
        # diventano il valore.
        if testo is not None and senza_etichette(p) and testo.strip().casefold() in (_("acceso").casefold(), _("spento").casefold()):
            valore, testo = (1.0 if testo.strip().casefold() == _("acceso").casefold() else 0.0), None
        # Per annulla e ripeti: la serie di cambi dello stesso parametro è un passo solo.
        storia_prima = self._istantanea(valori={p["indice"]: p["valore"]})
        chiave = ("parametro", id(self.oggetto), p["indice"])
        # La finestra può restare aperta mentre Rack cade o si ferma: allora il valore si ricorda
        # nell'oggetto, come senza Rack, e il modulo lo riprende quando rinasce.
        if self.vivo is not None and getattr(self.vivo, "stato_rack", "") == IN_FUNZIONE:
            prima = p["valore"]
            if testo is not None and lo_stesso_testo(p, testo):
                # Confermato com'era: si manda il valore, e non il testo, che per qualche modulo vuol dire altro. Il "C" di
                # noteDetector Rack lo leggerebbe 261.63.
                valore, testo = prima, None
            if valore is not None:
                p["valore"] = valore
            # Ogni richiesta ha il suo numero: la risposta a una richiesta superata non conta.
            numero = self._richieste[p["indice"]] = self._richieste.get(p["indice"], 0) + 1
            pulito = None if testo is None else espressioni.preparata(testo, p.get("unita", ""), p.get("posizioni") or ())
            self.vivo.param(self.oggetto, p["indice"],
                            lambda dati, problema: wx.CallAfter(self._param_da_rack, p, dati, problema, testo, prima, numero),
                            valore=valore, testo=pulito, cerca=cerca)
            self._annota(self._nome_parametro(p), storia_prima, chiave)
            return
        if testo is not None:
            nato = next((voce for voce in self._della_cache if voce["indice"] == p["indice"]), {})
            formula_sua = con_una_formula_sua(nato)
            if lo_stesso_testo(p, testo) or (formula_sua and e_gia_cosi(p, testo)):
                self.annuncia(p.get("testo", "") + p.get("unita", ""), come_scritto=True)
                return
            if formula_sua or (solo_a_parole(nato) and re.search(r"[^\W\d_]", espressioni.preparata(testo, p.get("unita", "")))):
                self.annuncia(_("Questo valore si scrive solo con Rack in funzione, resta {valore}").format(valore=p.get("testo", "") + p.get("unita", "")),
                              suono="azione_impossibile", come_scritto=True)
                return
            valore = valore_scritto(p, testo)
            minimo, massimo = sorted(limiti(p))
            valore = None if valore is None else min(massimo, max(minimo, valore))
            if valore is None or not math.isfinite(valore):
                self.annuncia(_("{scritto} non accettato, resta {valore}").format(scritto=testo, valore=p.get("testo", "") + p.get("unita", "")),
                              suono="azione_impossibile", come_scritto=True)
                return
            if discreto(p):
                valore = float(round(valore))
        p["valore"] = valore
        p["testo"] = testo_del_valore(p, valore)
        self.oggetto.valori[p["indice"]] = valore
        self._annota(self._nome_parametro(p), storia_prima, chiave)
        self._rinfresca(p)
        self.annuncia(p["testo"] + p.get("unita", ""), come_scritto=True)

    def _param_da_rack(self, p, dati, problema, scritto=None, prima=None, numero=None):
        if not self:
            return
        ultima = numero is None or numero == self._richieste.get(p["indice"])
        if problema is not None or dati is None:
            # Rack ha rifiutato: il valore scritto in anticipo torna quello di prima.
            if ultima and prima is not None:
                p["valore"] = prima
                self._rinfresca(p)
            self.annuncia(_("Rack non ha cambiato il valore: {problema}").format(problema=problema), suono="azione_impossibile")
            return
        if not ultima:
            # Con le ripetizioni veloci una risposta può arrivare dopo la richiesta seguente:
            # non riporta indietro il valore, e non si annuncia.
            return
        for chiave in ("valore", "testo", "unita", "min", "max"):
            if chiave in dati:
                p[chiave] = dati[chiave]
        completa_testo(p)
        self._rinfresca(p)
        valore = p.get("testo", "") + p.get("unita", "")
        # Un testo che Rack non capisce lo lascia com'era, senza errore: lo si dice.
        if scritto is not None and p["valore"] == prima and not e_gia_cosi(p, scritto):
            self.annuncia(_("{scritto} non accettato, resta {valore}").format(scritto=scritto, valore=valore), suono="azione_impossibile", come_scritto=True)
            return
        self.annuncia(valore, come_scritto=True)

    def _gancio(self, evento):
        """Ogni tasto, prima del dialogo: l'Invio sull'elenco dei parametri va a tasto_lista, e
        I, O e D, da soli, sono i tasti rapidi, su qualunque controllo di questa finestra."""
        codice = evento.GetKeyCode()
        if evento.GetEventObject() is self.lista:
            self._cursore_lasciato = None
        if codice in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and evento.GetEventObject() is self.lista:
            self.tasto_lista(evento)
            return
        if codice == wx.WXK_F1 and evento.ControlDown() and evento.ShiftDown() and not evento.AltDown() and self._e_mio(evento.GetEventObject()):
            if self.principale is not None:
                self.principale.informazioni_sul_modulo(self, self.oggetto.plugin, self.oggetto.modello, self.oggetto.nome)
            return
        if codice == ord("P") and evento.ControlDown() and evento.ShiftDown() and not evento.AltDown() and self._e_mio(evento.GetEventObject()):
            if not evento.IsAutoRepeat():
                self.scegli_un_preset()
            return
        if codice == wx.WXK_F1 and evento.ControlDown() and not (evento.AltDown() or evento.ShiftDown()) and self._e_mio(evento.GetEventObject()):
            if self.principale is None:
                self.annuncia(_("Questo comando si usa dalla griglia"), suono="azione_impossibile")
                return
            import manuali
            self.principale.dici_manuale(*manuali.di_chi(self.oggetto), self.oggetto.proprio or self.oggetto.nome)
            return
        if codice in MONITOR and not (evento.ControlDown() or evento.AltDown() or evento.ShiftDown()) and self._e_mio(evento.GetEventObject()):
            if not evento.IsAutoRepeat():
                self.monitor(codice)
            return
        if codice == wx.WXK_F8 and evento.ShiftDown() and not (evento.ControlDown() or evento.AltDown()) and self._e_mio(evento.GetEventObject()):
            if not evento.IsAutoRepeat():
                self.di_i_segnali(canali=True)
            return
        if codice in (ord("Z"), ord("Y")) and evento.ControlDown() and not evento.AltDown() and self._e_mio(evento.GetEventObject()):
            # Il tasto tenuto giù non ripete: annullerebbe tutto in un attimo.
            if not evento.IsAutoRepeat():
                self.annulla_o_ripeti(ripeti=codice == ord("Y") or evento.ShiftDown())
            return
        ctrl, alt, shift = evento.ControlDown(), evento.AltDown(), evento.ShiftDown()
        if codice == ord("S") and ctrl and not alt and self._e_mio(evento.GetEventObject()):
            if not evento.IsAutoRepeat():
                self.salva_il_preset(self, con_nome=shift)
            return
        if codice in (ord("X"), ord("V")) and ctrl and shift and not alt and self._e_mio(evento.GetEventObject()):
            if not evento.IsAutoRepeat():
                if codice == ord("X"):
                    self.taglia_un_capo()
                else:
                    self.incolla_il_capo()
            return
        # Dalla 1.15.0, sull'elenco del Fronte: Ctrl+M mappa il parametro, Ctrl+Shift+M lo smappa.
        # Dalla 1.16.0 Ctrl+M su uno slot impara di nuovo il CC, o la nota.
        if codice == ord("M") and ctrl and not alt and evento.GetEventObject() is self.lista:
            if not evento.IsAutoRepeat():
                p = self.parametro_scelto()
                s = self.scelta_scelta()
                if p is None and s is not None and s.get("mappa") is not None and not shift:
                    self.impara_slot(s["mappa"])
                elif p is None:
                    self.annuncia(_("Ctrl+M mappa un parametro: scendi su uno"), suono="azione_impossibile")
                elif shift:
                    self.smappa_parametro(p)
                else:
                    self.mappa_parametro(p)
            return
        comando = COMANDI_SUL_MODULO.get((codice, alt, shift)) if ctrl else None
        if comando is not None and self._e_mio(evento.GetEventObject()):
            if not evento.IsAutoRepeat():
                self.comando_sul_modulo(comando)
            return
        if codice in TASTI_RAPIDI and not (evento.ControlDown() or evento.AltDown() or evento.ShiftDown()) and self._e_mio(evento.GetEventObject()):
            # Il tasto tenuto giù non ripete: la voce ricomincerebbe a ogni ripetizione.
            if not evento.IsAutoRepeat():
                self.tasto_rapido(codice)
            return
        evento.Skip()

    # Annulla e ripeti

    def _istantanea(self, **adesso):
        """L'istantanea della griglia prima di un cambio. adesso ha, per valori, opzioni e
        periferiche, quello che il Fronte mostra: l'oggetto ricorda solo quello che ha già
        cambiato una volta, e annullare deve sapere dove tornare."""
        prima = self.istantanea()
        stato = prima.stato(self.oggetto) if prima is not None else None
        if stato is not None:
            for nome, cambi in adesso.items():
                getattr(stato, nome).update(copy.deepcopy(cambi))
        return prima

    def _annota(self, nome, prima, chiave=None):
        if prima is not None:
            self.annota(_("{voce} di {oggetto}").format(voce=nome, oggetto=self.oggetto.detto), prima, chiave=chiave)

    def salva_il_preset(self, davanti, con_nome=False):
        """Dalla 3.2.0: Ctrl+S e Ctrl+Shift+S salvano la griglia anche da qui e dalla playlist, che è davanti. Prima in
        queste finestre i due tasti non facevano niente, e non lo dicevano."""
        if self.principale is None:
            self.annuncia(_("Questo comando si usa dalla griglia"), suono="azione_impossibile")
            return
        (self.principale.salva_con_nome if con_nome else self.principale.salva)(davanti)

    def annulla_o_ripeti(self, ripeti=False):
        """Ctrl+Z, Ctrl+Y e Ctrl+Shift+Z, come nella griglia; un passo che toglierebbe questo
        oggetto dalla griglia si fa da lì."""
        if self.annulla is None:
            self.annuncia(_("Niente da ripetere") if ripeti else _("Niente da annullare"), suono="azione_impossibile")
            return
        if self._preset_in_attesa:
            self._annulla_dopo = (ripeti,)
            return
        testo, suono = self.annulla(ripeti=ripeti, tieni=self.oggetto)
        self.annuncia(testo, suono=suono)
        if suono != suoni.NON_RIUSCITO:
            # Che preset ci sia adesso non si sa più: può essere tornato il suono di partenza.
            self.preset_attuale = self.preset_provato = None
            self.ricarica()

    def comando_sul_modulo(self, nome):
        """Ctrl+Shift+T, Ctrl+Alt+T, Ctrl+E e Ctrl+U, come nella griglia: li fa la finestra
        principale, poi il Fronte si rilegge."""
        if self.comando is None:
            self.annuncia(_("Questo comando si usa dalla griglia"), suono="azione_impossibile")
            return
        self.comando(nome, self.oggetto, lambda testo, suono: self._dopo_il_comando(nome, testo, suono))

    def _dopo_il_comando(self, nome, testo, suono):
        if not self:
            return
        self.annuncia(testo, suono=suono)
        if suono != suoni.NON_RIUSCITO:
            if nome in ("inizializza", "casuali"):
                # Il suono non è più quello del preset.
                self.preset_attuale = self.preset_provato = None
            self.ricarica()

    def ricarica(self):
        """Dopo annulla e ripeti: i cavi si rileggono dalla griglia; i parametri, le porte, le
        scelte e il menu da Rack, o senza Rack dall'oggetto. Il titolo dice se il modulo è spento."""
        self.SetTitle(titolo_finestra(self.oggetto, self.casa))
        self.mostra_prese()
        if self.vivo is not None and self._rack_c_e():
            self.vivo.info(self.oggetto, lambda dati, problema: wx.CallAfter(self._info_da_rack, dati, problema))
            self.vivo.periferiche(self.oggetto, lambda dati, problema: wx.CallAfter(self._periferiche_da_rack, dati, problema))
            self.vivo.campi(self.oggetto, lambda dati, problema: wx.CallAfter(self._campi_da_rack, dati, problema))
            self.vivo.menu(self.oggetto, lambda dati, problema: wx.CallAfter(self._menu_da_rack, dati, problema))
            self.chiedi_al_player()
            return
        self._valori_senza_rack()
        self.mostra_parametri()

    def _e_mio(self, controllo):
        """Vero se il controllo sta in questa finestra, e non in un dialogo aperto da lei: nel
        campo dove si scrive un valore o un nome le lettere restano lettere."""
        return isinstance(controllo, wx.Window) and wx.GetTopLevelParent(controllo) is self

    def tasto_lista(self, evento):
        riga = self.riga_menu_scelta()
        if riga is not None:
            self.tasto_menu(riga, evento)
            return
        scelta = self.scelta_scelta()
        if scelta is not None:
            self.tasto_scelta(scelta, evento)
            return
        codice = evento.GetKeyCode()
        ctrl, alt, shift = evento.ControlDown(), evento.AltDown(), evento.ShiftDown()
        p = self.parametro_scelto()
        if codice in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and p is not None:
                if alt and not (ctrl or shift):
                    togli_carattere_di_sistema(self.lista)
                    self.valore_iniziale(p)
                elif not (ctrl or alt or shift):
                    self.scrivi_valore(p)
            return
        if codice in (wx.WXK_LEFT, wx.WXK_RIGHT, wx.WXK_PAGEUP, wx.WXK_PAGEDOWN, wx.WXK_HOME, wx.WXK_END) and not alt:
            if p is not None:
                freccia = codice in (wx.WXK_LEFT, wx.WXK_RIGHT)
                self.passo(p, codice, shift and freccia, ctrl and freccia)
            return
        if codice == wx.WXK_SPACE and not (ctrl or alt):
            if p is not None and not evento.IsAutoRepeat():
                self.premi(p)
            return
        if codice == wx.WXK_F2 and p is not None:
            self.rinomina_parametro(p)
            return
        evento.Skip()

    def passo(self, p, codice, shift=False, ctrl=False):
        nuovo = nuovo_valore(p, codice, shift, ctrl)
        if nuovo is None:
            return
        if nuovo == p["valore"]:
            minimo, massimo = limiti(p)
            valore = f"{p.get('testo', '')}{p.get('unita', '')}"
            # Uguali, e non maggiore o minore: qualche modulo ha i limiti scambiati.
            if nuovo == massimo:
                valore = _("Massimo") + ", " + valore
            elif nuovo == minimo:
                valore = _("Minimo") + ", " + valore
            # Una manopola senza fine corsa non ha un minimo né un massimo da dire: resta il suono.
            self.annuncia(valore, suono="limite_parametro", come_scritto=True)
            return
        # Destra e Sinistra, anche con Shift, vanno almeno fino al testo successivo: la forma d'onda
        # dell'LFO di Surge XT, per esempio, ha voci larghe quasi un decimo dell'intervallo.
        cerca = nuovo - p["valore"] if codice in (wx.WXK_LEFT, wx.WXK_RIGHT) and not ctrl else None
        self.cambia(p, valore=nuovo, cerca=cerca)

    def valore_iniziale(self, p):
        suoni.suona("valore_iniziale")
        predefinito = p.get("predefinito")
        self.cambia(p, valore=predefinito if predefinito is not None else p.get("min") or 0)

    def scrivi_valore(self, p):
        suoni.suona("valore_scritto")
        dialogo = wx.TextEntryDialog(self, _("Valore di {nome}, per esempio {esempio}:").format(
            nome=self._nome_parametro(p), esempio=p.get("testo", "")), _("Scrivi il valore"), p.get("testo", ""))
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            testo = dialogo.GetValue().strip()
        finally:
            dialogo.Destroy()
        if testo:
            self.cambia(p, testo=testo)

    def premi(self, p):
        if opzioni_moduli.e_il_recorder(self.oggetto) and p["indice"] == opzioni_moduli.INDICE_RECORD:
            self.registra()
            return
        if p.get("pulsante"):
            if self.vivo is None:
                self.annuncia(_("Il pulsante si preme solo con Rack in funzione"), suono="azione_impossibile")
                return
            self._comandi_al_player += 1
            self.vivo.premi(self.oggetto, p["indice"], p.get("min") or 0, p["max"] if p.get("max") is not None else 1,
                            lambda dati, problema: wx.CallAfter(self._premuto, p, dati, problema))
            return
        minimo, massimo = limiti(p)
        if discreto(p) and massimo - minimo == 1:
            suoni.suona("pulsante_premuto")
            self.cambia(p, valore=minimo if p["valore"] >= massimo else massimo)
            return
        self.annuncia(_("Non è un pulsante: usa le frecce"), suono="azione_impossibile")

    def registra(self):
        """Il pulsante Record del Recorder: accende e spegne la registrazione, come Ctrl+Shift+R."""
        if self.vivo is None:
            self.annuncia(_("Si registra solo con Rack in funzione"), suono="registrazione_non_riuscita")
            return
        self.vivo.registra([self.oggetto], lambda dati, problema: wx.CallAfter(self._registrato, dati, problema))

    def _registrato(self, dati, problema):
        if not self:
            return
        suono = suoni.della_registrazione(dati, problema)
        if problema is not None:
            self.annuncia(_("La registrazione non è cambiata: {problema}").format(problema=problema), suono=suono)
            return
        self.annuncia(opzioni_moduli.testo_della_registrazione(dati), suono=suono)

    def _premuto(self, p, dati, problema):
        if not self:
            return
        if problema is not None:
            self.annuncia(_("Pulsante non premuto: {problema}").format(problema=problema), suono="azione_impossibile")
            return
        self.annuncia(_("{nome} premuto").format(nome=self._nome_parametro(p)), suono="pulsante_premuto", come_scritto=True)

    def rinomina_parametro(self, p):
        if self._rinomina("parametri", p["indice"], p.get("nome", "")):
            self._rinfresca(p)

    def _rinomina(self, tipo, indice, nome_rack):
        attuale = nomi_personali.nome(self.nomi, self.oggetto.plugin, self.oggetto.modello, tipo, indice) or ""
        dialogo = wx.TextEntryDialog(self, _("Nome nuovo; vuoto torna a quello di Rack, {nome}:").format(nome=nome_rack or _("senza nome")),
                                     _("Rinomina"), attuale)
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return False
            nuovo = dialogo.GetValue()
        finally:
            dialogo.Destroy()
        nomi_personali.rinomina(self.nomi, self.oggetto.plugin, self.oggetto.modello, tipo, indice, nuovo)
        self.salva_nomi()
        return True

    def menu_lista(self, _evento):
        riga = self.riga_menu_scelta()
        if riga is not None:
            self.apri_riga_menu(riga, tutte_le_voci=True)
            return
        p = self.parametro_scelto()
        scelta = self.scelta_scelta()
        if scelta is not None and ("cella" in scelta or "mappa" in scelta or "intero" in scelta):
            self._menu_mappatura(scelta)
            return
        if scelta is not None and "campo_testo" in scelta:
            menu = wx.Menu()
            elemento = menu.Append(wx.ID_ANY, _("Leggi e cambia il testo (Invio)"))
            self.Bind(wx.EVT_MENU, lambda _e: self.modifica_campo(scelta), elemento)
            self.lista.PopupMenu(menu)
            menu.Destroy()
            return
        if scelta is not None:
            menu = wx.Menu()
            azione, etichetta = ((self.scegli_un_preset, _("Scegli (Invio)")) if "preset" in scelta else (self.apri_la_playlist, _("Apri la playlist (Invio)"))
                                 if "playlist" in scelta else (lambda: self.scegli_periferica(scelta), _("Scegli (Invio)")))
            elemento = menu.Append(wx.ID_ANY, etichetta)
            self.Bind(wx.EVT_MENU, lambda _e: azione(), elemento)
            self.lista.PopupMenu(menu)
            menu.Destroy()
            return
        voci = [
            (_("Scrivi il valore (Invio)"), lambda: p and self.scrivi_valore(p)),
            (_("Valore iniziale (Alt+Invio)"), lambda: p and self.valore_iniziale(p)),
            (_("Premi (Spazio)"), lambda: p and self.premi(p)),
            (_("Rinomina (F2)"), lambda: p and self.rinomina_parametro(p)),
            (_("Mappa (Ctrl+M)"), lambda: p and self.mappa_parametro(p)),
            (_("Togli la mappatura (Ctrl+Shift+M)"), lambda: p and self.smappa_parametro(p)),
            (_("Parametri nascosti..."), self.scegli_nascosti),
        ]
        controllo = ("parametro", p["indice"]) if p is not None else None

        def mostra(sue):
            menu = wx.Menu()
            for etichetta, azione in voci:
                elemento = menu.Append(wx.ID_ANY, etichetta)
                self.Bind(wx.EVT_MENU, lambda _e, azione=azione: azione(), elemento)
            # In fondo, le voci che lo sviluppatore del modulo ha dato a questa manopola.
            if sue:
                menu.AppendSeparator()
                _menu, mappa = menu_modulo.costruisci_menu(sue, menu)
                for numero, voce in mappa.items():
                    self.Bind(wx.EVT_MENU, lambda _e, voce=voce: self.esegui_voce_menu(voce, controllo), id=numero)
            self.lista.PopupMenu(menu)
            menu.Destroy()
        self._con_le_sue_voci(controllo, mostra)

    # La playlist di un Player, dalla 2.21.0, issue 17

    def brani(self):
        """La playlist, con le durate che il modulo ha misurato."""
        return [{**b, "durata": self._durate[b["id"]]} if b.get("id") in self._durate else dict(b) for b in playlist.di(self.oggetto)]

    def _tasto_playlist(self, evento):
        if evento.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and not (evento.ControlDown() or evento.AltDown() or evento.ShiftDown()):
                self.apri_la_playlist()
            return
        evento.Skip()

    def apri_la_playlist(self):
        from finestra_playlist import DialogoPlaylist
        dialogo = DialogoPlaylist(self)
        try:
            dialogo.ShowModal()
        finally:
            dialogo.orologio.Stop()
            dialogo.Destroy()
        self.mostra_parametri()
        self.chiedi_al_player()
        self.lista.SetFocus()

    def cartella_dei_brani(self):
        """Da dove comincia il dialogo dei file: la cartella dell'ultimo brano che si legge. Senza, la sceglie Windows, che
        ricorda l'ultima; e non si guarda se c'è, perché un disco di rete spento fermerebbe tutto."""
        import os
        return next((os.path.dirname(b["file"]) for b in reversed(self.brani()) if self.stati_dei_brani.get(b["id"]) == "buono"), "")

    def chiedi_al_player(self, poi=None):
        """Che cosa suona, quanto durano i brani e quali non si leggono; poi(dati) quando Rack risponde, o None se non
        può. Finché di qualche brano non si sa ancora niente, si richiede ogni secondo."""
        if self.vivo is None or not playlist.e_il_player(self.oggetto):
            return

        def arrivati(dati, _problema):
            if not self:
                return
            if dati is None:
                if poi is not None:
                    poi(None)
                return
            if any(b["stato"] == "ignoto" for b in dati["brani"]) and (self._ancora_le_durate is None or not self._ancora_le_durate.IsRunning()):
                self._ancora_le_durate = wx.CallLater(1000, lambda: self and self.chiedi_al_player())
            self.stati_dei_brani = {b["id"]: b["stato"] for b in dati["brani"]}
            self._durate = {b["id"]: b["durata"] for b in dati["brani"] if b.get("durata")}
            riga = self._riga_della_scelta(("playlist",))
            if riga is not None and self.lista.GetString(riga) != self.testo_scelta(self.sopra[riga]):
                # Come in finestra_playlist.rinfresca: così NVDA non rilegge la riga del cursore, se è un'altra.
                scelta = self.lista.GetSelection()
                self.lista.Insert(self.testo_scelta(self.sopra[riga]), riga + 1)
                self.lista.Delete(riga)
                if self.lista.GetSelection() != scelta:
                    self.lista.SetSelection(scelta)
            if poi is not None:
                poi(dati)
        self.vivo.player(self.oggetto, lambda dati, problema: wx.CallAfter(arrivati, dati, problema))

    def metti_i_brani(self, nuova, detto, chiave=None):
        """La playlist nuova, nell'oggetto e in Rack, da annullare con Ctrl+Z; gli spostamenti di seguito sono un passo
        solo. detto è quello che dice la voce."""
        prima = self._istantanea(opzioni={playlist.CHIAVE: self.brani()})
        self.oggetto.opzioni[playlist.CHIAVE] = copy.deepcopy(nuova)
        if self.collegamento is not None:
            def arrivata(_dati, problema):
                # Se Rack è fermo o caduto si sa già, e la playlist gli arriva con l'oggetto quando riparte.
                if self and problema is not None and self.vivo is not None and self._rack_c_e():
                    self.annuncia(_("Rack non ha preso la playlist: {problema}").format(problema=problema), suono="azione_impossibile")
            # Al collegamento, e non a self.vivo: mentre Rack si avvia la richiesta resta in coda, dopo quelle di annulla.
            self.collegamento.opzioni(self.oggetto, {playlist.CHIAVE: copy.deepcopy(nuova)},
                                      lambda dati, problema: wx.CallAfter(arrivata, dati, problema), ricorda=False)
        self._annota(_("Playlist"), prima, ("playlist", id(self.oggetto), chiave) if chiave is not None else None)
        # Nei nomi dei brani C4 è una nota, e non una casa.
        self.annuncia(detto, suono="voce_cambiata", come_scritto=True)

    def suona_il_brano(self, brano):
        """Fa partire il brano, e dice com'è andata davvero: un file che mancava può essere tornato, e uno che c'era può
        essere sparito."""
        if self.vivo is None:
            self.annuncia(self._perche_no(), suono="azione_impossibile")
            return
        nome, mancava = playlist.nome(brano), self.stati_dei_brani.get(brano["id"]) in ("manca", "non_si_legge")
        self._comandi_al_player += 1
        questo, prima = self._comandi_al_player, []

        def arrivata(dati, problema, volte):
            if not self or questo != self._comandi_al_player:
                return
            if dati is None:
                self.annuncia(_("Rack non ha preso il comando: {problema}").format(problema=problema), suono="azione_impossibile")
                return
            stato, durata = next(((b["stato"], b["durata"]) for b in dati["brani"] if b["id"] == brano["id"]), (None, 0))
            prima.append((dati["stato"], dati["brano"]))
            if dati["stato"] == "suona" and dati["brano"] == brano["id"]:
                self.annuncia(_("Suona {nome}").format(nome=nome), come_scritto=True)
            elif stato in ("manca", "non_si_legge") and not (mancava and volte):
                self.annuncia((_("{nome} manca") if stato == "manca" else _("{nome} non si legge")).format(nome=nome), suono="azione_impossibile", come_scritto=True)
            elif volte:
                wx.CallLater(ATTESA_DEL_BRANO, chiedi, None, volte - 1)
            elif prima[0] == prima[-1] and not (stato == "buono" and 0 < durata < 2 * ATTESA_DEL_BRANO / 1000):
                # Se intanto è cambiato qualcosa, o è più corto di due domande, è già partito, e finito.
                self.annuncia(_("{nome} si sta aprendo").format(nome=nome), come_scritto=True)

        def chiedi(vai, volte):
            if self and self.vivo is not None and questo == self._comandi_al_player:
                self.vivo.player(self.oggetto, lambda dati, problema: wx.CallAfter(arrivata, dati, problema, volte), vai=vai)
        chiedi(brano["id"], 8)

    def premi_il_player(self, pulsante):
        """Stop o Pausa del Player, dalla finestra della playlist: si premono i suoi pulsanti, e poi la voce dice come
        sta davvero, perché Pausa ferma e fa ripartire."""
        if self.vivo is None:
            self.annuncia(self._perche_no(), suono="azione_impossibile")
            return
        self._comandi_al_player += 1

        def detto(dati):
            if dati is None:
                return
            brano = next((b for b in dati["brani"] if b["id"] == dati["brano"]), None)
            suona = _("Suona {nome}").format(nome=playlist.nome(brano)) if brano is not None else _("Suona un brano tolto dalla playlist")
            stati = {"fermo": _("Fermo"), "si_ferma": _("Si ferma"), "pausa": _("In pausa"), "suona": suona}
            self.annuncia(stati.get(dati["stato"], ""), come_scritto=True)

        def premuto(_dati, problema):
            if not self:
                return
            if problema is None:
                self.chiedi_al_player(detto)
            else:
                self.annuncia(_("Rack non ha preso il comando: {problema}").format(problema=problema), suono="azione_impossibile")
        self.vivo.premi(self.oggetto, playlist.PULSANTI[pulsante], 0, 1, lambda dati, problema: wx.CallAfter(premuto, dati, problema))

    # I preset del modulo, dalla 2.18.0, issue 21

    def _posto_del_preset(self, percorso=None):
        """Il posto nell'elenco di quel preset, o di quello messo per ultimo; None se non c'è."""
        return next((i for i, p in enumerate(self.preset_moduli) if p.percorso == (percorso or self.preset_attuale)), None)

    def _testo_del_preset(self):
        quanti, posto = len(self.preset_moduli), self._posto_del_preset()
        if posto is not None:
            return _("Preset del modulo: {nome}, {n} di {quanti}").format(nome=self.preset_moduli[posto].nome, n=posto + 1, quanti=quanti)
        return _("Preset del modulo: {quanti}").format(quanti=plurale(quanti, "{n} da provare", "{n} da provare") if quanti else _("nessuno"))

    def _tasto_preset(self, evento):
        """Invio apre l'elenco; Destra e Sinistra mettono subito il preset seguente o il precedente, Home e Fine il
        primo e l'ultimo, per sentirli uno dopo l'altro."""
        codice = evento.GetKeyCode()
        ctrl, alt, shift = evento.ControlDown(), evento.AltDown(), evento.ShiftDown()
        if codice in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and not (ctrl or alt or shift):
                self.scegli_un_preset()
            return
        if codice not in (wx.WXK_LEFT, wx.WXK_RIGHT, wx.WXK_HOME, wx.WXK_END) or alt:
            evento.Skip()
            return
        if not self.preset_moduli:
            self.annuncia(_("{nome} non ha preset. Invio, Salva con nome, ne fa uno").format(nome=self.oggetto.nome), suono="azione_impossibile")
            return
        posto, ultimo = self._posto_del_preset(self.preset_provato), len(self.preset_moduli) - 1
        nuovo = {wx.WXK_LEFT: -1 if posto is None else posto - 1, wx.WXK_RIGHT: 0 if posto is None else posto + 1, wx.WXK_HOME: 0, wx.WXK_END: ultimo}[codice]
        nuovo = max(0, min(nuovo, ultimo))
        if nuovo == posto:
            limite = _("Ultimo preset") if codice in (wx.WXK_RIGHT, wx.WXK_END) else _("Primo preset")
            self.annuncia(f"{limite}. {self.preset_moduli[nuovo].nome}", suono="limite_parametro", come_scritto=True)
            return
        self._metti_il_preset(self.preset_moduli[nuovo])

    def scegli_un_preset(self):
        """Invio sulla riga, o Ctrl+Shift+P da tutta la finestra."""
        if self.principale is None:
            self.annuncia(_("Questo comando si usa dalla griglia"), suono="azione_impossibile")
            return
        scelto = self.principale.scegli_preset(self, self.oggetto, self._preset_salvato, self.preset_attuale)
        if scelto is not None:
            # La cartella può essere cambiata da quando si è aperta la finestra.
            self.preset_moduli = preset_moduli.elenco(self.oggetto.plugin, self.oggetto.modello)
            self._metti_il_preset(scelto)

    def _metti_il_preset(self, scelto):
        if self._preset_in_attesa:
            return
        self._preset_in_attesa, self.preset_provato = True, scelto.percorso
        # I preset provati di seguito si annullano insieme: si torna al suono di partenza.
        self.principale.applica_preset(self.oggetto, scelto, lambda testo, suono, riuscito: self._preset_messo(scelto, testo, suono, riuscito),
                                       chiave=("preset del modulo", id(self.oggetto)))

    def _preset_messo(self, scelto, testo, suono, riuscito):
        if not self:
            # Chiusa prima che Rack rispondesse: un preset che non è andato si deve sapere lo stesso.
            if not riuscito:
                self.principale.dici(testo, suono=suono, come_scritto=True)
            return
        self._preset_in_attesa = False
        annulla, self._annulla_dopo = self._annulla_dopo, None
        if not riuscito:
            # Non ha lasciato niente da annullare: un Ctrl+Z chiesto intanto annullerebbe l'azione di prima.
            self.annuncia(testo, suono=suono, come_scritto=True)
            return
        if annulla is not None:
            self.annulla_o_ripeti(ripeti=annulla[0])
            return
        self.ricarica()
        self.preset_attuale = scelto.percorso
        self.mostra_parametri()
        posto = self._posto_del_preset()
        self.annuncia(scelto.nome if posto is None else _("{nome}, {n} di {quanti}").format(nome=scelto.nome, n=posto + 1, quanti=len(self.preset_moduli)),
                      suono=suono, come_scritto=True)

    def _preset_salvato(self, testo, suono, file):
        if not self:
            self.principale.dici(testo, suono=suono, come_scritto=True)
            return
        if file is not None:
            self.preset_moduli = preset_moduli.elenco(self.oggetto.plugin, self.oggetto.modello)
            self.preset_attuale = self.preset_provato = file
            self.mostra_parametri()
        self.annuncia(testo, suono=suono, come_scritto=True)

    def scegli_nascosti(self):
        senza = [p for p in self.parametri if p.get("sul_pannello") is False]
        if not senza:
            self.annuncia(_("Questo modulo non ha parametri nascosti"))
            return
        voci = [(p["indice"], f"{self._nome_parametro(p)}: {p.get('testo', '')}{p.get('unita', '')}") for p in senza]
        scelti = nomi_personali.mostrati(self.nomi, self.oggetto.plugin, self.oggetto.modello)
        dialogo = DialogoNascosti(self, _("Parametri nascosti di {nome}").format(nome=self.oggetto.detto), voci, scelti)
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            scelti = dialogo.scelti()
        finally:
            dialogo.Destroy()
        nomi_personali.mostra(self.nomi, self.oggetto.plugin, self.oggetto.modello, scelti)
        self.salva_nomi()
        self.mostra_parametri()
        self.lista.SetFocus()

    # Prese

    def _nome_presa(self, tipo, presa, posizione):
        indice = presa.get("indice", posizione) if isinstance(presa, dict) else posizione
        nome_rack = presa.get("nome", "") if isinstance(presa, dict) else str(presa)
        return indice, manopole.nome_presa(self.nomi, self.oggetto, tipo, indice, nome_rack, self.dati_modulo)

    def _cavi_della_presa(self, tipo, indice):
        if self.griglia is None:
            return []
        if tipo == "ingressi":
            return [(testi_cavi.testo_entrata(self.griglia, self.nomi, c), c) for c in self.griglia.cavi_in(self.oggetto) if c.ingresso == indice]
        return [(testi_cavi.testo_uscita(self.griglia, self.nomi, c), c) for c in self.griglia.cavi_out(self.oggetto) if c.uscita == indice]

    # Mappature, dalla 1.15.0; dalla 1.16.0 anche coi mappatori di stoermelder

    def _righe_mappature(self):
        """Le righe di scelta della voce 9: le sedici celle di MIDI-CC, MIDI-Gate, CV-CC e
        CV-Gate, o gli slot del mappatore, con in fondo Mappa nuova se c'è posto, e dalla 1.16.0
        Mappa un modulo intero per MIDI-CAT e CV-MAP."""
        if mappature.celle_di(self.oggetto) is not None:
            return [{"cella": i} for i in range(mappature.NUMERO_CELLE)]
        if mappature.e_mappatore(self.oggetto) and hasattr(self.griglia, "mappe_di"):
            quante = len(self.griglia.mappe_di(self.oggetto))
            righe = [{"mappa": i} for i in range(quante)]
            if quante < mappature.massimo(self.oggetto):
                righe.append({"mappa": None})
            if mappature.tipo_di(self.oggetto).intero:
                righe.append({"intero": True})
            return righe
        return []

    def _nome_cella(self, indice):
        """Il nome della cella: quello della presa sotto di lei, come Cell 3, o Gate 3."""
        celle = mappature.celle_di(self.oggetto)
        for posizione, presa in enumerate(self.prese.get(celle.prese, [])):
            if (presa.get("indice", posizione) if isinstance(presa, dict) else posizione) == indice:
                # Quello di Rack, o di F2: che cosa ascolta la cella, anche una manopola, lo dice il suo valore.
                nome_rack = presa.get("nome", "") if isinstance(presa, dict) else str(presa)
                return nomi_personali.nome_presa(self.nomi, self.oggetto.plugin, self.oggetto.modello, celle.prese, indice, nome_rack)
        return _("Cella {numero}").format(numero=indice + 1)

    def _testo_cella(self, indice):
        celle = mappature.celle_di(self.oggetto)
        valori = mappature.valori_celle(self.oggetto, self.dati_modulo)
        return f"{self._nome_cella(indice)}: {mappature.testo_valore(celle.tipo, valori[indice], celle.prese == "uscite")}"

    def _mappe_dello_slot(self):
        """Le mappature del mappatore, nell'ordine delle righe."""
        if not hasattr(self.griglia, "mappe_di"):
            return []
        return mappature.mappe_del_mappatore(self.griglia, self.oggetto)

    def _mappa_dello_slot(self, indice):
        mappe = self._mappe_dello_slot()
        return mappe[indice] if indice is not None and 0 <= indice < len(mappe) else None

    def _testo_slot(self, indice):
        mappa = self._mappa_dello_slot(indice)
        if mappa is None:
            return _("Mappa nuova")
        return _("Mappa {numero}: {mappa}").format(numero=indice + 1, mappa=mappature.testo_mappa(self.griglia, self.cache, self.nomi, mappa))

    def _seleziona_scelta(self, chiave):
        posizione = self._riga_della_scelta(chiave)
        if posizione is not None:
            self.lista.SetSelection(posizione)

    def _seleziona_mappa(self, mappa):
        mappe = self._mappe_dello_slot()
        if mappa in mappe:
            self._seleziona_scelta(("mappa", mappe.index(mappa)))

    def _tasto_mappatura(self, s, evento):
        codice = evento.GetKeyCode()
        modificatori = evento.ControlDown() or evento.AltDown() or evento.ShiftDown()
        if codice in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.guardia.vale(evento) and not modificatori:
                if "cella" in s:
                    self.impara_cella(s["cella"])
                elif "intero" in s:
                    self.mappa_intero()
                else:
                    self.cambia_slot(s["mappa"])
            return
        if codice == wx.WXK_DELETE and "mappa" in s and not modificatori:
            if not evento.IsAutoRepeat():
                self.togli_slot(s["mappa"])
            return
        evento.Skip()

    def _menu_mappatura(self, s):
        menu = wx.Menu()
        mappa = None
        if "cella" in s:
            voci = [(_("Impara o scrivi (Invio)"), lambda: self.impara_cella(s["cella"]))]
        elif "intero" in s:
            voci = [(_("Scegli l'oggetto (Invio)"), self.mappa_intero)]
        else:
            tipo = mappature.tipo_di(self.oggetto)
            mappa = self._mappa_dello_slot(s["mappa"])
            invio = {"cc": _("Scegli il parametro e il CC (Invio)"), "cc_o_nota": _("Scegli il parametro e il CC o la nota (Invio)")}
            voci = [(invio.get(tipo.impara, _("Scegli il parametro (Invio)")), lambda: self.cambia_slot(s["mappa"]))]
            if mappa is not None:
                if tipo.impara == "cc":
                    voci.append((_("Impara il CC (Ctrl+M)"), lambda: self.impara_slot(s["mappa"])))
                elif tipo.impara == "cc_o_nota":
                    voci.append((_("Impara il CC o la nota (Ctrl+M)"), lambda: self.impara_slot(s["mappa"])))
                voci.append((_("Togli la mappatura (Canc)"), lambda: self.togli_slot(s["mappa"])))
        for etichetta, azione in voci:
            self._voce(menu, etichetta, azione)
        if mappa is not None:
            self._impostazioni_nel_menu(menu, mappa)
        self.lista.PopupMenu(menu)
        menu.Destroy()

    def _voce(self, menu, etichetta, azione, tipo=wx.ITEM_NORMAL, spuntata=False, abilitata=True):
        """Una voce del menu: le voci a scelta e a spunta dicono se sono scelte."""
        elemento = menu.Append(wx.ID_ANY, etichetta, kind=tipo)
        if tipo != wx.ITEM_NORMAL:
            elemento.Check(spuntata)
        elemento.Enable(abilitata)
        self.Bind(wx.EVT_MENU, lambda _e: azione(), elemento)
        return elemento

    def _impostazioni_nel_menu(self, menu, mappa):
        """Dalla 1.16.0, voluto da Gabriele: le impostazioni dello slot, come nel menu dello slot
        in Rack, tranne i LED e il CLK. I modi di MIDI-CAT, il canale di CV-MAP e di CV-PAM, i
        cursori, gli intervalli già pronti e l'etichetta."""
        tipo = mappature.tipo_di(mappa.mappatore)
        valori = mappature.impostazioni(mappa)
        if tipo.impara == "cc_o_nota":
            if mappa.cc is not None:
                self._sottomenu_dei_modi(menu, mappa, _("Modo del CC"), "ccMode", mappature.MODI_CC)
                self._voce(menu, _("14-bit"), lambda: self.imposta_slot(mappa, _("14-bit: {stato}").format(
                    stato=_("spento") if valori.get("cc14bit") else _("acceso")), cc14bit=not valori.get("cc14bit")),
                    wx.ITEM_CHECK, bool(valori.get("cc14bit")), mappa.cc < 32)
            if mappa.nota is not None:
                self._sottomenu_dei_modi(menu, mappa, _("Modo della nota"), "noteMode", mappature.MODI_NOTA)
                opzioni = int(valori.get("midiOptions") or 0)
                accesa = bool(opzioni >> mappature.BIT_VELOCITA_ZERO & 1)
                self._voce(menu, _("Manda note on con velocità 0"), lambda: self.imposta_slot(mappa, _("Note on con velocità 0: {stato}").format(
                    stato=_("spento") if accesa else _("acceso")), midiOptions=opzioni ^ (1 << mappature.BIT_VELOCITA_ZERO)),
                    wx.ITEM_CHECK, accesa)
        if tipo.canali is not None:
            self._sottomenu_dei_canali(menu, mappa, tipo)
        for chiave, nome, minimo, massimo, percento in mappature.cursori(mappa.mappatore):
            testo = mappature.testo_cursore(valori[chiave], percento)
            self._voce(menu, f"{nome}: {testo}...",
                       lambda chiave=chiave, nome=nome, minimo=minimo, massimo=massimo, percento=percento:
                       self.scrivi_cursore(mappa, chiave, nome, minimo, massimo, percento))
        intervalli = mappature.intervalli(mappa.mappatore)
        if intervalli:
            sottomenu = wx.Menu()
            for nome, minimo, massimo in intervalli:
                scelto = math.isclose(valori["min"], minimo) and math.isclose(valori["max"], massimo)
                self._voce(sottomenu, nome, lambda nome=nome, minimo=minimo, massimo=massimo: self.imposta_slot(
                    mappa, _("Intervallo: {nome}").format(nome=nome), min=minimo, max=massimo), wx.ITEM_CHECK, scelto)
            menu.AppendSubMenu(sottomenu, _("Intervallo"))
        if tipo.impara == "cc_o_nota":
            etichetta = valori.get("label") or ""
            self._voce(menu, _("Etichetta: {etichetta}...").format(etichetta=etichetta or _("nessuna")), lambda: self.scrivi_etichetta(mappa))

    def _sottomenu_dei_modi(self, menu, mappa, nome, chiave, modi):
        attuale = mappature.impostazioni(mappa).get(chiave, 0)
        sottomenu = wx.Menu()
        for numero, modo in enumerate(modi):
            self._voce(sottomenu, modo, lambda numero=numero, modo=modo: self.imposta_slot(
                mappa, _("{nome}: {modo}").format(nome=nome, modo=modo), **{chiave: numero}), wx.ITEM_RADIO, attuale == numero)
        testo_attuale = modi[attuale] if isinstance(attuale, int) and 0 <= attuale < len(modi) else str(attuale)
        menu.AppendSubMenu(sottomenu, _("{nome}: {modo}").format(nome=nome, modo=testo_attuale))

    def _sottomenu_dei_canali(self, menu, mappa, tipo):
        """Il canale d'ingresso di CV-MAP, o quello d'uscita di CV-PAM: due sottomenu, uno per
        porta, coi sedici canali. Su CV-PAM un canale preso da un'altra mappatura dice quale, e
        non si sceglie: lo slot è il canale."""
        occupati = {}
        if tipo.canali == "uscita":
            occupati = {m.canale: m for m in self.griglia.mappe_di(mappa.mappatore) if m != mappa}
        canali = wx.Menu()
        for porta in range(2):
            sottomenu = wx.Menu()
            for numero in range(16):
                canale = porta * 16 + numero
                etichetta = _("Canale {numero}").format(numero=numero + 1)
                altra = occupati.get(canale)
                if altra is not None:
                    etichetta += ", " + mappature.nome_oggetto(self.griglia, altra.bersaglio) + " " + mappature.nome_parametro(
                        self.cache, self.nomi, altra.bersaglio, altra.parametro)
                self._voce(sottomenu, etichetta, lambda canale=canale: self.cambia_canale(mappa, canale), wx.ITEM_RADIO,
                           mappa.canale == canale, altra is None)
            nome_porta = _("Ingresso {numero}") if tipo.canali == "ingresso" else _("Uscita {numero}")
            canali.AppendSubMenu(sottomenu, nome_porta.format(numero=porta + 1))
        nome = _("Canale d'ingresso") if tipo.canali == "ingresso" else _("Canale d'uscita")
        menu.AppendSubMenu(canali, f"{nome}: {mappature.testo_canale(tipo.canali, mappa.canale or 0)}")

    def impara_cella(self, indice):
        """Invio su una cella: il CC, o la nota, imparato muovendo il controller o suonando, o
        scritto. Senza Rack l'oggetto lo ricorda, e Rack lo riceve quando riparte."""
        celle = mappature.celle_di(self.oggetto)
        valori = mappature.valori_celle(self.oggetto, self.dati_modulo)
        s = {"cella": indice}
        valore = mappature.impara(self, _("{nome} di {oggetto}").format(nome=self._nome_cella(indice), oggetto=self.oggetto.detto), celle.tipo,
                                  attuale=valori[indice], vivo=self.vivo, avvisa=self.annuncia, ascolta=celle.prese == "uscite")
        self.lista.SetFocus()
        if valore is None:
            self.annuncia(_("Annullato. {riga}").format(riga=self.testo_scelta(s)), suono="apprendimento_annullato")
            return
        if valore == valori[indice]:
            self.annuncia(self.testo_scelta(s), come_scritto=True)
            return
        # Come in Rack, un CC o una nota sta in una cella sola: quella che l'aveva resta senza.
        nuovi = [-1 if v == valore else v for v in valori]
        nuovi[indice] = valore
        prima = self._istantanea(opzioni={celle.chiave: valori})
        if self.vivo is not None:
            self.vivo.opzioni(self.oggetto, {celle.chiave: nuovi}, lambda dati, problema: wx.CallAfter(self._cella_da_rack, s, dati, problema, prima))
            return
        self.oggetto.opzioni[celle.chiave] = nuovi
        self._annota(self._titolo_scelta(s), prima, ("scelta", id(self.oggetto), *chiave_scelta(s)))
        self.mostra_parametri()
        self.annuncia(self.testo_scelta(s), suono="cella_impostata", come_scritto=True)

    def _cella_da_rack(self, s, dati, problema, prima):
        if not self:
            return
        if problema is not None or dati is None:
            self.annuncia(_("La cella non è cambiata: {problema}").format(problema=problema), suono="azione_impossibile")
            return
        self.dati_modulo = dati
        self.mostra_parametri()
        self._annota(self._titolo_scelta(s), prima, ("scelta", id(self.oggetto), *chiave_scelta(s)))
        self.annuncia(self.testo_scelta(s), suono="cella_impostata", come_scritto=True)

    def _si_mappa(self, *altri):
        """Le mappature si cambiano con la finestra principale, che dà mappa e smappa, e per le
        impostazioni e i moduli interi anche imposta e intero: altri sono quelli che servono."""
        if self.mappa_controllo is None or self.smappa is None or not hasattr(self.griglia, "mappe_di") or any(a is None for a in altri):
            self.annuncia(_("Le mappature si fanno dalla finestra di un oggetto della griglia"), suono="azione_impossibile")
            return False
        return True

    def _impara_ingresso(self, mappatore, titolo, attuale):
        """Il CC, o per MIDI-CAT il CC o la nota, imparato o scritto: i campi di Mappa, o None se
        si annulla. attuale è la mappatura che il parametro, o lo slot, aveva, o None."""
        tipo = mappature.tipo_di(mappatore)
        if tipo.impara == "cc":
            cc = mappature.impara(self, titolo, "cc", attuale=attuale.cc if attuale is not None else None, vivo=self.vivo, avvisa=self.annuncia)
            return None if cc is None else {"cc": cc}
        di_prima = None
        if attuale is not None and attuale.cc is not None:
            di_prima = ("cc", attuale.cc)
        elif attuale is not None and attuale.nota is not None:
            di_prima = ("nota", attuale.nota)
        valore = mappature.impara(self, titolo, "cc_o_nota", attuale=di_prima, vivo=self.vivo, avvisa=self.annuncia)
        if valore is None:
            return None
        return {"cc": valore[1], "nota": None} if valore[0] == "cc" else {"cc": None, "nota": valore[1]}

    def _campi_nuovi(self, mappatore, titolo, attuale, stessa):
        """I campi della mappatura nuova: il CC o la nota, se il mappatore li impara; il canale,
        per CV-MAP e CV-PAM, quello dello slot o il primo libero, come ha deciso Gabriele; le
        impostazioni dello slot, se resta lo stesso. attuale è la mappatura di prima, di
        qualunque mappatore, stessa quella dello stesso mappatore. None se si annulla."""
        tipo = mappature.tipo_di(mappatore)
        if tipo.impara is not None:
            campi = self._impara_ingresso(mappatore, titolo, attuale)
            if campi is None:
                return None
        else:
            campi = {"cc": None}
        if tipo.canali is not None:
            canale = stessa.canale if stessa is not None and stessa.canale is not None else mappature.canale_libero(self.griglia, mappatore)
            campi["canale"] = canale if canale is not None else 0
        if stessa is not None:
            campi["impostazioni"] = stessa.impostazioni
        return campi

    def mappa_parametro(self, p):
        """Ctrl+M: mappa il parametro col mappatore della griglia; se ce n'è più d'uno si sceglie
        quale. Il CC, o la nota, si impara muovendo il controller o suonando, o si scrive; CV-MAP e
        CV-PAM prendono il primo canale libero, µMAP niente. µMAP, che ha uno slot solo, lascia la
        mappatura di prima per la nuova."""
        if not self._si_mappa():
            return
        mappatori = mappature.mappatori_della_griglia(self.griglia)
        if not mappatori:
            # Dalla 2.17.0, issue 20: prima si impara, poi si posa. Annullando, la griglia resta com'era.
            nuovo = self.principale.mappatore_da_posare() if self.principale is not None else None
            if nuovo is None:
                self.annuncia(_("Nella griglia non c'è un mappatore, come MIDI Map. Posalo dalla libreria, poi torna qui con Ctrl+M."),
                              suono="azione_impossibile")
                return
            domanda = _("Nella griglia non c'è un mappatore. Poso un {nome} e mappo {parametro}?").format(nome=nuovo.nome, parametro=self._nome_parametro(p))
            if wx.MessageBox(domanda, _("Mappa un parametro"), wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
                self.lista.SetFocus()
                return
            mappatori = [nuovo]
        attuale = self.griglia.mappa_del_controllo(self.oggetto, p["indice"])
        mappatore = mappatori[0]
        if len(mappatori) > 1:
            voci = [(mappature.nome_oggetto(self.griglia, o) + (", " + _("in uso") if attuale is not None and attuale.mappatore is o else ""), o)
                    for o in mappatori]
            mappatore = testi_cavi.scegli(self, _("Con quale mappatore"), [(_("Mappatori"), voci)],
                                          iniziale=attuale.mappatore if attuale is not None else None)
            self.lista.SetFocus()
            if mappatore is None:
                return
        stessa = attuale if attuale is not None and attuale.mappatore is mappatore else None
        campi = self._campi_nuovi(mappatore, _("Mappa {nome} di {oggetto}").format(nome=self._nome_parametro(p), oggetto=self.oggetto.detto),
                                  attuale, stessa)
        self.lista.SetFocus()
        if campi is None:
            self.annuncia(_("Mappatura annullata"), suono="apprendimento_annullato")
            return
        al_posto = None
        mappe = self.griglia.mappe_di(mappatore)
        if stessa is None and mappature.massimo(mappatore) == 1 and mappe:
            al_posto = mappe[0]
        testo, suono = self.mappa_controllo(mappatore, campi.pop("cc"), self.oggetto, p["indice"], al_posto, **campi)
        self.mostra_parametri()
        self.annuncia(testo, suono=suono)

    def smappa_parametro(self, p):
        """Ctrl+Shift+M: toglie la mappatura del parametro."""
        if not self._si_mappa():
            return
        attuale = self.griglia.mappa_del_controllo(self.oggetto, p["indice"])
        if attuale is None:
            self.annuncia(_("{nome} non è mappato").format(nome=self._nome_parametro(p)), suono="azione_impossibile")
            return
        testo, suono = self.smappa(attuale)
        self.mostra_parametri()
        self.annuncia(testo, suono=suono)

    def _scegli_parametro(self, vecchia=None):
        """L'albero degli oggetti della griglia coi loro parametri sotto, chiusi: Invio su un
        oggetto lo apre, su un parametro lo sceglie. Restituisce (oggetto, indice), o None."""
        voci = []
        for oggetto in self._oggetti_da_mappare():
            figli = []
            for indice, nome in mappature.parametri_del_modello(self.cache, self.nomi, oggetto):
                mappa = self.griglia.mappa_del_controllo(oggetto, indice)
                figli.append((nome + (", " + mappature.testo_sul_controllo(mappa) if mappa is not None else ""), ("parametro", oggetto, indice)))
            if figli:
                voci.append((mappature.nome_oggetto(self.griglia, oggetto), ("oggetto", oggetto), figli))
        if not voci:
            self.annuncia(_("Nella griglia non ci sono parametri da mappare"), suono="azione_impossibile")
            return None

        def azione(dialogo, dato):
            if dato[0] != "oggetto":
                return dato
            voce = dialogo.albero.GetSelection()
            dialogo.albero.Expand(voce)
            figlio, _cookie = dialogo.albero.GetFirstChild(voce)
            if figlio.IsOk():
                dialogo.albero.SelectItem(figlio)
            return None
        iniziale = ("parametro", vecchia.bersaglio, vecchia.parametro) if vecchia is not None else None
        scelto = testi_cavi.scegli(self, _("Il parametro da mappare"), [(_("Oggetti"), voci)], azione=azione, iniziale=iniziale)
        return (scelto[1], scelto[2]) if scelto is not None else None

    def _oggetti_da_mappare(self):
        """Gli oggetti della griglia che hanno parametri da mappare, come si legge la griglia: i
        mappatori no."""
        return [o for o in sorted(self.griglia.case.values(), key=lambda o: mappature.ordine_di_lettura(self.griglia, o))
                if not mappature.e_mappatore(o)]

    def cambia_slot(self, indice):
        """Invio su uno slot del mappatore, o su Mappa nuova: il parametro, dall'albero degli
        oggetti, poi il CC o la nota, imparati o scritti, se il mappatore li vuole. Lo slot tiene
        il suo canale e le sue impostazioni."""
        if not self._si_mappa():
            return
        vecchia = self._mappa_dello_slot(indice)
        scelto = self._scegli_parametro(vecchia)
        self.lista.SetFocus()
        if scelto is None:
            return
        bersaglio, parametro = scelto
        gia = self.griglia.mappa_del_controllo(bersaglio, parametro)
        stessa = vecchia if vecchia is not None else (gia if gia is not None and gia.mappatore is self.oggetto else None)
        nome = mappature.nome_parametro(self.cache, self.nomi, bersaglio, parametro)
        campi = self._campi_nuovi(self.oggetto, _("Mappa {nome} di {oggetto}").format(nome=nome, oggetto=mappature.nome_oggetto(self.griglia, bersaglio)),
                                  vecchia if vecchia is not None else gia, stessa)
        self.lista.SetFocus()
        if campi is None:
            self.annuncia(_("Mappatura annullata"), suono="apprendimento_annullato")
            return
        testo, suono = self.mappa_controllo(self.oggetto, campi.pop("cc"), bersaglio, parametro, vecchia, **campi)
        self.mostra_parametri()
        self._seleziona_mappa(self.griglia.mappa_del_controllo(bersaglio, parametro))
        self.annuncia(testo, suono=suono)

    def impara_slot(self, indice):
        """Ctrl+M su uno slot di MIDI Map o di MIDI-CAT: impara di nuovo il CC, o la nota, e il
        parametro resta quello."""
        if not self._si_mappa():
            return
        mappa = self._mappa_dello_slot(indice)
        tipo = mappature.tipo_di(self.oggetto)
        if mappa is None:
            self.annuncia(_("Lo slot è vuoto: Invio sceglie il parametro"), suono="azione_impossibile")
            return
        if tipo.impara is None:
            self.annuncia(_("{nome} non impara dal controller: Invio sceglie il parametro").format(nome=tipo.nome), suono="azione_impossibile")
            return
        nome = mappature.nome_parametro(self.cache, self.nomi, mappa.bersaglio, mappa.parametro)
        campi = self._campi_nuovi(self.oggetto, _("Mappa {nome} di {oggetto}").format(
            nome=nome, oggetto=mappature.nome_oggetto(self.griglia, mappa.bersaglio)), mappa, mappa)
        self.lista.SetFocus()
        if campi is None:
            self.annuncia(_("Mappatura annullata"), suono="apprendimento_annullato")
            return
        testo, suono = self.mappa_controllo(self.oggetto, campi.pop("cc"), mappa.bersaglio, mappa.parametro, mappa, **campi)
        self.mostra_parametri()
        self._seleziona_mappa(self.griglia.mappa_del_controllo(mappa.bersaglio, mappa.parametro))
        self.annuncia(testo, suono=suono)

    def togli_slot(self, indice):
        """Canc su uno slot del mappatore: toglie la mappatura."""
        if not self._si_mappa():
            return
        mappa = self._mappa_dello_slot(indice)
        if mappa is None:
            self.annuncia(_("Lo slot è vuoto"), suono="azione_impossibile")
            return
        testo, suono = self.smappa(mappa)
        self.mostra_parametri()
        rimaste = len(self.griglia.mappe_di(self.oggetto))
        self._seleziona_scelta(("mappa", indice if indice < rimaste else None))
        self.annuncia(testo, suono=suono)

    def imposta_slot(self, mappa, descrizione, **cambi):
        """Una scelta del menu dello slot: le impostazioni cambiate."""
        self._metti_impostazione(mappa, mappature.con_impostazioni(mappa, **cambi), descrizione)

    def cambia_canale(self, mappa, canale):
        tipo = mappature.tipo_di(mappa.mappatore)
        nome = _("Canale d'ingresso") if tipo.canali == "ingresso" else _("Canale d'uscita")
        self._metti_impostazione(mappa, mappa._replace(canale=canale), f"{nome}: {mappature.testo_canale(tipo.canali, canale)}")

    def _metti_impostazione(self, vecchia, nuova, descrizione):
        if not self._si_mappa(self.imposta):
            return
        if nuova == vecchia:
            self.annuncia(descrizione)
            return
        testo, suono = self.imposta(vecchia, nuova, descrizione)
        self.mostra_parametri()
        self._seleziona_mappa(nuova)
        self.annuncia(testo, suono=suono)

    def scrivi_cursore(self, mappa, chiave, nome, minimo, massimo, percento):
        """Slew, minimo, massimo e curva dello slot: si scrive il valore, nei limiti di Rack."""
        attuale = mappature.impostazioni(mappa)[chiave]
        limiti = _("da {minimo} a {massimo}").format(minimo=mappature.testo_cursore(minimo, percento), massimo=mappature.testo_cursore(massimo, percento))
        dialogo = wx.TextEntryDialog(self, _("{nome}, {limiti}:").format(nome=nome, limiti=limiti), _("Impostazione dello slot"),
                                     mappature.testo_cursore(attuale, percento))
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            testo = dialogo.GetValue()
        finally:
            dialogo.Destroy()
            self.lista.SetFocus()
        valore = mappature.leggi_cursore(testo, minimo, massimo, percento)
        if valore is None:
            self.annuncia(_("Scrivi un numero {limiti}").format(limiti=limiti), suono="azione_impossibile")
            return
        self.imposta_slot(mappa, f"{nome}: {mappature.testo_cursore(valore, percento)}", **{chiave: valore})

    def scrivi_etichetta(self, mappa):
        """L'etichetta dello slot di MIDI-CAT, come Custom label di PackOne; vuota si toglie."""
        attuale = mappature.impostazioni(mappa).get("label") or ""
        dialogo = wx.TextEntryDialog(self, _("Etichetta dello slot; vuota, si toglie:"), _("Impostazione dello slot"), attuale)
        try:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            testo = dialogo.GetValue().strip()
        finally:
            dialogo.Destroy()
            self.lista.SetFocus()
        descrizione = _("Etichetta: {etichetta}").format(etichetta=testo) if testo else _("Etichetta tolta")
        self.imposta_slot(mappa, descrizione, label=testo)

    def mappa_intero(self):
        """Invio su Mappa un modulo intero, di MIDI-CAT e CV-MAP: l'oggetto, da un elenco, e i suoi
        parametri prendono uno slot ciascuno, come Map module di PackOne."""
        if not self._si_mappa(self.intero):
            return
        voci = []
        for oggetto in self._oggetti_da_mappare():
            quanti = len(mappature.parametri_del_modello(self.cache, self.nomi, oggetto))
            if quanti:
                voci.append((mappature.nome_oggetto(self.griglia, oggetto) + ", " + plurale(quanti, "{n} parametro", "{n} parametri"), oggetto))
        if not voci:
            self.annuncia(_("Nella griglia non ci sono parametri da mappare"), suono="azione_impossibile")
            return
        bersaglio = testi_cavi.scegli(self, _("Il modulo da mappare intero"), [(_("Oggetti"), voci)])
        self.lista.SetFocus()
        if bersaglio is None:
            return
        testo, suono = self.intero(self.oggetto, bersaglio)
        self.mostra_parametri()
        self.annuncia(testo, suono=suono)

    def scheda_cambiata(self, evento):
        evento.Skip()
        if evento.GetSelection() == 1 and self._prese_da_rifare:
            self.mostra_prese()

    def mostra_prese(self):
        """Riempie l'albero, con i cavi sotto le loro prese, e rimette il fuoco dove c'era: sul
        cavo, o sulla presa, se il cavo non c'è più.

        Solo con la scheda Retro davanti: scegliendo una voce, l'albero manda l'evento di fuoco
        anche da nascosto, e NVDA, sul Fronte appena aperto, leggeva "Ingressi". Lo ha mostrato
        un banco con un gancio WinEvent, nella 0.7.0. Dietro, l'albero resta da rifare, e si
        rifà quando la scheda viene davanti.
        """
        if self.schede.GetSelection() != 1:
            self._prese_da_rifare = True
            return
        self._prese_da_rifare = False
        scelta = self.albero.GetSelection()
        scelto = self.albero.GetItemData(scelta) if scelta.IsOk() else None
        presa_scelta = None
        if scelto is not None and scelto[0] == "cavo":
            presa_scelta = scelto[2]
        self.albero.DeleteAllItems()
        radice = self.albero.AddRoot(_("Prese"))
        da_scegliere = None
        for tipo, titolo in (("ingressi", _("Ingressi")), ("uscite", _("Uscite"))):
            prese = self.prese[tipo]
            ramo = self.albero.AppendItem(radice, f"{titolo}, {len(prese)}", data=(tipo, None))
            for posizione, presa in enumerate(prese):
                indice, nome = self._nome_presa(tipo, presa, posizione)
                cavi = self._cavi_della_presa(tipo, indice)
                if self.griglia is not None:
                    collegata = bool(cavi)
                else:
                    collegata = isinstance(presa, dict) and presa.get("collegato")
                if len(cavi) > 1:
                    stato = plurale(len(cavi), "{n} cavo", "{n} cavi")
                else:
                    stato = _("collegata") if collegata else _("nessun cavo")
                voce = self.albero.AppendItem(ramo, f"{nome}, {stato}", data=(tipo, indice))
                if scelto == (tipo, indice) or presa_scelta == (tipo, indice):
                    da_scegliere = voce
                for testo_cavo, cavo in cavi:
                    figlio = self.albero.AppendItem(voce, testo_cavo, data=("cavo", cavo, (tipo, indice)))
                    # Un cavo che l'oggetto manda a sé stesso sta sotto due prese: vale quella di prima.
                    if scelto is not None and scelto[0] == "cavo" and scelto[1] is cavo and scelto[2] == (tipo, indice):
                        da_scegliere = figlio
                if cavi:
                    self.albero.Expand(voce)
            self.albero.Expand(ramo)
            if scelto == (tipo, None):
                da_scegliere = ramo
        voci_espansori = self._aggiungi_gli_espansori(radice)
        if scelto is not None and scelto[0] == "espansori" and voci_espansori:
            # Il ramo, o la stessa riga, o l'ultima se adesso sono di meno.
            da_scegliere = voci_espansori[0 if scelto[1] is None else min(scelto[1] + 1, len(voci_espansori) - 1)]
        if da_scegliere is None:
            da_scegliere, _cookie = self.albero.GetFirstChild(radice)
        if da_scegliere is not None and da_scegliere.IsOk():
            self.albero.SelectItem(da_scegliere)

    def _aggiungi_gli_espansori(self, radice):
        """Dalla 2.16.0, issue 22: in fondo al Retro, solo quando serve, a che modulo è attaccato questo
        espansore, e quali espansori ha attaccati. Voci da leggere soltanto, col dato ("espansori", posto).
        Restituisce il ramo e le sue voci, o una lista vuota."""
        if self.griglia is None or self.griglia.dove(self.oggetto) is None:
            return []
        righe = []
        mio = espansori.legami(self.griglia.case, self.cache).get(id(self.oggetto))
        if mio is not None:
            legame = mio[2]
            casa = g.coordinata(*self.griglia.dove(legame.altro)) if legame.altro is not None else None
            righe.append(espansori.testo_del_legame(self.oggetto, legame, self.cache, casa))
        for altro, casa in espansori.attaccati_a(self.griglia.case, self.cache, self.oggetto):
            righe.append(_("{casa} {nome}, un suo espansore").format(casa=g.coordinata(*casa), nome=altro.detto))
        if not righe:
            return []
        ramo = self.albero.AppendItem(radice, _("Espansori, {n}").format(n=len(righe)), data=("espansori", None))
        voci = [self.albero.AppendItem(ramo, riga, data=("espansori", posto)) for posto, riga in enumerate(righe)]
        self.albero.Expand(ramo)
        return [ramo, *voci]

    def tasto_albero(self, evento):
        codice = evento.GetKeyCode()
        voce = self.albero.GetSelection()
        dati = self.albero.GetItemData(voce) if voce.IsOk() else None
        if codice == wx.WXK_DELETE and not (evento.ControlDown() or evento.AltDown() or evento.ShiftDown()):
            if dati and dati[0] == "cavo" and self.scollega is not None:
                self.annuncia(self.scollega(dati[1]))
                self.mostra_prese()
            else:
                self.annuncia(_("Canc toglie un cavo: scendi sul cavo, sotto la sua presa"), suono="azione_impossibile")
            return
        if codice == wx.WXK_F2:
            if dati and dati[0] in ("ingressi", "uscite") and dati[1] is not None:
                tipo, indice = dati
                presa = next((p for p in self.prese[tipo] if isinstance(p, dict) and p.get("indice") == indice), {})
                if self._rinomina(tipo, indice, presa.get("nome", "")):
                    self.mostra_prese()
            return
        evento.Skip()

    # Taglia e incolla dei cavi, dalla 2.15.0, issue 18

    def _presa_del_retro(self):
        """Dove sta il cursore nell'albero del Retro: (cavo, tipo, indice), con cavo None su una presa e
        indice None su Ingressi o Uscite. None sul Fronte, o senza una voce scelta."""
        if self.schede.GetSelection() != 1:
            return None
        voce = self.albero.GetSelection()
        dati = self.albero.GetItemData(voce) if voce.IsOk() else None
        if not dati or dati[0] == "espansori":
            return None
        if dati[0] == "cavo":
            return dati[1], *dati[2]
        return None, *dati

    def taglia_un_capo(self):
        """Ctrl+Shift+X: prende in mano il capo di un cavo di questo oggetto. Nel Retro è quello sotto il
        cursore, sul cavo o sulla presa che ne ha uno solo; con più cavi sulla presa, e sul Fronte, si
        sceglie da un elenco. Il cavo resta collegato finché il capo non si incolla altrove."""
        if self.principale is None:
            self.annuncia(_("Questo comando si usa dalla griglia"), suono="azione_impossibile")
            return
        presa = self._presa_del_retro()
        rami = self.principale.capi_dell_oggetto(self.oggetto)
        if presa is not None and presa[2] is not None:
            _cavo, tipo, indice = presa
            rami = [(titolo, [voce for voce in voci if voce[1][1:] == (tipo, indice)]) for titolo, voci in rami]
        capi = [dato for _titolo, voci in rami for _testo, dato in voci]
        if not capi:
            self.annuncia(_("Nessun cavo su questa presa") if presa is not None and presa[2] is not None
                          else _("{nome} non ha cavi").format(nome=self.oggetto.detto), suono="azione_impossibile")
            return
        if presa is not None and presa[0] is not None:
            scelta = presa
        elif presa is not None and presa[2] is not None and len(capi) == 1:
            scelta = capi[0]
        else:
            scelta = testi_cavi.scegli(self, self.principale.titolo_del_taglio(self.oggetto), rami)
        if scelta is not None:
            self.annuncia(self.principale.prendi_il_capo(self.oggetto, *scelta) + " " + _("Ctrl+Shift+V sulla presa d'arrivo, qui o in un altro oggetto."),
                          suono="cavo_tolto")

    def incolla_il_capo(self):
        """Ctrl+Shift+V: posa qui il cavo in mano. Nel Retro sulla presa sotto il cursore, se è del tipo
        giusto; sul Fronte, o su Ingressi e Uscite, la porta si sceglie da un elenco."""
        if self.principale is None:
            self.annuncia(_("Questo comando si usa dalla griglia"), suono="azione_impossibile")
            return
        # Un cavo nuovo si prende dalla griglia: qui Ctrl+Invio non fa niente.
        problema = (_("Nessun cavo in mano: taglialo con Ctrl+Shift+X, o prendine uno nuovo dalla griglia") if self.principale.cavo_in_mano is None
                    else self.principale.problema_della_mano())
        if problema is not None:
            self.annuncia(problema, suono="azione_impossibile")
            return
        presa = self._presa_del_retro()
        if presa is not None and presa[2] is not None:
            _cavo, tipo, indice = presa
            if tipo != self.principale.tipo_d_arrivo():
                self.annuncia(_("Il cavo in mano va su un'uscita, e questo è un ingresso") if tipo == "ingressi"
                              else _("Il cavo in mano va su un ingresso, e questa è un'uscita"), suono="azione_impossibile")
                return
        else:
            titolo, rami = self.principale.porte_d_arrivo(self.oggetto)
            if not rami:
                self.annuncia(self.principale.testo_senza_porte(self.oggetto), suono="azione_impossibile")
                return
            scelta = testi_cavi.scegli(self, titolo, rami)
            if scelta is None:
                return
            indice = scelta[1]
        testo, suono = self.principale.posa_in_mano(self.oggetto, indice)
        self.annuncia(testo, suono=suono)
        self.mostra_prese()

    def menu_albero(self, _evento):
        """Il menu del cavo, col tasto Applicazioni o Shift+F10: su un cavo, o su una presa, per
        tutti i suoi cavi e, dalla 2.20.0, con le voci che lo sviluppatore del modulo le ha dato."""
        voce = self.albero.GetSelection()
        dati = self.albero.GetItemData(voce) if voce.IsOk() else None
        if dati and dati[0] == "cavo":
            cavi = [dati[1]]
        elif dati and dati[0] in ("ingressi", "uscite") and dati[1] is not None:
            cavi = [cavo for _testo, cavo in self._cavi_della_presa(*dati)]
        else:
            return
        controllo = ("ingresso" if dati[0] == "ingressi" else "uscita", dati[1]) if dati[0] != "cavo" else None
        self._con_le_sue_voci(controllo, lambda sue: self._menu_della_presa(cavi, sue, controllo))

    def _menu_della_presa(self, cavi, sue, controllo):
        if not cavi and not sue:
            self.annuncia(_("Nessun cavo su questa presa"), suono="azione_impossibile")
            return
        scelta = testi_cavi.menu_del_cavo(self, self.albero, cavi, togli=self.scollega is not None, sue=sue)
        if scelta is None:
            return
        if scelta[0] == "voce":
            self.esegui_voce_menu(scelta[1], controllo)
            return
        if scelta[0] == "togli":
            self.annuncia(self.scollega(cavi[0]))
        elif self.colora is not None:
            self.annuncia(self.colora(cavi, scelta[1]))
        self.mostra_prese()


def apri(genitore, oggetto, colonna, riga, cache, nomi, vivo=None, dici=None, salva_nomi=None, griglia=None, scollega=None, braille=None,
         colora=None, annota=None, istantanea=None, annulla=None, comando=None, mappa=None, smappa=None, imposta=None, intero=None,
         principale=None, parametro=None):
    """Apre la finestra dell'oggetto, con la descrizione del modulo presa dalla cache; parametro è il numero di
    quello da cui partire."""
    descrizione = cache.get("plugin", {}).get(oggetto.plugin, {}).get("modelli", {}).get(oggetto.modello)
    finestra = FinestraOggetto(genitore, oggetto, g.coordinata(colonna, riga), descrizione, nomi, vivo, dici, salva_nomi, griglia, scollega, braille,
                               colora, annota, istantanea, annulla, comando, mappa, smappa, cache, imposta, intero, principale)
    if parametro is not None:
        finestra.parti_dal_parametro(parametro)
    try:
        finestra.ShowModal()
    finally:
        finestra.smetti_display()
        componente_nvda.componente().togli_il_segno(finestra.display)
        finestra.Destroy()
