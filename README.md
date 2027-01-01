# ChessTrainer su Windows

Applicazione Django locale disponibile su http://localhost:5076. Il server ascolta su `127.0.0.1:5076`; aprendo quell’indirizzo nel browser, `localhost.js` porta a `localhost` insieme alle preferenze salvate.

## Anti Caro-Kann per il Bianco

La raccolta **Anti Caro Kann** propone la Fantasy con `1.e4 c6 2.d4 d5 3.f3`:
217 linee, comprendenti 58 basi progressive e 159 continuazioni. Il percorso
raggruppa le sequenze comuni, presenta le basi prima dei seguiti e mantiene lo
stesso ordine nello studio e nel pulsante **Prossima linea**. Le difese del Nero
comprendono la Fantasy accettata, `...e6`, `...Qb6`, `...g6`, `...e5` e `...Nf6`.
Le note in italiano includono indizi prima delle mosse e spiegazioni dopo.

Il contenuto versionato è in `repertoire/data/anti-caro-fantasy.json`, con fonti
per ciascuna linea, e nel PGN portabile `repertoire/data/anti-caro-fantasy.pgn`.
Le sequenze sono state selezionate da studi pubblici Lichess; i commenti italiani
sono originali. La validazione richiede mosse legali e una sola risposta del
Bianco per ogni stessa posizione, includendo trasposizioni, diritti di arrocco
ed en passant legale. Stockfish 19 ha controllato 712 scelte del Bianco a nodi
limitati; i controlli al motore non costituiscono una prova teorica completa.

Per installare o ripetere l'importazione:

```powershell
.\.venv\Scripts\python.exe manage.py seed_anti_caro --dry-run
.\.venv\Scripts\python.exe manage.py seed_anti_caro
```

L'importazione conserva numeri, contenuti personali e progressi; ripeterla non
aggiunge duplicati. Il vecchio segnaposto senza note viene arricchito con titolo
e spiegazione. Se una linea esistente richiede una risposta del Bianco diversa
nella stessa posizione, l'importazione si interrompe senza modificare i dati.

## Aspetto

Le pagine di studio delle linee usano posizioni FEN validate con python-chess,
compresi arrocco, en passant, promozione e disambiguazione. La scacchiera segue
il colore dell'apertura; frecce della tastiera, Home/Fine, mosse cliccabili e
cursore permettono di rivedere la sequenza. La riproduzione automatica si ferma
alla fine, salvo attivare **Ripeti**; la navigazione manuale la interrompe.
I commenti compaiono sotto la scacchiera, come nell'allenamento. Durante
l'allenamento l'avversario risponde automaticamente anche alle mosse annotate:
la spiegazione resta leggibile insieme all'eventuale indizio sulla nuova posizione.

La voce **Impostazioni** in fondo alla sidebar apre un modale condiviso da
tutte le pagine. Le sezioni Scacchiere, Pezzi, Sfondo e Preimpostati offrono sei
scacchiere (incluse texture legno e ghiaccio), quattro set di pezzi, tema chiaro o
scuro, quattro colori del tema chiaro (Bosco, Ardesia, Sabbia, Prugna), quattro
sfondi e quattro abbinamenti pronti. Le selezioni aggiornano
soltanto l'anteprima fino a **Salva**; chiudere annulla le modifiche. Ripristina
predefiniti prepara i valori iniziali nell'anteprima, da confermare con Salva.

Le preferenze sono conservate nel browser e sincronizzate tra le schede dello
stesso browser. La precedente preferenza `darkMode` viene riconosciuta. Colori,
texture e pezzi si applicano a scacchiere interattive e miniature SVG senza
modificare posizioni, orientamento, evidenziazioni o progressi. Non occorre
scaricare risorse esterne durante l'uso: pezzi e texture sono serviti dal PC.
Le fonti e le licenze dei set aggiunti sono in
`repertoire/static/repertoire/pieces/{merida,chessnut}/ATTRIBUTION.md` e
`LICENSE.txt`, con manifest delle fonti fissate e hash in `pieces/SOURCES.json`.
Il set **Endgame Heroes** di Chess.com è selezionabile in **Impostazioni → Pezzi**:
include tutti i dodici pezzi PNG originali trasparenti a 300×300 pixel, serviti
localmente anche nelle anteprime. Fonte, titolarità e hash sono documentati in
`pieces/endgame-heroes/ATTRIBUTION.md` e `SOURCES.json`.

