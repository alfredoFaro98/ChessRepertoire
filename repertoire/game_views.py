import json

import chess
from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST, require_http_methods

from . import games
from .models import PlayedGame, GamePositionAnalysis


class GameImportForm(forms.Form):
    pgn_text = forms.CharField(label='Incolla una partita PGN o una posizione FEN', required=False, widget=forms.Textarea(attrs={'rows':10, 'placeholder':'PGN: [Event "..."] e mosse della partita\n\nFEN: r1b1r1k1/p2p2pp/3q4/1ppP1p2/N1R1n3/1P1QPN2/1P4PP/R5K1 w - b6 0 22'}))
    pgn_file = forms.FileField(label='Oppure carica un file .pgn, .fen o .txt', required=False, widget=forms.ClearableFileInput(attrs={'accept':'.pgn,.fen,.txt'}))
    position_title = forms.CharField(label='Titolo della posizione FEN (facoltativo)', max_length=200, required=False)
    player_side = forms.ChoiceField(label='Con quale colore giocavi?', required=False, choices=[('', 'Da scegliere / osservatore'), ('w','Bianco'), ('b','Nero')])
    nickname = forms.CharField(label='Il tuo nickname (facoltativo, utile per importazioni multiple)', max_length=200, required=False)

    def clean(self):
        data = super().clean()
        text = data.get('pgn_text') or ''
        upload = data.get('pgn_file')
        if not text and upload:
            if upload.size > games.MAX_IMPORT_BYTES: raise forms.ValidationError('Il file deve essere al massimo di 2 MB.')
            try: text = upload.read(games.MAX_IMPORT_BYTES+1).decode('utf-8-sig')
            except UnicodeDecodeError: raise forms.ValidationError('Salva il PGN in formato UTF-8 e riprova.')
        try: data['games'] = games.parse_import(text,data.get('position_title') or '')
        except (ValueError, ValidationError) as exc: raise forms.ValidationError(str(exc))
        return data


def body(request):
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict): raise ValueError()
        return data
    except (ValueError, UnicodeDecodeError):
        raise ValueError('Richiesta non valida.')


def error_response(exc):
    return JsonResponse({'ok':False,'error':str(exc)},status=400)


def games_list(request):
    from .game_archive import archive_preview
    query = request.GET.get('q','').strip()[:200]
    items = PlayedGame.objects.annotate(position_count=Count('analyses', distinct=True)).order_by('-created_at','-id').prefetch_related(
        Prefetch('analyses',queryset=GamePositionAnalysis.objects.only('game_id','ply','cp','mate','engine'),to_attr='archive_analyses'))
    if query: items = items.filter(Q(white__icontains=query) | Q(black__icontains=query) | Q(notes__icontains=query) | Q(pgn__icontains=query))
    result = request.GET.get('result','')
    if result in {'1-0','0-1','1/2-1/2','*'}: items = items.filter(result=result)
    page = Paginator(items,20).get_page(request.GET.get('page'))
    for game in page:
        game.position_total = len(game.moves)+1
        game.progress = round(100*game.position_count/game.position_total)
        game.archive=archive_preview(game,game.archive_analyses)
    return render(request,'repertoire/games_list.html',{'page':page,'query':query,'result':result,
        'total_games':PlayedGame.objects.count()})


def games_import(request):
    form = GameImportForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        imported, duplicates = [], 0
        with transaction.atomic():
            for values in form.cleaned_data['games']:
                nickname = form.cleaned_data['nickname'].casefold()
                side = form.cleaned_data['player_side']
                if nickname:
                    side = 'w' if nickname == values['white'].casefold() else 'b' if nickname == values['black'].casefold() else ''
                if not values['moves'] and not side:
                    side = 'w' if chess.Board(values['start_fen']).turn else 'b'
                game, created = PlayedGame.objects.get_or_create(fingerprint=values['fingerprint'], defaults=dict(values,player_side=side))
                imported.append(game.pk)
                duplicates += int(not created)
        if len(imported) == 1:
            return redirect(reverse('game_detail', args=[imported[0]]) + ('?duplicate=1' if duplicates else '?imported=1'))
        return render(request,'repertoire/games_import.html',{'form':GameImportForm(),'imported':len(imported)-duplicates,'duplicates':duplicates,'finished':True})
    return render(request,'repertoire/games_import.html',{'form':form})


