from uuid import uuid4

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import courses


def _course(key):
    if key not in courses.COURSES:
        raise Http404('Corso inesistente.')
    return key


def course_list(request):
    items = []
    for key, course in courses.COURSES.items():
        rows = courses.sessions(key)
        items.append({**course, 'cycle': courses.cycle_state(rows[-1]) if rows else None})
    return render(request, 'repertoire/courses.html', {'courses': items})


def course_detail(request, key):
    return render(request, 'repertoire/course_detail.html', {**courses.page_context(_course(key)), 'run': uuid4().hex})


@require_POST
def course_enrol(request, key):
    _course(key)
    size, difficulty = request.POST.get('size', ''), request.POST.get('difficulty', '')
    if not size.isdigit() or int(size) not in courses.SIZES or difficulty not in courses.DIFFICULTIES:
        messages.error(request, 'Scegli quanti puzzle vuoi e la difficoltà.')
        return redirect('course_detail', key)
    if courses.active_session(key) and request.POST.get('replace') != '1':
        messages.error(request, 'Hai già una serie in corso.')
        return redirect('course_detail', key)
    session = courses.enrol(key, int(size), difficulty)
    if session is None:
        messages.error(request, 'Non ci sono abbastanza puzzle nuovi: importa un catalogo dalla pagina Puzzle.')
    elif len(session.config['puzzles']) < int(size):
        messages.info(request, f"Ho trovato solo {len(session.config['puzzles'])} puzzle nuovi: la serie è più corta.")
    return redirect('course_detail', key)


@require_POST
def course_next_cycle(request, key):
    if courses.next_cycle(_course(key)) is None:
        messages.error(request, 'Il ciclo successivo si apre quando finisci quello in corso.')
    return redirect('course_detail', key)
