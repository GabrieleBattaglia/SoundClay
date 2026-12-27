"""Gli strumenti di Chiedi alla AI: quello che il modello guarda e cambia nella griglia.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 21 dicembre 2026 con la 2.0.0, issue 12 di Gabriele.

Esecutore.esegui gira nel filo della AI, non in quello di wx: la griglia la tocca solo dentro
principale(funzione), che esegue la funzione nel filo di wx e ne restituisce il risultato; Rack
lo interroga aspettando la sua risposta. Ogni strumento restituisce un dizionario per il modello,
con "errore" se non si è potuto.

Ogni cambio si dice a voce, accodato agli altri, col suono della stessa azione fatta a mano, e
si annota con la chiave della domanda: i cambi di seguito sono un passo solo di Ctrl+Z. Se nel
frattempo Gabriele fa qualcosa, i cambi che seguono sono un passo nuovo.
"""

import contextlib
import copy
import threading
import time

import cache_nomi
import cavi as c
import colori
import espressioni
import griglia as g
import nomi_personali
import segnali
from dal_vivo import IN_FUNZIONE
from lingua import _

# Quanto si aspetta una risposta di Rack, in secondi.
ATTESA_RACK = 20.0
# Fra le due letture del Display: la prima comincia la misura dei segnali, come nel Fronte.
PAUSA_MISURA, MISURE = 0.45, 4
# E quante altre, se un LED lampeggia piano e il ponte non l'ha ancora guardato abbastanza.
MISURE_DEI_LED = 7
# Dopo ogni cambio, perché i suoni non si sovrappongano.
PAUSA_CAMBIO = 0.4
# Quanti moduli dà al massimo cerca_moduli.
MODULI_MASSIMI = 30
# Dalla 2.1.0: le domande suggerite dalla AI, in pulsanti sotto la risposta.
SUGGERIMENTI_MASSIMI = 3


class Errore(Exception):
    """Un problema da dire al modello."""


def _senza_spazi(testo):
    return " ".join(str(testo).split()).casefold()


