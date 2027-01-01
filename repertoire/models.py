from django.db import models
from django.utils import timezone

from .personal import Owned, Personal


DIFFICOLTA_CHOICES = [
    ("facile", "Facile"),
    ("media", "Media"),
    ("difficile", "Difficile"),
]

SIDE_CHOICES = [
    ("w", "Bianco"),
    ("b", "Nero"),
]


class Account(models.Model):
    """Utente di ChessTrainer. Regole e pagine in accounts.py."""
    # L'account di Apollo. Vuoto per gli utenti nati prima, finché non si collegano al primo accesso.
    apollo_id = models.UUIDField(blank=True, null=True, unique=True)
    user_name = models.CharField(max_length=60, unique=True)
    display_name = models.CharField(max_length=80)
    password_hash = models.CharField(max_length=200)
    is_admin = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    failed_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(blank=True, null=True)
    # Da qui in giù si usavano quando la password era di ChessTrainer; tentativi e blocco servono ancora al collegamento.
    stamp = models.CharField(max_length=32)
    must_change_password = models.BooleanField(default=False)
    last_login = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['display_name', 'id']

    def __str__(self):
        return self.display_name


class ReviewFieldsMixin(models.Model):
    completamenti = models.PositiveIntegerField(default=0)
    last_reviewed = models.DateTimeField(blank=True, null=True)
    due_at = models.DateTimeField(blank=True, null=True)
    review_attempts = models.PositiveIntegerField(default=0)
    mistakes = models.PositiveIntegerField(default=0)
    accuracy = models.FloatField(default=0)

    class Meta:
        abstract = True


REVIEW_PROGRESS = {'completamenti': 0, 'last_reviewed': None, 'due_at': None, 'review_attempts': 0, 'mistakes': 0, 'accuracy': 0}


class SharedReviewColumns(models.Model):
    """Colonne usate prima del login, quando i progressi erano uno per linea. Restano nel database ma non si usano più:
    il loro contenuto è stato copiato nelle tabelle dei progressi personali (migrazione 0031)."""
    old_completamenti = models.PositiveIntegerField(default=0, editable=False, db_column='completamenti')
    old_last_reviewed = models.DateTimeField(blank=True, null=True, editable=False, db_column='last_reviewed')
    old_due_at = models.DateTimeField(blank=True, null=True, editable=False, db_column='due_at')
    old_review_attempts = models.PositiveIntegerField(default=0, editable=False, db_column='review_attempts')
    old_mistakes = models.PositiveIntegerField(default=0, editable=False, db_column='mistakes')
    old_accuracy = models.FloatField(default=0, editable=False, db_column='accuracy')

    class Meta:
        abstract = True


class MistakeBase(Owned):
    # FEN participates in a unique key; SQL Server cannot index nvarchar(max).
    fen = models.CharField(max_length=255)
    wrong_move = models.CharField(max_length=30)
    expected_move = models.CharField(max_length=30)
    move_index = models.PositiveIntegerField(default=0)
    side_to_train = models.CharField(max_length=1, choices=SIDE_CHOICES, default="w")
    occurrence_count = models.PositiveIntegerField(default=1)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-occurrence_count", "-last_seen"]


class OpeningRoot(Personal):
    PERSONAL = {'preferito': False}

    nome = models.CharField(max_length=100, unique=True)
    moves = models.CharField(max_length=50, blank=True, null=True)
    descrizione = models.TextField(blank=True, null=True)
    difesa = models.BooleanField(default=False)
    old_preferito = models.BooleanField(default=False, editable=False, db_column='preferito')

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class OpeningLine(Personal, SharedReviewColumns):
    PERSONAL = REVIEW_PROGRESS

    root = models.ForeignKey("OpeningRoot", on_delete=models.CASCADE, related_name="linee")
    numero = models.PositiveIntegerField(default=0, null=True, blank=True)
    titolo = models.CharField(max_length=200, blank=True, null=True)
    pgn = models.TextField()
    note = models.TextField(blank=True, null=True)
    flipped = models.BooleanField(default=False)
    difficolta = models.CharField(max_length=20, choices=DIFFICOLTA_CHOICES, default="media", blank=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="varianti",
    )

    class Meta:
        ordering = ["numero"]

    def __str__(self):
        return f"{self.root.nome} - Linea {self.numero}"

    def count_moves(self):
        from .utils import tokenize_pgn
        return len(tokenize_pgn(self.pgn))

    def clean(self):
        from .validation import san_line
        from django.core.exceptions import ValidationError
        san_line(self.pgn)
        seen = {self.pk} if self.pk else set()
        parent = self.parent
        while parent:
            if parent.pk in seen or parent.root_id != self.root_id:
                raise ValidationError({'parent': 'La variante deve appartenere alla stessa apertura e non creare cicli.'})
            seen.add(parent.pk)
            parent = parent.parent

    def mosse_chiave(self):
        return " ".join(self.pgn.split()[:6])

    def label_with_indent(self):
        indent = ""
        cur = self
        while cur.parent:
            indent += "- "
            cur = cur.parent
        return f"{indent}{self.mosse_chiave()}"

    def is_leaf(self):
        return not self.varianti.exists()

    def depth(self):
        d = 0
        parent = self.parent
        while parent:
            d += 1
            parent = parent.parent
        return d


