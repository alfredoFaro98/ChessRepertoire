# Changelog

## 1.7.1

- Primo accesso: chi è di primo livello collega il vecchio amministratore con un clic, senza la vecchia password.

## 1.7.0

- Si entra con l'account di Apollo: un solo accesso, e solo per chi è abilitato a ChessTrainer. Password e utenti si gestiscono in Apollo; uscendo da Apollo si esce anche da ChessTrainer.
- Chi aveva già un utente in ChessTrainer lo collega al primo accesso, scrivendo un'ultima volta la vecchia password: progressi, rating, partite e tip restano suoi.
- Schema del database: migrazione 0032, applicata da `start-chess.ps1`. Aggiunge solo una colonna facoltativa.

## 1.6.0

- Login con nome utente e password. Il primo account è l'amministratore e prende progressi, rating, partite, preferiti e tip già salvati; gli altri li aggiunge lui da Utenti.
- Ognuno ha i propri ripassi, errori, puzzle affrontati, rating, sessioni, corsi, percorso, preferiti, partite e tip. Aperture, finali, matti, puzzle e segnalazioni dei puzzle sono comuni.
- Solo un amministratore può importare linee nel repertorio o ampliare il catalogo dei puzzle.
- Schema del database: migrazione 0031. `start-chess.ps1` la applica da solo all'avvio.

## 1.5.1

- Corsi: le card dei motivi sono tutte della stessa altezza, con i pulsanti allineati. I titoli apribili non hanno più il riquadro attorno.

## 1.5.0

- Corsi: nuova sezione, con il Metodo Woodpecker come primo corso. Una serie fissa di 50, 100, 250 o 500 puzzle dal tuo archivio, ripetuta fino a sette cicli da 28 giorni a 1.
- Riscaldamento sui motivi tattici, esercizi da rivedere e confronto fra i cicli.
- Nessuna modifica allo schema del database.

## 1.4.0

- Colore del tema chiaro a scelta nelle Impostazioni: Bosco, Ardesia, Sabbia o Prugna. Vale solo per questa app; il tema scuro non cambia.
- Scegliere una tinta riporta lo sfondo su Originale, così la tinta si vede intera.
- Pagina di errore con lo stile dell'app per 403, 404, 500, 503 e gli altri casi, con le indicazioni su cosa fare.

## 1.3.0

- Percorso dei puzzle: 30 livelli da 12 caselle, dal Pedone al Re, con stelle, caselle del cavallo e traguardo. Si apre dalla pagina Puzzle.
- Nessuna modifica allo schema del database.

## 1.2.1

- L'indirizzo è `http://localhost:5076`, come le altre app di Apollo. Chi apre `127.0.0.1` viene spostato e le preferenze salvate nel browser passano al nuovo indirizzo.

## 1.2.0

- Nuovo menu principale: ripresa dell'ultimo ripasso, obiettivo del giorno, giorni di fila e dati reali nelle card.
- Personalizza: ordine delle card per sezione e obiettivo giornaliero.
- Leggibile il nome "Trainer" nella sidebar del tema chiaro.
- Nessuna modifica allo schema del database.

## 1.1.0

- Tema e sidebar condivisi; blocco Impostazioni/Apollo/versione/tema compatibile con menu ridotto.
- Versione allineata al tag Git e istruzioni dello schema del database nel repository.
