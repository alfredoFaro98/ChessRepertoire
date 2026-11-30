# Chess Repertoire su Windows

Applicazione Django locale disponibile su http://127.0.0.1:5076.

## Aspetto

La pagina iniziale `/` e il **Menu principale**, con dodici accessi a studio,
allenamento, analisi e importazione. Le aperture hanno la pagina dedicata
`/openings/`; il logo e la voce Menu principale riportano sempre alla scelta
delle funzionalita.
Ogni card del menu ha un'illustrazione SVG dedicata alla funzione, con accenti
cromatici, dettagli scacchistici e un leggero effetto al passaggio del mouse.
Le grafiche sono decorative; nomi e descrizioni restano accessibili e gli
effetti vengono disattivati se il sistema richiede movimento ridotto.

Navigazione con sidebar condivisa, riducibile su desktop e a scomparsa sui piccoli
schermi. La favicon e il marchio usano un re scacchistico SVG nella palette verde.
Tema chiaro e scuro allineati alla palette di Apollo, con colori condivisi in
`repertoire/static/repertoire/css/suite.css`. Anche le schermate autonome di
allenamento, dettaglio linea e minigiochi usano questi colori. I colori delle
case, dei pezzi e degli indicatori di mossa restano separati dai colori dell'interfaccia.

## Database operativo

Dal 29 novembre 2026 il database operativo e **SQL Server**, istanza locale
`localhost` (`MSSQLSERVER`), database `ChessRepertoire`, con autenticazione Windows.
Backend Django: `mssql-django`; connessione tramite `pyodbc` e Microsoft ODBC Driver 18.
Il servizio SQL Server deve essere avviato e l'utente Windows deve avere accesso al database.

SQL Server e l'unico backend supportato, anche per i test. La collation
`Latin1_General_100_BIN2` mantiene distinti gli identificativi Lichess con
maiuscole/minuscole diverse.

## Preparazione di una nuova installazione

Prerequisiti: Python 3.13, SQL Server locale e ODBC Driver 18. Da PowerShell
nella cartella del progetto, con un account autorizzato a creare il database:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Crea soltanto un database nuovo; non cancella un database esistente.
sqlcmd -S localhost -E -C -b -Q "IF DB_ID(N'ChessRepertoire') IS NULL CREATE DATABASE [ChessRepertoire] COLLATE Latin1_General_100_BIN2;"
.\.venv\Scripts\python.exe manage.py migrate --noinput
.\scripts\start-chess.ps1
```

Lo script avvia il server Django su loopback, senza autoreload e senza finestre.
Se la porta 5076 e gia occupata non crea altri processi. Log in `.local`.
Il server e per uso personale locale.

Le impostazioni predefinite non richiedono password. Variabili facoltative:

| Variabile | Default |
| --- | --- |
| `CHESSREPERTOIRE_SQLSERVER_HOST` | `localhost` |
| `CHESSREPERTOIRE_SQLSERVER_NAME` | `ChessRepertoire` |
| `CHESSREPERTOIRE_SQLSERVER_PORT` | porta dell'istanza predefinita |
| `CHESSREPERTOIRE_SQLSERVER_USER` / `CHESSREPERTOIRE_SQLSERVER_PASSWORD` | vuote: autenticazione Windows |
| `CHESSREPERTOIRE_SQLSERVER_EXTRA_PARAMS` | `Encrypt=yes;TrustServerCertificate=yes` per l'istanza locale |
| `CHESSREPERTOIRE_SQLSERVER_TEST_NAME` | `test_ChessRepertoire` |

Per un server remoto con certificato valido impostare
`CHESSREPERTOIRE_SQLSERVER_EXTRA_PARAMS=Encrypt=yes;TrustServerCertificate=no`.

## Backup e ripristino

Backup e ripristino usano SQL Server e i suoi file `.bak`, tramite SSMS o gli
strumenti SQL Server. Prima di un ripristino fermare l'app; al termine verificare
il database e riavviare con `scripts/start-chess.ps1`.

La migrazione e stata completata. I vecchi database e lo strumento usato per
trasferirli sono archiviati in `.local/backups/sqlite-retired-20261129/`, con
un manifesto dei file e delle impronte SHA-256. Sono copie storiche separate
dall'applicazione e non sostituiscono un backup aggiornato di SQL Server.

## Avvio automatico

Apollo Suite richiama `scripts/start-chess.ps1` all'accesso a Windows tramite il
collegamento gia presente nella cartella Esecuzione automatica. Usa SQL Server;
non servono variabili impostate nella sessione di migrazione.
Non e un servizio Windows eseguito prima del login. Apollo mostra la scheda su
http://localhost:5050.

## Aggiornamenti e controlli

Prima degli aggiornamenti fare un backup SQL Server da SSMS. Poi aggiornare le
dipendenze, applicare le migrazioni e riavviare il processo locale:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate --noinput
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py audit_study --fail-on-error
.\.venv\Scripts\python.exe manage.py test repertoire --noinput
node --test repertoire\js-tests\*.test.cjs
```

