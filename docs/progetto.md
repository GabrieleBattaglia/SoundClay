# SoundClay, documento di progetto
Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
Nato il 3 dicembre 2026 dalla sessione di brainstorming sul punto 75 di idee.txt. Raccoglie le decisioni prese con Gabriele; quelle ancora da discutere stanno nelle tappe, in fondo.
## Cos'è
- SoundClay è un'interfaccia accessibile per VCV Rack 2, il sintetizzatore modulare virtuale: si scolpisce il suono come argilla, da tastiera, con NVDA e il display braille.
- Rack disegna tutto in OpenGL e per uno screen reader non esiste. SoundClay lo lascia suonare senza finestra e ne diventa l'unica interfaccia.
- Il nome non contiene VCV: secondo il LICENSE.md di Rack il nome VCV è un marchio e non si può usare per prodotti non ufficiali. La licenza ammette invece la formula "for VCV Rack" per presentare un plugin, e il riconoscimento al progetto si dà così: "SoundClay, an accessible interface for VCV Rack", nel README, nel manuale e nella finestra Informazioni. Logo e icona di VCV non si usano.
- Licenza GPL-3.0, repository pubblico.
## Architettura
Tre pezzi.
- **L'app**, in Python con wxPython: griglia, finestre, menu, gestore della libreria, patch. È la sola cosa che Gabriele vede e usa.
- **Il ponte**, "SoundClay Bridge": un plugin di Rack in C++, piccolo, scritto e mantenuto da ClaudIA, nella cartella bridge. Apre un canale TCP solo su 127.0.0.1 e ascolta soltanto quando Rack è stato lanciato da SoundClay con la variabile d'ambiente SOUNDCLAY_PORTA, che porta la porta da usare.
- Il ponte vive dentro un modulo, Bridge, che sta in ogni patch lanciata da SoundClay e che la griglia non mostra. Serve perché il contesto di Rack vale solo nel filo che lo imposta, e i plugin vengono inizializzati prima che il contesto esista: il modulo, creato quando la patch si carica, lo consegna al ponte. Senza il modulo il ponte risponde che manca il contesto; il ponte rifiuta di togliersi da solo.
- **Rack 2 Free ufficiale**, lanciato da SoundClay in modalità senza finestra (headless). Non si modifica né si ricompila: si aggiorna da sé come sempre.
App e ponte si parlano in righe JSON: una richiesta per riga, con "cmd" e i suoi argomenti, e una risposta per riga, con "ok" vero o falso e, se falso, "errore"; il numero "n" della richiesta torna nella risposta. I comandi della tappa 1:
- ping, stato (campioni elaborati, frequenza, moduli, cavi, modulo principale);
- catalogo (plugin installati, con moduli, descrizioni ed etichette), audio e midi (driver e periferiche);
- moduli, cavi, info (parametri con nome, valore, intervallo, testo e unità, posizioni degli interruttori; ingressi e uscite con nome, collegamento e tensione; i dati del modulo);
- aggiungi, togli, sposta (posizioni in HP e file, da zero come nelle patch), disponi (dalla 2.2.0 del ponte: le posizioni di tanti moduli in un colpo solo, controllati tutti prima di muoverne uno), param (con un valore o con un testo, come "440"), collega (sostituisce il cavo che occupava l'ingresso e lo dice), scollega, dati (le scelte dei menu contestuali, per esempio la scheda audio), salva (tolto dal ponte 2.11.6: scriveva un file in un percorso qualunque, e lo usava solo la prova; resta esporta, che dà la patch a chi chiede).
### Il ponte non si confonde col Rack di tutti i giorni
- Aprendo e salvando, Rack passa per la cartella dell'autosave della sua cartella utente: se SoundClay usasse la cartella del Rack normale, ne sovrascriverebbe la patch in corso. SoundClay lancia quindi Rack con una cartella utente sua (opzione -u), che ha anche i suoi plugin.
- Rack ammette una sola istanza alla volta, e se ne trova un'altra mostra un messaggio e si chiude: SoundClay deve accorgersene prima di lanciarlo.
- Senza finestra Rack si chiude in ordine quando riceve un Invio sullo stdin: SoundClay gli tiene aperto lo stdin e lo usa per chiuderlo.
### La cache dei nomi
- Nella patch le manopole sono soltanto numeri: param 0 vale 0.5, ingresso 3, uscita 1. Nomi, intervalli, unità di misura, interruttori e pulsanti stanno nel codice compilato di ogni plugin, e li conosce solo Rack quando carica il modulo.
- Il comando descrivi del ponte crea per un istante un modulo, con la sua interfaccia, senza metterlo nella patch, ne legge parametri (nome, descrizione, unità, intervallo, valore iniziale e il suo testo, posizioni degli interruttori, il modo in cui Rack mostra il valore) e prese (nome, descrizione), e lo cancella. cache_nomi.py lo chiede per ogni modulo installato e scrive tutto in soundclay_nomi.json, nella cartella utente di Rack.
- La cache si aggiorna per plugin: quelli con la stessa versione si tengono, i nuovi o cambiati si descrivono, i disinstallati spariscono. Si descrive un modulo per richiesta: se un costruttore fa cadere Rack, il modulo si scarta col motivo, Rack si riavvia e si prosegue. Dopo una caduta il registro di Rack resta tronco e al lancio seguente Rack chiederebbe con una finestra se ripartire: per questo, prima di ogni lancio, il registro vecchio si mette da parte in log_precedente.txt.
- Sulla collezione di Gabriele, il 3 dicembre 2026: 53 plugin, 1392 moduli, 21778 parametri in 14,7 secondi, compreso l'avvio di Rack, e nessuno scartato; il file pesa 10,4 MB. Il secondo giro, con tutto invariato, dura 0,9 secondi.
- I nomi mancano spesso: Rack chiama #3 le prese e i parametri che il plugin non ha nominato. Senza nome sono 6832 prese su 19486, il 35%, e 3620 parametri su 21778, il 17%. Soprattutto plugin vecchi: NYSTHI (3882 prese senza nome su 4069), Bidoo, DrumKit, SurgeRack, voxglitch. Tutte le prese nominate ce le hanno 18 plugin su 53. Parte dei parametri senza nome sono quelli nascosti, come #1 e #4 del VCO di Fundamental.
- Dalla cache 2, col ponte 2.3.0, ogni parametro dice anche se ha un controllo sul pannello e se è un pulsante che torna su da solo: per saperlo il ponte crea l'interfaccia del modulo. Qualche interfaccia fa cadere Rack fuori dal motore: allora il modulo si descrive di nuovo senza, con descrivi e pannello falso, e di quel modulo non si sa quali parametri sono nascosti. Il 4 dicembre 2026, con Rack 2.6.6: 54 plugin, 1435 moduli, 22635 parametri in 25,6 secondi, nessuno scartato; 2665 parametri senza controllo sul pannello, 4050 pulsanti, 5 moduli descritti senza interfaccia.
- strumenti/costruisci_cache.py la costruisce o la aggiorna; --da-capo ignora quella esistente.
### Rischi verificati nella tappa 1
- Senza finestra Rack crea lo stesso la sua scena, la parte che tiene le posizioni dei moduli e compone il salvataggio: il ponte aggiunge moduli e cavi come fa Rack stesso, e le patch salvate hanno posizioni e cavi giusti.
- Le operazioni dal filo della rete passano per un lucchetto solo; il filo principale di Rack, senza finestra, resta fermo ad aspettare lo stdin, e il motore ha i suoi lucchetti contro il filo dell'audio. Nella prova il motore gira a 48000 Hz sul filo della scheda audio mentre il ponte lavora.
- Ancora da verificare: la tastiera virtuale. Il ponte dovrebbe registrare in Rack un suo driver MIDI, "SoundClay", da scegliere nel modulo MIDI-CV come si sceglie una tastiera vera.
- Da indagare: a volte Rack resta dieci secondi sull'inizializzazione del MIDI, prima di caricare i plugin; altre volte ci mette 20 millisecondi. Era già nel registro di MetaRack di novembre: è Windows che avvia il suo Servizio MIDI, midisrv, al primo programma MIDI dopo l'accensione, come misurato nella 0.14.1.
### Compilazione del ponte
- In locale con MSYS2 (MinGW 64 bit, gcc 16), nativo Windows, installato con winget in C:\msys64: niente WSL, niente Linux. Pacchetti: make, zip, unzip, jq, mingw-w64-x86_64-gcc, mingw-w64-x86_64-pkgconf.
- Si compila contro l'SDK ufficiale di Rack 2.6.4, in E:\git\Others\Rack-SDK-2.6.4\Rack-SDK, non contro i sorgenti di Rack; il ponte così compilato funziona anche con Rack 2.6.6. libstdc++ è collegata staticamente; le altre DLL (libgcc, winpthread) sono quelle che Rack porta con sé.
- Dalla shell MINGW64, nella cartella bridge: make dist prepara dist/SoundClay e il pacchetto .vcvplugin. Il plugin compilato si copia fra i plugin della cartella utente di Rack.
- La versione del plugin deve cominciare con 2, come quella di Rack: il ponte ha una numerazione sua, 2.x.y, distinta da quella dell'app.
- Più avanti, per le release, anche con GitHub Actions.
### La prova del ponte
- strumenti/prova_ponte.py lancia Rack senza finestra con una cartella utente di prova (E:\git\tmp\soundclay_rack2), una patch col solo ponte, e prova tutti i comandi: aggiunge un VCO e l'uscita audio, li collega, scrive la frequenza come testo, controlla che il motore giri, sostituisce un cavo, esporta la patch e ne rilegge posizioni e cavi. Il volume dell'uscita resta a zero.
- Con --ascolto, alla fine fa sentire quattro note, sulla periferica predefinita di WASAPI o su quella scelta con --periferica, per parte del nome (per esempio --periferica Altoparlanti).
## Il gestore della libreria
- Il catalogo della libreria VCV si legge senza login, dall'API pubblica (api.vcvrack.com): sfogliare, cercare e filtrare non chiede l'account.
- Per scaricare serve l'account di Gabriele. Come fa Rack, si salva solo il token che VCV rilascia al login, mai la password, in settings/secrets.json, come il token di Lichess in Orologic. Il file e le sue copie di riserva (secrets.json*) stanno nel .gitignore.
- La cartella utente di Rack per SoundClay è %LOCALAPPDATA%\SoundClay\Rack2, e i plugin stanno nella sua plugins-win-x64. Ci sono i 52 plugin dell'epoca di MetaRack, copiati il 3 dicembre 2026 dalla cartella del Rack normale, con i dati dei plugin. Il Rack normale, %LOCALAPPDATA%\Rack2, si legge soltanto. I nomi dati con F2 stanno in %LOCALAPPDATA%\SoundClay\nomi_personali.json. Tutti i percorsi li calcola percorsi.py.
- L'app guida l'utente: cosa c'è, cosa è installato, cosa ha aggiornamenti, scarica, aggiorna, rimuovi.
### L'API di VCV
- Letta nel codice di Rack 2.6.4 (library.cpp) e nello script del sito (vcvrack.com/client.js). Il token si manda come cookie, token=...
- POST /token con email e password dà il token, o un errore. GET /user dice chi è l'account; senza token risponde 401.
- GET /library/manifests?version=2 dà il catalogo senza account: 635 plugin, di cui 118 a pagamento. Ogni manifesto ha nome, marca, autore, versione, architetture (win-x64), premium, minRackVersion, descrizione, popolarità; i moduli no.
- GET /modules dà i plugin dell'account: per ognuno true, se c'è tutto, o l'elenco dei moduli scelti.
- POST /plugins con pluginSlug aggiunge all'account un plugin gratuito, come Subscribe del sito; DELETE /plugins lo toglie. Sono le chiamate del sito, non ancora provate con l'account di Gabriele.
- GET /download?slug&version&arch=win-x64 dà il pacchetto .vcvplugin, un tar compresso con zstd. Senza token funziona solo per Fundamental; per un plugin che non è nell'account il server risponde 403.
### Installare, aggiornare, rimuovere
- Rack scarica il pacchetto fra i plugin e lo estrae al lancio seguente, sopra la cartella vecchia, dove i file tolti dalla versione nuova restano orfani. SoundClay lo estrae subito in una cartella di lavoro, controlla che contenga solo la cartella del plugin col suo plugin.json, poi la scambia con la vecchia. Il filtro data di tarfile rifiuta i percorsi che escono dalla cartella.
- Con Rack aperto la DLL del plugin è in uso e lo scambio non riesce: si installa a Rack chiuso.
- Rimuovi manda la cartella del plugin nel cestino, con nel_cestino di GBUtils. Il ponte di SoundClay non si rimuove dal gestore.
- Dopo un cambiamento la cache dei nomi va aggiornata: la finestra lo segnala in cambiati.
- Il gestore conosce la versione del Rack installato dal suo CHANGELOG.html. Dal 4 dicembre 2026 è la 2.6.6, e anche i quattro plugin che la chiedono si possono installare.
### La finestra del gestore
- Account, con Accedi e Esci dall'account; Cerca; Mostra, con i filtri: tutti quelli per Windows, installati, aggiornabili, da installare, a pagamento, non per Windows o per questo Rack, proprio tutti.
- La lista dei plugin, una riga per plugin, per esempio "Bidoo, aggiornabile da 2.1.1 a 2.7.13". Invio installa, Canc rimuove.
- Dettagli, Riepilogo con le statistiche, Lavoro in corso, Avanzamento; i pulsanti Installa (che diventa Installa l'aggiornamento, o Aggiungi all'account e installa per un plugin gratuito), Aggiorna tutti, Rimuovi, Apri la pagina, Ferma, Chiudi.
- L'accesso: email e password, oppure Usa l'accesso del Rack normale, quando nel suo settings.json c'è un token. La password si cancella dal campo dopo ogni tentativo.
## I nomi dati da Gabriele
- F2, su un parametro o su una presa, nella finestra dell'oggetto e nei pop-up dei cavi, chiede un nome nuovo. Vale per quel modello, in tutte le patch e per ogni copia del modulo; un nome vuoto torna a quello di Rack.
- Il nome dato vince su quello di Rack ovunque SoundClay lo mostri. I nomi inventati da Rack, come #3, si riconoscono con senza_nome.
- Il file è nomi_personali.json, per plugin, modello, tipo (parametri, ingressi, uscite) e indice. Un file guasto va da parte con la data nel nome, invece di sparire al primo salvataggio.
## La griglia
- Una scacchiera, con A1 in basso a sinistra. All'inizio è 3 per 2, fino a C2, tutta vuota. Le colonne sono lettere, le righe numeri.
- Ogni casa contiene al massimo un oggetto, cioè un modulo di Rack.
- L'aspetto visivo in Rack è indifferente: dalla tappa 5 i moduli si dispongono per colonne, come spiega Il collegamento dal vivo, e le righe della griglia diventano file di Rack.
- La finestra principale ha una grande area di testo con la griglia in espansione: se ne mostra a scorrimento la parte utile e ci si muove con le frecce.
- Una riga della griglia è una riga di testo. Frecce sinistra e destra saltano di casa, su e giù vanno alla stessa colonna della riga accanto.
- Casa occupata: la coordinata, il nome dell'oggetto, poi cavi e porte, per esempio "F12 VCO In 2/8 Out 0/2".
- Casa vuota: "A1 (vuota)".
- Molti acceleratori da tastiera e un ricco sistema di menu che riepiloga tutti i comandi.
### Tasti della griglia
- Frecce: muovono fra le case.
- Invio su un oggetto: apre la sua finestra.
- Invio su una casa vuota: apre la libreria, con ricerca per nome e filtri per categoria e per plugin, fra i moduli installati; Invio posa il modulo nella casa.
- Canc: toglie l'oggetto, senza chiedere conferma (approvato da Gabriele il 4 dicembre 2026).
- Ctrl+frecce: spostano l'oggetto. Se la casa è occupata, spingono: si spostano di una casa gli oggetti attaccati, fino alla prima casa vuota; se il buco non c'è fino al bordo, la griglia si allarga da sola in quella direzione. I cavi restano collegati.
- Spazio: solleva l'oggetto; ci si muove con le frecce e Spazio lo posa. Su una casa occupata spinge, come Ctrl+frecce, nella direzione dell'ultimo movimento.
- Alt+frecce su una casa del bordo: allargano la griglia in quella direzione, fino a un limite molto grande.
- I e O: leggono i cavi in entrata e in uscita dell'oggetto, con le case e i nomi degli oggetti collegati.
- Shift+I e Shift+O: leggono le porte di ingresso e di uscita dell'oggetto, coi nomi dati con F2 al posto di quelli di Rack.
- Aggiunti nella tappa 4: Home e Fine vanno alla prima e all'ultima casa della riga, Pagina su e Pagina giù alla riga più alta e alla riga 1, Ctrl+Home ad A1, Ctrl+Fine all'ultima casa in alto; Ctrl+G va alla casa scritta; Ctrl+R dice il riepilogo della griglia; Esc con un oggetto sollevato lo lascia dov'era.
- Il limite della griglia: 702 colonne, fino a ZZ dopo Z, AA, AB, e 999 righe. Questa misura ed Esc li ha approvati Gabriele il 4 dicembre 2026.
- Le case di una colonna sono allineate, come in una griglia ASCII: sul display braille le colonne si leggono anche in verticale.
- NVDA, a ogni freccia in un campo di testo, legge da sé il carattere o la riga sotto il cursore. La casa intera la dice SoundClay, con GBsintesi, 60 millisecondi dopo e interrompendo NVDA; il cursore si posa all'inizio della casa, così la barra braille mostra la riga giusta. Il ritardo sta in RITARDO_ANNUNCIO, in finestra.py, e si regola dopo le prove di Gabriele.
- Alla voce le colonne arrivano in alfabeto NATO, "Bravo 12"; il braille resta con le lettere. Deciso da Gabriele il 4 dicembre 2026, nella 0.8.2.
- Alla voce, in tutta l'app, la punteggiatura stacca i dati e mette le pause: i due punti dopo la casa, frasi brevi chiuse dal punto, come "Collegato. Da Alfa 1: LFO, Out Sine. A Charlie 1: VCO, In FM.". Le frasi da dire si scrivono già così; le regole generali, case e dati della casa, stanno in testo_parlato di griglia.py. Il braille resta col testo scritto. Deciso da Gabriele il 4 dicembre 2026, nella 0.8.3.
- Invio su un oggetto apre la sua finestra, con le schede Fronte: pannello e Retro: cavi.
### I cavi
- Ctrl+Invio su un oggetto inizia la connessione: un pop-up con un piccolo albero, In e Out, e dentro le rispettive porte; Invio sceglie la porta di partenza.
- Si va alla destinazione e si preme Shift+Invio: stesso pop-up, ma con le sole porte compatibili, cioè In se si è partiti da una Out e viceversa. Invio stabilisce il collegamento.
- Nei pop-up ogni porta ha davanti In o Out; il pop-up d'arrivo dice nel titolo il capo in mano. Partendo da un ingresso si offrono le uscite: il cavo va sempre da un'uscita a un ingresso. Nella 0.8.1, dopo la prova di Gabriele.
- Ctrl+Invio con un cavo già in mano lo dimentica e si prepara a ricevere una nuova porta di partenza. Esc lo dimentica e basta; dopo il collegamento la mano è vuota.
- Nei pop-up ogni porta dice il suo stato: un ingresso "libera" o "occupata da", un'uscita quanti cavi ha. La barra di stato ricorda il cavo in mano.
- In Rack un ingresso accetta un solo cavo, un'uscita tanti. Se la porta In di destinazione è occupata, nel pop-up compare come tale, per esempio "V/Oct (occupata da B3 VCO, Out Sine)": Invio sostituisce il vecchio cavo, e la voce dice quale cavo è stato tolto.
- Per togliere un cavo: Canc sul cavo nell'albero delle connessioni dell'oggetto, oppure Ctrl+Canc su un oggetto della griglia, che apre un pop-up con tutti i suoi cavi.
- I e O dicono i cavi dell'oggetto con l'altro capo, per esempio "V/Oct da A1 LFO, Out Tri"; il testo della casa, In 1/2 Out 0/1, conta le prese collegate.
- Togliere un oggetto toglie i suoi cavi; spostarlo, spingerlo o sollevarlo no.
- Non è previsto un annullamento generale.
- Il modello sta in griglia.py, con Cavo e i metodi collega, scollega, cavi_in e cavi_out; i testi e il pop-up in cavi.py.
## Il collegamento dal vivo
- Sta in dal_vivo.py. All'avvio SoundClay installa il ponte nella sua cartella utente di Rack, se è cambiato, scrive una patch col solo modulo Bridge e lancia Rack senza finestra; poi ricrea in Rack gli oggetti già sulla griglia.
- Rack lavora in un filo suo, che prende i comandi da una coda: la finestra non aspetta mai. Ogni comando porta una fotografia della griglia, cioè le case e gli oggetti in quel momento, così il filo non legge mai la griglia mentre la finestra la cambia.
- Posare un modulo lo crea in Rack, Canc lo toglie; spostare, spingere, sollevare, posare e allargare chiedono una nuova disposizione di tutti i moduli, col comando disponi del ponte.
- La disposizione è per colonne: ogni colonna della griglia è larga quanto il modulo più largo che contiene, una colonna vuota LARGHEZZA_VUOTA, 4 HP; la riga più alta della griglia è la fila 0 di Rack, e il Bridge sta nella fila -1, fuori dalla vista. Così anche una casa vuota in mezzo a una riga lascia il suo spazio in Rack.
- Gli eventi tornano alla finestra con wx.CallAfter: avviato, non avviato, caduto, errore, stato, fermo. Se Rack cade lo si dice, e Riavvia Rack, nel menu Rack, lo rilancia ricreando gli oggetti. Ctrl+T dice lo stato.
- Rack tiene in uso le DLL dei plugin: la libreria dei plugin lo ferma prima e lo riavvia dopo; l'aggiornamento dei nomi lo fa il filo stesso, in pausa, fra una fermata e un riavvio.
- Appena compilata o copiata, la DLL del ponte può restare bloccata qualche istante, probabilmente dall'antivirus: il ponte si reinstalla solo se i file sono diversi, e un blocco si riprova sei volte, ogni mezzo secondo.
- I cavi seguono gli oggetti: collega e scollega nella coda, e al riavvio rinascono dopo tutti gli oggetti. Togliendo un modulo Rack toglie da sé i suoi cavi.
- Prova col Rack vero, il 4 dicembre 2026: avvio in mezzo secondo, quattro moduli creati e ridisposti dopo una spinta e un allargamento in 60 millisecondi, posizioni giuste nella patch salvata.
## La finestra dell'oggetto
- Dalla 0.19.2, chiesto da Gabriele, i numeri mostrati perdono gli zeri inutili dei decimali (3.000 diventa 3): NVDA in italiano legge un punto seguito da tre cifre come separatore delle migliaia. Lo fa numeri.leggibile, in dal_vivo per i testi di Rack e dove SoundClay scrive numeri da sé.
Una finestra a schede.
- **Fronte: pannello**, la scheda scelta all'apertura: una riga per parametro, per esempio "Frequency 440 Hz". Su e Giù scelgono il parametro; Destra e Sinistra cambiano di un passo, un centesimo dell'intervallo, con Shift di dieci passi, con Ctrl di un decimo di passo; Pagina su e Pagina giù di un decimo dell'intervallo. Home e Fine vanno al minimo e al massimo, Invio fa scrivere il valore esatto, Alt+Invio torna al valore iniziale, Esc chiude la finestra. I parametri a scatti e gli interruttori vanno di una posizione, i pulsanti si premono con Spazio.
- **Display**, nel Fronte sotto i parametri, in sola lettura: con Rack in funzione, due volte al secondo, i testi delle caselle e delle etichette del pannello, le luci col loro nome e, per le uscite collegate, livello minimo e massimo e frequenza, o media, misurati dal modulo Bridge sul primo canale. Si riscrivono solo le righe cambiate, col cursore fermo; la riga sotto il cursore, se è cambiata dall'ultimo tasto, va al braille come messaggio di GBsintesi, rimandato a ogni giro finché non arriva un tasto. La voce non dice niente da sola. I display disegnati a mano non si leggono: in Rack sono figure.
- Destra e Sinistra, anche con Shift, chiedono a Rack di proseguire a passi uguali finché il testo del valore cambia: tanti parametri scelgono fra voci sparse su un intervallo continuo, come Type dell'LFO di Surge XT, da 0 a 0.775. Con Ctrl no. Nella 0.8.1, col ponte 2.5.0, dopo la prova di Gabriele.
- Il ponte, comando letture: i testi vengono da LedDisplayChoice, TextField e Label, e le caselle, che il testo lo prendono nel loro step, le fa avanzare il ponte stesso, perché senza finestra nessuno lo fa. Le luci sono quelle configurate, e un LED a colori vale la più accesa delle sue luci. Le misure le fa il modulo Bridge nel filo dell'audio, con un try_lock: se il ponte sta leggendo, quel campione si salta; la frequenza conta i passaggi verso l'alto attraverso la metà della finestra precedente, con un decimo di isteresi.
- I parametri senza un controllo sul pannello non si mostrano; il menu Parametri nascosti li elenca con una casella ciascuno, e quelli scelti, ricordati per modello, compaiono al loro posto con "nascosto" in fondo alla riga.
- **Retro: cavi**: un albero con In e Out da espandere, e sotto ogni presa i suoi cavi con la destinazione o la provenienza. Canc sul cavo lo toglie, e il fuoco torna sulla presa. Le connessioni si fanno dalla griglia.
- Per i moduli Core di Rack servono anche le scelte che Rack tiene nei menu contestuali: driver e periferica del modulo audio, driver, periferica e canale dei moduli MIDI. Il ponte le espone, e la finestra dell'oggetto le mostra.
## Il riepilogo del percorso del segnale
- Una finestra, da un menu, che racconta a parole, in solo testo e in forma descrittiva, tutti gli oggetti collegati fra loro e con quali rapporti.
- Segue il percorso del segnale dalle sorgenti (MIDI, oscillatori, LFO) fino all'uscita audio, con le biforcazioni e gli anelli di ritorno.
- Racconta solo i collegamenti: i valori dei parametri si leggono nella finestra dell'oggetto.
- Fatto nella 0.15.0, in percorso.py. I gruppi di oggetti collegati sono i percorsi, in ordine di griglia, per colonna e poi per riga. In un percorso le partenze sono gli oggetti che non ricevono cavi da altri, gli arrivi quelli che non ne mandano; ogni oggetto si racconta dopo quelli che gli mandano il segnale, e fra quelli pronti il primo della griglia. In un anello, che nessuno può aspettare, si riprende dall'oggetto che riceve già da uno raccontato. Una riga per uscita collegata; i cavi verso un oggetto già raccontato, o verso sé stesso, sono anelli di ritorno.
- Nella 0.18.0, scelta di Gabriele, in testa al racconto c'è l'elenco dei cavi, che tratta i cavi come oggetti: ognuno si chiama con le case di partenza e d'arrivo, in quest'ordine, separate da un trattino (A1-B1), e ha una riga con i due oggetti e le prese fra parentesi, legati da verso. Ordine del racconto: percorso, oggetto, uscita, arrivo.
- Resta da decidere la descrizione sommaria del segnale, con i valori dei parametri: Gabriele ha visto un esempio tratto dall'esempio 08.
## Suonare
### La tastiera virtuale
- Per le prove al volo, come la funzione Tastiera di Chitabry: lo stesso layout dei tasti e lo stesso sistema di cambio d'ottava.
- La riga di Z, X, C con i diesis su S, D, G è l'ottava base; la riga di Q, W, E con i diesis sui numeri è l'ottava sopra. Shift sposta di un'altra ottava, sotto per la riga di Z e sopra per la riga di Q. F1-F8 impostano l'ottava base, da 2 a 9; all'ingresso è la 3. La mappa sta in KB_MAP di Chitabry, player.py.
- In wx le note nascono dagli eventi di pressione e rilascio dei tasti, con la nota tenuta finché il tasto resta giù. L'auto-ripetizione di Windows va ignorata, e le ripetizioni che arrivano come rilascio e nuova pressione, come in Chitabry dalla 10.0.0, vanno riconosciute.
- Le note arrivano a Rack attraverso il ponte, come se venissero da una tastiera MIDI. Verificato il 4 dicembre 2026 col ponte 2.8.0: il ponte registra in Rack, con midi::addDriver dell'SDK, un driver MIDI suo, "SoundClay", con un solo dispositivo d'ingresso, "SoundClay keyboard" (bridge/src/tastiera.cpp). Il comando nota {nota, velocita, canale}, con velocita 0 per spegnerla, passa la nota al dispositivo, e ogni modulo MIDI che lo sceglie la riceve come da una tastiera vera. Col Rack vero, un MIDI-CV su SoundClay keyboard dà Gate a 10 V col Do centrale, 60, e Pitch a 0 V, a 1 V col Do sopra, Gate a 0 V spegnendo; il comando torna in meno di un millisecondo, e Rack si chiude pulito.
- L'altra strada, keyboard::press e release, il driver Computer keyboard di Rack, è scartata: ha la mappa dei tasti e i cambi d'ottava di Rack, non quelli di Chitabry.
- Dalla 0.12.0 la tastiera vive in una finestra sua, tastiera.py, che Ctrl+K apre dal menu Suona: i tasti si riconoscono dal carattere senza Shift nella disposizione in uso, la forza è sempre 127, Spazio spegne tutto ed Esc chiude. Nella griglia la tastiera è un oggetto: Tastiera SoundClay, in cima alla libreria, posa un MIDI to CV, le cui uscite si collegano come le altre. Core e Fundamental non hanno un modulo tastiera da suonare senza mouse: fra i plugin installati Autodafe Keyboard e unless_modules pianoid hanno una tastiera disegnata sul pannello, da cliccare.
### La tastiera MIDI vera
- Dalla 0.13.0 la tastiera vera si sceglie una volta, con Tastiera MIDI nel menu Suona, e il ponte la inoltra a SoundClay keyboard: i moduli ascoltano sempre lui. Una porta MIDI del ponte apre il dispositivo e passa ogni messaggio al dispositivo SoundClay keyboard (bridge/src/tastiera.cpp).
- Non c'è un pilota da scrivere: lo fa Rack. Il modulo Core MIDI-CV trasforma la tastiera in tensioni di controllo (nota V/Oct, gate, velocity, pitch bend, mod wheel, aftertouch), polifonico fino a 16 voci. MIDI-CC e MIDI-Gate servono per controller e pad. MIDI-Map associa una manopola fisica a qualunque manopola di qualunque modulo.
- SoundClay deve solo permettere di scegliere driver e periferica dai moduli MIDI, attraverso il ponte.
- La tastiera del PC di Rack funziona solo quando la finestra di Rack ha il fuoco, e senza finestra non c'è: la sostituisce la tastiera virtuale.
### Registrare
- Dalla 0.19.0, scelta di Gabriele: si registra col modulo Recorder del plugin VCV-Recorder 2.0.3, posato solo dove serve, invece di scrivere un registratore in SoundClay.
- Il Recorder non legge il parametro Record: accende e spegne al clic del mouse, in RecordButton::onDragStart, che prima apre il dialogo del file se il file manca o la sua cartella non c'è. Senza finestra il dialogo bloccherebbe Rack: il comando registra del ponte 2.11.0 controlla il file, poi chiama onDragStart e onDragEnd del pulsante col tasto sinistro. Lo stato si legge dalla luce del pulsante, la 12; la risposta dice se registrava prima del clic, e SoundClay lo rilegge dopo 0,3 secondi.
- Tasti: Ctrl+Shift+R nella griglia, F10 nella tastiera virtuale, preso anche al rilascio perché Windows non apra il menu di sistema, e Spazio sulla riga Record del Fronte. Se un Recorder registra già, si spengono tutti; altrimenti si accendono tutti.
- Righe del Fronte: Output file, di tipo file col dialogo di Windows, Audio format, Bit depth, Bit rate e Append -001, -002. La frequenza di campionamento la prende dal motore; i formati video restano fuori. Il file di partenza è Documenti\My SoundClay Recordings\Registrazione.wav, dalle opzioni di partenza di opzioni_moduli.
## Le patch
- SoundClay apre qualunque .vcv: le sue, quelle di Rack normale, di MetaRack2, della community. La fila di Rack diventa la riga, l'ordine da sinistra diventa la colonna.
- Salva .vcv standard, apribili da qualunque Rack.
- Dalla 0.9.0 i preset di Gabriele stanno nella cartella My SoundClay Presets dei Documenti, in due copie con lo stesso nome: il .vcv standard, senza il ponte, e il .json in chiaro, rientrato con un tab e commentato con righe //, JSON con commenti, che dicono oggetti, cavi e nomi dei parametri. SoundClay apre l'uno e l'altro. Deciso da Gabriele il 4 dicembre 2026.
- Menu File: Nuovo preset, con la griglia pulita; Apri; Salva, che senza nome passa a Salva con nome; Salva con nome. Chiudendo, il lavoro in corso si salva sempre, col suo nome o come Senza nome, e all'avvio si riapre: quello senza nome resta senza nome. Deciso da Gabriele il 4 dicembre 2026; la riapertura all'avvio è di ClaudIA.
- La griglia si scrive nella patch, sotto la chiave soundclay, che Rack ignora: misura e casa di ogni modulo, per id. Il ponte non va mai nei preset: un Rack senza SoundClay lo segnalerebbe come modulo mancante. Con Rack in funzione la patch viene dal comando esporta del ponte, con lo stato intero dei moduli; senza, SoundClay la scrive dalla griglia, dallo stato aperto e dai valori cambiati. Un modulo aperto da un preset rinasce in Rack col comando aggiungi e il suo JSON.
- Dalla 0.11.0 il programma porta con sé la cartella examples, con otto preset d'esempio, e il menu File ha Apri un esempio; salvando un esempio, la copia va fra i preset dell'utente. Gli esempi li rigenera strumenti/crea_esempi.py nel Rack vero, senza scheda audio, misurando che ognuno suoni; usano solo Fundamental e Core, l'Audio senza scheda scelta e il MIDI to CV su SoundClay keyboard. Chiesti da Gabriele il 4 dicembre 2026, con il manuale; l'ottavo, 08 Pronto da suonare, nella 0.13.1.
- Un .vcv di Rack 2 è un archivio tar compresso con zstd che contiene patch.json; Python 3.14 lo legge con compression.zstd e tarfile, senza librerie esterne. Dentro ci sono i moduli (plugin, modello, posizione in HP e fila, valori dei parametri per numero) e i cavi (modulo e porta di uscita, modulo e porta di ingresso).
## Lingua, strumenti, distribuzione
- Il programma è in italiano ma pronto per essere tradotto, con gli strumenti di GBUtils: polipo per la lingua, pybabel e un babel.cfg sul modello di Ciechino per il catalogo.
- Si usa tutto ciò che serve di GBUtils e GBwx, importato e mai copiato: polipo, gestisci_aggiornamento, scarica, crea_archivio_release, Donazione come voce di menu, informazioni_di_sistema e, in GBwx, adatta_finestra, GuardiaInvio, finestra_mail.
- Compilazione con PyInstaller, onedir. Installatore con Inno Setup, sul modello di Ciechino (setup_maker.py e il file .iss); l'installatore si chiama SoundClay-Setup.exe, senza il numero di versione. Il pacchetto porta anche il plugin del ponte già compilato, da mettere fra i plugin di Rack.
- Manuale in HTML, CHANGELOG.md aggiornato insieme a ogni modifica, versione x.y.z secondo le regole di Gabriele. Il manuale, manuale.html sul modello di Ciechino, è nato nella 0.11.0 e si apre con Shift+F1: primi passi, gli esempi, Volt, note e frequenze, e Le mie prime prove, tre sintetizzatori da costruire da soli, chiesti da Gabriele il 4 dicembre 2026. I capitoli sul resto del programma crescono con le tappe.
- Rientro a quattro spazi, ruff check sul modello di Ciechino, pytest dove ci sono prove. Il componente di NVDA, in nvda_addon, segue invece la convenzione di NVDA, con le tabulazioni.
- Il componente di NVDA, dalla 0.17.0: nvda_addon, con manifest.ini, COPYING.txt e globalPlugins/soundclay.py, licenza GPL 2 o successive come NVDA. Il pacchetto, quando ci sarà, deve portare la cartella intera.
## MetaRack2, il lavoro di Luca Casarotti
- github.com/lcasarotti/Metarack: un fork di Rack 2 (la 2.6.6 più le sue modifiche) con un livello accessibile fatto di controlli nativi Win32 (ListView, TreeView, barra di stato), acceso e spento con Ctrl+Shift+A dentro la finestra di Rack. Per Windows si compila tutto Rack, incrociato da WSL Ubuntu con MinGW: ecco la fatica che Gabriele ricorda.
- Anche lì la vista del rack è una griglia in due dimensioni, con le frecce, e le viste di parametri, ingressi e uscite del modulo scelto. Utile da studiare per i nomi e il comportamento, non da copiare.
- SoundClay prende l'altra strada: Rack ufficiale intatto, un plugin piccolo, e tutta l'interfaccia fuori, in Python.
## Le tappe
Ogni tappa registra le decisioni prese, con la data, e quelle da discutere: queste ultime sono un promemoria per ClaudIA, che le porta in chat a Gabriele quando la tappa arriva. Nel documento non si scrivono domande.
1. Prova di fattibilità: MSYS2, SDK di Rack, un ponte minimo che con Rack senza finestra risponde a Python. Fatta il 3 dicembre 2026, nella 0.1.0.
2. La cache dei nomi di parametri e prese di tutti i moduli installati. Fatta il 3 dicembre 2026, nella 0.2.0.
3. Il gestore della libreria: catalogo, login col token, download e aggiornamenti dei plugin. Fatta il 3 dicembre 2026, nella 0.3.0, con la cartella dei plugin e i nomi di F2; Gabriele l'ha provata il 4 dicembre: funziona.
4. La griglia wx: movimento, libreria con Invio, Canc, spinta con Ctrl+frecce, Spazio, allargamento con Alt+frecce. Fatta il 4 dicembre 2026, nella 0.4.0.
   - Deciso il 4 dicembre: Canc toglie senza conferma; Esc rimette a posto l'oggetto sollevato; limite di 702 colonne e 999 righe.
   - Deciso il 4 dicembre, dopo la prova di Gabriele: l'annuncio delle case si accavalla un po' a NVDA, e per ora va bene così.
   - Deciso da Gabriele il 4 dicembre: il componente di NVDA, sul modello di quello di Orologic, toglie l'accavallamento: nella griglia NVDA tace dopo le frecce e la casa si annuncia subito. Fatto nella 0.17.0, in nvda_addon, col lato di SoundClay in componente_nvda.py e ComponenteNVDA di GBUtils.
5. Il suono dal vivo: la griglia comanda Rack attraverso il ponte. Fatta il 4 dicembre 2026, nella 0.5.0: provata col Rack vero, senza suono finché mancano i cavi.
   - Deciso il 4 dicembre: Rack Free aggiornato alla 2.6.6, l'ultima, scaricata dal sito di VCV perché winget arriva alla 2.6.4; SoundClay legge la versione installata dal CHANGELOG.html di Rack. Il ponte resta compilato con l'SDK 2.6.4 e funziona con la 2.6.6, nella 0.5.1.
6. La finestra dell'oggetto: Fronte e Retro, nati come Controlli e Connessioni. Fatta il 4 dicembre 2026, nella 0.6.0, col ponte 2.3.0; provata col Rack vero.
   - Deciso il 4 dicembre: i parametri senza un controllo sul pannello, come #1 e #4 del VCO, che nei sorgenti di Fundamental sono MODE e FINE, tolti, non si mostrano. Il menu Parametri nascosti li elenca con una casella ciascuno; quelli scelti compaiono al loro posto nella lista, con "nascosto" in fondo alla riga, e la scelta si ricorda per quel modello.
   - Deciso il 4 dicembre: le prese senza nome si presentano come "Ingresso 3" e "Uscita 2", contando da 1, finché F2 non dà loro un nome. Niente nomi automatici presi dai sorgenti dei plugin.
   - Deciso il 4 dicembre: un passo è un centesimo dell'intervallo, Shift dieci passi, Ctrl un decimo di passo; i parametri a scatti vanno di uno. Pagina su e Pagina giù fanno un decimo dell'intervallo, Home e Fine vanno al minimo e al massimo, Invio fa scrivere il valore, Alt+Invio rimette il valore iniziale, Esc chiude la finestra.
   - Deciso il 4 dicembre: suoni brevi di conferma e di errore, dalla collezione comune, distinti per evento; Gabriele li ascolta prima che entrino nel programma. Non sono ancora nella 0.6.0: aspettano la sessione d'ascolto.
   - Nella 0.19.1 l'ascolto è pronto: strumenti/ascolta_suoni.py, con la mappa in suoni.py, 32 eventi in cinque gruppi, un preset per evento dalla collezione comune; la coppia acceso e spento della registrazione, chiesta da Gabriele, è spia_che_si_accende e spia_che_si_spegne. Dopo l'ascolto i suoni entrano nel programma, e i preset prendono la firma di SoundClay in usato_da, con una versione nuova di GBUtils.
   - Nella 0.19.3, chiesto da Gabriele, l'ascolto va un suono alla volta, col commento dopo ciascuno: a gruppi non li ricordava.
   - Nella 0.19.4, dopo il primo ascolto: 29 suoni approvati; nuovi orecchio_che_cerca per la scheda assente, nastro_che_riparte per il preset nuovo e scendi per l'oggetto rimesso a posto; campanellino passa a Invio che apre la scrittura di un valore. Approvati anche i tre nuovi, il 4 dicembre alle 17:31: l'ascolto è concluso, tutti e 32 i suoni vanno bene.
   - Nella 0.20.0 i suoni sono nel programma, col via di Gabriele alla firma dei preset in GBUtils, V326. Il suono parte prima della voce; con Rack pronto e la scheda assente suona solo l'avviso della scheda.
   - Deciso il 4 dicembre, dopo la prova di Gabriele della 0.6.0: le schede si chiamano Fronte: pannello e Retro: cavi, e all'apertura è scelta Fronte.
   - Deciso da Gabriele il 4 dicembre, dopo la 0.17.0: Esc chiude la finestra dell'oggetto e tiene i cambiamenti, che vanno a Rack mentre si fanno; niente annullamento alla chiusura.
   - Deciso il 4 dicembre: le scelte dei menu dei moduli Core, scheda audio e periferiche MIDI, arrivano con la tappa 9, Audio e MIDI.
7. I cavi: Ctrl+Invio, Shift+Invio, i pop-up, la sostituzione annunciata, Canc e Ctrl+Canc; I, O, Shift+I, Shift+O. Fatta il 4 dicembre 2026, nella 0.7.0; provata col Rack vero.
   - Deciso il 4 dicembre: il capo in mano può essere un'uscita o un ingresso; Esc lo lascia; dopo il collegamento la mano è vuota. Collegare di nuovo due porte già collegate non cambia niente e lo dice.
   - Deciso il 4 dicembre: l'annuncio del collegamento dice i due capi, dall'uscita all'ingresso, e il cavo tolto dalla sostituzione.
8. I display del Fronte: l'area Display, in tempo reale. Fatta il 4 dicembre 2026, nella 0.8.0, col ponte 2.4.0; provata col Rack vero.
   - Deciso il 4 dicembre: nell'area i testi del pannello, le luci col loro nome e i segnali delle uscite collegate; il testo disegnato a mano, da catturare intercettando il disegno, resta fuori per ora.
   - Deciso il 4 dicembre: due letture al secondo; la voce solo con le frecce; il braille col messaggio di GBsintesi.
   - Deciso da Gabriele il 4 dicembre: col componente di NVDA la barra segue l'area Display senza messaggi. Fatto nella 0.17.0, insieme al rimedio per l'accavallamento della tappa 4; senza componente restano i messaggi.
   - Deciso il 4 dicembre, dopo la prova della 0.7.0: aprendo la finestra dell'oggetto NVDA leggeva "Ingressi"; l'albero del Retro si riempie solo quando la sua scheda viene davanti, nella 0.7.1.
9. Audio e MIDI: le periferiche, la tastiera virtuale. In corso; la tastiera virtuale è nella 0.12.0.
   - Fatto il 4 dicembre, col ponte 2.7.0: i comandi periferiche e periferica leggono e cambiano le porte audio e MIDI di un modulo, trovate nel pannello attraverso le caselle di driver e dispositivo e i pulsanti dei menu, con driver, dispositivo, frequenza e blocco per l'audio, canale per il MIDI, e tutte le scelte possibili; dal_vivo li chiede. Provato col Rack vero: l'Audio 2 elenca WASAPI, ASIO e DirectSound e le periferiche del computer; il MIDI-CV elenca Windows MIDI, Computer keyboard/mouse, Gamepad e Loopback, e il canale si cambia e si rimette. La scelta sta nei dati del modulo, e quindi nei preset.
   - Fatto il 4 dicembre, nella 0.10.0, col sì di Gabriele: nel Fronte, dopo i parametri, una riga per ogni scelta, come "Audio, driver: WASAPI" e "MIDI in, canale: All channels". Invio apre il pop-up con le scelte, quella in uso segnata; Destra e Sinistra passano alla seguente e alla precedente, Home e Fine alla prima e all'ultima. Provato col Rack vero sul desktop nascosto.
   - Fatto il 4 dicembre, col ponte 2.8.0: il driver MIDI SoundClay e il comando nota, provati col Rack vero; lo spiega Suonare.
   - Deciso da Gabriele il 4 dicembre: la tastiera virtuale in una finestra sua, con Ctrl+K, e anche come oggetto della griglia, con le sue uscite. Fatto nella 0.12.0: l'oggetto è il MIDI to CV, Tastiera SoundClay in cima alla libreria.
   - Deciso da Gabriele il 4 dicembre: i moduli MIDI nuovi ascoltano SoundClay keyboard; quelli aperti da un preset tengono la loro scelta. Fatto nella 0.12.0, e le porte scelte nel Fronte restano nell'oggetto, per la rinascita.
   - Deciso da Gabriele il 4 dicembre: la tastiera virtuale suona alla forza massima, 127; con una tastiera MIDI vera la velocity è quella del tocco, come Rack fa da sé.
   - Deciso il 4 dicembre: ogni griglia nuova nasce con l'Audio 2 in C1, l'ultima casa della riga 1, perché una patch senza uscita audio non suona; resta un oggetto come gli altri. Gabriele lo ha chiesto, e ClaudIA lo ha consigliato e fatto nella 0.12.0.
   - Deciso da Gabriele il 4 dicembre: niente banchi alla MeTeOra, era una svista. La tastiera MIDI vera entra in SoundClay keyboard, insieme alla virtuale, con un ingresso solo: fatto nella 0.13.0, col ponte 2.9.0 e il comando tastiera, che inoltra il dispositivo scelto. La scelta si ricorda per nome in impostazioni.json e si ricollega a ogni avvio. Provato col Loopback, e il 4 dicembre da Gabriele con la sua KORG microKEY2 Air, insieme alla tastiera virtuale: funziona.
   - Deciso da Gabriele il 4 dicembre: la scheda audio scelta per ultima nel Fronte di un modulo audio si ricorda per nome, in impostazioni.json, e i moduli audio nuovi nascono su di lei; anche l'Audio dei preset e degli esempi senza scheda, mentre un preset con la sua la tiene. Fatto nella 0.14.0.
   - Deciso da Gabriele il 4 dicembre: le voci del menu dei moduli, come Polyphony channels del MIDI to CV, sono righe nel Fronte dopo le porte, e Tastiera SoundClay nasce a 8 voci col pitch bend di 2 semitoni; nella tastiera virtuale il pitch bend a molla su Pagina su e Pagina giù, la modulazione con Shift, il pedale su Ctrl, la trasposizione su F11 e F12, il latch su F9, e il volume su Home e Fine, cioè il Level degli Audio 2. Fatto nella 0.16.0, col ponte 2.10.0 e il comando messaggio; provato col Rack vero senza scheda audio.
   - Deciso da Gabriele il 4 dicembre: l'attesa di dieci secondi che a volte Rack fa sull'inizializzazione del MIDI è l'avvio su richiesta del Servizio MIDI di Windows, midisrv, al primo programma MIDI dopo l'accensione. Nella 0.14.1 SoundClay dice, dopo tre secondi, che Rack sta ancora partendo e perché; sul computer di Gabriele midisrv è in avvio automatico ritardato.
10. Le patch: apertura di qualunque .vcv e salvataggio standard. Fatta il 4 dicembre 2026, nella 0.9.0, coi preset chiesti da Gabriele, col ponte 2.6.0; provata col Rack vero.
   - Deciso il 4 dicembre: le coordinate della griglia vanno nella patch, sotto la chiave soundclay, e non nei dati del Bridge; il Bridge non si salva. Una patch senza la chiave si dispone dalle posizioni di Rack.
   - Da provare: i moduli che tengono file accanto alla patch, nella cartella modules dell'archivio, come i campionatori; il preset per ora porta solo patch.json.
11. Il racconto del percorso del segnale. Fatta il 4 dicembre 2026, nella 0.15.0, in percorso.py; provata sugli otto esempi.
   - Deciso da Gabriele il 4 dicembre: Ctrl+P, anche nel menu Rack, apre una finestra con un testo in sola lettura, una frase per riga; Ctrl+R resta il riepilogo della griglia.
   - Deciso da Gabriele il 4 dicembre: il racconto va dalle sorgenti all'uscita, e ogni passaggio dice sempre l'uscita e l'ingresso.
12. Il pacchetto: PyInstaller, Inno Setup, il ponte compilato, il manuale, la release. Fatta il 4 dicembre 2026: la 1.0.0 è pubblicata su GitHub, con lo zip e l'installatore.
   - Deciso da Gabriele il 4 dicembre: prima della 1.0 l'aggiornamento automatico, le voci del PUB e il caffè; se Rack 2 Free manca, un avviso con il link a vcvrack.com, senza scegliere un Rack.exe altrove.
   - Da discutere: se i nomi dati con F2 si possano condividere con altri utenti.
   - Deciso da Gabriele il 4 dicembre: prima del pacchetto, un periodo in cui Gabriele usa SoundClay e chiede ritocchi; la tappa 12 parte quando lo dice lui.
