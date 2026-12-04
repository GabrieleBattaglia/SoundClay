"""Prove della 1.0.0: aggiornamento automatico e PUB."""

import aggiornamento
import pub


def test_aggiornamento_solo_compilato_e_frasi():
    assert aggiornamento.controlla(object(), "1.0.0") is None
    assert aggiornamento.traduci("Hai gia' l'ultima versione,") == "Hai già l'ultima versione,"
    assert aggiornamento.traduci("Novita' della versione, piu' veloce") == "Novità della versione, più veloce"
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

