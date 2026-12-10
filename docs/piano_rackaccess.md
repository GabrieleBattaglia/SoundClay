# SoundClay, il piano delle novità prese da RackAccess
Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 10 dicembre 2026. Il 9 dicembre il moderatore di rwp@groups.io ha segnalato RackAccess di Raised Bar, github.com/RaisedBar/RackAccess, la 2.0.0 del 5 dicembre 2026: un plugin che rende accessibile da dentro la finestra di Rack. Il 10 dicembre Gabriele ha deciso che SoundClay prende da RackAccess tutto ciò che non ha, per essere il più completo possibile; la traduzione in inglese resta fuori, lasciata a chi vorrà farla.
I sorgenti di RackAccess sono in E:\git\Others\RackAccess, quasi tutti in src/Access.cpp. Hanno la licenza GPL 3 o successive, e SoundClay la GPL 3: le idee si prendono liberamente, e il codice copiato o tradotto porta il riconoscimento, nel sorgente e nei Ringraziamenti del README e del manuale.
Le voci si affrontano una alla volta, nell'ordine che sceglie Gabriele, e si discutono quando arrivano. Come nelle tappe di progetto.md, qui si scrive solo ciò che è deciso e ciò che resta da discutere, con la data; le domande si fanno in chat.
## Le voci
1. I colori dei cavi. Fatta il 10 dicembre 2026, nella 1.7.0, col ponte 2.12.0; provata nel Rack vero.
   - Deciso da Gabriele il 10 dicembre: un cavo nuovo prende il colore successivo del giro, come in Rack; il colore si dice sempre, ovunque si dice un cavo, senza un tasto per zittirlo; si cambia dal menu del cavo; la tavolozza ha undici colori, i cinque di Rack più arancione, azzurro, rosa, bianco, grigio e marrone, e il giro li percorre tutti.
   - Deciso da ClaudIA, da confermare nel collaudo: il giro segue l'ultimo cavo fatto, quindi una griglia senza cavi comincia dal rosso; il colore si dice dopo i capi, come "Cavo rosso."; il nero e gli altri colori senza tinta si dicono bianco o grigio.
   - Da fare con la voce 8: le altre voci del menu del cavo, Vai all'altro capo, Sposta e Copia.
   - Da decidere con Gabriele: un suono per il cambio di colore, da scegliere all'ascolto; per ora il cambio non suona.
   - In RackAccess ogni porta dice il colore dei suoi cavi, e così ogni annuncio di collegamento, spostamento e distacco; Ctrl+Shift+C zittisce i colori. I nomi vengono dalle etichette che l'utente dà ai colori nelle impostazioni di Rack, poi dai cinque colori di fabbrica, rosso, giallo, verde, blu e viola, poi dal colore più vicino calcolato dalla tinta. Un cavo nuovo prende il colore che Rack gli dà a turno; il menu della porta lascia scegliere il colore di un cavo nuovo e cambiare quello dei cavi che ci sono, anche tutti insieme.
   - Oggi il ponte dà a ogni cavo il colore che Rack sceglie a turno, e SoundClay non lo dice mai; preset.py scrive il rosso di Rack per i cavi nati senza Rack.
2. Il manuale dell'oggetto, anche dalla libreria, prima di posare il modulo. Fatta il 10 dicembre 2026, nella 1.8.0.
   - Deciso da Gabriele il 10 dicembre: Ctrl+F1, nella griglia, nella finestra dell'oggetto e nella libreria dei moduli; il manuale si apre nel browser, che va al capitolo del modulo e può tradurre, invece che in una finestra di SoundClay. Prima la soluzione più semplice anche per i PDF; se nel browser non vanno bene, si prova altro.
   - Da provare con Gabriele: un manuale in PDF, per esempio di Sanguine Monsters, e uno con l'ancora, come il VCO di Fundamental.
   - RackAccess apre nel browser il manualUrl del modulo con Ctrl+F1, anche dalla libreria.
   - Sui 1443 moduli installati da Gabriele il 10 dicembre: 731 hanno un manuale proprio, 525 solo quello del plugin, 187 nessuno. Gli indirizzi sono soprattutto README di GitHub, 769, poi pagine web, con un'ancora che punta al modulo, e qualche PDF.