I test creano e rimuovono un database SQL Server separato, `test_ChessRepertoire`;
il nome deve essere riservato ai test e l'account deve poter creare database.
La configurazione con SQL Server come unico backend e stata verificata con
123 test Django, piu 44 test JavaScript del motore, della revisione e dei salvataggi.
Node serve solo a eseguire questi test; non e necessario per usare l'app.

`audit_study` verifica legalita delle FEN, sequenze di mosse e gerarchie delle
varianti, comprese partite importate, analisi e posizioni personali. Non modifica
i dati. Con `--json` restituisce anche un resoconto leggibile
da altri strumenti. Il controllo automatico della legalita non sostituisce la
revisione delle spiegazioni didattiche.

## Avanzamento delle aperture

Le card, la vista a righe e il dettaglio mostrano la percentuale di linee numerate
completate almeno una volta in allenamento. Ripetere una linea non aumenta il
numero di linee completate; le linee legacy senza numero non entrano nel totale.
Anche le aperture vuote mostrano la barra a zero con una spiegazione.

Dal dettaglio, `Resetta progressi` apre una pagina di conferma. Solo il POST
confermato e protetto da CSRF azzera completamenti, accuratezza, errori registrati
e pianificazione del ripasso di quella apertura. Varianti, note, gerarchie,
difficolta e preferiti restano salvati. Le altre aperture non cambiano.
Le ricevute dei vecchi eventi restano conservate per impedire che un tentativo
gia salvato e ritrasmesso dalla coda offline ripristini progressi azzerati.
Nella barra della raccolta, `Resetta tutte` apre una conferma distinta per azzerare
i progressi di tutte le aperture, anche se la ricerca ne mostra solo alcune.
Il reset globale conserva i contenuti del repertorio e non tocca finali, matti o
tattica; l'aggiornamento resta atomico anche per repertori di grandi dimensioni.

## Le mie partite

La sezione `/partite/` conserva le partite giocate separatamente dal repertorio:

1. Importare un PGN o una FEN incollati, oppure un file UTF-8 `.pgn`, `.fen` o
   `.txt`. Il formato viene riconosciuto automaticamente. Il PGN puo contenere
   piu partite; la FEN rappresenta una singola posizione e puo avere un titolo.
   Massimo 2 MB, 100 partite per importazione e 1000 semimosse per partita.
   Vengono conservati intestazioni, commenti e varianti. Il testo copiato con
   barre di fine riga o punteggiatura escapata viene ripulito. I duplicati
   riaprono la partita esistente e mantengono note e analisi. Una partita
   illegale impedisce l'intera importazione, evitando salvataggi parziali.
2. Scegliere il proprio colore; per file multipli il nickname puo riconoscerlo
   in ogni partita. Si puo anche usare la vista osservatore. Colore e note
   personali si salvano dalla revisione.