Nell'allenamento delle aperture il flag **Controllo delle case** sovrappone un
conteggio e una sfumatura blu alle case controllate dal colore del repertorio.
Include attacchi, difese e pedoni; le linee di alfiere, torre e donna si fermano
al primo pezzo. Un asterisco segnala contributi di pezzi inchiodati al re, che
contano nel controllo geometrico ma possono avere mosse illegali. Il numero
non valuta la sicurezza di una cattura. Passando su una casa, o scegliendola
dal selettore **Casa…** anche con tastiera o telefono, vengono evidenziati i
pezzi che la controllano. Il flag viene ricordato nel browser; la mappa segue
anche ripresa della sessione, revisione delle mosse e rotazione, senza
modificare scacchiera, progressi o dimensioni del pannello dei commenti.
Lo stesso flag è disponibile in **Analisi**, per partite PGN e posizioni FEN:
parte dal colore del giocatore (Bianco se non specificato) e permette di
scegliere il colore della mappa. Segue la posizione selezionata e mantiene
separati contatori, simboli di qualità delle mosse e frecce del motore.

La pagina iniziale `/` è il **Menu principale**. In alto propone un solo passo:
riprendere l'ultima apertura o l'ultimo finale allenato che ha ancora ripassi,
partendo dalla linea scaduta da più tempo; senza ripassi suggerisce i puzzle da
rivedere e, a database vuoto, l'importazione. Accanto ci sono i puzzle diversi
risolti oggi rispetto all'obiettivo, i giorni di fila e la settimana: conta un
giorno con almeno un puzzle, una linea, un finale o un esempio di matto.
Sotto, le card di **Allenamento** e **Partite e strumenti** mostrano dati reali
calcolati in `repertoire/home.py`, senza scorrere l'intero catalogo dei puzzle.
**Personalizza** permette di trascinare le card nella loro sezione (o Alt +
frecce) e di cambiare l'obiettivo, da 5 a 200, predefinito 20. Ordine e obiettivo
restano in questo browser. **Consigli** apre la finestra "Prima di muovere".
Le illustrazioni SVG sono decorative e gli effetti vengono disattivati se il
sistema richiede movimento ridotto.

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

## Accesso e utenti

Si entra con l'account di Apollo, che deve essere acceso. Apollo decide chi è abilitato a ChessTrainer e gestisce
password e utenti; qui il modello `Account` conserva solo la riga a cui appartengono i progressi, collegata con
`apollo_id`. Al primo accesso chi aveva già un utente lo collega con la vecchia password. Se non c'è ancora nessun
utente, il primo a entrare deve essere di primo livello e riceve tutti i dati già presenti. Se l'abilitazione viene
tolta, l'accesso si chiude entro mezzo minuto e i dati restano. Senza accesso rispondono solo `/health`, i file statici
e quelli della PWA. `/admin/` è riservato al primo livello e chiede in più l'accesso di Django.

Variabili facoltative: `APOLLO_URL` (`http://localhost:5050`), `APOLLO_INTERNAL_URL` se l'app raggiunge Apollo a un altro
indirizzo, `APOLLO_KEY_FILE` per la chiave, che di norma Apollo crea in `%LOCALAPPDATA%\Apollo\accessi`.

Il catalogo è comune: aperture, linee, finali, matti, puzzle e segnalazioni dei puzzle. È di ognuno tutto il resto.
Le regole sono in `repertoire/personal.py`:

- i modelli `Owned` (tentativi, sessioni, errori, partite, tip...) hanno un proprietario e `objects` restituisce solo
  le righe di chi sta usando l'app; per leggerle tutte serve `everyone`;
- i progressi su linee, finali, puzzle e aperture preferite stanno in tabelle a parte (`OpeningLineProgress`,
  `FinaleLineProgress`, `PuzzleProgress`, `OpeningFavorite`), ma nel codice si usano come campi dell'oggetto;
- le vecchie colonne dei progressi (`old_*` nei modelli) restano nel database e non si usano più.

I comandi di `manage.py` girano senza utente e lavorano solo sul catalogo.

## Backup e ripristino

Backup e ripristino usano SQL Server e i suoi file `.bak`, tramite SSMS o gli
strumenti SQL Server. Prima di un ripristino fermare l'app; al termine verificare
il database e riavviare con `scripts/start-chess.ps1`.

La migrazione e stata completata. I vecchi database e lo strumento usato per
trasferirli sono archiviati in `.local/backups/sqlite-retired-20261129/`, con
un manifesto dei file e delle impronte SHA-256. Sono copie storiche separate
dall'applicazione e non sostituiscono un backup aggiornato di SQL Server.

## Avvio automatico

Apollo Suite richiama `scripts/start-chess.ps1` all'accesso a Windows tramite
l'attività pianificata **Apollo Suite - Avvio automatico**. Usa SQL Server;
non servono variabili impostate nella sessione di migrazione.
Non e un servizio Windows eseguito prima del login. Apollo mostra la scheda su
http://localhost:5050.

Prima di avviare il server lo script applica le eventuali migrazioni in sospeso. Se non riescono, l'app non parte, il
database resta com'era e il motivo è in `.local/migrate-stderr.log`.

