"""Original teaching prompts for a repeatable, optional pre-move routine."""

QUICK_CHECKS = [
    ('changed', 'Che cosa minaccia l’ultima mossa?', 'Guarda cosa è cambiato: scacchi, catture, attacchi e linee appena aperte.'),
    ('safety', 'Il mio re e i miei pezzi sono al sicuro?', 'Se sei sotto scacco, cerca prima le risposte legali. Poi controlla i pezzi indifesi.'),
    ('candidates', 'Ho confrontato le candidate sensate?', 'Considera scacchi, catture e minacce, ma anche una mossa tranquilla utile.'),
    ('reply', 'Qual è la risposta più forte dell’avversario?', 'Non calcolare soltanto la risposta che speri di vedere: cerca di confutare la tua idea.'),
    ('lastcheck', 'Dopo la mia mossa lascio qualcosa in presa?', 'Visualizza la posizione risultante e ricontrolla scacchi, catture e attacchi doppi avversari.'),
    ('clock', 'Sto usando bene il tempo?', 'Approfondisci le decisioni difficili; con poco tempo mantieni soprattutto il controllo di sicurezza.'),
]

QUESTION_GROUPS = [
    {
        'key':'opponent','title':'Capire l’avversario','intro':'Prima di cercare il tuo piano, rileggi la sua ultima mossa.',
        'questions':[
            ('Sono sotto scacco?', 'Se sì, considera solo le mosse che eliminano lo scacco. Nello scacco doppio deve muovere il re.'),
            ('Che cosa è cambiato con l’ultima mossa?', 'Quale casa è stata lasciata, quale linea si è aperta e quale pezzo ha perso un difensore?'),
            ('Se non facessi nulla di utile, cosa giocherebbe?', 'Individua la minaccia concreta: matto, cattura, promozione o ingresso di un pezzo. Poi verifica se è davvero forzante.'),
            ('Quali scacchi, catture e minacce ha a disposizione?', 'Fai la ricerca anche dal suo punto di vista. Una mossa tranquilla può nascondere una minaccia forte.'),
            ('Posso rispondere alla minaccia con qualcosa di più forte?', 'Confronta difesa, cambio e controgioco. Non ignorare una minaccia reale senza aver calcolato il seguito.'),
        ],
    },
    {
        'key':'safety','title':'Sicurezza e tattica','intro':'Il conteggio del materiale non basta: controlla chi attacca e chi difende.',
        'questions':[
            ('Quali pezzi sono indifesi o difesi una sola volta?', 'Cerca i bersagli di entrambi i colori. Un pezzo apparentemente protetto può dipendere da un difensore inchiodato o sovraccarico.'),
            ('Il pezzo che sto muovendo difende qualcosa?', 'Controlla quale pedone, pezzo o casa di matto rimane scoperta quando abbandona la casa attuale.'),
            ('Può arrivare una forchetta o un attacco doppio?', 'Guarda soprattutto gli scacchi di cavallo, gli attacchi di donna e le spinte di pedone che attaccano due bersagli.'),
            ('C’è un’inchiodatura, un’infilata o un attacco di scoperta?', 'Visualizza i pezzi allineati: muovere o cambiare il pezzo davanti può esporre quello dietro.'),
            ('Un difensore sta facendo troppi lavori?', 'Se deve proteggere due bersagli, cerca una deviazione o un cambio che gli impedisca di mantenerli entrambi.'),
            ('Esiste un sacrificio concreto?', 'Calcola le risposte migliori, comprese le possibilità di rifiutarlo. Attività e minacce devono compensare davvero il materiale ceduto.'),
        ],
    },
    {
        'key':'candidates','title':'Scegliere le candidate','intro':'Costruisci alternative con un motivo, senza esaminare ogni mossa allo stesso modo.',
        'questions':[
            ('Quali scacchi meritano di essere calcolati?', 'Uno scacco è una candidata, non una scelta automatica. Scarta quelli che migliorano il re avversario o perdono materiale senza compenso.'),
            ('Quali catture cambiano davvero la posizione?', 'Guarda prima di tutto cosa può essere ripreso, con quale pezzo e con quali conseguenze sulla struttura.'),
            ('Posso creare una minaccia utile?', 'Una minaccia è forte se migliora anche la posizione o obbliga a una concessione; attaccare un pezzo senza seguito può perdere un tempo.'),
            ('Qual è il mio pezzo peggiore e come lo attivo?', 'Cerca una casa migliore, una colonna aperta o una diagonale utile, rispettando le minacce avversarie.'),
            ('Serve una mossa di pedone o una mossa di attesa?', 'Prima di una spinta irreversibile, valuta le case indebolite. A volte migliorare il re o mantenere la tensione è più utile.'),
        ],
    },
    {
        'key':'calculation','title':'Calcolare e controllare','intro':'Metti alla prova la tua idea come se dovessi difendere la posizione avversaria.',
        'questions':[
            ('Qual è la sua risposta migliore, non quella più comoda per me?', 'Cerca scacchi intermedi, catture con tempo, difese inattese e possibilità di cambiare l’ordine delle mosse.'),
            ('Ho aggiornato mentalmente la scacchiera dopo ogni mossa?', 'Rimuovi i pezzi catturati, libera le case di partenza e ricontrolla linee, inchiodature e nuove case controllate.'),
            ('Sto interrompendo il calcolo troppo presto?', 'Non fermarti nel mezzo di scacchi e ricatture. Arriva a una posizione abbastanza stabile da poterne valutare le conseguenze.'),
            ('Come valuto la posizione alla fine della variante?', 'Confronta materiale, sicurezza dei re, attività, pedoni passati e tempi. Un guadagno materiale non cancella una minaccia di matto.'),
            ('La casa di arrivo è sicura nella posizione risultante?', 'Ricontrolla catture e scacchi avversari dopo la mossa immaginata: il pezzo può aver aperto una linea o abbandonato una difesa.'),
        ],
    },
    {
        'key':'exchanges','title':'Scambi e piano','intro':'Uno scambio va valutato anche per la posizione che lascia.',
        'questions':[
            ('Chi beneficia dello scambio?', 'Quale pezzo attivo scompare, quale pezzo passivo si libera e chi migliora la struttura pedonale?'),
            ('Dopo le ricatture, che finale rimane?', 'Confronta attività dei re, pedoni passati e pezzi rimasti. Avere un pedone in più non garantisce un finale vinto.'),
            ('Devo cambiare i pezzi o mantenere la tensione?', 'Quando sei in vantaggio, semplifica solo se l’esito resta favorevole. Quando difendi, valuta quale cambio elimina la minaccia.'),
            ('Quale miglioramento concreto cerco nelle prossime mosse?', 'Formula un obiettivo breve: attivare un pezzo, occupare una colonna, attaccare una debolezza o creare un passato.'),
        ],
    },
    {
        'key':'opening','title':'In apertura','intro':'Sviluppo e sicurezza del re, controllando sempre le esigenze della posizione.',
        'questions':[
            ('Sto sviluppando i pezzi e mettendo al sicuro il re?', 'Valuta il centro e la possibilità di arroccare. Le esigenze tattiche concrete vengono prima dei principi generali.'),
            ('Sto muovendo più volte lo stesso pezzo senza un motivo?', 'Chiediti se il tempo guadagna qualcosa o se lascia altri pezzi inattivi.'),
            ('Conosco il piano o sto ricordando soltanto una sequenza?', 'Se l’avversario devia, rivaluta minacce e sviluppo. Una mossa del repertorio può non avere più lo stesso senso.'),
        ],
    },
    {
        'key':'endgame','title':'Nel finale','intro':'Il tratto e i tempi possono cambiare l’esito anche con pochissimo materiale.',
        'questions':[
            ('Posso attivare il re senza esporlo?', 'Cerca case d’ingresso e percorsi utili; con donne e torri ancora presenti, controlla prima gli scacchi.'),
            ('Quali pedoni sono passati e chi arriva per primo?', 'Conta spinte, tempi di cattura e sostegno del re. Non usare la regola del quadrato ignorando gli altri pezzi.'),
            ('Contano opposizione, case chiave o un tempo di riserva?', 'Confronta la stessa posizione con il tratto invertito. Una spinta di pedone può essere un tempo prezioso oppure rovinarlo.'),
            ('Il cambio di torri o pezzi conserva vittoria o patta?', 'Valuta la posizione dopo l’ultima ricattura: attività del re, colore dell’alfiere e pedoni di torre possono essere decisivi.'),
            ('Promuovere a donna è davvero la scelta giusta?', 'Controlla stallo, scacchi e possibili sottopromozioni. In difesa cerca anche sacrifici che eliminino tutti i pedoni.'),
        ],
    },
    {
        'key':'clock','title':'Tempo ed emozioni','intro':'Usa una routine breve e approfondisci le decisioni che lo richiedono.',
        'questions':[
            ('È una decisione critica o una scelta semplice?', 'Dedica più attenzione a sacrifici, cambi irreversibili e mosse che cambiano la sicurezza del re; evita di rifare lo stesso calcolo senza informazioni nuove.'),
            ('Sto reagendo per fretta, paura o rabbia?', 'Dopo una sorpresa, rileggi la posizione prima di cercare rivincite immediate. La tua mossa deve rispondere alla scacchiera.'),
            ('Quanto tempo posso usare senza compromettere il seguito?', 'Considera tempo rimasto, incremento e difficoltà. Non fissare lo stesso numero di secondi per tutte le mosse.'),
            ('Con poco tempo, ho almeno controllato scacchi e pezzi in presa?', 'Riduci il numero delle candidate e la profondità, mantenendo il controllo finale sulla mossa scelta.'),
        ],
    },
]
