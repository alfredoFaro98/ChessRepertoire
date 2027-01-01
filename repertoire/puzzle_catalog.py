"""Provider adapters and non-repeating, configurable training queues."""
import csv
import hashlib
import io
import json
import random
import zipfile
from contextlib import contextmanager
from datetime import timedelta

import chess
from django import forms
from django.db import connection, transaction
from django.db.models import OuterRef, Q, Subquery
from django.utils import timezone

from .models import Puzzle, PuzzleAttempt, PuzzleProgress
from .validation import puzzle_line

TCN = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?{~}(^)[_]@#$'


def position_key(fen, moves):
    try:
        board = chess.Board(fen)
        board.push_uci(moves.split()[0])
        return hashlib.sha256(' '.join(board.fen().split()[:4]).encode()).hexdigest()
    except (ValueError, IndexError, TypeError):
        return ''  # audit_study reports invalid legacy data


def decode_tcn(value):
    if not isinstance(value, str) or len(value) % 2 or not value:
        raise ValueError('Soluzione TCN non valida.')
    moves = []
    for i in range(0, len(value), 2):
        a, b = TCN.index(value[i]), TCN.index(value[i + 1])
        if a > 63:
            raise ValueError('Casa di partenza TCN non valida.')
        promotion = ''
        if b > 63:
            promotion = 'qnrbk'[(b - 64) // 3]
            if promotion == 'k':
                raise ValueError('Promozione non valida.')
            b = a + (-8 if a < 16 else 8) + ((b - 64) % 3) - 1
        if not 0 <= b < 64:
            raise ValueError('Casa di arrivo TCN non valida.')
        moves.append(chess.square_name(a) + chess.square_name(b) + promotion)
    return moves


def chesscom_fields(row):
    key = str(row['id'])
    if not key.isdecimal() or len(key) > 13:
        raise ValueError('Identificativo del puzzle non valido.')
    fen = row['initialFen']
    moves = ' '.join(decode_tcn(row['tcnMoveList']))
    final = puzzle_line(fen, moves)
    initial = chess.Board(fen)
    initial.push_uci(moves.split()[0])
    expected_color = 'white' if initial.turn else 'black'
    if row.get('colorOfUser') and row['colorOfUser'] != expected_color:
        raise ValueError('Colore del giocatore incoerente.')
    rating = int(row['rating'])
    if not 0 < rating <= 5000:
        raise ValueError('Rating non valido.')
    # This source does not publish tactical themes. Never invent them from a guess.
    themes = ' mate ' if final.is_checkmate() else ''
    return {'lichess_id': 'cc:' + key, 'fen': fen, 'moves': moves, 'rating': rating,
            'source': 'chesscom', 'themes': themes, 'position_key': position_key(fen, moves)}


@contextmanager
def catalog_rows(path):
    """Stream CSV or zipped CSV; small JSON samples are also accepted."""
    if str(path).lower().endswith('.zip'):
        with zipfile.ZipFile(path) as archive:
            files = [n for n in archive.namelist() if n.lower().endswith('.csv')]
            if len(files) != 1:
                raise ValueError('Lo ZIP deve contenere un solo catalogo CSV.')
            with archive.open(files[0]) as raw, io.TextIOWrapper(raw, encoding='utf-8-sig', newline='') as stream:
                yield csv.DictReader(stream)
    elif str(path).lower().endswith('.json'):
        with open(path, encoding='utf-8-sig') as stream:
            content = stream.read(20 * 1024 * 1024 + 1)
            if len(content) > 20 * 1024 * 1024:
                raise ValueError('Per il catalogo completo usa il CSV o lo ZIP CSV.')
            data = json.loads(content)
            if not isinstance(data, (dict, list)):
                raise ValueError('Il JSON deve contenere una raccolta di puzzle.')
            yield iter(data.values() if isinstance(data, dict) else data)
    else:
        with open(path, encoding='utf-8-sig', newline='') as stream:
            yield csv.DictReader(stream)


class SessionForm(forms.Form):
    source = forms.ChoiceField(label='Catalogo', choices=[('all', 'Tutti i cataloghi'), ('lichess', 'Lichess'), ('chesscom', 'Catalogo importato')], initial='all')
    mode = forms.ChoiceField(label='Selezione', initial='misto', choices=[('misto', 'Misto secondo i pesi scelti'), ('nuovi', 'Solo mai affrontati'), ('errori', 'Ultimo tentativo sbagliato o assistito'), ('ripasso', 'Ripassi in scadenza'), ('consolidamento', 'Già risolti, da consolidare'), ('deboli', 'Temi più deboli'), ('preferiti', 'I miei preferiti')])
    tema = forms.ChoiceField(label='Tema', required=False, choices=[('', 'Tutti i temi')])
    min_rating = forms.IntegerField(label='Rating minimo', min_value=0, max_value=5000, initial=0)
    max_rating = forms.IntegerField(label='Rating massimo', min_value=0, max_value=5000, initial=5000)
    adaptive = forms.BooleanField(label='Difficoltà adattiva (±300 dal rating della fonte)', required=False, initial=True)
    opening = forms.CharField(label='Apertura (tag del catalogo, se disponibili)', max_length=100, required=False)
    count = forms.IntegerField(label='Numero di puzzle', min_value=1, max_value=100, initial=10)
    minutes = forms.IntegerField(label='Durata massima in minuti (0 = libera)', min_value=0, max_value=180, initial=0)
    cooldown = forms.IntegerField(label='Giorni prima di riproporre una posizione già provata', min_value=0, max_value=365, initial=1)
    new_weight = forms.IntegerField(label='Peso nuovi', min_value=0, max_value=100, initial=70)
    error_weight = forms.IntegerField(label='Peso errori', min_value=0, max_value=100, initial=20)
    review_weight = forms.IntegerField(label='Peso consolidamento', min_value=0, max_value=100, initial=10)
    rated = forms.BooleanField(label='Aggiorna il rating interno al primo tentativo senza aiuti', required=False, initial=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from .tactics import THEMES
        self.fields['tema'].choices += [(k, v['nome']) for k, v in THEMES.items()]

    def clean(self):
        data = super().clean()
        if data.get('min_rating', 0) > data.get('max_rating', 5000):
            raise forms.ValidationError('Il rating minimo deve essere inferiore o uguale al massimo.')
        if data.get('mode') == 'misto' and sum(data.get(k, 0) for k in ('new_weight', 'error_weight', 'review_weight')) == 0:
            raise forms.ValidationError('Assegna un peso ad almeno una categoria.')
        return data


def select_custom(config, theme=None, exclude_ids=(), collection=None):
    from .tactics import attempted_ids, unseen, puzzle_queryset, current_rating, theme_filter_value, weak_themes, theme_stats
    qs = puzzle_queryset(collection).exclude(pk__in=list(exclude_ids))
    source = config['source']
    if source == 'chesscom': qs = qs.filter(source='chesscom')
    elif source == 'lichess': qs = qs.exclude(source='chesscom')
    qs = qs.filter(rating__gte=config['min_rating'], rating__lte=config['max_rating'])
    if config.get('opening'): qs = qs.filter(opening_tags__icontains=config['opening'])
    if theme: qs = qs.filter(themes__contains=theme_filter_value(theme))
    now = timezone.now()
    # A puzzle ID is not a position identity: exclude equivalent positions too.
    shown_keys = Puzzle._base_manager.filter(pk__in=list(exclude_ids)).exclude(position_key='').values('position_key')
    qs = qs.exclude(position_key__in=shown_keys)
    recent = Puzzle._base_manager.filter(pk__in=PuzzleProgress.objects.filter(
        last_attempt_at__gt=now - timedelta(days=config['cooldown'])).values('item')).exclude(position_key='').values('position_key')
    qs = qs.exclude(position_key__in=recent)
    if config['adaptive']:
        lr, cr = current_rating('lichess'), current_rating('chesscom')
        qs = qs.filter((Q(source='chesscom') & Q(rating__gte=cr-300, rating__lte=cr+300)) |
                       (~Q(source='chesscom') & Q(rating__gte=lr-300, rating__lte=lr+300)))
    attempted_keys = Puzzle._base_manager.filter(pk__in=attempted_ids()).exclude(position_key='').values('position_key')
    fresh = unseen(qs).exclude(position_key__in=attempted_keys)
    # Last outcome matters; a past failure followed by a success is no longer an error.
    last = PuzzleAttempt.objects.filter(puzzle_id=OuterRef('pk')).order_by('-created_at', '-id').values('success')[:1]
    errors = qs.annotate(last_success=Subquery(last)).filter(attempt_count__gt=0).filter(Q(last_success=False) | Q(last_success__isnull=True))
    mastered = qs.filter(attempt_count__gt=0).exclude(pk__in=errors.values('pk'))
    due = qs.filter(due_at__lte=now)
    mode = config['mode']
    if mode == 'deboli' and not theme:
        stats, _ = theme_stats()
        weak = weak_themes(stats, limit=8)
        condition = Q()
        for item in weak: condition |= Q(themes__contains=theme_filter_value(item['key']))
        if weak: fresh = fresh.filter(condition)
        return choose(fresh), 'deboli'
    pools = {'nuovi': fresh, 'errori': errors, 'ripasso': due, 'consolidamento': mastered, 'preferiti': qs.attempted(favorite=True)}
    if mode != 'misto': return choose(pools.get(mode, fresh)), mode
    categories = [('nuovi', fresh, config['new_weight']), ('errori', errors, config['error_weight']), ('consolidamento', mastered, config['review_weight'])]
    available = [(name, pool, weight) for name, pool, weight in categories if weight > 0 and pool.exists()]
    if not available: return None, mode
    name, pool, _ = random.choices(available, weights=[p[2] for p in available])[0]
    return choose(pool), name


def choose(qs):
    # Uniform selection over matching IDs, without SQL Server ORDER BY RAND().
    count = qs.count()
    return qs.order_by('id')[random.randrange(count)] if count else None


def session_config(params):
    defaults = {k: f.initial if f.initial is not None else '' for k, f in SessionForm().fields.items()}
    defaults.update({k: params[k] for k in defaults if k in params})
    form = SessionForm(defaults)
    if not form.is_valid():
        raise ValueError('Configurazione della sessione non valida: ' + '; '.join(str(e) for errors in form.errors.values() for e in errors))
    return form.cleaned_data


def import_chesscom(path, limit=12000, min_rating=0, max_rating=5000, min_attempts=0, progress=None):
    from django.core.exceptions import ValidationError
    existing = set(Puzzle.objects.values_list('lichess_id', flat=True))
    positions = set(Puzzle.objects.exclude(position_key='').values_list('position_key', flat=True))
    batch, added, invalid, duplicates, scanned = [], 0, 0, 0, 0
    with catalog_rows(path) as rows:
        for row in rows:
            scanned += 1
            if not isinstance(row, dict):
                invalid += 1
                continue
            try:
                rating = int(row.get('rating') or 0)
                if not min_rating <= rating <= max_rating or int(row.get('attemptCount') or 0) < min_attempts:
                    continue
                if 'cc:' + str(row.get('id')) in existing:
                    duplicates += 1
                    continue
                fields = chesscom_fields(row)
                if fields['position_key'] in positions:
                    duplicates += 1
                    continue
            except (KeyError, ValueError, TypeError, ValidationError):
                invalid += 1
                continue
            batch.append(Puzzle(**fields))
            existing.add(fields['lichess_id'])
            positions.add(fields['position_key'])
            if len(batch) >= 1000 or added + len(batch) >= limit:
                insert_catalog_batch(batch)
                added += len(batch)
                batch = []
                if progress: progress(added, scanned)
            if added >= limit: break
    if batch:
        insert_catalog_batch(batch)
        added += len(batch)
    return {'added': added, 'invalid': invalid, 'duplicates': duplicates, 'scanned': scanned}


def insert_catalog_batch(batch):
    """Insert validated catalogue rows without requesting unused generated IDs.

    ODBC array binding avoids compiling thousands of large SQL statements for
    the full catalogue. Each batch commits atomically and remains resumable.
    """
    if not batch:
        return
    if connection.vendor != 'microsoft':
        Puzzle.objects.bulk_create(batch, batch_size=100)
        return
    import pyodbc
    fields = [f for f in Puzzle._meta.local_concrete_fields if not f.primary_key]
    rows = [tuple(f.get_db_prep_save(f.pre_save(item, True), connection=connection) for f in fields) for item in batch]
    quote = connection.ops.quote_name
    sql = 'INSERT INTO ' + quote(Puzzle._meta.db_table) + ' (' + ','.join(quote(f.column) for f in fields) + ') VALUES (' + ','.join(['%s'] * len(fields)) + ')'
    with transaction.atomic(), connection.cursor() as cursor:
        raw = cursor
        while hasattr(raw, 'cursor'):
            raw = raw.cursor
        if not hasattr(raw, 'fast_executemany'):
            cursor.executemany(sql, rows)
            return
        # Size string buffers from this bounded batch, including nvarchar(max)
        # columns, instead of letting the driver allocate an unbounded buffer.
        sizes = [(pyodbc.SQL_WVARCHAR, max(1, max(len(row[i] or '') for row in rows)), 0)
                 if f.get_internal_type() in ('CharField', 'TextField') else None
                 for i, f in enumerate(fields)]
        raw.setinputsizes(sizes)
        raw.fast_executemany = True
        cursor.executemany(sql, rows)
