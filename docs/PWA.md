# ChessTrainer: browser e PWA online

La stessa applicazione funziona dal browser oppure installata come PWA. Dati e operazioni restano sul server, che deve essere acceso e raggiungibile. Non sono previste modifiche offline o sincronizzazione differita.

## Installazione dal telefono

Usare l'indirizzo HTTPS definitivo dell'app con un certificato riconosciuto dal telefono. In Chrome/Android usare il comando di installazione del browser; in Safari/iPhone usare Condividi e Aggiungi alla schermata Home. Il browser determina la disponibilita e la forma del comando.

Il sito resta utilizzabile normalmente anche senza installarlo. In caso di collegamento assente durante l'apertura di una pagina, la PWA mostra un messaggio con Riprova.

## Configurazione

Manifest: `/manifest.webmanifest`. Worker: `/service-worker.js`, scope `/`. Il pacchetto comprende icone PNG 192/512, maskable 512 e Apple 180. La configurazione presuppone che l'app sia pubblicata alla radice della propria origine, con hostname o porta dedicati.

HTTP su localhost e utile per lo sviluppo sullo stesso computer; per installare dal telefono tramite l'indirizzo del mini PC occorre HTTPS. I link della suite devono essere aggiornati agli indirizzi definitivi durante il deployment. Autenticazione e accesso remoto restano configurazioni del server.

Il worker richiede le pagine al server, non salva dati applicativi in una cache offline e non ricarica forzatamente le pagine aperte. Le API e le scritture mantengono il comportamento normale. L'attivazione PWA non modifica i database.

Gli asset comuni provengono dal kit di Apollo e sono copiati localmente in ogni repository: l'app installata non dipende dal processo Apollo. Prima di pubblicare aggiornamenti ricompilare gli asset .NET oppure riavviare Django e distribuire gli statici con collectstatic.
