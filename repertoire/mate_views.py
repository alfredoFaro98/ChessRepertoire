"""Checkmate collection and verified, unrated teaching examples."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path

import chess
import chess.svg
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from . import tactics
from .mate_catalog import ALIASES, EXTRA_PATTERNS, LENGTHS, PATTERNS
from .models import MateExampleCompletion, PuzzleAttempt

DATA_DIR = Path(__file__).parent / 'data'


@lru_cache(maxsize=1)
def lesson_catalog():
    catalog = {}
    originals = json.loads((DATA_DIR / 'mates-lessons.json').read_text(encoding='utf-8'))
    for item in originals:
        if item['key'] in EXTRA_PATTERNS:
            title, plan, signals, error, level = EXTRA_PATTERNS[item['key']]
            catalog[item['key']] = dict(item, title=title, plan=plan, signals=signals,
                                       error=error, level=level, theme='')
        else:
            level = 'Avanzato' if item['key']=='bishopKnight' else 'Intermedio' if item['key'] in ('bishopPair','legalMate') else 'Base'
            catalog[item['key']] = dict(item, level=level, theme='')
    rows = json.loads((DATA_DIR / 'mates-puzzles.json').read_text(encoding='utf-8'))
    for key in list(PATTERNS) + list(LENGTHS):
        candidates = [row for row in rows if key in row['Themes'].split()]
        candidates.sort(key=lambda row: (len(row['Moves'].split()), int(row['Rating']), row['PuzzleId']))
        # Three different games, from the shortest line to the longest one.
        selected = [candidates[0], candidates[len(candidates)//2], candidates[-1]]
        if key in PATTERNS:
            title, plan, signals, error, level = PATTERNS[key]
            group = 'Schemi di matto'
        else:
            title, plan = LENGTHS[key]
            signals = ['Esamina gli scacchi e tutte le risposte legali.']
            error, level, group = 'Non fermarti alla prima difesa: controlla le alternative.', 'Progressivo', 'Calcolo del matto'
        drills = []
        for row in selected:
            board = chess.Board(row['FEN'])
            moves = row['Moves'].split()
            board.push_uci(moves[0])
            drills.append({'fen':board.fen(), 'moves':moves[1:],
                           'source':f"https://lichess.org/training/{row['PuzzleId']}"})
        catalog[key] = {'key':key, 'title':title, 'plan':plan, 'signals':signals, 'error':error,
                        'level':level, 'group':group, 'theme':key,
                        'drills':drills}
    for key, lesson in catalog.items():
        lesson['aliases'] = ALIASES.get(key, [])
    return catalog


def example_data(lesson, example=0):
    drill = lesson['drills'][example]
    board = chess.Board(drill['fen'])
    if not board.is_valid():
        raise ValueError('Esempio non valido.')
    frames = [board.fen()]
    sans = []
    for uci in drill['moves']:
        move = board.parse_uci(uci)
        sans.append(board.san(move))
        board.push(move)
        frames.append(board.fen())
    if not board.is_checkmate():
        raise ValueError('La dimostrazione deve terminare in matto.')
    return {'frames':frames, 'sans':sans, 'moves':drill['moves'], 'practiceFen':frames[-2],
            'orientation':'white' if chess.Board(frames[-2]).turn else 'black',
            'source':drill.get('source','')}


def example_hash(drill):
    # Identity follows the content, not its index: reordering examples must not
    # transfer a completion to a new position, and editing notes must preserve it.
    content=[chess.Board(drill['fen']).fen(),drill['moves']]
    return hashlib.sha256(json.dumps(content,separators=(',',':')).encode()).hexdigest()


def example_progress():
    saved={}
    for key,fingerprint in MateExampleCompletion.objects.values_list('lesson_key','example_hash'):
        saved.setdefault(key,set()).add(fingerprint)
    progress={}
    for key,lesson in lesson_catalog().items():
        completed=[index for index,drill in enumerate(lesson['drills']) if example_hash(drill) in saved.get(key,set())]
        total=len(lesson['drills'])
        progress[key]={'completed':len(completed),'total':total,'indices':completed,
                       'percent':round(100*len(completed)/total)}
    return progress


def training_progress():
    """Count distinct puzzles by their latest attempt; hints never count as solved."""
    queryset = tactics.puzzle_queryset('matti')
    latest = {}
    attempts = PuzzleAttempt.objects.filter(puzzle_id__in=queryset.values('pk')).order_by(
        'puzzle_id', '-created_at', '-id'
    ).values('puzzle_id', 'success', 'hint_used', 'solution_shown', 'time_ms')
    for attempt in attempts:
        latest.setdefault(attempt['puzzle_id'], attempt)

    def empty():
        return {'total':0, 'seen':0, 'solved':0, 'due':0, 'times':[]}

    overall = empty()
    by_theme = {key:empty() for key in list(PATTERNS) + list(LENGTHS)}
    now = timezone.now()
    for puzzle_id, tags, due_at in queryset.values_list('pk','themes','due_at'):
        attempt = latest.get(puzzle_id)
        clean = bool(attempt and attempt['success'] and not attempt['hint_used'] and not attempt['solution_shown'])
        buckets = [overall] + [by_theme[key] for key in set(tags.split()) & by_theme.keys()]
        for stats in buckets:
            stats['total'] += 1
            stats['seen'] += int(attempt is not None)
            stats['solved'] += int(clean)
            stats['due'] += int(due_at is not None and due_at <= now)
            if clean and attempt['time_ms']:
                stats['times'].append(attempt['time_ms'])
    for stats in [overall] + list(by_theme.values()):
        times = stats.pop('times')
        stats['mean_seconds'] = round(sum(times)/len(times)/1000) if times else None
        stats['percent'] = round(100*stats['solved']/stats['total']) if stats['total'] else 0
    return overall, by_theme


def card_data(lesson, progress, examples):
    data = example_data(lesson)
    board = chess.Board(data['practiceFen'])
    preview = chess.svg.board(board, size=240, coordinates=False,
                             orientation=board.turn, colors={'square light':'#eeeed2', 'square dark':'#769656'})
    stats = progress.get(lesson['theme'])
    return dict(lesson, preview=mark_safe(preview), count=stats['total'] if stats else 0,
                progress=stats, examples=len(lesson['drills']), example_progress=examples[lesson['key']])


def mates_list(request):
    progress, by_theme = training_progress()
    examples=example_progress()
    grouped = {}
    for lesson in lesson_catalog().values():
        grouped.setdefault(lesson['group'],[]).append(card_data(lesson,by_theme,examples))
    order = ['Schemi di matto', 'Matti classici in apertura', 'Tecniche elementari', 'Calcolo del matto']
    return render(request,'repertoire/mates_list.html', {
        'groups':[{'title':title,'items':grouped[title]} for title in order],
        'pattern_count':len(PATTERNS)+len(EXTRA_PATTERNS), 'topic_count':len(lesson_catalog()),
        'puzzle_count':progress['total'], 'due_count':progress['due'], 'progress':progress,
        'example_count':sum(len(lesson['drills']) for lesson in lesson_catalog().values()),
        'completed_example_count':sum(item['completed'] for item in examples.values()),
    })


@ensure_csrf_cookie
def mate_detail(request, key):
    lesson = lesson_catalog().get(key)
    if not lesson:
        raise Http404('Schema di matto non trovato.')
    try:
        example = int(request.GET.get('esempio','0'))
    except ValueError:
        example = 0
    example = max(0,min(len(lesson['drills'])-1,example))
    progress=example_progress()[key]
    data=example_data(lesson,example)
    data.update(completionUrl=reverse('mate_example_complete',args=[key,example]),
                exampleHash=example_hash(lesson['drills'][example]),lessonKey=key,exampleNumber=example+1,
                completed=example in progress['indices'],completedCount=progress['completed'],examplesTotal=progress['total'])
    return render(request,'repertoire/mate_detail.html', {
        'lesson':lesson, 'example':example, 'example_numbers':range(len(lesson['drills'])),
        'lesson_data':data,'example_progress':progress,
        'count':tactics.puzzle_queryset('matti').filter(themes__contains=tactics.theme_filter_value(key)).count() if lesson['theme'] else 0,
    })


@require_POST
def mate_example_complete(request, key, example):
    lesson=lesson_catalog().get(key)
    if not lesson or not 0<=example<len(lesson['drills']):
        raise Http404('Esempio non trovato.')
    try:
        payload=json.loads(request.body)
        if not isinstance(payload,dict) or not isinstance(payload.get('move'),str):
            raise ValueError()
    except (ValueError,UnicodeDecodeError):
        return JsonResponse({'ok':False,'error':'Invia la mossa della prova finale.'},status=400)
    fingerprint=example_hash(lesson['drills'][example])
    if payload.get('example_hash')!=fingerprint:
        return JsonResponse({'ok':False,'error':'Questo esempio è cambiato. Ricarica la pagina.'},status=409)
    board=chess.Board(example_data(lesson,example)['practiceFen'])
    try:
        move=chess.Move.from_uci(payload['move'])
        if move not in board.legal_moves:
            raise ValueError()
        board.push(move)
    except ValueError:
        return JsonResponse({'ok':False,'error':'La mossa non è legale nella prova finale.'},status=400)
    if not board.is_checkmate():
        return JsonResponse({'ok':False,'error':'La mossa deve concludere la prova con scacco matto.'},status=400)
    _,created=MateExampleCompletion.objects.get_or_create(lesson_key=key,example_hash=fingerprint)
    progress=example_progress()[key]
    return JsonResponse({'ok':True,'created':created,'completed':True,
                         'completed_count':progress['completed'],'total_examples':progress['total']})