class FinaleCapitolo(models.Model):
    nome = models.CharField(max_length=100, unique=True)
    descrizione = models.TextField(blank=True, null=True)
    ordine = models.PositiveIntegerField(default=0)
    fen_preview = models.TextField(
        blank=True,
        null=True,
        help_text="FEN per la miniatura del capitolo. Se vuoto, usa la prima linea.",
    )

    class Meta:
        ordering = ["ordine", "nome"]

    def __str__(self):
        return self.nome

    def clean(self):
        if self.fen_preview:
            from .validation import position_board
            position_board(self.fen_preview)


class FinaleLine(Personal, SharedReviewColumns):
    PERSONAL = REVIEW_PROGRESS

    capitolo = models.ForeignKey(FinaleCapitolo, on_delete=models.CASCADE, related_name="linee")
    numero = models.PositiveIntegerField(default=0, null=True, blank=True)
    titolo = models.CharField(max_length=200, blank=True, null=True)
    fen_start = models.TextField()
    pgn = models.TextField()
    note = models.TextField(blank=True, null=True)
    flipped = models.BooleanField(default=False)
    difficolta = models.CharField(max_length=20, choices=DIFFICOLTA_CHOICES, default="media", blank=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="varianti",
    )

    class Meta:
        ordering = ["numero"]

    def __str__(self):
        return f"{self.capitolo.nome} - Linea {self.numero}"

    def count_moves(self):
        from .utils import tokenize_pgn
        return len(tokenize_pgn(self.pgn))

    def clean(self):
        from .validation import san_line
        from django.core.exceptions import ValidationError
        san_line(self.pgn, self.fen_start)
        seen = {self.pk} if self.pk else set()
        parent = self.parent
        while parent:
            if parent.pk in seen or parent.capitolo_id != self.capitolo_id:
                raise ValidationError({'parent': 'La variante deve appartenere allo stesso capitolo e non creare cicli.'})
            seen.add(parent.pk)
            parent = parent.parent

    def is_leaf(self):
        return not self.varianti.exists()


class FinalePosizione(models.Model):
    capitolo = models.ForeignKey(FinaleCapitolo, on_delete=models.CASCADE, related_name="posizioni")
    titolo = models.CharField(max_length=200)
    fen = models.TextField()
    note = models.TextField(blank=True, null=True)
    difficolta = models.CharField(max_length=20, choices=DIFFICOLTA_CHOICES, default="media")
    ordine = models.PositiveIntegerField(default=0)
    completamenti = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["ordine", "id"]

    def __str__(self):
        return f"{self.capitolo.nome} - {self.titolo}"

    def clean(self):
        from .validation import position_board
        position_board(self.fen)


class OpeningLineMistake(MistakeBase):
    line = models.ForeignKey(OpeningLine, on_delete=models.CASCADE, related_name="mistake_entries")

    class Meta(MistakeBase.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "line", "fen", "wrong_move", "expected_move", "move_index", "side_to_train"],
                name="uniq_opening_line_mistake",
            ),
        ]

    def __str__(self):
        return f"{self.line.root.nome} - {self.expected_move} vs {self.wrong_move}"


class FinaleLineMistake(MistakeBase):
    line = models.ForeignKey(FinaleLine, on_delete=models.CASCADE, related_name="mistake_entries")

    class Meta(MistakeBase.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "line", "fen", "wrong_move", "expected_move", "move_index", "side_to_train"],
                name="uniq_finale_line_mistake",
            ),
        ]

    def __str__(self):
        return f"{self.line.capitolo.nome} - {self.expected_move} vs {self.wrong_move}"