3. La prima revisione senza valutazioni parte automaticamente. Stockfish usa la
   modalita rapida (massimo 0,5 secondi, profondita obiettivo
   14) o approfondita (5 secondi, obiettivo 22). Il motore gira nel browser:
   la pagina deve restare aperta durante il calcolo. I risultati vengono salvati
   posizione per posizione su SQL Server, con profondita effettiva, motore e
   budget usato. Pausa, riapertura e ripresa conservano il lavoro completato.
   Un'analisi piu superficiale non sostituisce una gia piu profonda. Accanto al
   grafico si trovano stato, conteggio delle posizioni e pulsante per completare
   l'andamento. Una revisione parziale resta in pausa quando si riapre la pagina.
4. Esplorare grafico, mosse e momenti critici. Le etichette sono stime basate
   sul peggioramento della valutazione per il colore che ha mosso: da 100
   centesimi imprecisione, 200 errore, 400 errore grave. Sono soglie conservative
   dell'app e non le percentuali o le classificazioni di Chess.com. La mossa
   proposta dal motore non viene penalizzata per oscillazioni fra ricerche.
   Nei momenti critici e possibile approfondire le due posizioni prima/dopo.
   La casella di arrivo della mossa selezionata mostra colore e simbolo:
   verde scuro e stella per Migliore, verde e spunta per Buona, giallo `?!`
   per Imprecisione, arancione `?` per Errore e rosso `??` per Errore grave.
   La legenda e sotto la scacchiera. Il flag "Mostra mossa migliore", attivo
   inizialmente, mostra una freccia verde con contorno, origine e destinazione
   e la proposta esplicita del motore come confronto con la mossa selezionata.
   La proposta viene calcolata dalla posizione prima della mossa; la scacchiera,
   il turno e il punteggio mostrano sempre la posizione dopo la mossa giocata.
   Attivare o disattivare il flag cambia la freccia, senza riportare indietro i
   pezzi. Nella posizione iniziale o in una FEN la proposta si riferisce alla
   posizione stessa. Freccia e simboli seguono la
   rotazione della scacchiera; senza analisi disponibile il flag e disabilitato.
   Colore e simbolo restano sulla casa di arrivo effettiva del pezzo giocato,
   anche quando la freccia del confronto e visibile.
5. Usare "Riprova questa posizione" oppure "Salva per il ripasso". La risposta
   resta nascosta fino al tentativo o alla richiesta della soluzione. Si allena
   la prima mossa proposta dall'analisi salvata; altre mosse possono essere
   giocabili. Un altro scacco matto immediato viene comunque accettato. La
   variante completa disponibile serve a studiare il seguito.

Una FEN viene conservata con tutti i sei campi, inclusi arrocco, en passant e
contatori, ed esportata come PGN con intestazioni SetUp/FEN. Si analizza una sola
posizione, senza inventare uno storico. Dalla variante calcolata si puo salvare
un esercizio personale anche senza mosse precedenti. Le FEN non valide vengono
rifiutate prima di creare dati.

Gli esercizi personali sono visibili anche nella pagina Ripasso quando scadono.
Una risposta corretta pianifica intervalli di 1, 2, 4, 8, 16 e fino a 30 giorni;
errore o soluzione mostrata fanno tornare la posizione dopo 12 ore. Questi
esercizi non cambiano il rating dei puzzle Lichess. I tentativi firmati evitano
duplicati quando un salvataggio viene ripetuto. Il browser conserva nella
sessione la risposta ancora da inviare e la ritenta alla riapertura dell'esercizio.
Se si aggiorna solo la variante, i progressi restano; se cambia la prima mossa
proposta, l'esercizio torna da ripassare.

Il confronto col repertorio indica la sequenza coperta e la prima deviazione,
specificando chi l'ha giocata e le alternative memorizzate. Rispetta le mosse
iniziali dell'apertura e distingue una deviazione dalla fine di una linea
memorizzata. Il confronto segue l'ordine delle mosse; non riconosce trasposizioni.
Le partite da posizioni FEN personalizzate si possono revisionare, ma non vengono
confrontate con le aperture dalla posizione iniziale standard.