3. Il menu di ogni modulo, con le voci che vi aggiungono gli sviluppatori: oggi SoundClay le ha soltanto per il MIDI to CV, scritte a mano in opzioni_moduli.py. RackAccess le prende da Rack, che costruisce il menu con createContextMenu, e le legge. Da discutere.
4. Annulla e ripeti, con la cronologia di Rack, e la voce che dice che cosa si è annullato, per esempio "annullato: spostato Frequency del VCO". Da discutere.
5. I comandi sul modulo che mancano: duplicare con i cavi, inizializzare, rendere casuali i valori, escludere il modulo senza toglierlo, cioè il bypass, staccare tutti i suoi cavi. Da discutere.
6. Incollare le impostazioni copiate su un modulo dello stesso tipo, invece di posarne un gemello. Da discutere.
7. Selezionare più moduli e usare i comandi su tutti insieme: copiare, duplicare, togliere, inizializzare, rendere casuali, escludere; incollare un gruppo con la sua disposizione. Da discutere.
8. Lavorare su un cavo che c'è: spostarne un capo tenendo fermo l'altro, e il colore; copiarlo, cioè farne uno nuovo con lo stesso capo dall'altra parte; andare all'altro capo. Da discutere.
9. Le mappature MIDI e CV: MIDI-Map di Core, con l'apprendimento da tastiera, i suoi slot detti con la mappatura, la mappatura detta anche sul controllo mappato, con un tasto per zittirla; MIDI-CAT e MIDI-CAT XL di stoermelder, che mappano anche le note; CV-MAP, CV-PAM e µMAP; le 16 celle di MIDI-CC, MIDI-Gate, CV-CC e CV-Gate, da far imparare o da scrivere, come CC 21 o C4. Da discutere.
10. I campi di testo dei moduli, come le note: leggerli e scriverli. Oggi l'area Display li mostra soltanto. Da discutere.
11. Un passo ancora più fine sui parametri: un decimillesimo dell'intervallo. Oggi il più fine è un millesimo, con Ctrl. Da discutere.
12. Un nome personale per l'oggetto, come "Basso", detto prima del nome del modulo e salvato nella patch. Oggi F2 dà un nome a parametri e prese, per tutti i moduli dello stesso tipo. Da discutere.
13. Il carico del processore del motore di Rack, medio e di picco, detto su un tasto. Da discutere.
14. I menu di Rack: quello che serve davvero a SoundClay, per esempio le impostazioni del motore come la frequenza di campionamento e i fili di calcolo. Da discutere.
15. Ciò che in RackAccess serve a lavorare con un vedente, cioè il fuoco che segue il mouse, lo zoom sul modulo e i misuratori del processore sul pannello: SoundClay oggi tiene Rack senza finestra, quindi andrebbe pensato da capo, per esempio con un Rack visibile a richiesta. Da discutere.
16. Altri screen reader e altri sistemi: JAWS su Windows, VoiceOver su macOS, Orca su Linux. Gabriele sviluppa per Windows, e il resto è gradito ma non è una priorità: si discute per ultimo. Da discutere.
## Già in SoundClay
- Gli interruttori a due posizioni senza etichette dicono acceso e spento, dalla 1.6.1: RackAccess fa lo stesso con premuto e non premuto.
- Valore iniziale, scrittura del valore, minimo e massimo, passi grandi e piccoli, copia e incolla di un modulo, spostamento dei moduli, libreria con la ricerca, cavi da tastiera con le sole porte compatibili, scelta di driver e periferiche audio e MIDI.