Lo script attende che il database configurato risponda a `SELECT 1` prima di
avviare Django (fino a 180 secondi), perché all'accesso il servizio SQL Server
può essere avviato ma non ancora pronto ad accettare connessioni. Il comando
`python manage.py wait_for_database --timeout 180 --interval 3` effettua questo
controllo senza modificare dati o eseguire migrazioni. I tentativi usano timeout
brevi e non cambiano la configurazione delle normali connessioni dell'app.

L'avvio resta nascosto, impedisce avvii simultanei e riprova fino a tre volte
se il server termina durante la partenza. Viene considerato riuscito solo
dopo una risposta HTTP 200 da `/health`, che legge il database. Un server
già attivo viene riutilizzato. I log sono in `.local/startup.log`,
`.local/database-ready*.log`, `.local/stdout.log` e `.local/stderr.log`.
Per un controllo manuale o un riavvio dopo che l'app si è chiusa:

```powershell
.\scripts\start-chess.ps1
```

Non occorre aprire manualmente SQL Server né il terminale dopo ogni accesso.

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
Una FEN viene conservata con tutti i sei campi, inclusi arrocco, en passant e
contatori, ed esportata come PGN con intestazioni SetUp/FEN. Si analizza una sola
posizione, senza inventare uno storico. Le FEN non valide vengono rifiutate
prima di creare dati.

La funzionalità Esercizi personali è stata eliminata: pagina, contatori,
salvataggio dalle analisi e tentativi dedicati non sono più disponibili.
La migrazione `0029_remove_personal_exercises` rimuove i relativi modelli.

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
di conferma con il contenuto selezionato e il conteggio delle analisi
collegate. La conferma elimina definitivamente anche questi dati;
"Annulla" torna all'elenco. Filtri e pagina vengono mantenuti.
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

Il pulsante flottante verde **+**, disponibile anche durante revisione e
allenamenti, apre il modale **Prima di muovere**. Non ha più una pagina o una
voce nel menu: `/analisi-domande/` è stata rimossa. Il contenuto è una lista
semplice di sei controlli spuntabili; **Altre domande** raccoglie le 37 domande
originali in gruppi richiudibili, senza card interne.

Il modale si chiude con X, Escape o clic sullo sfondo, ripristinando il focus
sul pulsante. Le scorciatoie della scacchiera restano sospese mentre è aperto.
Le spunte rimangono alla riapertura sulla stessa pagina; **Azzera spunte** e
il ricaricamento le azzerano. Non modificano rating o progressi. Il contenuto
è condiviso tramite il tag `thinking_modal` della libreria `study_tools`;
stile e comportamento sono in `thinking-modal.css` e `thinking-modal.js`.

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
sono condivisi con gli stessi puzzle gia presenti in Puzzle.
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


## Giocatori PGN e cataloghi tattici

La revisione mostra nome, colore e rating PGN dei due giocatori sopra e sotto
la scacchiera. Le etichette seguono la rotazione e il giocatore al tratto viene
evidenziato. Il rating assente non viene inventato. I nomi sono semplici
etichette: la funzionalità Andamento e la pagina `/profilo/` sono state
eliminate, insieme ai profili e agli alias salvati. Il colore durante
l’importazione si può indicare direttamente oppure tramite nickname.

Da `/tattica/` è possibile salvare la configurazione della prossima sessione:
fonte, tema, intervallo di rating, difficoltà adattiva, tag dell'apertura,
numero di esercizi, tempo massimo, intervallo prima delle ripetizioni, pesi del
misto e aggiornamento facoltativo del rating. Nuovi, errori dell'ultimo
tentativo, ripassi dovuti, consolidamento, punti deboli e preferiti hanno
selezioni distinte. I pesi iniziali sono 70/20/10 e regolano la probabilità fra
categorie disponibili: non promettono quote esatte in ogni piccola sessione.
Il tempo massimo impedisce di caricare un altro esercizio; quello in corso
può essere completato.

L'identità della posizione è l'hash della FEN dopo la mossa iniziale avversaria,
con pezzi, turno, arrocco ed en passant legale, senza i contatori. Le sessioni
escludono anche duplicati con ID diversi. Solo nuovi esclude tutte le posizioni
già tentate; gli altri filtri non vengono allargati silenziosamente quando la
selezione termina. Configurazione e preferiti sono nel database; sessione in
corso e salvataggio in sospeso sono nella sessionStorage del browser, con token
firmato e invio ripetibile. Non svuotare i dati del browser con eventi pendenti.

`/tattica/storico/` conserva gli esiti, distingue aiuti e soluzione mostrata,
mostra tempi e consente di riaprire un esercizio. I rating interni di Lichess e
Chess.com sono calcolati separatamente e non sono i rating ufficiali degli
account. La modalità libera conserva lo storico senza aggiornare il rating.

