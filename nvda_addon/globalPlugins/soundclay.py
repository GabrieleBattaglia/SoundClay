# SoundClay per NVDA: la griglia e l'area Display di SoundClay.
# Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalita' auto).
# Copyright (C) 2026 Gabriele Battaglia. Questo componente e' software
# libero, sotto la GNU General Public License versione 2 o successive: il
# testo e' in COPYING.txt.
# 4 dicembre 2026: versione 1.0.0, da quello di Orologic 1.0.1, con SoundClay
# 0.17.0.

"""Il componente di NVDA per SoundClay, l'interfaccia accessibile per VCV
Rack 2.

Fa due cose, e solo sulle aree che SoundClay segna con la proprieta' di
finestra SoundClay.area, nei processi di SoundClay: in ogni altro programma,
e in ogni altro controllo di SoundClay, NVDA resta com'e'.

1. La griglia, SoundClay.area 1. Con le frecce, Home, Fine, Pagina su e
   Pagina giu' SoundClay sposta da se' il cursore sulla casa e annuncia la
   casa col suo oggetto. NVDA, come in ogni campo di testo, direbbe anche il
   carattere o la riga sotto il cursore, e i due annunci si accavallano.
   Qui, dopo il tasto, NVDA fa tutto come sempre, il cursore di esplorazione
   e la barra braille, ma non parla. Quando SoundClay riscrive la griglia,
   per un oggetto posato o spostato, la barra e il cursore di esplorazione
   tornano sulla riga del cursore.
2. L'area Display del Fronte, SoundClay.area 2, che SoundClay aggiorna da
   se' due volte al secondo con le misure delle uscite. NVDA rilegge un
   campo di testo per la barra solo dopo un tasto: quando SoundClay cambia
   il testo, avvisa con l'evento di Windows valueChange, e qui la barra
   rilegge la riga, senza voce e senza spostare niente: il display resta
   sulla pagina che si sta leggendo.

Perche' SoundClay sappia che il componente c'e', e smetta di mandare la riga
alla barra come messaggio e di aspettare prima di annunciare la casa, sulle
aree che ha segnato il componente scrive la proprieta' SoundClay.nvda, col
numero del processo di NVDA. Quando NVDA si chiude, o il componente si
spegne, la toglie.

Cosa non fa, per scelta: non usa la rete, non scrive file, non lancia
programmi, non esegue testi che arrivano da fuori, non prende tasti a NVDA,
non cambia il codice di NVDA. Nelle finestre di SoundClay scrive solo il
segno di presenza, e solo sulle aree che SoundClay stesso ha segnato. Usa le
classi sovrapposte, la strada che NVDA prevede per dare un comportamento
proprio a un controllo, e ogni errore resta qui, nel registro di NVDA, senza
fermare NVDA.
"""

import ctypes
import os
from ctypes import wintypes

import api
import braille
import globalPluginHandler
import globalVars
import review
from logHandler import log
from NVDAObjects import NVDAObject
from NVDAObjects.behaviors import EditableTextWithAutoSelectDetection

# La proprieta' di finestra con cui SoundClay segna le sue aree, e i valori.
PROPRIETA = "SoundClay.area"
GRIGLIA = 1
DISPLAY = 2
# Il segno di presenza del componente, col numero del processo di NVDA.
PRESENZA = "SoundClay.nvda"
# Le aree di SoundClay sono controlli RichEdit di wxPython: gli altri
# controlli non si guardano nemmeno.
CLASSI = ("RICHEDIT50W",)
# I processi di SoundClay: il pacchetto compilato, e Python per chi lo usa
# dai sorgenti.
APPLICAZIONI = ("soundclay", "python", "pythonw")

_user32 = ctypes.WinDLL("user32")
_GetPropW = _user32.GetPropW
_GetPropW.argtypes = (wintypes.HWND, wintypes.LPCWSTR)
_GetPropW.restype = wintypes.HANDLE
_SetPropW = _user32.SetPropW
_SetPropW.argtypes = (wintypes.HWND, wintypes.LPCWSTR, wintypes.HANDLE)
_SetPropW.restype = wintypes.BOOL
_RemovePropW = _user32.RemovePropW
_RemovePropW.argtypes = (wintypes.HWND, wintypes.LPCWSTR)
_RemovePropW.restype = wintypes.HANDLE
_IsWindow = _user32.IsWindow
_IsWindow.argtypes = (wintypes.HWND,)
_IsWindow.restype = wintypes.BOOL


