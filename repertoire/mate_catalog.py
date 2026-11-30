"""Original Italian teaching notes; pattern keys follow the Lichess taxonomy."""

PATTERNS = {
    'backRankMate': ('Matto del corridoio', 'Torre o donna danno scacco sull’ultima traversa. I pedoni del difensore impediscono al re di uscire.', ['Re chiuso dietro i propri pedoni', 'Ultima traversa accessibile a una torre o alla donna'], 'Crea una casa di fuga prima di perdere il controllo della traversa.', 'Base'),
    'smotheredMate': ('Matto affogato', 'Il cavallo dà matto a un re circondato dai propri pezzi. Il salto del cavallo supera lo schermo dei difensori.', ['Re senza case libere', 'Un cavallo può dare scacco senza essere catturato'], 'Controlla gli scacchi di cavallo anche quando il re sembra ben protetto.', 'Base'),
    'arabianMate': ('Matto arabo', 'Torre e cavallo coordinano il matto vicino all’angolo: il cavallo protegge la torre e controlla una via di fuga.', ['Re nell’angolo', 'Torre e cavallo possono sostenersi vicino al re'], 'Allontana il cavallo o impedisci alla torre di arrivare a contatto.', 'Intermedio'),
    'anastasiaMate': ('Matto di Anastasia', 'Un cavallo controlla le fughe del re sul bordo; una torre o la donna sfruttano la colonna aperta per dare matto.', ['Re sul bordo', 'Cavallo che limita le fughe e un pezzo del difensore che completa la gabbia'], 'Non aprire la colonna del re senza controllare il ruolo del cavallo avversario.', 'Intermedio'),
    'hookMate': ('Matto a uncino', 'Una torre dà matto sostenuta da un cavallo, con un pedone che protegge il cavallo e completa la rete.', ['Torre a contatto con il re', 'Catena di protezione pedone–cavallo–torre'], 'Interrompi la catena di protezione prima che la torre arrivi.', 'Intermedio'),
    'bodenMate': ('Matto di Boden', 'Due alfieri incrociano le diagonali contro un re le cui fughe sono occupate dai propri pezzi.', ['Due diagonali incrociate verso il re', 'Pezzi del difensore bloccano le case libere'], 'Non contare soltanto gli attaccanti: verifica dove può realmente scappare il re.', 'Intermedio'),
    'doubleBishopMate': ('Matto con due alfieri', 'Due alfieri su diagonali vicine dividono i compiti: uno dà scacco e l’altro copre le fughe, insieme ai blocchi presenti.', ['Diagonali di entrambi i colori', 'Re confinato dai propri pezzi'], 'Apri una fuga o cambia uno degli alfieri prima che la rete si chiuda.', 'Intermedio'),
    'dovetailMate': ('Matto a coda di colomba', 'La donna dà matto a contatto diagonale con il re; due pezzi del difensore occupano le fughe dietro di lui.', ['Donna protetta vicina al re', 'Due fughe diagonali ostruite'], 'Non presumere che una donna a contatto possa essere catturata: controlla chi la difende.', 'Intermedio'),
    'swallowstailMate': ('Matto a coda di rondine', 'Donna e sostegno costruiscono una rete a forma di V: il re non può catturare la donna né utilizzare le fughe residue.', ['Donna a contatto con il re', 'Case di fuga chiuse in una disposizione a V'], 'Verifica le case dietro il re e il sostegno della donna.', 'Avanzato'),
    'epauletteMate': ('Matto delle spalline', 'Il re sotto scacco ha due fughe laterali occupate da pezzi del proprio colore, come due spalline.', ['Due pezzi propri ai lati del re', 'Una linea aperta per donna o torre'], 'Evita di chiudere entrambe le uscite laterali del re.', 'Base'),
    'balestraMate': ('Matto della balestra', 'L’alfiere dà il matto mentre la donna controlla le case che il re potrebbe utilizzare per fuggire.', ['Donna che limita le fughe', 'Diagonale disponibile per l’alfiere'], 'Considera donna e alfiere come un’unica rete di controllo.', 'Avanzato'),
    'blindSwineMate': ('Matto delle due torri sulla settima', 'Due torri collaborano sulle traverse vicine al re e lo confinano in un piccolo spazio prima del matto.', ['Torri attive sulla settima o seconda traversa', 'Re confinato in una zona di due case per due'], 'Non lasciare entrare entrambe le torri senza una difesa coordinata.', 'Intermedio'),
    'cornerMate': ('Matto d’angolo', 'Una torre o la donna chiudono il re nell’angolo; il colpo conclusivo è uno scacco di cavallo.', ['Re confinato nell’angolo', 'Salto di cavallo verso una casa di scacco'], 'Controlla i salti di cavallo oltre alle linee dei pezzi pesanti.', 'Intermedio'),
    'killBoxMate': ('Matto nella scatola', 'Una torre a contatto con il re è sostenuta dalla donna, che controlla anche le fughe attorno alla torre.', ['Torre vicina al re', 'Donna che protegge la torre e restringe lo spazio'], 'Togli il sostegno della donna o crea una fuga prima del contatto.', 'Avanzato'),
    'pillsburysMate': ('Matto di Pillsbury', 'La torre dà il colpo finale mentre l’alfiere controlla le vie di fuga del re.', ['Linea aperta per la torre', 'Alfiere puntato sulle fughe del re'], 'Non sottovalutare un alfiere lontano dalla casa di matto.', 'Intermedio'),
    'morphysMate': ('Matto di Morphy', 'L’alfiere dà il matto mentre una torre limita il re. È la coordinazione dei due pezzi a rendere decisivo lo scacco.', ['Diagonale aperta verso il re', 'Torre che taglia le fughe'], 'Difendi sia le diagonali sia le colonne vicine al re.', 'Intermedio'),
    'operaMate': ('Matto dell’Opera', 'Una torre dà scacco matto sostenuta da un alfiere che ne impedisce la cattura.', ['Torre sulla traversa o colonna del re', 'Alfiere che protegge la casa della torre'], 'Controlla se il pezzo che dà scacco è protetto prima di prevedere una cattura del re.', 'Intermedio'),
    'triangleMate': ('Matto del triangolo', 'Donna e torre, allineate e separate da una casa, controllano il re da vicino formando una rete triangolare.', ['Donna e torre sulla stessa linea', 'Re avversario vicino ai due pezzi pesanti'], 'Impedisci ai pezzi pesanti di coordinarsi a contatto con il re.', 'Avanzato'),
    'vukovicMate': ('Matto di Vuković', 'Una torre protetta dà matto; il cavallo controlla le fughe del re e un altro pezzo sostiene l’attacco.', ['Cavallo che toglie le fughe', 'Torre sostenuta vicino al re'], 'Conta anche i pezzi che sostengono l’attacco senza dare scacco.', 'Avanzato'),
}