`/tattica/importa/` legge il catalogo Chess.com di
https://github.com/IchNukeDichWeg/chess.com-puzzles (snapshot v2 del 16 settembre
2026). Sono supportati CSV, ZIP CSV e campioni JSON fino a 20 MB. Il CSV viene
letto progressivamente, il TCN viene convertito in UCI e ogni sequenza viene
validata. Il catalogo non fornisce temi tattici o tag di apertura; questi filtri
restano disponibili per i puzzle Lichess che li possiedono. Gli ID Chess.com
sono conservati come `cc:<id>`. Le importazioni aggiungono soltanto nuove
posizioni, a blocchi; in caso di interruzione, i blocchi già salvati restano e
si può riprendere senza duplicarli.

Il catalogo ZIP completo scaricato è in
`.local/catalogs/chesscom-puzzles-csv.zip`. La prima importazione ha aggiunto
12.000 posizioni ai precedenti 863 puzzle Lichess. Dalla pagina di importazione
si possono aggiungere altri gruppi, anche filtrando il rating, usando il pulsante
per il catalogo locale senza doverlo caricare di nuovo. Comando equivalente:

```powershell
.\.venv\Scripts\python.exe manage.py import_chesscom_puzzles --download --limit 12000
# --file permette di importare un CSV/ZIP CSV/JSON già disponibile.
# --min-rating, --max-rating e --min-attempts aggiungono filtri.
```

La migrazione `0024_profiles_puzzle_catalog` aggiunge profili, preferenze,
preferiti e indice delle posizioni, indicizzando anche i puzzle precedenti.
La successiva `0028_delete_playerprofile` rimuove il modello dei profili dopo
l'eliminazione della funzionalità Andamento; partite e storico Puzzle restano
indipendenti da questo modello.
Prima dell'aggiornamento è stato creato e verificato il backup SQL Server
`D:\Sqlserver\MSSQL17.MSSQLSERVER\MSSQL\Backup\ChessRepertoire-before-profiles-puzzles-20261207.bak`.


### Percorso dei puzzle

`/tattica/percorso/` dispone i puzzle su un tabellone: 30 livelli, cinque per ogni
pezzo dal Pedone al Re, da 12 caselle ciascuno. Un puzzle risolto senza aiuti fa
avanzare di una casella; errore, aiuto o soluzione lasciano fermi e propongono un
altro puzzle. Le caselle 3 e 8 (cavallo), risolte al primo colpo, saltano anche la
successiva. Tre stelle senza errori, due fino a due errori, altrimenti una.
Il livello 1 usa puzzle intorno a 500, ogni livello sale di 75. Sono aperti i
livelli fino al rating dell'ultimo tentativo valutato e quello dopo ogni livello
completato. I tentativi contano normalmente per rating, storico e ripasso.
Le regole sono in `repertoire/puzzle_path.py`: la posizione si ricava rileggendo i
tentativi delle sessioni con modalità `percorso`, senza tabelle aggiuntive.

### Corsi

`/corsi/` raccoglie i corsi; il primo è `/corsi/woodpecker/`. La serie si sceglie una
volta (50, 100, 250 o 500 puzzle mai affrontati, dal più facile al più difficile,
vicini al proprio rating) e si ripete nello stesso ordine per al massimo sette cicli:
28, 14, 7, 4, 2, 1 e 1 giorni. Ogni esercizio conta una volta per ciclo, giusto o
sbagliato. Il corso finisce quando una ripetizione sta in un giorno, o al settimo ciclo.

Le regole sono in `repertoire/courses.py`: un ciclo è una sessione con modalità `corso`
che contiene l'elenco dei puzzle, senza tabelle aggiuntive. I testi sono originali e i
puzzle vengono dall'archivio dell'app, non dal libro *The Woodpecker Method*. Per
aggiungere un altro corso si parte da `COURSES`.

### Catalogo completo e segnalazioni dei puzzle

L'importazione completa del 7 dicembre 2026 ha esaminato tutte le **952.898**
righe dello ZIP v2: **950.991** puzzle Chess.com disponibili, **1.907** posizioni
duplicate escluse, **0** soluzioni non valide, **0** record mancanti inattesi.
Con i precedenti **863** puzzle Lichess, il totale è **951.854**. Sono state
aggiunte **938.991** posizioni rispetto al primo caricamento. La riconciliazione
completa con il file sorgente è in `.local/full-catalog-audit.json`.

Il caricamento usa blocchi atomici e array ODBC con buffer limitati; conserva
ID e progressi già presenti e può essere ripreso. Le statistiche per tema
vengono aggregate nel database. La migrazione `0025` aggiunge gli indici per
fonte/rating, tentativi e ultima attività, per mantenere utilizzabile la raccolta
completa. L'audit dei dati legge gli oggetti progressivamente.