def _area_di(obj):
	"""Il valore di SoundClay.area sulla finestra del controllo, o 0."""
	try:
		if getattr(obj, "windowClassName", None) not in CLASSI:
			return 0
		finestra = getattr(obj, "windowHandle", None)
		if not finestra:
			return 0
		area = _GetPropW(finestra, PROPRIETA) or 0
		if area not in (GRIGLIA, DISPLAY):
			return 0
		if obj.appModule.appName not in APPLICAZIONI:
			return 0
		return area
	# Un controllo che sparisce mentre lo si guarda non deve fermare NVDA.
	except Exception:  # noqa: BLE001
		log.debugWarning("SoundClay: area non letta", exc_info=True)
		return 0


class AreaDiSoundClay(NVDAObject):
	"""Un'area che SoundClay aggiorna da se': al valueChange la barra rilegge
	la riga, e la voce tace."""

	def event_valueChange(self):
		# Quello che NVDA fa di suo nei campi di testo, e che resta.
		if isinstance(self, EditableTextWithAutoSelectDetection):
			self.hasContentChangedSinceLastSelection = True
		try:
			# La barra rilegge la riga dov'e', e il display resta sulla pagina
			# che si sta leggendo: niente si sposta.
			braille.handler.handleUpdate(self)
		except Exception:  # noqa: BLE001
			log.debugWarning("SoundClay: barra non aggiornata", exc_info=True)


class GrigliaDiSoundClay(AreaDiSoundClay):
	"""La griglia: dopo un tasto che muove il cursore tutto come sempre, ma
	senza la voce, perche' la casa e l'oggetto li annuncia SoundClay. Quando
	il testo cambia, il cursore di esplorazione e la barra tornano sulla riga
	del cursore, come dopo un tasto: anche se SoundClay ha riscritto tutta la
	griglia, e la posizione di prima non si legge piu'."""

	def event_valueChange(self):
		try:
			fuoco = api.getFocusObject()
			if fuoco == self:
				braille.handler.handleCaretMove(fuoco)
				review.handleCaretMove(fuoco)
		except Exception:  # noqa: BLE001
			log.debugWarning("SoundClay: griglia non riletta dal cursore", exc_info=True)
		super().event_valueChange()

	def _caretScriptPostMovedHelper(self, speakUnit, *args, **kwargs):
		# Senza unita' da leggere NVDA aggiorna il cursore di esplorazione e
		# la barra, e non parla.
		super()._caretScriptPostMovedHelper(None, *args, **kwargs)


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		# Le finestre col segno di presenza, da togliere alla chiusura.
		self._segnate = set()

	def chooseNVDAObjectOverlayClasses(self, obj, clsList):
		# Nelle schermate protette di Windows non si fa niente.
		if globalVars.appArgs.secure:
			return
		area = _area_di(obj)
		if area == GRIGLIA:
			clsList.insert(0, GrigliaDiSoundClay)
		elif area == DISPLAY:
			clsList.insert(0, AreaDiSoundClay)
		else:
			return
		self._segna_la_presenza(obj.windowHandle)

	def _segna_la_presenza(self, finestra):
		"""Il segno che dice a SoundClay che il componente c'e'."""
		try:
			if finestra not in self._segnate:
				# Le aree chiuse escono dall'elenco.
				self._segnate = {segnata for segnata in self._segnate if _IsWindow(segnata)}
			_SetPropW(finestra, PRESENZA, os.getpid())
			self._segnate.add(finestra)
		except Exception:  # noqa: BLE001
			log.debugWarning("SoundClay: segno di presenza non scritto", exc_info=True)

	def terminate(self):
		# SoundClay torna a mandare la riga alla barra da se'.
		for finestra in self._segnate:
			try:
				if _IsWindow(finestra):
					_RemovePropW(finestra, PRESENZA)
			except Exception:  # noqa: BLE001
				log.debugWarning("SoundClay: segno di presenza non tolto", exc_info=True)
		self._segnate.clear()
		super().terminate()