class Esecutore:
    def __init__(self, finestra, principale):
        self.f = finestra
        self.principale = principale
        self.chiave = None
        self.cambi = []
        self.suggerimenti = []
        # Vero quando la finestra del dialogo si chiude, o si apre o si crea un altro preset: gli
        # strumenti non toccano più niente, e la domanda in corso finisce.
        self.fermo = False

    def nuova_domanda(self, numero):
        """Una domanda nuova: i suoi cambi sono un passo nuovo di Ctrl+Z."""
        self.chiave = ("ai", numero)
        self.cambi = []
        self.suggerimenti = []

    def esegui(self, nome, argomenti):
        import ai
        if self.fermo:
            raise ai.Fermata()
        if nome not in {voce[0] for voce in ai.STRUMENTI}:
            return {"errore": f"strumento sconosciuto: {nome}"}
        try:
            return getattr(self, "_" + nome)(**argomenti)
        except Errore as problema:
            return {"errore": str(problema)}
        except TypeError as problema:
            return {"errore": f"argomenti sbagliati per {nome}: {problema}"}

    # Aiuti

    def _rack_acceso(self):
        vivo = self.f.vivo
        return vivo is not None and getattr(vivo, "stato_rack", "") == IN_FUNZIONE

    def _serve_rack(self):
        if not self._rack_acceso():
            raise Errore(_("Rack non è in funzione: l'utente può riavviarlo dal menu Rack"))

    def _rack(self, chiedi):
        """Manda una richiesta a Rack e ne aspetta la risposta: chiedi(richiamo)."""
        fatto, esito = threading.Event(), {}

        def richiamo(dati, problema):
            esito["dati"], esito["problema"] = dati, problema
            fatto.set()

        chiedi(richiamo)
        if not fatto.wait(ATTESA_RACK):
            raise Errore(_("Rack non ha risposto in tempo"))
        if esito["problema"] is not None or esito["dati"] is None:
            raise Errore(_("Rack ha rifiutato: {problema}").format(problema=esito["problema"]))
        return esito["dati"]

    def _casa(self, casa):
        try:
            colonna, riga = g.leggi_coordinata(str(casa))
        except ValueError:
            raise Errore(_("{casa} non è una casa: si scrive come A1 o C3").format(casa=casa)) from None
        if not self.f.griglia.dentro(colonna, riga):
            raise Errore(_("{casa} è fuori dalla griglia, che ha {colonne} colonne e {righe} righe").format(
                casa=g.coordinata(colonna, riga), colonne=self.f.griglia.colonne, righe=self.f.griglia.righe))
        return colonna, riga

    def _oggetto(self, casa):
        colonna, riga = self._casa(casa)
        oggetto = self.f.griglia.oggetto(colonna, riga)
        if oggetto is None:
            raise Errore(_("La casa {casa} è vuota").format(casa=g.coordinata(colonna, riga)))
        return oggetto

    def _dove(self, oggetto):
        casa = self.f.griglia.dove(oggetto)
        return g.coordinata(*casa) if casa is not None else "?"

    def _presa(self, oggetto, tipo, testo):
        """L'indice della presa scritta col nome, quello di F2 o di Rack, o col numero."""
        prese = c.prese(oggetto, tipo)
        testo = str(testo).strip()
        if testo.isdigit():
            for indice, _nome in prese:
                if indice + 1 == int(testo):
                    return indice
        cercato = _senza_spazi(testo)
        for prefisso in ("in ", "out "):
            cercato = cercato.removeprefix(prefisso)
        nomi = [(indice, _senza_spazi(c.nome_porta(self.f.nomi, oggetto, tipo, indice)), _senza_spazi(nome)) for indice, nome in prese]
        for indice, mostrato, di_rack in nomi:
            if cercato in (mostrato, di_rack):
                return indice
        simili = [indice for indice, mostrato, di_rack in nomi if cercato and (cercato in mostrato or cercato in di_rack)]
        if len(simili) == 1:
            return simili[0]
        elenco = ", ".join(c.nome_porta(self.f.nomi, oggetto, tipo, indice) for indice, _nome in prese) or _("nessuna")
        if tipo == "ingressi":
            raise Errore(_("{nome} non ha l'ingresso {presa}; i suoi ingressi: {elenco}").format(nome=oggetto.detto, presa=testo, elenco=elenco))
        raise Errore(_("{nome} non ha l'uscita {presa}; le sue uscite: {elenco}").format(nome=oggetto.detto, presa=testo, elenco=elenco))

    def _libero(self):
        if self.f.sollevato is not None:
            raise Errore(_("L'utente tiene in mano {nome}, sollevato dalla griglia: deve prima posarlo").format(nome=self.f.sollevato.detto))

    def _cambiato(self, prima, testo, suono=None):
        """Nel filo di wx, dopo un cambio: la griglia ridisegnata, il passo di Ctrl+Z con quelli
        della stessa domanda, e la frase detta in coda alle altre."""
        self.cambi.append(testo)
        n = len(self.cambi)
        nome = _("un cambio della AI") if n == 1 else _("{n} cambi della AI").format(n=n)
        self.f.disegna()
        self.f.annota(nome, prima, chiave=self.chiave)
        self.f.accoda(testo, suono=suono)

    def _dopo_il_cambio(self):
        time.sleep(PAUSA_CAMBIO)

    # Le letture

    def _leggi_patch(self):
        return self.principale(self._patch)

    def _patch(self):
        griglia, nomi = self.f.griglia, self.f.nomi
        oggetti = []
        for (colonna, riga), oggetto in sorted(griglia.case.items(), key=lambda voce: (voce[0][1], voce[0][0])):
            voce = {"casa": g.coordinata(colonna, riga), "nome": oggetto.detto, "plugin": oggetto.plugin, "modello": oggetto.modello,
                    "ingressi": [c.nome_porta(nomi, oggetto, "ingressi", indice) for indice, _nome in c.prese(oggetto, "ingressi")],
                    "uscite": [c.nome_porta(nomi, oggetto, "uscite", indice) for indice, _nome in c.prese(oggetto, "uscite")]}
            if oggetto.spento:
                voce["spento"] = True
            oggetti.append(voce)
        cavi = [{"da": c.capo(griglia, nomi, cavo.da, "uscite", cavo.uscita), "a": c.capo(griglia, nomi, cavo.a, "ingressi", cavo.ingresso),
                 "colore": colori.detto(cavo.colore, cavo.a_mano)} for cavo in griglia.cavi]
        return {"colonne": griglia.colonne, "righe": griglia.righe, "rack_in_funzione": self._rack_acceso(), "oggetti": oggetti, "cavi": cavi}

    def _prese_con_cavi(self, oggetto):
        griglia, nomi = self.f.griglia, self.f.nomi
        risultato = {}
        for tipo in ("ingressi", "uscite"):
            elenco = []
            for indice, _nome in c.prese(oggetto, tipo):
                voce = {"numero": indice + 1, "nome": c.nome_porta(nomi, oggetto, tipo, indice)}
                if tipo == "ingressi":
                    altri = [c.capo(griglia, nomi, cavo.da, "uscite", cavo.uscita) for cavo in griglia.cavi if cavo.a is oggetto and cavo.ingresso == indice]
                else:
                    altri = [c.capo(griglia, nomi, cavo.a, "ingressi", cavo.ingresso) for cavo in griglia.cavi if cavo.da is oggetto and cavo.uscita == indice]
                if altri:
                    voce["collegata a"] = altri
                elenco.append(voce)
            risultato[tipo] = elenco
        return risultato

    def _leggi_oggetto(self, casa):
        oggetto, voce = self.principale(lambda: self._descrizione(casa))
        if not self._rack_acceso():
            voce["parametri"] = _("Rack non è in funzione: i parametri non si leggono")
            return voce
        parametri = self._parametri(oggetto)
        voce["parametri"] = [self._voce_parametro(oggetto, p) for p in parametri]
        # Dalla 2.3.0 le porte audio e MIDI: un MIDI to CV che non ascolta SoundClay keyboard, o
        # una tastiera vera, non suona.
        with contextlib.suppress(Errore):
            porte = self._rack(lambda richiamo: self.f.vivo.periferiche(oggetto, richiamo))
            if porte:
                voce["periferiche"] = [self._voce_periferica(p) for p in porte]
        return voce

    def _voce_periferica(self, porta):
        """Una porta audio o MIDI del modulo, coi nomi del driver e del dispositivo."""
        if porta.get("tipo") == "audio":
            tipo = "audio"
        else:
            tipo = _("MIDI in ingresso") if porta.get("ingresso") else _("MIDI in uscita")
        voce = {"tipo": tipo, "driver": porta.get("nome_driver") or _("nessuno"), "dispositivo": porta.get("nome_dispositivo") or _("nessuno")}
        if porta.get("tipo") == "midi" and porta.get("nome_canale"):
            voce["canale"] = porta["nome_canale"]
        return voce

    def _descrizione(self, casa):
        oggetto = self._oggetto(casa)
        voce = {"casa": self._dove(oggetto), "nome": oggetto.detto, "plugin": oggetto.plugin, "modello": oggetto.modello,
                **self._prese_con_cavi(oggetto)}
        if oggetto.spento:
            voce["spento"] = True
        return oggetto, voce

    def _parametri(self, oggetto):
        """I parametri che il Fronte mostra, letti da Rack, col testo dei valori."""
        from finestra_oggetto import completa_testo
        dati = self._rack(lambda richiamo: self.f.vivo.info(oggetto, richiamo))
        mostrati = self.principale(lambda: set(nomi_personali.mostrati(self.f.nomi, oggetto.plugin, oggetto.modello)))
        return [completa_testo(p) for p in dati.get("parametri", []) if p.get("sul_pannello") is not False or p["indice"] in mostrati]

    def _nome_parametro(self, oggetto, p):
        return nomi_personali.nome_da_mostrare(self.f.nomi, oggetto.plugin, oggetto.modello, "parametri", p["indice"], p.get("nome", ""))

    def _voce_parametro(self, oggetto, p):
        from finestra_oggetto import senza_etichette, testo_del_valore
        unita = p.get("unita", "")
        voce = {"numero": p["indice"] + 1, "nome": self._nome_parametro(oggetto, p), "valore": f"{p.get('testo', '')}{unita}"}
        if p.get("pulsante"):
            voce["pulsante"] = True
        elif p.get("posizioni"):
            voce["posizioni"] = list(p["posizioni"])
        elif senza_etichette(p):
            voce["posizioni"] = [_("spento"), _("acceso")]
        elif p.get("min") is not None and p.get("max") is not None:
            voce["da"] = testo_del_valore(p, p["min"]) + unita
            voce["a"] = testo_del_valore(p, p["max"]) + unita
        else:
            voce["senza fine corsa"] = True
        if p.get("descrizione"):
            voce["descrizione"] = p["descrizione"]
        return voce

    def _parametro(self, oggetto, parametri, testo):
        testo = str(testo).strip()
        if testo.isdigit():
            for p in parametri:
                if p["indice"] + 1 == int(testo):
                    return p
        cercato = _senza_spazi(testo)
        nomi = [(p, _senza_spazi(self._nome_parametro(oggetto, p)), _senza_spazi(p.get("nome", ""))) for p in parametri]
        for p, mostrato, di_rack in nomi:
            if cercato in (mostrato, di_rack):
                return p
        simili = [p for p, mostrato, di_rack in nomi if cercato and (cercato in mostrato or cercato in di_rack)]
        if len(simili) == 1:
            return simili[0]
        elenco = ", ".join(self._nome_parametro(oggetto, p) for p in parametri) or _("nessuno")
        raise Errore(_("{nome} non ha il parametro {parametro}; i suoi parametri: {elenco}").format(nome=oggetto.detto, parametro=testo, elenco=elenco))

    def _misura(self, casa):
        self._serve_rack()
        oggetto = self.principale(lambda: self._oggetto(casa))
        self._rack(lambda richiamo: self.f.vivo.letture(oggetto, richiamo))
        prese, dati = [], {}
        for volta in range(MISURE + MISURE_DEI_LED):
            if volta >= MISURE and dati.get("led_completi", True):
                break
            # Una lettura parla dell'ultimo mezzo secondo: per un LFO lento se ne mettono insieme quattro.
            time.sleep(PAUSA_MISURA)
            dati = self._rack(lambda richiamo: self.f.vivo.letture(oggetto, richiamo))
            prese = segnali.unisci(prese, dati.get("prese") or [])
        self.f.vivo.smetti_di_osservare()
        dati = {**dati, "prese": prese}

        def righe():
            from finestra_oggetto import righe_display
            return {"casa": self._dove(oggetto), "nome": oggetto.detto, "letture": righe_display(dati, segnali.con_i_nomi(self.f.nomi, oggetto), alla_voce=True)}

        return self.principale(righe)

    def _cerca_moduli(self, testo):
        parole = _senza_spazi(testo).split()
        trovati = []
        for modulo in self.principale(self.f.moduli_della_libreria):
            plugin, modello = modulo.get("chi") or (modulo["plugin"], modulo["modello"])
            pagliaio = _senza_spazi(" ".join([modulo["nome"], modulo.get("nome_plugin", ""), plugin, modello, modulo.get("descrizione", ""),
                                              *modulo.get("etichette", [])]))
            if all(parola in pagliaio for parola in parole):
                trovati.append({"plugin": plugin, "modello": modello, "nome": modulo["nome"], "marca": modulo.get("nome_plugin", ""),
                                "descrizione": modulo.get("descrizione", "")[:200], "ingressi": len(modulo.get("ingressi", [])),
                                "uscite": len(modulo.get("uscite", [])),
                                **({"espansore": modulo["espansore"]} if modulo.get("espansore") else {})})
        if not trovati:
            for modulo in cache_nomi.solo_da_guardare(self.f.cache):
                if parole and all(parola in _senza_spazi(f"{modulo['nome']} {modulo['modello']} {modulo['nome_plugin']}") for parola in parole):
                    return {"trovati": 0, "moduli": [], "nota": self._solo_da_guardare(modulo)}
            return {"trovati": 0, "moduli": [], "nota": _("Nessun modulo installato con {testo}").format(testo=testo)}
        return {"trovati": len(trovati), "moduli": trovati[:MODULI_MASSIMI]}

    @staticmethod
    def _solo_da_guardare(modulo):
        return _("{nome}, {plugin}, è installato, ma è solo visivo: se serve lo posa l'utente dalla libreria, senza Nascondi moduli solo visivi").format(nome=modulo["nome"], plugin=modulo["nome_plugin"])

    # I cambi

    def _collega(self, da, uscita, a, ingresso):
        risultato = self.principale(lambda: self._fai_collega(da, uscita, a, ingresso))
        self._dopo_il_cambio()
        return risultato

    def _fai_collega(self, da, uscita, a, ingresso):
        self._libero()
        griglia, nomi = self.f.griglia, self.f.nomi
        partenza, arrivo = self._oggetto(da), self._oggetto(a)
        indice_uscita, indice_ingresso = self._presa(partenza, "uscite", uscita), self._presa(arrivo, "ingressi", ingresso)
        esistente = griglia.cavo_fra(partenza, indice_uscita, arrivo, indice_ingresso)
        if esistente is not None:
            return {"fatto": _("Già collegati. {cavo}").format(cavo=c.frase_cavo(griglia, nomi, esistente))}
        prima = self.f.istantanea()
        cavo, altri = griglia.collega(partenza, indice_uscita, arrivo, indice_ingresso)
        if self.f.vivo is not None:
            self.f.vivo.collega(cavo)
        breve = _("Collegato {da} a {a}").format(da=self._dove(partenza), a=self._dove(arrivo))
        fatto = _("Collegato. {cavo}").format(cavo=c.frase_cavo(griglia, nomi, cavo))
        if altri:
            quanti = c.frase_quanti(griglia, nomi, cavo)
            breve, fatto = f"{breve}. {quanti}", f"{fatto} {quanti}"
        self._cambiato(prima, breve, suono="cavo_aggiunto" if altri else "cavo_collegato")
        return {"fatto": fatto}

    def _cavi_della_presa(self, oggetto, tipo, indice, altra_casa, altra_presa):
        """I cavi di una presa. Dalla 2.5.0 anche un ingresso ne può avere più d'uno: con altra_casa
        solo quelli che vengono da quell'oggetto, o ci vanno, e con altra_presa solo quello fra le due
        prese. Errore se non ce n'è."""
        griglia, nomi = self.f.griglia, self.f.nomi
        entrata = tipo == "ingressi"
        cavi = griglia.cavi_nell_ingresso(oggetto, indice) if entrata else [cavo for cavo in griglia.cavi_out(oggetto) if cavo.uscita == indice]
        capo = c.capo(griglia, nomi, oggetto, tipo, indice)
        if altra_presa and not altra_casa:
            raise Errore(_("Con altra_presa serve anche altra_casa"))
        if altra_casa:
            altro = self._oggetto(altra_casa)
            cavi = [cavo for cavo in cavi if (cavo.da if entrata else cavo.a) is altro]
            if altra_presa:
                altra = self._presa(altro, "uscite" if entrata else "ingressi", altra_presa)
                cavi = [cavo for cavo in cavi if (cavo.uscita if entrata else cavo.ingresso) == altra]
            if not cavi:
                raise Errore(_("Nessun cavo fra {capo} e {altro}").format(capo=capo, altro=f"{self._dove(altro)} {altro.detto}"))
        if not cavi:
            raise Errore(_("Nessun cavo in {capo}").format(capo=capo))
        return cavi

    def _stacca(self, casa, presa, tipo="ingresso", altra_casa="", altra_presa=""):
        risultato = self.principale(lambda: self._fai_stacca(casa, presa, tipo, altra_casa, altra_presa))
        self._dopo_il_cambio()
        return risultato

    def _fai_stacca(self, casa, presa, tipo, altra_casa, altra_presa):
        self._libero()
        griglia, nomi = self.f.griglia, self.f.nomi
        oggetto = self._oggetto(casa)
        tipo = "uscite" if str(tipo).strip().casefold().startswith("u") else "ingressi"
        indice = self._presa(oggetto, tipo, presa)
        cavi = self._cavi_della_presa(oggetto, tipo, indice, altra_casa, altra_presa)
        capo = c.capo(griglia, nomi, oggetto, tipo, indice)
        frasi = [c.frase_cavo(griglia, nomi, cavo) for cavo in cavi]
        prima = self.f.istantanea()
        for cavo in cavi:
            griglia.scollega(cavo)
            if self.f.vivo is not None:
                self.f.vivo.scollega(cavo)
        if self.f.cavo_in_mano is not None and not self.f._cavo_in_mano_c_e():
            self.f.cavo_in_mano = None
        breve = _("Staccato {capo}").format(capo=capo) if len(cavi) == 1 else _("Staccati {n} cavi da {capo}").format(n=len(cavi), capo=capo)
        self._cambiato(prima, breve, suono="cavo_tolto")
        return {"fatto": _("Tolti: {cavi}").format(cavi=" ".join(frasi))}

    def _colora_cavo(self, casa, ingresso, colore, altra_casa="", altra_presa=""):
        risultato = self.principale(lambda: self._fai_colora(casa, ingresso, colore, altra_casa, altra_presa))
        self._dopo_il_cambio()
        return risultato

    def _fai_colora(self, casa, ingresso, colore, altra_casa, altra_presa):
        self._libero()
        griglia = self.f.griglia
        oggetto = self._oggetto(casa)
        indice = self._presa(oggetto, "ingressi", ingresso)
        cavi = self._cavi_della_presa(oggetto, "ingressi", indice, altra_casa, altra_presa)
        scelto = _senza_spazi(colore)
        regola = scelto in ("regola", _senza_spazi(_("regola")), _senza_spazi(_("secondo la regola")))
        esadecimale = None
        if not regola:
            nomi = [_senza_spazi(nome) for nome in colori.nomi()]
            if scelto not in nomi:
                raise Errore(_("Colore {colore} sconosciuto; i colori: {elenco}").format(colore=colore, elenco=", ".join(colori.nomi())))
            esadecimale = colori.TAVOLOZZA[nomi.index(scelto)][0]
        prima = self.f.istantanea()
        for cavo in cavi:
            cavo.a_mano = not regola
            nuovo = griglia.colore_della_regola(cavo) if regola else esadecimale
            if cavo.colore != nuovo:
                cavo.colore = nuovo
                if self.f.vivo is not None:
                    self.f.vivo.colora(cavo)
        frasi = " ".join(c.frase_cavo(griglia, self.f.nomi, cavo) for cavo in cavi)
        if len(cavi) == 1:
            detto = colori.detto(cavi[0].colore, cavi[0].a_mano)
            breve = _("Cavo {colore} per {casa}").format(colore=detto, casa=self._dove(oggetto))
            fatto = _("Il cavo ora è {colore}. {cavo}").format(colore=detto, cavo=frasi)
        else:
            detto = _("secondo la regola") if regola else colori.detto(esadecimale, True)
            breve = _("{n} cavi, colore {colore}, per {casa}").format(n=len(cavi), colore=detto, casa=self._dove(oggetto))
            fatto = _("Colorati {n} cavi. {cavi}").format(n=len(cavi), cavi=frasi)
        self._cambiato(prima, breve, suono="colore_cambiato")
        return {"fatto": fatto}

    def _imposta_parametro(self, casa, parametro, valore):
        self._serve_rack()
        from finestra_oggetto import completa_testo, e_gia_cosi, senza_etichette
        oggetto = self.principale(lambda: self._oggetto(casa))
        self.principale(self._libero)
        p = self._parametro(oggetto, self._parametri(oggetto), parametro)
        if p.get("pulsante"):
            raise Errore(_("{parametro} è un pulsante: usa premi_pulsante").format(parametro=self._nome_parametro(oggetto, p)))
        scritto, numero = str(valore).strip(), None
        if senza_etichette(p) and scritto.casefold() in (_("acceso").casefold(), _("spento").casefold(), "on", "off"):
            numero, scritto = (1.0 if scritto.casefold() in (_("acceso").casefold(), "on") else 0.0), None
        vecchio, testo_vecchio = p["valore"], p.get("testo", "") + p.get("unita", "")
        if scritto is not None:
            scritto = espressioni.preparata(scritto, p.get("unita", ""), p.get("posizioni") or ())
        prima = self.principale(self.f.istantanea)
        nuovo = completa_testo(self._rack(lambda richiamo: self.f.vivo.param(oggetto, p["indice"], richiamo, valore=numero, testo=scritto)))
        detto = nuovo.get("testo", "") + nuovo.get("unita", "")
        nome = self._nome_parametro(oggetto, p)
        if nuovo.get("valore") == vecchio:
            if scritto is None or e_gia_cosi(p, str(valore)):
                return {"fatto": _("{nome} è già {valore}").format(nome=nome, valore=detto)}
            return {"fatto": _("{nome} resta {valore}: Rack non ha accettato {scritto}").format(nome=nome, valore=detto, scritto=valore)}

        def annota():
            self._cambiato(prima, _("{casa} {nome}: {valore}").format(casa=self._dove(oggetto), nome=nome, valore=detto))
            # L'oggetto ricorda solo i valori già cambiati: Ctrl+Z deve sapere dove tornare.
            passo = self.f.cronologia.prossimo()
            stato = passo.stato.stato(oggetto) if passo is not None else None
            if stato is not None and p["indice"] not in stato.valori:
                stato.valori[p["indice"]] = vecchio

        self.principale(annota)
        self._dopo_il_cambio()
        return {"fatto": _("{nome}: da {prima} a {dopo}").format(nome=nome, prima=testo_vecchio, dopo=detto)}

    def _premi_pulsante(self, casa, parametro):
        self._serve_rack()
        oggetto = self.principale(lambda: self._oggetto(casa))
        self.principale(self._libero)
        p = self._parametro(oggetto, self._parametri(oggetto), parametro)
        minimo, massimo = p.get("min") or 0.0, p.get("max")
        if massimo is None:
            raise Errore(_("{parametro} non è un pulsante").format(parametro=self._nome_parametro(oggetto, p)))
        self._rack(lambda richiamo: self.f.vivo.premi(oggetto, p["indice"], minimo, massimo, richiamo))
        testo = _("Premuto {casa} {nome}").format(casa=self._dove(oggetto), nome=self._nome_parametro(oggetto, p))
        self.principale(lambda: self.f.accoda(testo))
        self._dopo_il_cambio()
        return {"fatto": testo}

    def _aggiungi_modulo(self, plugin, modello, casa=None):
        risultato = self.principale(lambda: self._fai_aggiungi(plugin, modello, casa))
        self._dopo_il_cambio()
        return risultato

    def _fai_aggiungi(self, plugin, modello, casa):
        self._libero()
        griglia = self.f.griglia
        scelto = None
        for modulo in self.f.moduli_della_libreria():
            coppia = modulo.get("chi") or (modulo["plugin"], modulo["modello"])
            if (_senza_spazi(coppia[0]), _senza_spazi(coppia[1])) == (_senza_spazi(plugin), _senza_spazi(modello)):
                scelto = modulo
                break
        if scelto is None:
            for modulo in cache_nomi.solo_da_guardare(self.f.cache):
                if (_senza_spazi(modulo["plugin"]), _senza_spazi(modulo["modello"])) == (_senza_spazi(plugin), _senza_spazi(modello)):
                    raise Errore(self._solo_da_guardare(modulo))
            raise Errore(_("Il modulo {plugin} {modello} non è installato: cercalo con cerca_moduli").format(plugin=plugin, modello=modello))
        prima = self.f.istantanea()
        allargata = False
        if casa:
            colonna, riga = self._casa(casa)
            if griglia.oggetto(colonna, riga) is not None:
                raise Errore(_("La casa {casa} è occupata da {nome}").format(casa=g.coordinata(colonna, riga), nome=griglia.oggetto(colonna, riga).detto))
        else:
            libere = [(colonna, riga) for riga in range(griglia.righe) for colonna in range(griglia.colonne) if griglia.oggetto(colonna, riga) is None]
            if libere:
                colonna, riga = libere[0]
            else:
                try:
                    griglia.allarga(g.DESTRA)
                except g.FuoriGriglia as problema:
                    raise Errore(str(problema)) from None
                colonna, riga, allargata = griglia.colonne - 1, 0, True
        oggetto = g.Oggetto(scelto["plugin"], scelto["modello"], scelto.get("nome_oggetto", scelto["nome"]), ingressi=scelto["ingressi"],
                            uscite=scelto["uscite"], opzioni=copy.deepcopy(scelto.get("opzioni", {})), proprio=scelto.get("proprio", ""))
        griglia.metti(colonna, riga, oggetto)
        if self.f.vivo is not None:
            self.f.vivo.aggiungi(oggetto, griglia)
        if allargata:
            self.f._disponi()
        dove = g.coordinata(colonna, riga)
        self._cambiato(prima, _("{nome} posato in {casa}").format(nome=oggetto.detto, casa=dove), suono="oggetto_posato")
        fatto = _("{nome} posato in {casa}").format(nome=oggetto.detto, casa=dove)
        if allargata:
            fatto += ". " + _("La griglia era piena: ora ha {colonne} colonne").format(colonne=griglia.colonne)
        # Dalla 2.16.0, issue 22: un espansore va accanto al suo modulo, e il modello deve saperlo.
        if scelto.get("espansore"):
            fatto += ". " + scelto["espansore"]
        return {"fatto": fatto, **self._prese_con_cavi(oggetto)}

    def _togli_oggetto(self, casa):
        risultato = self.principale(lambda: self._fai_togli(casa))
        self._dopo_il_cambio()
        return risultato

    def _fai_togli(self, casa):
        self._libero()
        oggetto = self._oggetto(casa)
        colonna, riga = self.f.griglia.dove(oggetto)
        dove = g.coordinata(colonna, riga)
        prima = self.f.istantanea()
        self.f.griglia.togli(colonna, riga)
        if self.f.cavo_in_mano is not None and (self.f.cavo_in_mano.oggetto is oggetto or not self.f._cavo_in_mano_c_e()):
            self.f.cavo_in_mano = None
        if self.f.vivo is not None:
            self.f.vivo.togli(oggetto, self.f.griglia)
        testo = _("{nome} tolto da {casa}").format(nome=oggetto.detto, casa=dove)
        self._cambiato(prima, testo, suono="oggetto_tolto")
        return {"fatto": testo}

    def _rinomina_oggetto(self, casa, nome=""):
        risultato = self.principale(lambda: self._fai_rinomina(casa, nome))
        self._dopo_il_cambio()
        return risultato

    def _fai_rinomina(self, casa, nome):
        self._libero()
        oggetto = self._oggetto(casa)
        nuovo = " ".join(str(nome).split())
        if nuovo.casefold() == oggetto.nome.casefold():
            nuovo = ""
        if nuovo == oggetto.proprio:
            return {"fatto": _("Il nome resta {nome}").format(nome=oggetto.detto)}
        prima, vecchio = self.f.istantanea(), oggetto.detto
        oggetto.proprio = nuovo
        if nuovo:
            testo = _("{prima} ora si chiama {nome}").format(prima=vecchio, nome=nuovo)
        else:
            testo = _("{prima} si chiama di nuovo {nome}").format(prima=vecchio, nome=oggetto.nome)
        self._cambiato(prima, testo, suono="nome_dato" if nuovo else "nome_tolto")
        return {"fatto": testo}

    # Le domande suggerite

    def _suggerisci_domande(self, domande):
        """Dalla 2.1.0: le domande con cui la AI propone di continuare. La finestra del dialogo le
        mostra come pulsanti, al più tre, senza doppioni; non toccano la griglia."""
        if isinstance(domande, str):
            domande = [domande]
        if not isinstance(domande, list):
            raise Errore(_("domande è un elenco di frasi"))
        scelte = []
        for domanda in domande:
            testo = " ".join(str(domanda).split())
            if testo and testo.casefold() not in {scelta.casefold() for scelta in scelte}:
                scelte.append(testo)
        if not scelte:
            raise Errore(_("Nessuna domanda da suggerire"))
        self.suggerimenti = scelte[:SUGGERIMENTI_MASSIMI]
        return {"fatto": _("Le domande compaiono come pulsanti sotto la risposta")}