Durante l'allenamento, **⚑ Segnala errore nel puzzle** permette di salvare una
nota facoltativa fino a 1000 caratteri. Non registra un tentativo sbagliato e
non cambia il rating né i tentativi già registrati. Il puzzle segnalato può
essere saltato senza incrementare i completamenti e viene escluso da tutte
le selezioni automatiche, anche preferiti e ripasso. Resta apribile direttamente
per verificarlo. Il flag si può rimuovere dalla scacchiera o da
`/tattica/segnalazioni/`; la nota resta consultabile nella vista di tutte le
segnalazioni. Le annotazioni sono soltanto locali e non vengono inviate a
Chess.com o Lichess. La migrazione `0026` le conserva in una tabella separata
dai tentativi e dal catalogo.

Verifica: 143 test Django superati, più prova nel browser di segnalazione,
ricaricamento, salto senza penalità, elenco e rimozione del flag. I test nel
browser hanno usato un database separato. Tutte le righe del catalogo sono
state riconciliate con gli ID e le posizioni importate.


### Allenamento compatto, attività e sessioni persistenti

La pagina Puzzle si apre con un grafico a linee degli ultimi 30 giorni:
numero giornaliero di esercizi affrontati, corretti senza aiuti e da rivedere.
Il grafico usa i tentativi reali già salvati e non rappresenta il rating.
I giorni senza attività valgono zero. Il pulsante Play accanto al grafico
avvia un nuovo allenamento misto, con contatori inizialmente a zero.
La configurazione **La tua prossima sessione** è chiusa per default e si apre
con un clic; errori di validazione la riaprono per poterli correggere.

Il pannello della scacchiera riunisce i comandi in una sola scheda compatta,
con modalità, statistiche e azioni allineate. Mostra **Di fila** per i corretti
consecutivi senza errori o aiuti, oltre a esercizi affrontati, corretti,
da rivedere e serie migliore della sessione. **Termina** conclude la sessione;
lo storico è in `/tattica/sessioni/`, con dettaglio dei singoli esercizi.
Ogni avvio dal Play, dai selettori di modalità o dalla configurazione genera
una sessione distinta. Ricaricare la pagina riprende la stessa sessione.

La migrazione `0027` aggiunge TacticSession e il collegamento facoltativo sui
tentativi. I contatori vengono aggiornati dal server nella stessa transazione
del risultato e sono protetti dalle ricevute dei tentativi: ritentare un
salvataggio non aumenta due volte i conteggi o la serie. Un errore viene
contato al primo risultato registrato per quell'esercizio; correggere poi
la mossa nello stesso tentativo non lo trasforma in un successo autonomo.
Aiuti e soluzioni mostrate contano come esercizi da rivedere e interrompono
la serie. I flag dei problemi del catalogo non sono tentativi sbagliati.

Le sessioni non vengono ricostruite retroattivamente dai vecchi tentativi,
perché non era registrato dove iniziavano e finivano. Questi tentativi restano
nel loro storico e contribuiscono al grafico giornaliero. Le nuove sessioni
rimangono nel database anche dopo aver chiuso il browser; quelle lasciate
senza premere Termina sono indicate come non concluse.

La selezione delle case usa un unico flusso di eventi pointer per mouse e
schermi touch, evitando la doppia attivazione attraverso eventi sintetici.
Gli indicatori delle mosse legali vengono ripristinati anche dopo animazioni,
snapback e ridimensionamento. Provati nel browser un puzzle di tre risposte,
la persistenza dei contatori al ricaricamento, un nuovo avvio dal Play,
lo storico di sessioni separate e l'apertura/chiusura delle impostazioni.

## Repertori contro il Gambetto di Donna

`python manage.py seed_queens_gambit` aggiunge due gruppi per il Nero:

- **Gambetto di Donna Rifiutato**: 16 linee, sistema ortodosso, liberazione
  di Capablanca, cambio/Carlsbad, Bf4, sviluppo con e3, Catalana e trasposizioni.
- **Difesa Slava**: 16 linee, classica con ...dxc4 e ...Bf5, cambio, e3,
  Qb3, Ne5, Bled, Geller, fianchetto e diramazione ...a6 contro Nc3/e3.

Le prime sei linee di ciascun gruppo costituiscono il percorso iniziale;
le altre approfondiscono deviazioni e ordini di mosse. Le note originali
spiegano piani ed errori tipici e sono consultabili nella **Guida della linea**,
chiusa per default sia nel dettaglio sia nell'allenamento. Sono esempi di
risposte del Bianco, non varianti forzate né un repertorio completo contro
qualsiasi seconda mossa dopo 1.d4.