Archivio con ricerca per giocatore/note, filtro risultato, paginazione ed
esportazione PGN. Le partite sono card compatte con il diagramma della posizione
finale (dal lato scelto), l'ultima mossa evidenziata e un mini grafico delle
valutazioni gia salvate. Sopra lo zero il Bianco e sotto il Nero; posizioni
mancanti e cambi di motore interrompono la curva. Senza analisi compare
"Analisi da avviare"; una FEN singola mostra il diagramma senza inventare uno
storico. Aprire l'archivio non avvia il motore. Ogni partita o FEN ha un pulsante
"Elimina": apre una pagina
di conferma con il contenuto selezionato e i conteggi di analisi ed esercizi
collegati. La conferma elimina definitivamente anche questi dati e i tentativi
degli esercizi; "Annulla" torna all'elenco. Filtri e pagina vengono mantenuti.
La cancellazione richiede un POST protetto da CSRF.
Tutti i dati dei nuovi modelli sono inclusi nei backup SQL Server.

## Motore, promozioni e progressi

Dal 30 novembre 2026 tutte le schermate usano **Stockfish 19 completo NNUE**,
distribuzione Stockfish.js 19.0.1. La build WebAssembly a un solo thread include
la rete completa (circa 99 MB), e servita dal PC e non richiede servizi esterni
ne intestazioni di isolamento cross-origin. Non e la variante Lite.
Asset originali e impronte SHA-256 sono documentati in
`repertoire/static/vendor/stockfish/UPSTREAM.txt`, insieme a sorgenti e licenza.
La versione 2018 e conservata come file storico, ma non viene piu caricata.

Le analisi precedenti rimangono visibili. Il pulsante "Aggiorna analisi a
Stockfish 19" le ricalcola anche se avevano profondita o budget maggiori;
pausa e ripresa conservano le posizioni gia aggiornate. La prima analisi del
nuovo motore puo sostituire quella precedente anche a profondita inferiore;
successivamente resta la protezione contro risultati piu superficiali e
contro il ritorno al vecchio motore. Durante il passaggio non si classificano
le mosse confrontando valutazioni di motori diversi. Le posizioni concluse
mantengono il risultato deterministico e non richiedono ricalcolo.

"Ruota scacchiera" e disponibile nella revisione delle partite e nei pannelli
Analisi del motore di aperture e finali, oltre che nell'analisi dei puzzle.
Cambia il punto di vista senza cambiare colore da allenare o posizione.

Il motore usa un controller UCI condiviso: attende l'inizializzazione,
interrompe la ricerca precedente prima di analizzare una nuova posizione e
associa ogni valutazione alla FEN corretta. Le valutazioni positive favoriscono
il Bianco. Il pannello Analisi del motore mostra stato, profondita e variante
principale. Nella tattica l'analisi si attiva dopo la conclusione del puzzle,
anche sulla posizione del proprio errore.

La promozione richiede la scelta fra donna, torre, alfiere e cavallo.
I tentativi assistiti da suggerimenti o soluzione vengono distinti dai successi
autonomi e non modificano il rating.

I salvataggi di allenamento hanno una chiave univoca: ritentare una richiesta
non incrementa due volte i progressi. In caso di rete o server non disponibili,
gli eventi rimangono nel browser e vengono ritentati alla successiva pagina
di allenamento, al ritorno della connessione o con il pulsante Riprova.
Non cancellare i dati del browser mentre sono presenti salvataggi in attesa.
Anche il risultato di un puzzle puo essere ritentato senza creare duplicati;
il passaggio al successivo attende la conferma del server.

## Materiale di studio

### Prima di muovere

La voce **Prima di muovere** nel menu apre `/analisi-domande/`, ampliando la
pagina esistente senza cambiare indirizzo. Contiene sei controlli rapidi
spuntabili e 37 domande con spiegazioni su minacce avversarie, sicurezza,
candidate, calcolo, scambi, apertura, finale e gestione del tempo. Ricerca e
filtri permettono di consultare soltanto la situazione pertinente.

Le spunte sono una routine temporanea: **Nuova posizione**, ricaricamento e
ritorno alla pagina le azzerano, senza modificare rating o progressi. Non
certificano la correttezza della mossa. I testi sono promemoria didattici
originali e non sono attribuiti a un campione; la pagina evita tempi fissi per
mossa e chiarisce che uno scacco non e automaticamente una buona scelta.

