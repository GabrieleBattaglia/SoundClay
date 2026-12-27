"""I conti nei campi dei valori: 440*2, 60000/120/4, C#4, 100/3.

Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.6, modalità auto).
Nato il 27 dicembre 2026, nella 3.1.0, chiesto da Gabriele. Rack i conti li sa già fare, con la libreria tinyexpr e
qualche nome suo, e il testo scritto nel Fronte ci arriva com'è. preparata lo sistema prima: la virgola decimale, che per
Rack separa due espressioni e lascia valere solo l'ultima, 440,5 diventava 5, e l'unità di misura, che non accetta.
calcola fa gli stessi conti, con le stesse regole e gli stessi nomi, tranne fattoriali e combinazioni: solo numeri,
operazioni, note e funzioni, mai codice Python. Serve senza Rack, e serve anche con Rack: qualche modulo, come quelli di
Surge XT, legge il testo a modo suo, e di 440*2 prende 440. Per questo un conto gli arriva già fatto.
"""

import math
import re

DO4 = 261.6256
_SEMITONI = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
_NOTA = re.compile(r"([a-g])([sb]?)(\d?)(v?)")
_PEZZO = re.compile(r"\s*(?:(\d+\.?\d*(?:e[-+]?\d+)?|\.\d+(?:e[-+]?\d+)?)|([a-z][a-z0-9_]*)|([-+*/^%(),]))")
_FUNZIONI = {
    "abs": abs, "acos": math.acos, "asin": math.asin, "atan": math.atan, "ceil": math.ceil, "cos": math.cos, "cosh": math.cosh,
    "exp": math.exp, "floor": math.floor, "ln": math.log, "log": math.log, "log10": math.log10, "log2": math.log2,
    "sin": math.sin, "sinh": math.sinh, "sqrt": math.sqrt, "tan": math.tan, "tanh": math.tanh,
    "gaintodb": lambda x: math.log10(x) * 20, "dbtogain": lambda x: math.pow(10, x / 20),
    "vtof": lambda x: math.pow(2, x) * DO4, "ftov": lambda x: math.log2(x / DO4),
    "vtobpm": lambda x: math.pow(2, x) * 120, "bpmtov": lambda x: math.log2(x / 120)}
_FUNZIONI_DI_DUE = {"atan2": math.atan2, "pow": math.pow}
# Quello che si manda com'è scritto: un numero o una nota, col segno, una frazione fra due interi, o una nota con
# l'ottava negativa, A-1, che Surge XT capisce; per Rack è una sottrazione, e la fa lui.
_SEMPLICE = re.compile(r"[-+]?\s*[\w.#]+|\d+\s*/\s*\d+|[a-gA-G][#sbSB]?-\d")
# Oltre queste misure non è un valore da manopola: la lettura si ferma, invece di annidarsi senza fine.
_PEZZI_AL_MASSIMO = 200


class _NonCapito(Exception):
    pass


def _nome(nome):
    """Il valore di un nome: pi, inf, o una nota, in hertz, e con la v in fondo in volt. La e è la nota Mi, come in Rack."""
    if nome in ("pi", "inf"):
        return getattr(math, nome)
    nota = _NOTA.fullmatch(nome)
    if nota is None:
        raise _NonCapito
    lettera, alterazione, ottava, volt = nota.groups()
    semitoni = _SEMITONI[lettera] + {"s": 1, "b": -1, "": 0}[alterazione]
    voltaggio = int(ottava or 4) - 4 + semitoni / 12
    return voltaggio if volt else 440 * 2 ** (voltaggio - 9 / 12)