Il pacchetto è in `repertoire/data/queens-gambit-repertoires.json`, con fonti
e attribuzioni (nomenclatura ECO confrontata con lichess-org/chess-openings,
CC0). Tutte le mosse sono validate con python-chess; il controllo rileva anche
risposte del Nero discordanti dopo trasposizioni. Le risposte sono state
riesaminate con Stockfish 19 WASM. Non è una promessa di valutazione perfetta
o di copertura esaustiva delle alternative avversarie.

L'importazione è atomica e ripetibile: conserva descrizioni, note, mosse e
progressi già presenti; riconosce le linee per titolo oppure PGN e aggiunge
numeri dopo quelli esistenti. Se entrambi vengono modificati, la linea non
è più riconoscibile dal pacchetto e va gestita manualmente prima di importare
di nuovo. Collisioni ambigue o gruppi omonimi per il Bianco interrompono
l'importazione senza modifiche parziali. Le nuove linee sono orientate al Nero.
La lista mostra i titoli e segue inizialmente i numeri, come i pulsanti di
navigazione dell'allenamento; ordinare per mosse o completamenti mantiene
visibile il numero reale della linea.

Prima dell'importazione è stato verificato un backup SQL Server con CHECKSUM:
`D:\Sqlserver\MSSQL17.MSSQLSERVER\MSSQL\Backup\ChessRepertoire-before-queens-gambit-20261207.bak`.

## Percorso dell’Italiana

La raccolta che parte da `1. e4 e5 2. Nf3 Nc6 3. Bc4` ha un percorso dedicato:
Giuoco Piano con c3–d4, Due Cavalli con d4, Evans come alternativa aggressiva,
e risposte secondarie. Pianissimo e deviazioni prima dell’Italiana sono extra
richiudibili. Le raccolte Fried Liver e Rousseau già presenti sono collegate,
senza duplicarne le linee.

L’ordine segue l’albero delle mosse: basi brevi prima delle continuazioni,
rami con prefisso comune contigui. Anche precedente/prossima linea seguono il
percorso; quello principale termina prima degli extra. Gli ordinamenti per
numero, lunghezza e completamenti operano all’interno di ciascun gruppo.
I numeri salvati e i vecchi URL restano validi. PGN identici appaiono una volta;
i relativi progressi sono aggregati nella vista, conservando tutti i record.

Il pacchetto `repertoire/data/italian-repertoire.json` contiene 49 nuove linee
con titoli, piani e riferimenti: 11 Piano, 11 Due Cavalli, 14 Evans, 8 risposte
secondarie e soltanto 5 Pianissimo. Il riferimento per nomenclatura e posizioni
è il dataset ufficiale Lichess `chess-openings`, CC0, fissato al commit indicato
nel JSON. Le estensioni e le note didattiche sono distinte dalle sequenze della
fonte; legalità, duplicati e coerenza delle scelte principali sono verificati.

```powershell
.venv\Scripts\python.exe manage.py seed_italian --dry-run
.venv\Scripts\python.exe manage.py seed_italian
```

L’importazione è idempotente e aggiunge soltanto le linee mancanti, senza
riscrivere contenuti, numeri o progressi esistenti. `--root-id` consente di
selezionare esplicitamente una raccolta già presente.

## Percorso della Caro-Kann

La raccolta per il Nero che parte da `1.e4 c6` usa lo stesso ordinamento per
mosse comuni dell’Italiana: posizione iniziale, Avanzata con …c5, Nc3/Nd2 con
…Nf6, Cambio, Panov, Due Cavalli, Fantasy e 2.Bc4. L’Avanzata con …Bf5 resta
un’alternativa separata, inizialmente chiusa. Precedente/prossima linea seguono
il percorso e le basi precedono le loro continuazioni.

Le 122 linee già presenti sono conservate integralmente. Titoli generici e
segnaposto ricevono un nome leggibile nella vista; PGN, numeri, collegamenti,
note e progressi salvati rimangono invariati. La raccolta bianca Anti Caro Kann
mantiene il proprio percorso indipendente. Non serve un’importazione.

## Tips personali

Il modale della lampadina include una lista compatta di tips personali, con
aggiunta, modifica ed eliminazione. Anche i tips personali hanno una casella
da spuntare: partecipano al contatore e al comando «Azzera spunte», come i
controlli predefiniti. Le spunte restano durante la pagina, senza modificare
i testi salvati. Ogni tip può contenere fino a 1000 caratteri.
I testi sono salvati in SQL Server nel modello `ThinkingTip`, disponibili da
tutte le pagine e inclusi nei backup del database. Un salvataggio fallito lascia
la bozza nel campo per consentire di riprovare.

## Commenti delle aperture e repertorio Anti d4

L’importazione PGN conserva i commenti, i simboli di valutazione (`!`, `??`, ecc.)
e i titoli `ChapterName`. I commenti rimangono associati alla posizione dopo
la mossa che li precede. Nello studio, le mosse annotate sono contrassegnate
e i pulsanti «Commento precedente/successivo» permettono di raggiungerle.

