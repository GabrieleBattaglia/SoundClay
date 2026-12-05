"""Prove del manuale: i collegamenti interni portano a un titolo, gli id sono unici, i titoli in ordine.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
"""

import itertools
import os
import re
from html.parser import HTMLParser

MANUALE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "manuale.html")


class _Pagina(HTMLParser):
    def __init__(self):
        super().__init__()
        self.id, self.collegamenti, self.titoli = [], [], []

    def handle_starttag(self, tag, attributi):
        attributi = dict(attributi)
        if "id" in attributi:
            self.id.append(attributi["id"])
        if tag == "a" and attributi.get("href", "").startswith("#"):
            self.collegamenti.append(attributi["href"][1:])
        if re.fullmatch(r"h[1-6]", tag):
            self.titoli.append(int(tag[1]))


def _pagina():
    pagina = _Pagina()
    with open(MANUALE, encoding="utf-8") as file:
        pagina.feed(file.read())
    pagina.close()
    return pagina


def test_collegamenti_e_id():
    pagina = _pagina()
    assert len(pagina.id) == len(set(pagina.id))
    assert set(pagina.collegamenti) <= set(pagina.id)
    # Ogni titolo, l'unico con un id, è nell'indice.
    assert set(pagina.id) <= set(pagina.collegamenti)


def test_titoli_in_ordine():
    titoli = _pagina().titoli
    assert titoli[0] == 1 and titoli.count(1) == 1
    assert all(dopo <= prima + 1 for prima, dopo in itertools.pairwise(titoli))


def test_versione():
    from version import __version__
    with open(MANUALE, encoding="utf-8") as file:
        assert f"Versione {__version__}," in file.read()