LENGTHS = {
    'mateIn1': ('Matto in una mossa', 'Trova uno scacco che non lasci alcuna risposta legale.'),
    'mateIn2': ('Matto in due mosse', 'Calcola la prima mossa, la difesa e il colpo finale.'),
    'mateIn3': ('Matto in tre mosse', 'Costruisci la rete e verifica le risposte del difensore.'),
    'mateIn4': ('Matto in quattro mosse', 'Segui una combinazione più lunga senza perdere il controllo delle fughe.'),
    'mateIn5': ('Matto in cinque o più mosse', 'Allena il calcolo di una sequenza lunga fino allo scacco matto.'),
}

# These names are not Lichess puzzle tags: they have original teaching drills,
# and must not be sent to the Lichess API or mixed into its recognition quiz.
EXTRA_PATTERNS = {
    'blackburneMate': ('Matto di Blackburne', 'Due alfieri e un cavallo dividono i compiti: un alfiere dà scacco, l’altro copre la diagonale di fuga e il cavallo sostiene la rete.', ['Due diagonali rivolte verso il re', 'Cavallo che protegge l’alfiere e controlla una fuga'], 'Controlla tutti e tre i pezzi: togliere un solo sostegno può spezzare la rete.', 'Intermedio'),
    'damianoMate': ('Matto di Damiano', 'La donna entra sulla settima traversa, sul bordo, protetta da un pedone avanzato. Il pedone controlla anche una fuga del re.', ['Pedone in sesta che protegge la casa di ingresso', 'Donna pronta a raggiungere il bordo', 'Fuga laterale occupata da un pezzo del difensore'], 'Prima di aprire la colonna laterale, verifica se la donna può entrare sostenuta dal pedone.', 'Intermedio'),
    'lolliMate': ('Matto di Lolli', 'Un pedone avanzato protegge l’ingresso della donna davanti al re arroccato. La donna dà matto a contatto, all’interno dello schermo di pedoni.', ['Pedone in sesta vicino al re', 'Donna che può entrare sulla casa protetta dal pedone'], 'Il pedone avanzato è un attaccante: rimuovilo o impedisci alla donna di raggiungerlo.', 'Intermedio'),
    'anderssenMate': ('Matto di Anderssen', 'Una torre entra sull’ultima traversa accanto al re, protetta da un pedone in settima. Il re attaccante sostiene il pedone e chiude le fughe.', ['Pedone in settima protetto', 'Ingresso della torre vicino al re sul bordo'], 'Non fermarti alla torre: controlla il pedone che la protegge e le fughe coperte dal re.', 'Intermedio'),
    'grecoMate': ('Matto di Greco', 'La torre dà matto lungo il bordo. Un alfiere lontano controlla la fuga diagonale e un pedone del difensore chiude l’altra uscita.', ['Colonna laterale aperta', 'Alfiere che controlla la fuga accanto all’angolo'], 'Questo schema non coincide con il sacrificio greco di alfiere: verifica la geometria della rete.', 'Intermedio'),
    'retiMate': ('Matto di Réti', 'L’alfiere dà matto vicino al re, sostenuto da una torre. I pezzi del difensore occupano le fughe residue; uno scacco doppio può preparare la rete.', ['Alfiere sostenuto dalla torre', 'Re centrale circondato dai propri pezzi'], 'Con uno scacco doppio deve muovere il re: catture e interposizioni contro un solo attaccante non bastano.', 'Avanzato'),
}

ALIASES = {
    'dovetailMate': ['Matto di Cozio'],
    'swallowstailMate': ['Matto del guéridon'],
    'epauletteMate': ['Matto dell’epaulette'],
    'hookMate': ['Matto dell’uncino'],
}

MATE_KEYS = frozenset(PATTERNS) | frozenset(LENGTHS) | {'mate'}

def theme_entries():
    entries = {key: {'nome': values[0], 'gruppo': 'Schemi di matto',
                    'descrizione': values[1], 'segnali': values[2], 'quiz': True}
               for key, values in PATTERNS.items()}
    entries.update({key: {'nome': title, 'gruppo': 'Altro', 'descrizione': description,
                         'segnali': ['Controlla lo scacco e tutte le risposte legali del re.'], 'quiz': False}
                    for key, (title, description) in LENGTHS.items()})
    return entries
