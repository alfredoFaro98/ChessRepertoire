"""Live data for the main menu: where to resume, today's goal and one figure per section.

Everything is read from the existing training tables. The puzzle catalogue can hold
hundreds of thousands of rows, so only indexed subsets (due or attempted) are read here.
"""
import re
from datetime import timedelta
from functools import lru_cache

import chess
import chess.svg
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe

from . import courses, tactics
from .mate_catalog import PATTERNS
from .models import (
    FinaleLine, FinaleLineProgress, GamePositionAnalysis, MateExampleCompletion, OpeningLine, OpeningLineProgress, OpeningRoot,
    PlayedGame, Puzzle,
    PuzzleAttempt, TrainingEventReceipt,
)
from .opening_study import is_study_root, move_sequence
from .utils import is_due

GOAL_COOKIE = 'chess_daily_goal'
DEFAULT_GOAL, MIN_GOAL, MAX_GOAL = 20, 5, 200
WEEKDAYS = (('L', 'lunedì'), ('M', 'martedì'), ('M', 'mercoledì'), ('G', 'giovedì'),
            ('V', 'venerdì'), ('S', 'sabato'), ('D', 'domenica'))
NUMBERED = Q(numero__isnull=False, numero__gt=0)


def plural(count, singular, many):
    return f'{count} {singular if count == 1 else many}'


def clean_goal(value):
    try:
        return max(MIN_GOAL, min(MAX_GOAL, int(value)))
    except (TypeError, ValueError):
        return DEFAULT_GOAL


def greeting(hour):
    return 'Buongiorno' if 5 <= hour < 13 else 'Buon pomeriggio' if 13 <= hour < 18 else 'Buonasera'


@lru_cache(maxsize=20000)
def _identity(pgn):
    """Lines with the same moves count once in study repertoires, as on their own page."""
    try:
        return move_sequence(pgn)[0]
    except (ValueError, TypeError):
        return None


def opening_progress(now):
    roots = {root.pk: root for root in OpeningRoot.objects.all()}
    lines = {pk: [] for pk in roots}
    for line in OpeningLine.objects.filter(NUMBERED).defer('note').order_by('numero', 'pk'):
        lines[line.root_id].append(line)
    result = []
    for pk, root in roots.items():
        groups = {}
        study = is_study_root(root)
        for line in lines[pk]:
            key = (_identity(line.pgn) if study else None) or line.pk
            groups.setdefault(key, []).append(line)
        # The most recently trained duplicate represents its group.
        current = [max(group, key=lambda item: (item.last_reviewed.timestamp() if item.last_reviewed else 0,
                                                item.review_attempts, item.pk)) for group in groups.values()]
        result.append({'root': root, 'lines': current, 'due': [line for line in current if is_due(line, now)],
                       'last': max((line for line in current if line.last_reviewed), key=lambda item: item.last_reviewed, default=None)})
    return [item for item in result if item['lines']]


def endgame_progress(now):
    chapters = {}
    lines = FinaleLine.objects.filter(NUMBERED, parent__isnull=True).select_related('capitolo').order_by(
        'capitolo__ordine', 'capitolo__nome', 'numero', 'pk')
    for line in lines:
        chapters.setdefault(line.capitolo_id, {'chapter': line.capitolo, 'lines': []})['lines'].append(line)
    for item in chapters.values():
        item['due'] = [line for line in item['lines'] if is_due(line, now)]
        item['studied'] = sum(line.completamenti > 0 for line in item['lines'])
        item['last'] = max((line for line in item['lines'] if line.last_reviewed), key=lambda line: line.last_reviewed, default=None)
    return list(chapters.values())


def _next_due(lines):
    """Lines already trained come back first, the longest overdue on top; new ones follow in study order."""
    seen = [line for line in lines if line.review_attempts and line.due_at]
    return min(seen, key=lambda line: line.due_at) if seen else lines[0]


