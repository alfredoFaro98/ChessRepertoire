"""
Script per sostituire il contenuto del capitolo "Re e Pedone".
Eseguire con: python manage.py shell < seed_re_e_pedone.py
"""
import django, os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chessrepertoire.settings')
django.setup()

from repertoire.models import FinaleCapitolo, FinaleLine, FinalePosizione

# ── Recupera il capitolo ──────────────────────────────────────────────────────
capitolo = FinaleCapitolo.objects.get(nome="Re e Pedone")

# ── Cancella tutto il vecchio contenuto ───────────────────────────────────────
FinaleLine.objects.filter(capitolo=capitolo).delete()
FinalePosizione.objects.filter(capitolo=capitolo).delete()
print("Vecchie linee e posizioni eliminate.")

# ── LINEE ─────────────────────────────────────────────────────────────────────

l1 = FinaleLine.objects.create(
    capitolo=capitolo,
    numero=1,
    titolo="La Regola del Quadrato",
    fen_start="8/8/8/8/P7/8/7k/K7 w - - 0 1",
    pgn="1. a5 Kg3 2. a6 Kf4 3. a7 Ke5 4. a8=Q",
    note="Traccia una diagonale dal pedone fino all'ultima traversa per creare un quadrato immaginario. Se il Re difensore può entrare in questo quadrato al suo turno, catturerà il pedone. Qui il Nero è fuori dal quadrato.",
    difficolta="facile",
    flipped=False,
)
print(f"Creata linea: {l1}")

l2 = FinaleLine.objects.create(
    capitolo=capitolo,
    numero=2,
    titolo="Pedone davanti al re: difesa e patta",
    fen_start="8/8/3k4/3P4/3K4/8/8/8 w - - 0 1",
    pgn="1. Kc4 Kd7 2. Kc5 Kc7 3. d6+ Kd7 4. Kd5 Kd8 5. Kc6 Kc8 6. d7+ Kd8 7. Kd6",
    note="Questa posizione è patta a gioco corretto. Il re nero resta davanti al pedone e usa l'opposizione per impedire l'ingresso del re bianco. La variante termina in stallo. Avere il pedone davanti al re non implica sempre patta: contano la traversa, le case chiave, il tratto e la posizione del difensore.",
    difficolta="facile",
    flipped=False,
)
print(f"Creata linea: {l2}")

l3 = FinaleLine.objects.create(
    capitolo=capitolo,
    numero=3,
    titolo="Re davanti al pedone: l'opposizione decide",
    fen_start="8/8/3k4/8/3K4/3P4/8/8 w - - 0 1",
    pgn="1. Kc4 Kc6 2. d4 Kd6 3. d5 Kd7 4. Kc5 Kc7 5. d6+ Kd7 6. Kd5 Kd8 7. Kc6 Kc8 8. d7+ Kd8 9. Kd6",
    note="Il re bianco è davanti al pedone, ma il Nero ha l'opposizione perché deve muovere il Bianco. La posizione è patta con difesa corretta: 1.Kc4 non forza la vittoria. La variante mostra come il Nero mantenga la barriera fino allo stallo. Essere davanti al pedone non basta: occorre conquistare una casa chiave.",
    difficolta="media",
    flipped=False,
)
print(f"Creata linea: {l3}")

l4 = FinaleLine.objects.create(
    capitolo=capitolo,
    numero=4,
    titolo="Mantenere l'opposizione per vincere",
    fen_start="8/3k4/8/3K4/3P4/8/8/8 b - - 0 1",
    pgn="1... Ke7 2. Kc6 Kd8 3. Kd6 Kc8 4. d5 Kd8 5. Ke6 Ke8 6. d6 Kd8 7. d7 Kc7 8. Ke7",
    note="Tocca al Nero muovere, quindi il Bianco HA l'opposizione. Quando il Nero si sposta di lato (es. Ke7), il Bianco avanza in diagonale dalla parte opposta (Kc6) controllando le case di promozione.",
    difficolta="media",
    flipped=False,
)
print(f"Creata linea: {l4}")

l5 = FinaleLine.objects.create(
    capitolo=capitolo,
    numero=5,
    titolo="Pedone di torre: vincere prima del blocco",
    fen_start="8/8/8/8/7P/8/8/K5k1 b - - 0 1",
    pgn="1... Kg2 2. h5 Kg3 3. h6 Kg4 4. h7 Kg5 5. h8=Q",
    note="Anche un pedone di torre può vincere se il re difensore è troppo lontano. Qui il Bianco promuove prima che il Nero possa fermarlo. Il caso classico di patta si presenta quando il re difensore raggiunge in tempo l'angolo di promozione: confronta la variante collegata.",
    difficolta="facile",
    flipped=False,
)
print(f"Creata linea: {l5}")