class _Lettura:
    """Una regola per metodo, le stesse di tinyexpr come lo compila Rack: la potenza va da destra a sinistra, e il meno
    davanti a una potenza si applica dopo."""

    def __init__(self, testo):
        self.pezzi, posto = [], 0
        testo = testo.rstrip()
        while posto < len(testo):
            trovato = _PEZZO.match(testo, posto)
            if trovato is None or len(self.pezzi) >= _PEZZI_AL_MASSIMO:
                raise _NonCapito
            self.pezzi.append(trovato.groups())
            posto = trovato.end()
        self.pezzi.append((None, None, None))
        self.qui = 0

    def segno(self, segni):
        """Il segno che c'è qui, se è uno di questi, e passa avanti."""
        segno = self.pezzi[self.qui][2]
        if segno is None or segno not in segni:
            return None
        self.qui += 1
        return segno

    def serve(self, segno):
        if self.segno(segno) is None:
            raise _NonCapito

    def tutto(self):
        valore = self.somma()
        if self.pezzi[self.qui] != (None, None, None):
            raise _NonCapito
        return valore

    def somma(self):
        valore = self.prodotto()
        while segno := self.segno("+-"):
            altro = self.prodotto()
            valore = valore + altro if segno == "+" else valore - altro
        return valore

    def prodotto(self):
        valore = self.potenza()
        while segno := self.segno("*/%"):
            altro = self.potenza()
            valore = valore * altro if segno == "*" else valore / altro if segno == "/" else math.fmod(valore, altro)
        return valore

    def meno(self):
        negativo = False
        while segno := self.segno("+-"):
            negativo ^= segno == "-"
        return negativo

    def potenza(self):
        negativo, basi = self.meno(), [self.base()]
        while self.segno("^"):
            basi.append(-self.base() if self.meno() else self.base())
        valore = basi.pop()
        while basi:
            valore = math.pow(basi.pop(), valore)
        return -valore if negativo else valore

    def base(self):
        numero, nome, _segno = self.pezzi[self.qui]
        if numero is None and nome is None:
            self.serve("(")
            valore = self.somma()
            self.serve(")")
            return valore
        self.qui += 1
        if numero is not None:
            return float(numero)
        if nome in _FUNZIONI_DI_DUE:
            self.serve("(")
            primo = self.somma()
            self.serve(",")
            secondo = self.somma()
            self.serve(")")
            return _FUNZIONI_DI_DUE[nome](primo, secondo)
        if nome in _FUNZIONI:
            # Come in tinyexpr, le parentesi si possono anche lasciare: sqrt 16.
            return float(_FUNZIONI[nome](-self.base() if self.meno() else self.base()))
        return _nome(nome)


def calcola(testo):
    """Il numero di un conto, o None se non lo è, o se non ha un risultato."""
    try:
        valore = _Lettura(testo.lower().replace("#", "s")).tutto()
    except (_NonCapito, ValueError, OverflowError, ZeroDivisionError, RecursionError):
        return None
    return None if math.isnan(valore) else valore


def preparata(testo, unita="", posizioni=()):
    """Il testo da mandare a Rack: con il punto decimale, senza l'unità del parametro, e coi conti già fatti. Il nome di
    una posizione resta com'è, e così un numero, una nota e una frazione semplice, che in qualche modulo è un rapporto,
    come 3/2. In quello che non si capisce la virgola diventa punto: 1.234,5 così Rack lo rifiuta, e non prende 5."""
    testo = testo.strip()
    if posizioni:
        return testo
    # Nelle funzioni di due valori la virgola li separa.
    pulito = testo if re.search(r"\b(?:atan2|pow|ncr|npr)\s*\(", testo, re.IGNORECASE) else testo.replace(",", ".")
    unita = (unita or "").strip().casefold()
    if unita == "%":
        # 50%+10%: ogni % senza un operando dopo di sé è l'unità. In 7%4 invece è il resto della divisione.
        pulito = re.sub(r"%(?!\s*[\w.(])", "", pulito)
    # c4v è il Do in volt, non un c4 con la sua unità: prima si guarda se il conto è già intero. Di ms/V, l'unità di
    # Process, basta ms.
    if calcola(pulito) is None:
        for finale in filter(None, (unita, unita.split("/")[0])):
            if pulito.casefold().endswith(finale) and calcola(pulito[:-len(finale)]) is not None:
                pulito = pulito[:-len(finale)]
                break
    pulito = pulito.strip()
    valore = calcola(pulito)
    if valore is None:
        # Una virgola accanto a pow(2,3) può essere di troppo: meglio il rifiuto che l'ultimo pezzo.
        return pulito if re.search(r"\bn[cp]r\b", pulito, re.IGNORECASE) else pulito.replace(",", ".")
    return pulito if _SEMPLICE.fullmatch(pulito) else f"{valore:.10g}"
