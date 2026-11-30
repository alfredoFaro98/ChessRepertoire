# Chess Repertoire su Windows

Applicazione Django locale disponibile su http://127.0.0.1:5076.

## Aspetto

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
84 test Django, piu 29 test JavaScript del motore, della revisione e dei salvataggi.
Node serve solo a eseguire questi test; non e necessario per usare l'app.

`audit_study` verifica legalita delle FEN, sequenze di mosse e gerarchie delle
varianti, comprese partite importate, analisi e posizioni personali. Non modifica
i dati. Con `--json` restituisce anche un resoconto leggibile
da altri strumenti. Il controllo automatico della legalita non sostituisce la
revisione delle spiegazioni didattiche.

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
   La legenda e sotto la scacchiera. Il flag "Mostra mossa migliore", spento
   inizialmente, mostra la posizione prima della mossa selezionata, una freccia
   azzurra e la proposta esplicita del motore. Togliendo il flag si torna alla
   posizione dopo la mossa giocata. Nella posizione iniziale o in una FEN la
   proposta si riferisce alla posizione stessa. Freccia e simboli seguono la
   rotazione della scacchiera; senza analisi disponibile il flag e disabilitato.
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
esportazione PGN. Ogni partita o FEN ha un pulsante "Elimina": apre una pagina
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

La raccolta locale comprende 341 puzzle reali su 33 temi, con almeno 12 puzzle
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

`seed_re_e_pedone.py` e uno script facoltativo di sostituzione del capitolo,
non una migrazione: cancella il contenuto esistente del capitolo e i progressi
associati. Non va eseguito durante un aggiornamento ordinario.
