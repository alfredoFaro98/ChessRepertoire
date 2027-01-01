import json
import tempfile
from uuid import uuid4
from pathlib import Path
from urllib.parse import urlencode
from zipfile import BadZipFile

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Avg, Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_http_methods

from .models import Puzzle, PuzzleAttempt, PuzzleReport, TacticsPreference
from .puzzle_catalog import SessionForm, import_chesscom
from . import puzzle_path, tactics


def setup_form(request):
    preferences = TacticsPreference.objects.order_by('id').first()
    form = SessionForm(request.POST if request.method == 'POST' else None, initial=preferences.config if preferences else {})
    return form, preferences


@require_POST
def start_session(request):
    form, preferences = setup_form(request)
    if not form.is_valid():
        from .views import tattica
        return tattica(request, session_form=form)
    config = form.cleaned_data
    if preferences is None: TacticsPreference.objects.create(config=config)
    else:
        preferences.config = config
        preferences.save(update_fields=['config'])
    params = {k: ('1' if v else '') if isinstance(v, bool) else v for k, v in config.items()}
    params['custom'] = '1'
    params['run'] = uuid4().hex
    return redirect(reverse('tattica_allena') + '?' + urlencode(params))


def path_board(request):
    context = puzzle_path.page_context(puzzle_path.parse_level(request.GET.get('livello')))
    context.update(run=uuid4().hex, has_puzzles=Puzzle.objects.exists())
    return render(request, 'repertoire/puzzle_path.html', context)


def history(request):
    qs = PuzzleAttempt.objects.select_related('puzzle').order_by('-created_at', '-id')
    source, outcome = request.GET.get('source', ''), request.GET.get('outcome', '')
    if source == 'chesscom': qs = qs.filter(puzzle__source='chesscom')
    elif source == 'lichess': qs = qs.exclude(puzzle__source='chesscom')
    if outcome == 'success': qs = qs.filter(success=True, hint_used=False, solution_shown=False)
    elif outcome == 'assisted': qs = qs.filter(hint_used=True) | qs.filter(solution_shown=True)
    elif outcome == 'error': qs = qs.filter(success=False, hint_used=False, solution_shown=False)
    stats = qs.aggregate(total=Count('id'), positions=Count('puzzle__position_key', distinct=True), average=Avg('time_ms'))
    return render(request, 'repertoire/puzzle_history.html', {'page': Paginator(qs, 40).get_page(request.GET.get('page')),
        'stats': stats, 'source': source, 'outcome': outcome, 'average_seconds': round((stats['average'] or 0) / 1000),
        'lichess_rating': tactics.current_rating(), 'chesscom_rating': tactics.current_rating('chesscom'),
        'query': urlencode({k: v for k, v in request.GET.items() if k != 'page'})})


@require_POST
def favorite(request, pk):
    puzzle = get_object_or_404(Puzzle, pk=pk)
    try:
        payload = json.loads(request.body)
        if not isinstance(payload.get('favorite'), bool): raise ValueError()
    except (ValueError, AttributeError):
        return JsonResponse({'ok': False, 'error': 'Preferenza non valida.'}, status=400)
    Puzzle.objects.filter(pk=pk).update(favorite=payload['favorite'])
    return JsonResponse({'ok': True, 'favorite': payload['favorite']})


@require_POST
def report_puzzle(request, pk):
    puzzle = get_object_or_404(Puzzle, pk=pk)
    json_request = request.content_type == 'application/json'
    try:
        if json_request:
            payload = json.loads(request.body)
            active = payload.get('active')
        else:
            payload = request.POST
            if payload.get('active') not in ('0', '1'): raise ValueError()
            active = payload['active'] == '1'
        note = payload.get('note')
        if not isinstance(active, bool) or (note is not None and (not isinstance(note, str) or len(note) > 1000)):
            raise ValueError()
    except (ValueError, AttributeError):
        return JsonResponse({'ok': False, 'error': 'Segnalazione non valida. La nota può avere al massimo 1000 caratteri.'}, status=400)
    report = PuzzleReport.objects.filter(puzzle=puzzle).first()
    if active or report:
        report, _ = PuzzleReport.objects.update_or_create(puzzle=puzzle, defaults={
            'active': active, 'note': note.strip() if note is not None else report.note if report else ''})
    if json_request:
        return JsonResponse({'ok': True, 'reported': active, 'report_note': report.note if report else ''})
    messages.success(request, 'Segnalazione salvata.' if active else 'Flag rimosso: il puzzle è di nuovo disponibile per l’allenamento.')
    return redirect('puzzle_reports')