# Variante della linea 5 (pedone di torre con patta)
l5v = FinaleLine.objects.create(
    capitolo=capitolo,
    numero=None,
    titolo="Pedone di torre: patta in angolo",
    fen_start="8/8/8/6k1/7P/6K1/8/8 b - - 0 1",
    pgn="1... Kh6 2. Kg4 Kg6 3. h5+ Kh6 4. Kh4 Kh7 5. Kg5 Kg7 6. h6+ Kh7 7. Kh5 Kh8 8. Kg6 Kg8 9. h7+ Kh8 10. Kh6",
    note="Il Nero può raggiungere h8 in tempo e impedire la promozione. La variante mostra la difesa nell'angolo e termina in stallo. Il Bianco non riesce a scacciare il re nero dalla casa di promozione.",
    difficolta="facile",
    flipped=False,
    parent=l5,
)
print(f"Creata variante: {l5v}")

l6 = FinaleLine.objects.create(
    capitolo=capitolo,
    numero=6,
    titolo="Spallata: limitare il re avversario",
    fen_start="8/8/8/8/1P6/3K4/5k2/8 w - - 0 1",
    pgn="1. Kd4 Ke2 2. Kc5 Kd3 3. b5",
    note="1.Kd4 limita l'avvicinamento del re nero e permette di sostenere il pedone passato: è un esempio di uso attivo del re. In questa posizione non è l'unica mossa vincente: anche 1.b5 e 1.Kc4 vincono. Non applicare la regola del quadrato ignorando il contributo del re attaccante.",
    difficolta="difficile",
    flipped=False,
)
print(f"Creata linea: {l6}")

# ── POSIZIONI ─────────────────────────────────────────────────────────────────

p1 = FinalePosizione.objects.create(
    capitolo=capitolo,
    titolo="Regola del quadrato - Riconoscimento",
    fen="7k/8/8/p7/8/8/2K5/8 w - - 0 1",
    note="Mossa al Bianco. Per il pedone nero a5 il quadrato è a5-e5-e1-a1. Il re bianco c2 è già al suo interno e, con gioco corretto, raggiunge e cattura il pedone. Per esempio 1.Kd3 oppure 1.Kd2 mantengono la patta. Il re nero è troppo lontano per sostenere l'avanzata.",
    difficolta="facile",
    ordine=1,
)
print(f"Creata posizione: {p1}")

p2 = FinalePosizione.objects.create(
    capitolo=capitolo,
    titolo="Chi ha l'opposizione?",
    fen="8/8/8/3k4/8/3K4/8/8 w - - 0 1",
    note="Mossa al Bianco. I Re si guardano con una casa dispari di distanza. Chi deve muovere perde l'opposizione. Qui tocca al Bianco, quindi il Nero ha l'opposizione.",
    difficolta="facile",
    ordine=2,
)
print(f"Creata posizione: {p2}")

p3 = FinalePosizione.objects.create(
    capitolo=capitolo,
    titolo="Case chiave: raggiungerle prima di spingere",
    fen="8/3k4/8/3K4/3P4/8/8/8 w - - 0 1",
    note="Per il pedone bianco d4, le case chiave sono c6, d6 ed e6. Se il re bianco ne conquista una, garantisce la promozione contro il solo re. Nella posizione mostrata il re è ancora in d5 e, con il tratto al Bianco, la posizione è patta a gioco corretto. Questa regola non si applica nello stesso modo ai pedoni di torre.",
    difficolta="media",
    ordine=3,
)
print(f"Creata posizione: {p3}")

p4 = FinalePosizione.objects.create(
    capitolo=capitolo,
    titolo="Trappola di stallo: pedone di torre",
    fen="7k/8/6KP/8/8/8/8/8 w - - 0 1",
    note="Mossa al Bianco. Dopo 1.h7 il Nero è in stallo: h7 e g7 sono controllate dal re bianco, g8 dal pedone e h8 non è sotto scacco. La posizione iniziale è già patta con difesa corretta; l'esempio serve a riconoscere lo stallo, non una vittoria mancata.",
    difficolta="difficile",
    ordine=4,
)
print(f"Creata posizione: {p4}")

print("\nDone! Capitolo 'Re e Pedone' aggiornato con successo.")