def _board(fen=None, moves='', flipped=False, label=''):
    board = chess.Board(fen) if fen else chess.Board()
    try:
        for token in re.sub(r'\d+\.+', ' ', moves or '').split():
            if token not in ('1-0', '0-1', '1/2-1/2', '*'):
                board.push_san(token)
    except ValueError:
        pass  # Show the position reached so far, as the opening list does.
    svg = chess.svg.board(board, size=240, coordinates=False, orientation=not flipped,
                          colors={'square light': '#eeeed2', 'square dark': '#769656'})
    return {'svg': mark_safe(svg), 'label': f'{label}, tocca al {"Bianco" if board.turn else "Nero"}'}


def _line_name(line):
    title = (line.titolo or '').split(' · ')[0].strip()
    return title if title and not re.match(r'1\s*\.', title) else f'linea {line.numero}'


def resume(openings, endgames, due_puzzles, can_import=True):
    """The single most useful next step: the last section trained that still has something to review."""
    candidates = [('opening', item) for item in openings if item['due']] + [('endgame', item) for item in endgames if item['due']]
    trained = [entry for entry in candidates if entry[1]['last']]
    if trained:
        kind, item = max(trained, key=lambda entry: entry[1]['last'].last_reviewed)
    elif due_puzzles:
        return _puzzle_resume(due_puzzles)
    elif candidates:
        # Nothing trained yet: favourites first, then the largest repertoire.
        kind, item = max(candidates, key=lambda entry: (entry[0] == 'opening', entry[0] == 'opening' and entry[1]['root'].preferito, len(entry[1]['lines'])))
    elif openings or endgames:
        return {'eyebrow': 'Tutto in pari', 'title': 'Nessun ripasso in sospeso', 'text': 'Hai chiuso tutti i ripassi di oggi. Qualche puzzle nuovo tiene viva la serie.',
                'action': 'Allena i puzzle', 'url': reverse('tattica'), 'other': 'Rivedi il repertorio', 'other_url': reverse('opening_list'),
                'board': _board(label='Posizione iniziale')}
    elif not can_import:
        return {'eyebrow': 'Per cominciare', 'title': 'Allena i puzzle', 'text': 'Le aperture le aggiunge un amministratore. Intanto puoi partire dai puzzle.',
                'action': 'Prova un puzzle', 'url': reverse('tattica'), 'other': 'Guarda i matti', 'other_url': reverse('mates_list'),
                'board': _board(label='Posizione iniziale')}
    else:
        return {'eyebrow': 'Per cominciare', 'title': 'Costruisci il tuo repertorio', 'text': 'Importa le tue linee da un file PGN: qui troverai ogni giorno da dove ripartire.',
                'action': 'Importa repertorio', 'url': reverse('import_pgn'), 'other': 'Prova un puzzle', 'other_url': reverse('tattica'),
                'board': _board(label='Posizione iniziale')}
    target, last, count = _next_due(item['due']), item['last'], len(item['due'])
    reached = f' Eri arrivato a: {_line_name(last)}.' if last else ''
    if kind == 'opening':
        root = item['root']
        return {'eyebrow': 'Continua da Aperture' if last else 'Comincia da Aperture', 'title': root.nome,
                'text': plural(count, 'variante', 'varianti') + ' da ripassare.' + reached,
                'action': 'Riprendi il ripasso' if last else 'Inizia lo studio', 'url': reverse('line_training', args=[root.pk, target.numero]),
                'other': 'Scegli un’altra apertura', 'other_url': reverse('opening_list'),
                'board': _board(moves=root.moves, flipped=root.difesa, label=f'Posizione di {root.nome}')}
    chapter = item['chapter']
    return {'eyebrow': 'Continua da Finali' if last else 'Comincia da Finali', 'title': chapter.nome,
            'text': plural(count, 'posizione', 'posizioni') + ' da ripassare.' + reached,
            'action': 'Riprendi il ripasso' if last else 'Inizia lo studio', 'url': reverse('finale_line_training', args=[chapter.pk, target.numero]),
            'other': 'Scegli un altro finale', 'other_url': reverse('finali_list'),
            'board': _board(fen=target.fen_start, flipped=target.flipped, label=f'Posizione di {chapter.nome}')}


