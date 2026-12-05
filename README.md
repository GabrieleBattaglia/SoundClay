# SoundClay
SoundClay, an accessible interface for VCV Rack.
Un'interfaccia accessibile per VCV Rack 2, il sintetizzatore modulare virtuale, pensata per NVDA e il display braille. I moduli stanno su una scacchiera di testo, si collegano con i cavi da tastiera, e si suonano con la tastiera MIDI o con quella del PC. Rack resta quello ufficiale e suona senza finestra: SoundClay ne diventa l'unica interfaccia.
## Installazione
SoundClay suona con VCV Rack 2 Free, da installare a parte: si scarica gratis da vcvrack.com, nella pagina Download, e si installa nella cartella che propone.
SoundClay si scarica dalla pagina delle release, github.com/GabrieleBattaglia/SoundClay/releases/latest: SoundClay-Setup.exe lo installa per l'utente, senza diritti di amministratore; SoundClay.zip si estrae in una cartella a scelta. Il manuale si apre dal programma con Shift+F1.
## Sorgenti
Serve Python 3.14 o più nuovo, con le librerie di requirements.txt; per le prove e il pacchetto, quelle di requirements-dev.txt. Il programma si avvia con python soundclay.py; la libreria GBUtils di Gabriele Battaglia deve stare nel percorso di Python. Il ponte, il plugin di Rack in bridge, si compila con MSYS2, con make dist. Le scelte e le tappe del progetto sono in docs/progetto.md.
## Autori
Gabriele Battaglia (IZ4APU) & ClaudIA.
## Ringraziamenti
SoundClay esiste grazie a VCV Rack, di VCV e Andrew Belt, e a tutti gli sviluppatori dei plugin della libreria VCV. VCV è un marchio di VCV; SoundClay non è un prodotto ufficiale VCV.
Grazie a Luca Casarotti, che con MetaRack2 ha aperto la strada di un Rack accessibile.
## Licenza
GPL-3.0, vedi LICENSE.
