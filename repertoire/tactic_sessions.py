import json
import re
from datetime import timedelta

from django.core import signing
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import PuzzleAttempt, TacticSession
from . import courses, puzzle_path
from .puzzle_catalog import session_config


def summary(session):
    return {'id': session.pk, 'mode': session.mode, 'total': session.total, 'correct': session.correct,
            'errors': session.errors, 'assisted': session.assisted, 'streak': session.streak,
            'best_streak': session.best_streak, 'ended': session.ended_at is not None}


def session_from_token(token, lock=False):
    payload = signing.loads(token, salt='tactics-session', max_age=7 * 86400)
    qs = TacticSession.objects.select_for_update() if lock else TacticSession.objects
    return qs.get(pk=payload['session'])


@require_POST
def begin(request):
    try:
        payload = json.loads(request.body)
        key = payload.get('key', '')
        if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{32}', key): raise ValueError()
        if payload.get('corso') is not None:
            # A cycle lasts for days: every visit continues the same session.
            session = courses.active_session(payload['corso'])
            if session is None: raise ValueError()
            return JsonResponse({'ok': True, 'session': summary(session),
                'session_token': signing.dumps({'session': session.pk}, salt='tactics-session')})
        if payload.get('percorso') is not None:
            level = puzzle_path.parse_level(payload['percorso'])
            if level is None or not puzzle_path.is_open(level): raise ValueError()
            config = {'mode': puzzle_path.MODE, 'livello': level}
        else:
            config = session_config(payload.get('config') or {})
            if payload.get('bounded') is not True: config.update(count=None, minutes=0)
    except (ValueError, TypeError, AttributeError) as exc:
        return JsonResponse({'ok': False, 'error': 'Sessione non valida.'}, status=400)
    if TacticSession.everyone.filter(pk=key).exists() and not TacticSession.objects.filter(pk=key).exists():
        return JsonResponse({'ok': False, 'error': 'Sessione di un altro utente.'}, status=400)
    session, _ = TacticSession.objects.get_or_create(pk=key, defaults={'mode': config['mode'], 'config': config})
    return JsonResponse({'ok': True, 'session': summary(session),
        'session_token': signing.dumps({'session': session.pk}, salt='tactics-session')})


@require_POST
def finish(request):
    try:
        payload = json.loads(request.body)
        session = session_from_token(payload.get('session_token', ''))
    except (ValueError, TypeError, AttributeError, KeyError, signing.BadSignature, TacticSession.DoesNotExist):
        return JsonResponse({'ok': False, 'error': 'Sessione non valida.'}, status=400)
    if session.ended_at is None and session.mode != courses.MODE:
        session.ended_at = timezone.now()
        session.save(update_fields=['ended_at'])
    return JsonResponse({'ok': True, 'session': summary(session)})


def history(request):
    sessions = TacticSession.objects.order_by('-started_at', '-id')
    selected = get_object_or_404(sessions, pk=request.GET['id']) if request.GET.get('id') else None
    return render(request, 'repertoire/tactics_sessions.html', {'page': Paginator(sessions, 30).get_page(request.GET.get('page')),
        'selected': selected, 'attempts': selected.attempts.select_related('puzzle').order_by('created_at', 'id') if selected else []})


def activity_chart(days=30):
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    rows = (PuzzleAttempt.objects.filter(created_at__date__gte=start, created_at__date__lte=today)
            .annotate(day=TruncDate('created_at')).values('day').annotate(
                total=Count('id'), correct=Count('id', filter=Q(success=True)),
                errors=Count('id', filter=Q(success=False))).order_by('day'))
    indexed = {row['day']: row for row in rows}
    points = []
    for i in range(days):
        day = start + timedelta(days=i)
        value = indexed.get(day, {})
        points.append({'date': day.isoformat(), 'label': day.strftime('%d/%m'),
                       **{k: value.get(k, 0) for k in ('total', 'correct', 'errors')}})
    return {'points': points, 'total': sum(p['total'] for p in points),
            'correct': sum(p['correct'] for p in points), 'errors': sum(p['errors'] for p in points), 'today': points[-1]}