def _puzzle_resume(due):
    puzzle = due[0]
    board = chess.Board(puzzle['fen'])
    board.push_uci(puzzle['moves'].split()[0])
    return {'eyebrow': 'Continua da Puzzle', 'title': plural(len(due), 'puzzle da rivedere', 'puzzle da rivedere'),
            'text': 'Sono quelli che avevi sbagliato: ripeterli adesso fissa il motivo.',
            'action': 'Rivedi i puzzle', 'url': reverse('tattica_allena') + '?mode=ripasso', 'other': 'Scegli un altro allenamento', 'other_url': reverse('tattica'),
            'board': _board(fen=board.fen(), flipped=not board.turn, label='Posizione del prossimo puzzle')}


def training_days(today):
    """Local days with at least one puzzle, line or mate drill, over the last year."""
    since = today - timedelta(days=370)
    days = set()
    for model, field in ((PuzzleAttempt, 'created_at'), (TrainingEventReceipt, 'created_at'), (MateExampleCompletion, 'completed_at'),
                         (OpeningLineProgress, 'last_reviewed'), (FinaleLineProgress, 'last_reviewed')):
        days.update(model.objects.filter(**{f'{field}__date__gte': since}).annotate(day=TruncDate(field))
                    .order_by().values_list('day', flat=True).distinct())
    return days


def daily_goal(goal, today):
    days = training_days(today)
    # Until midnight, yesterday's streak is still alive.
    cursor = today if today in days else today - timedelta(days=1)
    streak = 0
    while cursor in days:
        streak += 1
        cursor -= timedelta(days=1)
    monday = today - timedelta(days=today.weekday())
    week = []
    for index, (letter, name) in enumerate(WEEKDAYS):
        day = monday + timedelta(days=index)
        state = 'done' if day in days else 'today' if day == today else 'future' if day > today else 'missed'
        week.append({'letter': letter, 'state': state, 'today': day == today,
                     'label': f'{name}: ' + {'done': 'allenamento fatto', 'today': 'oggi, ancora da fare', 'future': 'in arrivo', 'missed': 'nessun allenamento'}[state]})
    solved = PuzzleAttempt.objects.filter(created_at__date=today, success=True).order_by().values('puzzle_id').distinct().count()
    if not streak:
        message = 'Comincia oggi una nuova serie'
    else:
        message = plural(streak, 'giorno di allenamento', 'giorni di fila')
        if today not in days:
            message += ', non fermarti oggi'
    return {'solved': solved, 'goal': goal, 'reached': solved >= goal, 'percent': min(100, round(100 * solved / goal)),
            'message': message, 'streak': streak, 'week': week, 'min': MIN_GOAL, 'max': MAX_GOAL}


def _puzzle_card(due):
    rated = PuzzleAttempt.objects.filter(rating_after__isnull=False).exists()
    return ((f'{len(due)} da rivedere' if due else 'Nessuno da rivedere') if rated or due else 'Inizia dal primo',
            f'Rating {tactics.current_rating()}' if rated else 'Il rating parte da 1500')


def _opening_card(openings):
    due = sum(len(item['due']) for item in openings)
    if not openings:
        return 'Nessuna apertura', 'Importa le tue linee PGN'
    return (plural(due, 'variante da ripassare', 'varianti da ripassare') if due else 'Tutto ripassato',
            plural(len(openings), 'apertura', 'aperture') + ' in repertorio')


def _mate_card(due):
    from .mate_views import example_hash, lesson_catalog
    schemes = {key for puzzle in due for key in puzzle['themes'].split() if key in PATTERNS}
    saved = set(MateExampleCompletion.objects.values_list('lesson_key', 'example_hash'))
    lessons = list(lesson_catalog().values())
    complete = 0
    following = None
    for lesson in lessons:
        if all((lesson['key'], _drill_hash(lesson['key'], index, example_hash)) in saved for index in range(len(lesson['drills']))):
            complete += 1
        elif following is None:
            following = lesson['title']
    main = plural(len(schemes), 'schema da ripassare', 'schemi da ripassare') if schemes else f'{complete} su {len(lessons)} schemi completati'
    return main, f'Prossimo: {following[0].lower() + following[1:]}' if following else 'Tutti gli schemi completati'