In allenamento, dopo una propria mossa annotata la spiegazione resta leggibile
sulla posizione corretta. «Continua» permette di vedere la risposta automatica;
si può anche giocare direttamente la propria mossa successiva: il trainer
verifica la mossa nella posizione prevista, esegue la risposta in attesa e poi
la mossa corretta del giocatore. Una risposta fuori linea lascia la spiegazione
e la posizione in attesa. I commenti dell’avversario sono visibili quando tocca al giocatore;
quelli delle mosse future restano nascosti. I commenti finali restano leggibili
e il completamento viene salvato normalmente. Le linee senza annotazioni
mantengono il normale flusso di allenamento.

Durante l’allenamento di aperture e finali, i tasti **← / →** permettono di
rivedere le posizioni già giocate. La partita attiva, i contatori e i salvataggi
restano al punto raggiunto; mentre si rivede una posizione non si possono
giocare nuove mosse. Tornando all’ultima posizione, premendo **Fine** o
«Riprendi allenamento» si torna al gioco. I commenti seguono la posizione
visualizzata e un’eventuale spiegazione in pausa viene ripristinata al ritorno.

Il PGN fornito dall’utente è conservato in
`repertoire/data/rifiutato-repertorio-nero.pgn`: 41 capitoli, 64 commenti testuali
e 8 simboli di valutazione, destinati all’allenamento del Nero. Include i percorsi
alternativi Tartakower e Lasker. Per importarlo senza duplicare linee già presenti:

```powershell
.\.venv\Scripts\python.exe manage.py import_opening_repertoire repertoire/data/rifiutato-repertorio-nero.pgn --name "Anti d4 · Gambetto di Donna Rifiutato" --black
```

Il comando accetta `--dry-run` per validare il file senza modificare il database.

Il repertorio Alapin del Bianco è in `repertoire/data/alapin-repertorio-bianco.pgn`:
44 linee legali e 93 commenti, con indizi sulle risposte del Nero e spiegazioni
delle proprie mosse. Si aggiunge alla raccolta Alapin esistente senza sostituire
le linee precedenti o azzerarne i progressi:

```powershell
.\.venv\Scripts\python.exe manage.py import_opening_repertoire repertoire/data/alapin-repertorio-bianco.pgn --name "Alapin Sicilian"
```

Il repertorio Anti-Pirc 150 Attack del Bianco è in
`repertoire/data/anti-pirc-150-attack-bianco.pgn`: 39 linee legali e 72 commenti.
Per aggiungerlo alla raccolta Anti Pirc, conservando eventuali progressi:

```powershell
.\.venv\Scripts\python.exe manage.py import_opening_repertoire repertoire/data/anti-pirc-150-attack-bianco.pgn --name "Anti Pirc"
```

Contro **1.e3 (Van’t Kruijs)** il pacchetto
`repertoire/data/anti-e3-vant-kruijs-nero.pgn` propone 20 linee originali per il
Nero con **1...d5**, con indizi dopo le mosse del Bianco e spiegazioni dopo le
risposte del Nero. Copre i rientri nel Gambetto di Donna Rifiutato, Colle,
Stonewall, b3/g3, c4, Nc3, e4 ritardata, scacchi di alfiere e uscite di donna.
Le risposte sono coerenti anche nelle trasposizioni. Il repertorio non tratta
1.e3 come un errore decisivo: sviluppa i pezzi e contesta il centro.

