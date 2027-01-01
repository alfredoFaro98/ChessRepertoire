"""Corsi: a fixed series of puzzles repeated in shorter and shorter cycles.

A cycle is a TacticSession with mode 'corso'; its configuration keeps the course, the cycle
number and the ordered puzzle ids. Progress comes from the ordinary attempts of that
session, so there is no extra table and rating, history and reviews keep working.
"""
import random
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from . import tactics
from .models import Puzzle, PuzzleAttempt, PuzzleReport, TacticSession
from .puzzle_path import last_rating

MODE = 'corso'
WOODPECKER = 'woodpecker'
COURSES = {WOODPECKER: {'key': WOODPECKER, 'title': 'Metodo Woodpecker',
                        'text': 'Una serie di puzzle ripetuta in cicli sempre più veloci, finché le combinazioni ti saltano all’occhio.'}}
CYCLE_DAYS = (28, 14, 7, 4, 2, 1, 1)
SIZES = (50, 100, 250, 500)
DEFAULT_SIZE = 250
MIN_SIZE = 10
BANDS = 10
START_RATING = 1200
# Distance from the player's rating of the first and of the last puzzle of the series.
DIFFICULTIES = {'comoda': ('Comoda', -600, -200), 'giusta': ('Giusta', -400, 0), 'tosta': ('Tosta', -200, 200)}
WARMUP_PUZZLES = 5


def rating_range(difficulty, rating=None):
    _, low, high = DIFFICULTIES[difficulty]
    rating = START_RATING if rating is None else rating
    low = max(300, rating + low)
    return low, max(low + 200, rating + high)


def _band(low, high, amount, used_ids, used_keys):
    """Unseen puzzles from one rating band, read as one block instead of ordering the whole catalogue."""
    pool = (tactics.unseen(Puzzle._base_manager).filter(rating__gte=low, rating__lte=high)
            .exclude(issue_report__active=True).order_by('id'))
    count, block = pool.count(), min(1000, amount * 8 + 50)
    start = random.randrange(max(1, count - block + 1))
    rows = [row for row in pool.values_list('id', 'position_key', 'rating')[start:start + block] if row[0] not in used_ids]
    keys = {row[1] for row in rows if row[1]}
    seen = set(Puzzle._base_manager.filter(pk__in=tactics.attempted_ids(), position_key__in=keys).values_list('position_key', flat=True)) if keys else set()
    random.shuffle(rows)
    chosen = []
    for pk, key, rating in rows:
        if len(chosen) == amount:
            break
        if key and (key in seen or key in used_keys):
            continue
        used_ids.add(pk)
        used_keys.add(key)
        chosen.append((rating, pk))
    return chosen


