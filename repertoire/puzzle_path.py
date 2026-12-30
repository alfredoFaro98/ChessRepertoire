"""Percorso: puzzles arranged as a board game, one puzzle per square.

Nothing is stored apart from the ordinary attempts. A game on the path is a TacticSession with
mode 'percorso' and its level in the configuration; the position on every board is
obtained by replaying those attempts in order, so there is no second copy to keep in sync.
"""
from .models import PuzzleAttempt, TacticSession
from .puzzle_catalog import select_custom, session_config

MODE = 'percorso'
TIERS = (('P', 'Pedone'), ('N', 'Cavallo'), ('B', 'Alfiere'), ('R', 'Torre'), ('Q', 'Donna'), ('K', 'Re'))
LEVELS_PER_TIER = 5
LEVELS = len(TIERS) * LEVELS_PER_TIER
SQUARES = 12
COLUMNS = 4
JUMPS = (3, 8)  # Solved without errors, the pawn skips the following square.
FIRST_RATING, LEVEL_STEP, SQUARE_STEP, FINAL_BONUS = 500, 75, 6, 60


def level_rating(level):
    return FIRST_RATING + (level - 1) * LEVEL_STEP


def square_rating(level, square):
    return level_rating(level) + (square - 1) * SQUARE_STEP + (FINAL_BONUS if square == SQUARES else 0)