Il nome e le risposte iniziali sono consultabili
nell’[esploratore Lichess](https://lichess.org/opening/Vant_Kruijs_Opening/e3).
Le linee didattiche del pacchetto sono state controllate per legalità e con
Stockfish 19; non costituiscono un albero esaustivo di tutte le risposte bianche.

```powershell
.\.venv\Scripts\python.exe manage.py import_opening_repertoire repertoire/data/anti-e3-vant-kruijs-nero.pgn --name "Anti 1.e3 · Van’t Kruijs" --black --description "Repertorio del Nero contro 1.e3: centro con d5, sviluppo e trasposizioni nel Rifiutato; 20 linee con indizi e spiegazioni."
```

Contro la **Philidor**, `repertoire/data/anti-philidor-bianco.pgn` propone
25 linee per il Bianco con 3.d4. Include la posizione fornita dall’utente dopo
`1.e4 e5 2.Nf3 d6 3.d4 exd4 4.Nxd4 Nf6 5.Nc3 Nbd7 6.Bg5 Ne5 7.Qd2 Be7`,
le strutture Hanham, i fianchetti, ...Bg4 e ...f5. Le risposte del Bianco sono
coerenti tra le linee anche dopo trasposizioni; indizi e spiegazioni restano
legati alla posizione corretta. Mosse e tattiche sono state controllate con
Stockfish 19. Il pacchetto contiene anche risposte a errori del Nero, senza
presentarle come continuazioni forzate contro ogni difesa.

Riferimento per la classificazione e le famiglie principali:
[Philidor Defence](https://en.wikipedia.org/wiki/Philidor_Defence).

```powershell
.\.venv\Scripts\python.exe manage.py import_opening_repertoire repertoire/data/anti-philidor-bianco.pgn --name "Anti Philidor · Bianco" --description "Repertorio del Bianco contro la Philidor con 3.d4: 25 linee con indizi e spiegazioni."
```

Il **Gambetto Scozzese** è in `repertoire/data/gambetto-scozzese-bianco.pgn`:
21 linee per il Bianco dall’ordine della foto
`1.e4 e5 2.Nf3 Nc6 3.Bc4 Nf6 4.d4 exd4 5.O-O`. Il pacchetto segue questo
ordine italiano, senza aggiungere una diversa scelta bianca alla terza mossa.
Copre ...Nxe4 con Re1 e la difesa ...d5, l’Attacco Max Lange contro ...Bc5,
gli spostamenti di donna e le altre difese alla quinta mossa. Gli indizi
precedono le scelte chiave; le spiegazioni seguono la propria mossa.

Legalità, coerenza delle risposte bianche e continuazioni sono state controllate
con Stockfish 19. Il gambetto offre attività e richiede calcolo: le linee non
promettono un vantaggio forzato contro ogni risposta del Nero.
Riferimenti: [Scotch Game, sezione Scotch Gambit](https://en.wikipedia.org/wiki/Scotch_Game#Scotch_Gambit),
[ordine con 5.O-O Nxe4](https://en.wikibooks.org/wiki/Chess_Opening_Theory/1._e4/1...e5/2._Nf3/2...Nc6/3._Bc4/3...Nf6/4._d4/4...exd4/5._O-O/5...Nxe4).

```powershell
.\.venv\Scripts\python.exe manage.py import_opening_repertoire repertoire/data/gambetto-scozzese-bianco.pgn --name "Gambetto Scozzese · Bianco" --description "Repertorio del Bianco con Bc4, d4 e O-O: gambetto accettato, Re1, Attacco Max Lange e altre difese; 21 linee con indizi e spiegazioni."
```

## Alternative del repertorio e prosecuzione dell’allenamento

Se una risposta diversa da quella attesa è prevista in un’altra linea della
stessa apertura o dello stesso capitolo di finali, il trainer la indica come
«alternativa del repertorio», citando numero e titolo della linea. Il confronto
usa la posizione completa, compresi turno, diritti di arrocco ed en passant
legalmente disponibile; riconosce le trasposizioni anche con ordini di mosse
diversi. Una mossa semplicemente legale viene descritta come «Fuori dalla linea».
La valutazione dell’allenamento resta riferita alla variante selezionata e il
pezzo ritorna alla posizione da cui si riprova la risposta attesa.

«Vai alla prossima» è disponibile anche prima di completare la linea. Alla fine
di una sezione del percorso, se restano altre sezioni, compare «Prossima sezione».
Il trainer distingue esplicitamente l’ultima linea della raccolta o del capitolo.

Nella lista delle linee di un’apertura, **Play** avvia l’allenamento,
**Riprendi** recupera posizione, colore allenato, commento in attesa, mosse
giocate e contatori; **Ripeti** riavvia una linea completata. Il pulsante **↻**
ricomincia la singola linea. In alto, **Riprendi** torna all’ultima linea in
corso, **Prossima linea** propone la prima ancora da completare e **Nuovo giro**
riparte dal percorso iniziale. Il conteggio del giro è distinto dai completamenti
storici nel database, che restano conservati.

Le riprese sono salvate automaticamente nel browser corrente (`localStorage`),
anche uscendo dalla pagina; cancellare i dati del browser elimina questi punti
di ripresa. Se il PGN cambia, il vecchio punto viene ignorato. Riprendere o
ricaricare una linea completata non genera un altro evento di completamento;
i tentativi in attesa di sincronizzazione restano nella coda di salvataggio.

## Versione e schema del database

La versione corrente è `1.6.0`, definita in `VERSION`; alla pubblicazione si crea il tag Git `v1.6.0`. Il numero mostrato nell'interfaccia proviene dalla stessa versione compilata (o da `VERSION` per ChessTrainer). Per una nuova release aggiornare `VERSION`, ricompilare e creare il tag corrispondente sul commit pubblicato.

Lo schema e la procedura di creazione del database sono documentati in [database/README.md](database/README.md).

## Browser e PWA online

La stessa app si usa dal browser oppure installata come PWA collegata al server. Manifest, icone e worker online sono inclusi; per il telefono occorre HTTPS sul server. Vedi [docs/PWA.md](docs/PWA.md) per installazione e deployment.