class Puzzle(Personal):
    """Puzzle tattico in formato Lichess: `fen` è la posizione prima della mossa avversaria,
    `moves` (UCI) inizia con quella mossa e prosegue con la soluzione."""

    PERSONAL = {'favorite': False, 'attempt_count': 0, 'success_count': 0, 'fail_count': 0,
                'last_attempt_at': None, 'review_streak': 0, 'due_at': None}

    lichess_id = models.CharField(max_length=16, unique=True)
    fen = models.TextField()
    moves = models.TextField()
    rating = models.PositiveIntegerField(default=1500, db_index=True)
    themes = models.CharField(max_length=400, blank=True, default="")
    game_url = models.CharField(max_length=200, blank=True, default="")
    opening_tags = models.CharField(max_length=200, blank=True, default="")
    source = models.CharField(max_length=20, blank=True, default="")
    position_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Usate prima del login, come in SharedReviewColumns: i progressi di ognuno sono in PuzzleProgress.
    old_favorite = models.BooleanField(default=False, editable=False, db_column='favorite')
    old_attempt_count = models.PositiveIntegerField(default=0, editable=False, db_column='attempt_count')
    old_success_count = models.PositiveIntegerField(default=0, editable=False, db_column='success_count')
    old_fail_count = models.PositiveIntegerField(default=0, editable=False, db_column='fail_count')
    old_last_attempt_at = models.DateTimeField(blank=True, null=True, editable=False, db_column='last_attempt_at')
    old_review_streak = models.PositiveIntegerField(default=0, editable=False, db_column='review_streak')
    old_due_at = models.DateTimeField(blank=True, null=True, db_index=True, editable=False, db_column='due_at')

    class Meta:
        ordering = ["rating", "id"]
        indexes = [
            models.Index(fields=['source', 'rating', 'id'], name='puzzle_source_rating_idx'),
            models.Index(fields=['old_attempt_count'], name='puzzle_attempt_count_idx'),
            models.Index(fields=['old_last_attempt_at'], name='puzzle_last_attempt_idx'),
        ]

    def __str__(self):
        return f"Puzzle {self.lichess_id} ({self.rating})"

    @property
    def lichess_url(self):
        if self.source == 'chesscom':
            return f"https://www.chess.com/puzzles/problem/{self.lichess_id.removeprefix('cc:')}"
        return f"https://lichess.org/training/{self.lichess_id}"

    @property
    def provider(self):
        return 'chesscom' if self.source == 'chesscom' else 'lichess'

    def save(self, *args, **kwargs):
        from .puzzle_catalog import position_key
        self.position_key = position_key(self.fen, self.moves)
        if kwargs.get('update_fields') and ({'fen', 'moves'} & set(kwargs['update_fields'])):
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'position_key'}
        super().save(*args, **kwargs)

    def clean(self):
        from .validation import puzzle_line
        puzzle_line(self.fen, self.moves)


class PersonalProgress(Owned):
    """Una riga per persona e per oggetto del catalogo. Si legge e si scrive dall'oggetto: vedi personal.py."""
    class Meta:
        abstract = True


class OpeningFavorite(PersonalProgress):
    item = models.ForeignKey(OpeningRoot, on_delete=models.CASCADE, related_name='personal')
    preferito = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner', 'item'], name='uniq_opening_favorite')]


class OpeningLineProgress(PersonalProgress, ReviewFieldsMixin):
    item = models.ForeignKey(OpeningLine, on_delete=models.CASCADE, related_name='personal')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner', 'item'], name='uniq_opening_line_progress')]


class FinaleLineProgress(PersonalProgress, ReviewFieldsMixin):
    item = models.ForeignKey(FinaleLine, on_delete=models.CASCADE, related_name='personal')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner', 'item'], name='uniq_finale_line_progress')]


class PuzzleProgress(PersonalProgress):
    item = models.ForeignKey(Puzzle, on_delete=models.CASCADE, related_name='personal')
    favorite = models.BooleanField(default=False)
    attempt_count = models.PositiveIntegerField(default=0)
    success_count = models.PositiveIntegerField(default=0)
    fail_count = models.PositiveIntegerField(default=0)
    last_attempt_at = models.DateTimeField(blank=True, null=True)
    review_streak = models.PositiveIntegerField(default=0)
    due_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner', 'item'], name='uniq_puzzle_progress')]
        indexes = [models.Index(fields=['owner', 'due_at'], name='puzzle_progress_due_idx')]


