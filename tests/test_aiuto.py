"""Prove della 1.0.0: aggiornamento automatico e PUB.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import aggiornamento
import pub


def test_aggiornamento_solo_compilato_e_frasi():
    assert aggiornamento.controlla(object(), "1.0.0") is None
    assert aggiornamento.traduci("Hai gia' l'ultima versione,") == "Hai già l'ultima versione,"
    assert aggiornamento.traduci("Novita' della versione, piu' veloce") == "Novità della versione, più veloce"
    # Rilievo B9: le parole in che' vogliono l'accento acuto, e il verbo è solo la parola intera.
    assert aggiornamento.traduci("finche' non e' pronto, perche' e' cosi'") == "finché non è pronto, perché è così"
    assert aggiornamento.traduci("E' pronto, ne' piu' ne' meno: cioe' c'e'") == "È pronto, né più né meno: cioè c'è"
    assert "SoundClay" in aggiornamento.traduci("Aggiornamento pronto, il programma si chiude per applicarlo.")


def test_mail_del_pub():
    from GBUtils import PUB_GRUPPO, PUB_ISCRIZIONE
    iscrizione = pub.mail_d_iscrizione()
    assert iscrizione["destinatario"] == PUB_ISCRIZIONE and len(iscrizione["passi"]) == 2
    assert "{programma}" in iscrizione["spiegazione"]
    aiuto = pub.mail_d_aiuto("1.0.0", True, {"windows": "Windows 11", "screen_reader": "NVDA"}, "Rack 2 Free 2.6.6")
    assert aiuto["destinatario"] == PUB_GRUPPO and aiuto["oggetto"] == "Chiedo per SoundClay 1.0.0"
    righe = aiuto["corpo"].splitlines()
    assert righe[2:5] == ["Programma: SoundClay 1.0.0, pacchetto compilato", "VCV Rack: Rack 2 Free 2.6.6", "Sistema operativo: Windows 11"]
    assert [testo.split(".")[0] for testo, _valore in aiuto["passi"]] == ["Passo 1 di 4", "Passo 2 di 4", "Passo 3 di 4", "Passo 4 di 4"]



class _FinestraAggiornabile:
    """La finestra come la vede aggiornamento.controlla: tre metodi, e le chiamate in ordine."""

    def __init__(self, accetta):
        self.accetta, self.chiamate = accetta, []

    def proponi_l_aggiornamento(self, attuale, nuova, note, attesa=None):
        self.chiamate.append(("proponi", attuale, nuova, note, attesa))
        return self.accetta

    def avvisa_dell_aggiornamento(self, testo):
        self.chiamate.append(("avvisa", testo))

    def chiudi_per_aggiornare(self):
        self.chiamate.append(("chiudi",))


def _controlla_dal_pacchetto(monkeypatch, finestra, aggiornato):
    """Lancia il controllo come dall'eseguibile compilato, con un gestisci_aggiornamento finto che
    propone la 9.9.9, avvisa e risponde aggiornato. Restituisce gli argomenti che ha ricevuto."""
    import sys

    import GBUtils
    ricevuti = {}

    def gestisci(app, versione, api, proponi, avvisa, avanzamento, traduci):
        import inspect
        ricevuti.update(app=app, versione=versione, api=api, traduci=traduci)
        # Come GBUtils: il tempo della domanda va a chi dichiara il parametro attesa.
        assert "attesa" in inspect.signature(proponi).parameters
        ricevuti["accettato"] = proponi(versione, "9.9.9", "Novita' della versione", attesa=120)
        avvisa(traduci("Scarico l'aggiornamento."))
        avanzamento(1, 2)
        return aggiornato and ricevuti["accettato"]
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(GBUtils, "gestisci_aggiornamento", gestisci, raising=False)
    # Il filo della finestra, qui, è quello che chiama: la funzione si esegue subito.
    filo = aggiornamento.controlla(finestra, "1.0.0", chiama_dopo=lambda funzione, *argomenti: funzione(*argomenti))
    filo.join(5)
    assert not filo.is_alive()
    return ricevuti


def test_aggiornamento_accettato_chiude_il_programma(monkeypatch):
    """Rilievo M14: dal pacchetto, la proposta e l'avviso passano dalla finestra, e a lavoro fatto si chiude."""
    finestra = _FinestraAggiornabile(accetta=True)
    ricevuti = _controlla_dal_pacchetto(monkeypatch, finestra, aggiornato=True)
    assert (ricevuti["app"], ricevuti["versione"], ricevuti["api"]) == ("SoundClay", "1.0.0", aggiornamento.API)
    assert ricevuti["traduci"] is aggiornamento.traduci and ricevuti["accettato"] is True
    assert finestra.chiamate == [("proponi", "1.0.0", "9.9.9", "Novita' della versione", 120), ("avvisa", "Scarico l'aggiornamento."), ("chiudi",)]


def test_aggiornamento_rifiutato_non_chiude(monkeypatch):
    finestra = _FinestraAggiornabile(accetta=False)
    ricevuti = _controlla_dal_pacchetto(monkeypatch, finestra, aggiornato=True)
    assert ricevuti["accettato"] is False
    assert ("chiudi",) not in finestra.chiamate


def test_aggiornamento_con_la_finestra_gia_chiusa(monkeypatch):
    """Una finestra distrutta è falsa: la proposta non la tocca e vale un no."""

    class FinestraChiusa(_FinestraAggiornabile):
        def __bool__(self):
            return False
    finestra = FinestraChiusa(accetta=True)
    ricevuti = _controlla_dal_pacchetto(monkeypatch, finestra, aggiornato=False)
    assert ricevuti["accettato"] is False and finestra.chiamate == []


def test_frasi_di_gbutils_con_gli_accenti():
    assert aggiornamento.traduci("Controllo non riuscito, si prosegue.") == "Controllo degli aggiornamenti non riuscito, si prosegue."
    assert aggiornamento.traduci("Novita' della 1.2.0: e' piu' veloce, perche' puo'") == "Novità della 1.2.0: è più veloce, perché può"