def reports(request):
    all_reports = request.GET.get('all') == '1'
    items = PuzzleReport.objects.select_related('puzzle').order_by('-updated_at', '-id')
    if not all_reports: items = items.filter(active=True)
    return render(request, 'repertoire/puzzle_reports.html', {'page': Paginator(items, 30).get_page(request.GET.get('page')),
        'all_reports': all_reports, 'active_count': PuzzleReport.objects.filter(active=True).count()})


class CatalogForm(forms.Form):
    catalog = forms.FileField(label='Catalogo (.csv, .zip CSV o campione .json)', required=False)
    limit = forms.IntegerField(label='Numero massimo da aggiungere', min_value=1, max_value=50000, initial=5000)
    min_rating = forms.IntegerField(label='Rating minimo', min_value=0, max_value=5000, initial=0)
    max_rating = forms.IntegerField(label='Rating massimo', min_value=0, max_value=5000, initial=5000)

    def clean_catalog(self):
        file = self.cleaned_data['catalog']
        if not file: return file
        if Path(file.name).suffix.lower() not in ('.csv', '.json', '.zip') or file.size > 300 * 1024 * 1024:
            raise forms.ValidationError('Usa CSV, ZIP CSV o JSON, al massimo 300 MB.')
        return file

    def clean(self):
        data = super().clean()
        if data.get('min_rating', 0) > data.get('max_rating', 5000): raise forms.ValidationError('Intervallo di rating non valido.')
        return data


@require_http_methods(['GET', 'POST'])
def import_catalog(request):
    # Il catalogo è comune: solo un amministratore può ampliarlo.
    if request.account and not request.account.is_admin:
        raise PermissionDenied
    form = CatalogForm(request.POST if request.method == 'POST' else None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        file = form.cleaned_data['catalog']
        cached = settings.BASE_DIR / '.local' / 'catalogs' / 'chesscom-puzzles-csv.zip'
        use_cached = request.POST.get('use_cached') == '1' and cached.is_file()
        if not file and not use_cached:
            form.add_error('catalog', 'Scegli un file oppure usa il catalogo locale già scaricato.')
            return render(request, 'repertoire/puzzle_import.html', {'form': form, 'cached_catalog': cached.is_file()})
        path = None
        try:
            if not use_cached:
                with tempfile.NamedTemporaryFile(suffix=Path(file.name).suffix.lower(), delete=False) as output:
                    path = Path(output.name)
                    for chunk in file.chunks(): output.write(chunk)
            result = import_chesscom(cached if use_cached else path, form.cleaned_data['limit'], form.cleaned_data['min_rating'], form.cleaned_data['max_rating'])
            messages.success(request, f"Catalogo aggiornato: {result['added']} nuovi, {result['duplicates']} duplicati e {result['invalid']} non validi scartati.")
            return redirect('tattica')
        except (ValueError, OSError, BadZipFile) as exc:
            form.add_error(None, 'Importazione interrotta. I blocchi già importati restano disponibili; riprovare non li duplica. ' + str(exc))
        finally:
            if path: path.unlink(missing_ok=True)
    return render(request, 'repertoire/puzzle_import.html', {'form': form,
        'cached_catalog': (settings.BASE_DIR / '.local' / 'catalogs' / 'chesscom-puzzles-csv.zip').is_file()})