### Raccolta di matti

La voce **Matti** nella sidebar apre `/matti/`, separata dai finali. Contiene
38 argomenti: tutti i 19 schemi del catalogo Lichess (corridoio, affogato,
arabo, Anastasia, uncino, Boden, due alfieri, coda di colomba, coda di rondine,
spalline, balestra, due torri sulla settima, angolo, scatola, Pillsbury,
Morphy, Opera, triangolo e Vukovic), sei schemi aggiuntivi (Blackburne,
Damiano, Lolli, Anderssen, Greco e Reti), cinque tecniche elementari, tre matti
classici in apertura (Imbecille, Barbiere e Legal) e cinque percorsi per
lunghezza, da matto in una a matto in cinque o piu mosse.

Sono disponibili 119 esempi interattivi verificati: piano, segnali da riconoscere,
errore tipico, variante navigabile, rotazione e prova del matto conclusivo.
Quest'ultima accetta ogni mossa che dia matto e non cambia il rating.
Giocare il matto nella prova finale registra l'esempio come completato nel
database, anche dopo aver consultato la soluzione. Aprire o scorrere una
dimostrazione non registra un completamento. Ogni esempio conta una sola volta;
la sua identita dipende da FEN e variante, cosi cambiare ordine o note non
trasferisce il progresso a un'altra posizione. I completamenti precedenti a
questa funzione non erano registrati e non vengono ricostruiti.
Il salvataggio e verificato dal server, protetto da CSRF e ripetibile senza
duplicati. In caso di errore il tentativo resta in attesa nel browser e puo
essere ritentato, anche riaprendo lo stesso esempio. Il contatore si aggiorna
solo dopo la conferma del server.
Le tecniche elementari hanno quattro disposizioni per esercitare il riconoscimento
della rete finale; non simulano una partita libera da qualunque posizione.
Le sequenze in apertura illustrano errori del difensore, non un matto forzato
contro ogni risposta.
Ogni schema Lichess e ogni percorso di calcolo hanno tre esempi da partite
diverse, ordinati dalla variante piu breve alla piu lunga. Il collegamento alla
fonte segue l'esempio scelto. I sei schemi aggiuntivi hanno quattro disposizioni
didattiche ciascuno, anche con il Nero: non vengono inventati tag Lichess o rating.
La ricerca include i sinonimi: Cozio rimanda alla coda di colomba, senza creare
un argomento duplicato; sono riconosciuti anche gueridon, epaulette e uncino.

La raccolta mostra i progressi complessivi e per tema: puzzle provati, risolti
senza aiuti, ripassi dovuti e tempo medio delle ultime soluzioni senza aiuti.
Conta l'ultimo tentativo di ogni puzzle: ripetere una soluzione non gonfia il
conteggio; un errore successivo, un suggerimento o la soluzione mostrata lo
tolgono dai risolti fino a un nuovo tentativo corretto senza aiuti. La percentuale
indica la quota di puzzle disponibili risolti, non una stima Elo o di padronanza.
Tutte le card mostrano una barra: **Puzzle risolti senza aiuti** per i temi con
puzzle disponibili, **Esempi guidati completati** per gli altri. I temi con
puzzle mostrano anche il conteggio degli esempi guidati completati. Ogni lezione
ha la propria barra degli esempi e una spunta sui selettori gia conclusi.

`repertoire/data/mates-puzzles.json` include 367 puzzle selezionati dal database
Lichess CC0, con almeno 16 esempi per ciascuno dei 19 schemi e dei cinque percorsi
di calcolo. Ogni FEN, mossa iniziale e variante e legale e termina in matto.
Per installarli o ripristinarli eseguire:

```powershell
.\.venv\Scripts\python.exe manage.py seed_mates
```

Il comando e ripetibile e conserva rating, tentativi e ripassi dei puzzle gia
presenti. L'allenamento usa `/tattica/allena/?raccolta=matti`: scelta del tema,
misto, punti deboli, ripasso e quiz restano nella raccolta di matti. I progressi
sono condivisi con gli stessi puzzle gia presenti in Tattica.
Fonti e condizioni di selezione sono in `repertoire/data/MATES-SOURCES.txt`.