@lru_cache(maxsize=1000)
def _drill_hash(key, index, compute):
    from .mate_views import lesson_catalog
    return compute(lesson_catalog()[key]['drills'][index])


def _endgame_card(endgames):
    if not endgames:
        return 'Nessuna lezione', 'Carica le lezioni di finale'
    open_chapters = [item for item in endgames if item['studied'] < len(item['lines'])]
    if not open_chapters:
        due = sum(len(item['due']) for item in endgames)
        return plural(due, 'posizione da ripassare', 'posizioni da ripassare') if due else 'Tutto ripassato', 'Tutti i capitoli studiati'
    started = [item for item in open_chapters if item['last']]
    item = max(started, key=lambda entry: entry['last'].last_reviewed) if started else open_chapters[0]
    following = next(line for line in item['lines'] if not line.completamenti)
    return f"{item['chapter'].nome}, {item['studied']} su {len(item['lines'])}", f'Prossimo: {_line_name(following)}'


def _games_card():
    # Two plain queries: SQL Server would otherwise have to group by the whole list of moves.
    analysed = dict(GamePositionAnalysis.objects.order_by().values('game_id').annotate(done=Count('id')).values_list('game_id', 'done'))
    total = pending = 0
    for pk, moves in PlayedGame.objects.order_by().values_list('pk', 'moves'):
        if moves:  # An empty list is a saved position, not a game.
            total += 1
            pending += analysed.get(pk, 0) < len(moves) + 1
    if not total:
        return 'Aggiungi la tua prima partita'
    return f'{pending} da rivedere con Stockfish' if pending else f'{plural(total, "partita analizzata", "partite analizzate")}'


def menu_context(request):
    now = timezone.now()
    today = timezone.localdate(now)
    openings, endgames = opening_progress(now), endgame_progress(now)
    due = list(Puzzle.objects.filter(due_at__isnull=False, due_at__lte=now).exclude(issue_report__active=True)
               .order_by('due_at', 'id').values('fen', 'moves', 'themes'))
    started = any(item['last'] for item in openings + endgames) or PuzzleAttempt.objects.exists()

    def item(group, title, route, figure, note, tint):
        return {'group': group, 'title': title, 'url': reverse(route), 'key': route, 'figure': figure, 'note': note, 'tint': tint}
    items = [
        item('training', 'Puzzle', 'tattica', *_puzzle_card(due), 'puzzle'),
        item('training', 'Corsi', 'courses', *courses.card(), 'course'),
        item('training', 'Aperture', 'opening_list', *_opening_card(openings), 'opening'),
        item('training', 'Matti', 'mates_list', *_mate_card(due), 'mate'),
        item('training', 'Finali', 'finali_list', *_endgame_card(endgames), 'endgame'),
        item('tools', 'Le mie partite', 'games_list', _games_card(), '', 'games'),
        item('tools', 'Analisi', 'games_import', '', 'Incolla un PGN o una FEN', 'analysis'),
        item('tools', 'Importa repertorio', 'import_pgn', '', 'Aggiungi linee da un file PGN', 'import'),
    ]
    can_import = not request.account or request.account.is_admin
    if not can_import:
        items.pop()
    return {
        'greeting': f"{greeting(timezone.localtime(now).hour)}, {'riprendiamo' if started else 'iniziamo'}?",
        'resume': resume(openings, endgames, due, can_import), 'daily': daily_goal(clean_goal(request.COOKIES.get(GOAL_COOKIE)), today),
        'menu_items': items, 'training_items': [i for i in items if i['group'] == 'training'], 'tool_items': [i for i in items if i['group'] == 'tools'],
    }
