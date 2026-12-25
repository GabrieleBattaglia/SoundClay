"""I plugin mancanti di una patch: quali si installano da soli, issue 9 di Gabriele.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 21 dicembre 2026 con la 1.27.0.

Quando una patch ha moduli che la cache dei nomi non conosce, SoundClay chiede al catalogo di VCV
di che plugin sono. Quelli gratuiti, o già nell'account, si propongono da installare; quelli
installati ma più vecchi del catalogo, da aggiornare, perché il modulo può essere arrivato in
una versione nuova. Gli altri si dicono col motivo: a pagamento, non per Windows, per un Rack più
nuovo, fuori dal catalogo. Una domanda sola, Sì o No, decisa da Gabriele il 21 dicembre 2026.
"""

from dataclasses import dataclass, field

import libreria
from lingua import _, plurale

INSTALLABILI = (libreria.GRATUITO, libreria.DA_SCARICARE)
# I moduli di Rack stesso: il catalogo di VCV li elenca, ma non per Windows, perché non si scaricano.
DI_RACK = "Core"
# Dalla 2.14.0 una patch può avere un modulo di SoundClay, che nel catalogo non c'è.
DI_SOUNDCLAY = "SoundClay"


def plugin_dei_moduli(mancanti):
    """"Bogaudio Bogaudio-VCO" diventa Bogaudio: gli slug dei plugin, in ordine, una volta sola.
    Gli slug dei plugin non hanno spazi, quindi il primo spazio divide il plugin dal modulo."""
    visti = []
    for voce in mancanti:
        slug = voce.split(" ", 1)[0]
        if slug and slug not in visti:
            visti.append(slug)
    return visti


@dataclass
class Proposta:
    """da_installare e da_aggiornare sono Voce della libreria; altri un elenco di (nome, motivo)."""

    da_installare: list = field(default_factory=list)
    da_aggiornare: list = field(default_factory=list)
    altri: list = field(default_factory=list)

    @property
    def slug(self):
        """I plugin da dare alla libreria, da installare o da aggiornare."""
        return [voce.slug for voce in self.da_installare + self.da_aggiornare]


def proposta(mancanti, catalogo, presenti, account=None, versione_rack=libreria.VERSIONE_RACK):
    """La proposta per i moduli mancanti, coi plugin nell'ordine in cui la patch li usa."""
    voci = {voce.slug: voce for voce in libreria.elenco(catalogo, presenti, account, versione_rack)}
    risultato = Proposta()
    for slug in plugin_dei_moduli(mancanti):
        if slug == DI_RACK:
            # Dalla 2.11.1, issue 13: Core non si cerca nel catalogo. Se il suo modulo non c'è, il Rack
            # installato è più vecchio di quello della patch.
            risultato.altri.append((slug, _("fa parte di Rack, e il Rack installato non ha questo modulo")))
            continue
        if slug == DI_SOUNDCLAY:
            risultato.altri.append((slug, _("la patch usa un modulo di un SoundClay più nuovo")))
            continue
        voce = voci.get(slug)
        if voce is None:
            risultato.altri.append((slug, _("fuori dal catalogo")))
        elif voce.stato in INSTALLABILI:
            risultato.da_installare.append(voce)
        elif voce.stato == libreria.AGGIORNABILE:
            risultato.da_aggiornare.append(voce)
        elif voce.stato in (libreria.INSTALLATO, libreria.SOLO_QUI):
            risultato.altri.append((voce.nome, _("installato, ma senza questo modulo")))
        else:
            risultato.altri.append((voce.nome, libreria.nome_stato(voce.stato)))
    return risultato


def testo(proposta):
    """La domanda, una frase per riga; senza niente da installare, solo l'avviso."""
    righe = [_("La patch usa moduli di plugin che non sono installati.")]
    if proposta.da_installare:
        righe.append(_("Da installare: {elenco}.").format(elenco=", ".join(voce.nome for voce in proposta.da_installare)))
    if proposta.da_aggiornare:
        righe.append(_("Da aggiornare: {elenco}.").format(elenco="; ".join(
            _("{nome}, dalla {prima} alla {dopo}").format(nome=voce.nome, prima=voce.installata, dopo=voce.versione)
            for voce in proposta.da_aggiornare)))
    if proposta.altri:
        righe.append(_("Non si installano da soli: {elenco}.").format(elenco="; ".join(f"{nome}, {motivo}" for nome, motivo in proposta.altri)))
    if proposta.slug:
        righe.append(plurale(len(proposta.slug), "Lo installo adesso?", "Li installo adesso?"))
    return "\n".join(righe)