def build_series(size, difficulty, rating=None):
    """Puzzle ids from the easiest band to the hardest; the range widens only when it is not enough."""
    low, high = rating_range(difficulty, rating)
    ids, keys, chosen = set(), set(), []
    for index in range(BANDS):
        amount = size * (index + 1) // BANDS - size * index // BANDS
        start = low + (high - low) * index // BANDS
        chosen += _band(start, low + (high - low) * (index + 1) // BANDS, amount, ids, keys)
    for margin in (0, 200, 500, 5000):
        if len(chosen) >= size:
            break
        chosen += _band(max(0, low - margin), high + margin, size - len(chosen), ids, keys)
    return [pk for _, pk in sorted(chosen)]


def sessions(course):
    """Cycles of the current series, oldest first."""
    rows = [s for s in TacticSession.objects.filter(mode=MODE).order_by('started_at', 'id')
            if (s.config or {}).get('corso') == course]
    series = rows[-1].config.get('serie') if rows else None
    return [s for s in rows if s.config.get('serie') == series]


def cycle_state(session):
    ids = session.config.get('puzzles') or []
    first = {}
    rows = session.attempts.order_by('created_at', 'id').values_list('puzzle_id', 'success', 'time_ms', 'created_at')
    for pk, success, time_ms, created in rows:
        first.setdefault(pk, (success, time_ms or 0, created))
    pending = [pk for pk in ids if pk not in first]
    if pending:
        available = set(Puzzle.objects.filter(pk__in=pending).values_list('pk', flat=True))
        available -= set(PuzzleReport.objects.filter(active=True, puzzle_id__in=pending).values_list('puzzle_id', flat=True))
        pending = [pk for pk in pending if pk in available]
    done = [first[pk] for pk in ids if pk in first]
    correct = sum(success for success, _, _ in done)
    dates = [timezone.localdate(created) for _, _, created in done]
    number = session.config.get('ciclo', 1)
    total = len(done) + len(pending)
    return {'number': number, 'target': CYCLE_DAYS[min(number, len(CYCLE_DAYS)) - 1], 'total': total, 'done': len(done),
            'correct': correct, 'accuracy': round(100 * correct / len(done)) if done else None,
            'percent': 100 * len(done) // total if total else 0, 'seconds': sum(t for _, t, _ in done) // 1000,
            'first_day': min(dates) if dates else None, 'last_day': max(dates) if dates else None,
            'days': (max(dates) - min(dates)).days + 1 if dates else 0,
            'completed': not pending, 'pending': pending, 'wrong': [pk for pk in ids if pk in first and not first[pk][0]]}


def method_finished(state):
    """The series ends when a repetition fits in one day, or after the last cycle."""
    return state['completed'] and (state['number'] >= len(CYCLE_DAYS) or state['number'] > 1 and state['days'] == 1)


def active_session(course):
    rows = sessions(course)
    return rows[-1] if rows and rows[-1].ended_at is None else None


def _create(course, number, series, puzzles):
    return TacticSession.objects.create(id=uuid4().hex, mode=MODE, config={
        'corso': course, 'serie': series, 'ciclo': number, 'puzzles': puzzles})


def enrol(course, size, difficulty):
    puzzles = build_series(size, difficulty, last_rating())
    if len(puzzles) < MIN_SIZE:
        return None
    with transaction.atomic():
        current = active_session(course)
        if current:
            current.ended_at = timezone.now()
            current.save(update_fields=['ended_at'])
        return _create(course, 1, uuid4().hex, puzzles)


def next_cycle(course):
    """Open the following cycle once; pressing the button twice does not open two."""
    with transaction.atomic():
        rows = sessions(course)
        if not rows:
            return None
        last = TacticSession.objects.select_for_update().get(pk=rows[-1].pk)
        state = cycle_state(last)
        if not state['completed'] or method_finished(state):
            return None
        config = last.config
        return _create(course, state['number'] + 1, config['serie'], config['puzzles'])


def close_if_done(session):
    if session and session.mode == MODE and session.ended_at is None and cycle_state(session)['completed']:
        session.ended_at = timezone.now()
        session.save(update_fields=['ended_at'])


def select(session):
    """The first exercise of the cycle not answered yet: the order is always the same."""
    pending = cycle_state(session)['pending']
    if not pending:
        close_if_done(session)
        return None
    return Puzzle.objects.get(pk=pending[0])


def public_state(session):
    """What the training page needs."""
    if not session or session.mode != MODE:
        return None
    state = cycle_state(session)
    return {key: state[key] for key in ('number', 'total', 'done', 'correct', 'percent', 'completed')} | {
        'course': session.config.get('corso'), 'title': COURSES[session.config['corso']]['title'],
        'exercise': min(state['total'], state['done'] + 1), 'finished': method_finished(state)}


def clock(seconds):
    hours, minutes = divmod(round(seconds / 60), 60)
    return f'{hours} h {minutes:02d} min' if hours else f'{minutes} min' if minutes else f'{seconds} s'


def _sentence(text):
    return text if not text or text[-1] in '.?!' else text + '.'


def warmup(rating):
    done = {(config or {}).get('tema') for config in TacticSession.objects.filter(mode='nuovi', total__gte=WARMUP_PUZZLES)
            .values_list('config', flat=True)}
    top = (START_RATING if rating is None else rating) + 200
    return [{'key': key, 'name': tactics.THEMES[key]['nome'], 'text': tactics.THEMES[key]['descrizione'],
             'signal': _sentence((tactics.THEMES[key].get('segnali') or [''])[0]), 'done': key in done, 'max_rating': top}
            for key in tactics.STARTER_THEMES]


def pace(state, today):
    """How many exercises a day keep the cycle within its target."""
    remaining = len(state['pending'])
    left = max(1, state['target'] - ((today - state['first_day']).days if state['first_day'] else 0))
    late = bool(state['first_day']) and (today - state['first_day']).days >= state['target']
    return {'per_day': -(-remaining // left), 'days_left': left, 'late': late}


def page_context(course):
    today, rating = timezone.localdate(), last_rating()
    rows = sessions(course)
    states = [cycle_state(s) for s in rows]
    context = {'course': COURSES[course], 'warmup': warmup(rating), 'rating': rating, 'warmup_puzzles': WARMUP_PUZZLES,
               'sizes': [{'value': n, 'per_day': -(-n // CYCLE_DAYS[0]), 'selected': n == DEFAULT_SIZE} for n in SIZES],
               'difficulties': [{'value': key, 'name': value[0], 'range': rating_range(key, rating), 'selected': key == 'giusta'}
                                for key, value in DIFFICULTIES.items()]}
    context['warmup_done'] = sum(item['done'] for item in context['warmup'])
    by_number = {state['number']: state for state in states}
    context['cycles'] = [{'number': n, 'target': days, 'state': by_number.get(n),
                          'time': clock(by_number[n]['seconds']) if n in by_number and by_number[n]['done'] else ''}
                         for n, days in enumerate(CYCLE_DAYS, 1)]
    if not states:
        return context
    current = states[-1]
    context.update(cycle=current, exercise=current['done'] + 1, finished=method_finished(current), pace=pace(current, today),
                   rest=current['completed'] and current['last_day'] == today,
                   next_target=CYCLE_DAYS[min(current['number'], len(CYCLE_DAYS) - 1)])
    wrong = Puzzle.objects.in_bulk(current['wrong'])
    numbers = {pk: i for i, pk in enumerate(rows[-1].config.get('puzzles') or [], 1)}
    context['wrong'] = [{'id': pk, 'number': numbers[pk], 'rating': wrong[pk].rating} for pk in current['wrong'] if pk in wrong]
    return context


def card():
    """Figure and note for the main menu."""
    session = next((s for s in TacticSession.objects.filter(mode=MODE).order_by('-started_at', '-id')[:1]), None)
    if session is None:
        return 'Metodo Woodpecker', 'Scegli la tua serie di puzzle'
    state = cycle_state(session)
    if method_finished(state):
        return 'Woodpecker completato', 'Puoi iniziare una nuova serie'
    if state['completed']:
        return f"Ciclo {state['number']} completato", f"Prossimo: ciclo {state['number'] + 1}"
    return f"Woodpecker, ciclo {state['number']}", f"{state['done']} esercizi su {state['total']}"