class PuzzleReport(models.Model):
    """Comune a tutti: un puzzle segnalato come sbagliato lo è per chiunque."""
    puzzle = models.OneToOneField(Puzzle, on_delete=models.CASCADE, related_name='issue_report')
    active = models.BooleanField(default=True, db_index=True)
    note = models.CharField(max_length=1000, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class TacticSession(Owned):
    id = models.CharField(max_length=32, primary_key=True)
    mode = models.CharField(max_length=20, default='misto')
    config = models.JSONField(default=dict)
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    total = models.PositiveIntegerField(default=0)
    correct = models.PositiveIntegerField(default=0)
    errors = models.PositiveIntegerField(default=0)
    assisted = models.PositiveIntegerField(default=0)
    streak = models.PositiveIntegerField(default=0)
    best_streak = models.PositiveIntegerField(default=0)


class PuzzleAttempt(Owned):
    session = models.ForeignKey(TacticSession, null=True, blank=True, on_delete=models.SET_NULL, related_name='attempts')
    submission_key = models.CharField(max_length=32, unique=True, null=True, blank=True)
    puzzle = models.ForeignKey(Puzzle, on_delete=models.CASCADE, related_name="attempts")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    success = models.BooleanField(default=False)
    first_attempt = models.BooleanField(default=True)
    is_review = models.BooleanField(default=False)
    solution_shown = models.BooleanField(default=False)
    hint_used = models.BooleanField(default=False)
    time_ms = models.PositiveIntegerField(blank=True, null=True)
    wrong_move = models.CharField(max_length=20, blank=True, default="")
    expected_move = models.CharField(max_length=20, blank=True, default="")
    error_fen = models.TextField(blank=True, default="")
    move_index = models.PositiveIntegerField(default=0)
    rating_after = models.IntegerField(blank=True, null=True)
    guess_theme = models.CharField(max_length=40, blank=True, default="")
    guess_target = models.CharField(max_length=40, blank=True, default="")
    guess_correct = models.BooleanField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        esito = "ok" if self.success else "errore"
        return f"{self.puzzle.lichess_id} - {esito}"


class TrainingEventReceipt(Owned):
    key = models.CharField(max_length=32, primary_key=True)
    scope = models.CharField(max_length=120)
    response = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)


class TacticsPreference(Owned):
    config = models.JSONField(default=dict)


class PlayedGame(Owned):
    fingerprint = models.CharField(max_length=64)
    pgn = models.TextField()
    headers = models.JSONField(default=dict)
    moves = models.JSONField(default=list, blank=True)
    start_fen = models.CharField(max_length=255)
    white = models.CharField(max_length=200)
    black = models.CharField(max_length=200)
    played_on = models.CharField(max_length=32, blank=True)
    result = models.CharField(max_length=7, default='*')
    player_side = models.CharField(max_length=1, choices=SIDE_CHOICES, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        constraints = [models.UniqueConstraint(fields=['owner', 'fingerprint'], name='uniq_played_game')]

    def __str__(self):
        return self.display_title if self.is_position else f'{self.white} – {self.black} ({self.result})'

    @property
    def is_position(self):
        return self.moves == []

    @property
    def display_title(self):
        return self.headers.get('Event', 'Posizione FEN') if self.is_position else f'{self.white} — {self.black}'

    def clean(self):
        from django.core.exceptions import ValidationError
        from .games import game_frames, parse_games
        try:
            game_frames(self)
            parsed = parse_games(self.pgn)
            if len(parsed) != 1 or parsed[0]['moves'] != self.moves or parsed[0]['start_fen'] != self.start_fen:
                raise ValueError('Il PGN e le mosse memorizzate non corrispondono.')
        except (ValueError, TypeError) as exc: raise ValidationError(str(exc)) from exc


class GamePositionAnalysis(models.Model):
    game = models.ForeignKey(PlayedGame, on_delete=models.CASCADE, related_name='analyses')
    ply = models.PositiveIntegerField()
    cp = models.IntegerField(null=True, blank=True)
    mate = models.IntegerField(null=True, blank=True)
    pv = models.JSONField(default=list)
    depth = models.PositiveIntegerField(default=0)
    movetime = models.PositiveIntegerField(default=0)
    engine = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['ply']
        constraints = [models.UniqueConstraint(fields=['game', 'ply'], name='uniq_game_analysis_ply')]

    def clean(self):
        from django.core.exceptions import ValidationError
        from .games import game_frames, validated_analysis, analysis_payload
        try:
            frames, _ = game_frames(self.game)
            validated_analysis(dict(analysis_payload(self),fen=frames[self.ply]['fen']),self.game)
        except (ValueError, TypeError, IndexError) as exc: raise ValidationError(str(exc)) from exc


class MateExampleCompletion(Owned):
    lesson_key = models.CharField(max_length=40)
    example_hash = models.CharField(max_length=64)
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner','lesson_key','example_hash'],name='uniq_mate_example_completion')]

    def __str__(self):
        return f'{self.lesson_key} — {self.example_hash[:12]}'


class ThinkingTip(Owned):
    text = models.CharField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return self.text[:80]