def tier(level):
    piece, name = TIERS[(level - 1) // LEVELS_PER_TIER]
    return {'piece': piece, 'name': name}


def parse_level(value):
    try:
        level = int(value)
    except (TypeError, ValueError):
        return None
    return level if 1 <= level <= LEVELS else None


def stars_for(errors):
    return 3 if not errors else 2 if errors <= 2 else 1


def _new_run(game):
    game.update(position=0, errors=0, slipped=False, skipped=[])


def play(game, success):
    """Apply one attempt to the board and describe the move."""
    if game['position'] >= SQUARES:
        _new_run(game)
    square = game['position'] + 1
    jump = False
    if success:
        jump = square in JUMPS and not game['slipped']
        game['position'] = square + int(jump)
        if jump:
            game['skipped'].append(square + 1)
        game['slipped'] = False
        if game['position'] == SQUARES:
            game['stars'] = max(game['stars'], stars_for(game['errors']))
    else:
        game['errors'] += 1
        game['slipped'] = True
    if game['position'] == SQUARES:
        message = 'Livello completato!'
    elif jump:
        message = f'Salto del cavallo! Vai alla casella {game["position"] + 1}.'
    elif success:
        message = f'Avanti: casella {game["position"] + 1}.'
    else:
        message = f'Resti sulla casella {square}: riprova con un altro puzzle.'
    game['message'] = message


def new_game():
    game = {'stars': 0, 'message': ''}
    _new_run(game)
    return game


def progress():
    """Boards by level, and the level played most recently."""
    levels = {pk: parse_level((config or {}).get('livello'))
              for pk, config in TacticSession.objects.filter(mode=MODE).values_list('pk', 'config')}
    games, last = {}, None
    rows = PuzzleAttempt.objects.filter(session__mode=MODE).order_by('created_at', 'id').values_list('session_id', 'success')
    for session_id, success in rows:
        level = levels.get(session_id)
        if level is None:
            continue
        play(games.setdefault(level, new_game()), success)
        last = level
    return games, last


def last_rating():
    return (PuzzleAttempt.objects.filter(rating_after__isnull=False).order_by('-created_at', '-id')
            .values_list('rating_after', flat=True).first())


def highest_open(games, rating):
    """Levels below the player's strength are open; finishing one opens the next."""
    suited = 1 if rating is None else (rating - FIRST_RATING) // LEVEL_STEP + 1
    reached = max([level + int(game['stars'] > 0) for level, game in games.items()], default=1)
    return max(1, min(LEVELS, max(suited, reached)))


def current_level(games, last, top):
    if last is None:
        return top
    finished = games[last]['position'] == SQUARES
    return min(LEVELS, last + 1) if finished else last


def board(level, game=None, restart=False):
    """Public state of a level, used by the pages and by the training API."""
    game = game or new_game()
    if restart and game['position'] >= SQUARES:
        game = {**game}
        _new_run(game)
    position = game['position']
    squares = []
    for number in range(1, SQUARES + 1):
        state = ('skipped' if number in game['skipped'] else 'done' if number <= position
                 else 'current' if number == position + 1 else 'todo')
        squares.append({'number': number, 'state': state, 'kind': 'final' if number == SQUARES else 'jump' if number in JUMPS else ''})
    return {'level': level, 'tier': tier(level), 'rating': level_rating(level), 'position': position, 'total': SQUARES,
            'square': min(SQUARES, position + 1), 'errors': game['errors'], 'stars': game['stars'],
            'run_stars': stars_for(game['errors']) if position == SQUARES else 0,
            'completed': position == SQUARES, 'message': game['message'], 'squares': squares,
            'next_level': level + 1 if level < LEVELS else None}


def session_level(session):
    return parse_level((session.config or {}).get('livello')) if session and session.mode == MODE else None


def session_board(session, restart=False):
    level = session_level(session)
    return board(level, progress()[0].get(level), restart) if level else None


def is_open(level):
    return level <= highest_open(progress()[0], last_rating())


def select(level, exclude=()):
    """An unseen puzzle close to the difficulty of the square; the range widens only when it runs out."""
    target = square_rating(level, session_square(level))
    for mode in ('nuovi', 'consolidamento'):
        for width in (30, 100, 300, 5000):
            config = session_config({'mode': mode, 'adaptive': False, 'cooldown': 0 if mode == 'nuovi' else 1,
                                     'min_rating': max(0, target - width), 'max_rating': min(5000, target + width)})
            puzzle, _ = select_custom(config, exclude_ids=exclude)
            if puzzle:
                return puzzle
    return None


def session_square(level):
    return board(level, progress()[0].get(level), restart=True)['square']


def _segment(index):
    """SVG line between square `index` and the next one, on a 100-unit grid climbing from the bottom."""
    def centre(number):
        row, column = divmod(number - 1, COLUMNS)
        x = column if row % 2 == 0 else COLUMNS - 1 - column
        return x * 100 + 50, (SQUARES // COLUMNS - 1 - row) * 100 + 50
    (x1, y1), (x2, y2) = centre(index), centre(index + 1)
    if y1 == y2:
        return f'M{x1} {y1}L{x2} {y2}'
    bend = x1 + (50 if x1 > COLUMNS * 50 else -50)
    return f'M{x1} {y1}C{bend} {y1} {bend} {y2} {x2} {y2}'


def page_context(selected=None):
    games, last = progress()
    rating = last_rating()
    top = highest_open(games, rating)
    current = min(top, current_level(games, last, top))
    level = selected if selected and selected <= top else current
    state = board(level, games.get(level))
    for square in state['squares']:
        row, column = divmod(square['number'] - 1, COLUMNS)
        square['row'] = SQUARES // COLUMNS - row
        square['column'] = column + 1 if row % 2 == 0 else COLUMNS - column
        square['label'] = f'Casella {square["number"]}' + {'jump': ', casella del cavallo', 'final': ', traguardo', '': ''}[square['kind']] + \
            {'done': ': superata', 'skipped': ': saltata', 'current': ': sei qui', 'todo': ''}[square['state']]
    tiers = []
    for index, (piece, name) in enumerate(TIERS):
        first = index * LEVELS_PER_TIER + 1
        items = [{'number': n, 'rating': level_rating(n), 'open': n <= top, 'stars': games[n]['stars'] if n in games else 0,
                  'started': n in games and 0 < games[n]['position'] < SQUARES, 'selected': n == level}
                 for n in range(first, first + LEVELS_PER_TIER)]
        tiers.append({'piece': piece, 'name': name, 'levels': items, 'open': first <= top,
                      'stars': sum(item['stars'] for item in items), 'max_stars': 3 * LEVELS_PER_TIER})
    return {'path': state, 'tiers': tiers, 'current_level': current, 'top_level': top, 'player_rating': rating,
            'segments': [{'d': _segment(n), 'done': n < state['square'] or state['completed']} for n in range(1, SQUARES)],
            'jumps': JUMPS, 'last_level': LEVELS}


def summary():
    """The board to resume, for the Puzzle page."""
    games, last = progress()
    top = highest_open(games, last_rating())
    level = min(top, current_level(games, last, top))
    return board(level, games.get(level), restart=True)