@require_http_methods(['GET', 'POST'])
def game_delete(request, pk):
    return_url = reverse('games_list')
    if request.GET:
        return_url += '?' + request.GET.urlencode()
    if request.method == 'POST':
        if request.POST.get('confirm') != 'delete':
            return HttpResponse('Conferma la cancellazione dalla pagina della partita.', status=400)
        with transaction.atomic():
            game = get_object_or_404(PlayedGame.objects.select_for_update(), pk=pk)
            title = game.display_title
            game.delete()
        messages.success(request, f'Eliminata: {title}.')
        return redirect(return_url)
    game = get_object_or_404(PlayedGame, pk=pk)
    return render(request, 'repertoire/game_delete.html', {
        'game': game, 'return_url': return_url,
        'analysis_count': game.analyses.count(),
    })


def rating_value(value):
    value = str(value or '').strip()
    return int(value) if value.isdecimal() and 0 < int(value) <= 5000 else None


def game_data(game):
    frames, _ = games.game_frames(game)
    analyses = list(game.analyses.all())
    return {'id':game.pk,'is_position':game.is_position,'engine_name':games.CURRENT_ENGINE,'frames':frames,'moves':games.review_moves(game,{a.ply:games.analysis_payload(a) for a in analyses}),
            'analyses':[games.analysis_payload(a) for a in analyses], 'side':game.player_side,
            'players': {side: {'name': name, 'rating': rating_value(game.headers.get(tag))}
                        for side, name, tag in [('w', game.white, 'WhiteElo'), ('b', game.black, 'BlackElo')]}}


@ensure_csrf_cookie
def game_detail(request, pk):
    game = get_object_or_404(PlayedGame,pk=pk)
    return render(request,'repertoire/game_detail.html',{'game':game,'game_data':game_data(game),
        'position_repertoire_message':games.repertoire_match(game)['message'] if game.is_position else '',
        'game_urls':{'analysis':reverse('game_analysis',args=[pk]),
                     'settings':reverse('game_settings',args=[pk]),'worker':static(games.ENGINE_WORKER)}})


@require_POST
def game_settings(request, pk):
    game = get_object_or_404(PlayedGame,pk=pk)
    try:
        data = body(request)
        side, notes = data.get('side',''), data.get('notes','')
        if side not in ('','w','b') or not isinstance(notes,str) or len(notes)>20000: raise ValueError('Colore o note non validi.')
        game.player_side, game.notes = side, notes
        game.save(update_fields=['player_side','notes'])
    except ValueError as exc: return error_response(exc)
    return JsonResponse({'ok':True})


def game_download(request, pk):
    game = get_object_or_404(PlayedGame,pk=pk)
    response = HttpResponse(game.pgn+'\n',content_type='application/x-chess-pgn; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="partita-{game.pk}.pgn"'
    return response


@require_POST
def game_analysis(request, pk):
    game = get_object_or_404(PlayedGame,pk=pk)
    try:
        data = body(request)
        ply, values = games.validated_analysis(data,game)
        with transaction.atomic():
            PlayedGame.objects.select_for_update().get(pk=pk)
            item = GamePositionAnalysis.objects.filter(game=game,ply=ply).first()
            if item is None: item = GamePositionAnalysis.objects.create(game=game,ply=ply,**values)
            elif ((values['engine'] == games.CURRENT_ENGINE and item.engine != games.CURRENT_ENGINE)
                  or (values['depth'] >= item.depth and
                      (item.engine != games.CURRENT_ENGINE or values['engine'] == games.CURRENT_ENGINE))):
                for key,value in values.items(): setattr(item,key,value)
                item.save()
        reviews = games.review_moves(game)
        return JsonResponse({'ok':True,'analysis':games.analysis_payload(item),
                             'reviews':[move for move in reviews if move['ply'] in (ply,ply+1)]})
    except (ValueError, TypeError, ValidationError) as exc: return error_response(exc)