Il pacchetto tattico iniziale comprende 341 puzzle reali su 33 temi, con almeno 12 puzzle
per tema; sono inclusi promozione e sottopromozione. I temi si sovrappongono:
un puzzle puo allenarne piu di uno. Il tema Deviazione e sovraccarico segue la
classificazione Lichess, con una spiegazione che distingue i due meccanismi.

I puzzle importati provengono dal [dataset ufficiale Lichess, CC0](https://database.lichess.org/#puzzles).
La selezione usata e il rapporto dei conteggi sono conservati in
`.local/backups/puzzle-enrichment-20261129/`. Ogni FEN e soluzione importata
e stata verificata con python-chess; ogni puzzle mantiene il suo identificativo
Lichess. Questi dati locali non vengono ricreati automaticamente su una nuova
installazione: trasferirli con un backup o con l'importatore CSV.

Sono state corrette le posizioni non valide e riviste le spiegazioni di
opposizione, case chiave, pedone di torre e stallo. Lucena comprende entrambi
i re ed entrambe le torri, con una variante allenabile del ponte. Posizione
e intera dimostrazione sono state verificate con le
[tablebase Syzygy di Lichess](https://github.com/lichess-org/lila-tablebase).
Le posizioni teoriche sono consultabili nei capitoli con diagramma, tratto e
spiegazione da aprire dopo aver cercato il piano. Le note delle linee sono
visibili anche nel dettaglio e nell'allenamento dei finali.

### Banca dati dei finali

La pagina `/finali/` include ricerca per tecnica, diagrammi dei capitoli,
conteggio delle sole linee principali allenabili e collegamenti agli esercizi
pratici. Il pacchetto aggiunge 32 lezioni tecniche, ciascuna anche a colori
invertiti (64 linee), e 32 posizioni da riconoscere: re e pedone, corse dei
passati, Lucena, Philidor, torre contro pedone, alfieri, cavalli, alfiere contro
cavallo, donne e risorse di patta, comprese Reti e Saavedra. I capitoli esistenti
Re e Pedone e Finali di torre vengono ampliati; gli altri dati sono conservati.

`repertoire/data/endgames-lessons.json` conserva per ogni mossa la risposta
Syzygy (FEN, categoria, DTZ e risultato dopo la mossa). La categoria relativa
al tratto viene normalizzata rispetto al colore: tutte le mosse mantengono lo
stesso esito di vittoria/patta. Le linee sono dimostrazioni, anche parziali, e
possono avere piu continuazioni corrette. Il trainer allena la variante salvata;
la segnalazione di una mossa diversa non equivale a una valutazione negativa.

`repertoire/data/endgames-puzzles.json` aggiunge 240 finali pratici da partite
Lichess CC0, 40 per ciascuna categoria di pedoni, torri, alfieri, cavalli,
donne, donna e torre. Ogni FEN e variante e legale; i puzzle di matto sono esclusi.
Le loro soluzioni sono esercizi tattici nella fase finale, non una verifica
tablebase dell'intera partita. Il totale nell'interfaccia comprende anche i
finali compatibili gia presenti nel database personale.

```powershell
.\.venv\Scripts\python.exe manage.py seed_endgames
```

Il comando e ripetibile, convalidato prima della scrittura e atomico: conserva
note, numeri di linea, completamenti, rating e ripassi gia esistenti. Non esegue
lo script distruttivo `seed_re_e_pedone.py`. Le nuove linee entrano nel normale
ripasso; gli esercizi pratici usano `?raccolta=finali`, con misto, categorie,
punti deboli e ripasso separati dai matti. Fonti e limiti della verifica sono in
`repertoire/data/ENDGAMES-SOURCES.txt`.

`seed_re_e_pedone.py` e uno script facoltativo di sostituzione del capitolo,
non una migrazione: cancella il contenuto esistente del capitolo e i progressi
associati. Non va eseguito durante un aggiornamento ordinario.
