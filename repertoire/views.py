import json
import re

import chess
import chess.svg
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core import signing
from django.db import transaction
from django.db.models import Count, F, Max, Q, Sum
from django.db.models.functions import Length
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.csrf import ensure_csrf_cookie

from .models import (
    FinaleCapitolo,
    FinaleLine,
    FinaleLineMistake,
    FinalePosizione,
    OpeningLine,
    OpeningLineMistake,
    OpeningRoot,
    Puzzle,
    PuzzleAttempt,
    TrainingEventReceipt,
    PersonalExercise,
)
from . import tactics
from .mate_catalog import MATE_KEYS, PATTERNS
from .endgame_catalog import ENDGAME_KEYS, ENDGAME_THEMES, study_package
from .validation import position_board, puzzle_line
from .utils import (
    due_label,
    extract_pgn_lines,
    is_due,
    normalize_pgn,
    pgn_preview,
    tokenize_pgn,
    trova_parent,
    update_review_fields,
)


def _pgn_to_moves(pgn):
    return tokenize_pgn(pgn)


def _build_move_tree(lines):
    root = {"n": "", "c": [], "l": None}
    for line in lines:
        moves = _pgn_to_moves(line.pgn)
        node = root
        for move in moves:
            child = next((c for c in node["c"] if c["n"] == move), None)
            if child is None:
                child = {"n": move, "c": [], "l": None}
                node["c"].append(child)
            node = child
        if moves:
            node["l"] = {"id": line.root_id, "num": line.numero}
    return root


def _opening_due_filter(now):
    return Q(linee__review_attempts=0) | Q(linee__due_at__isnull=True) | Q(linee__due_at__lte=now)


def _finale_due_filter(now):
    return Q(linee__review_attempts=0) | Q(linee__due_at__isnull=True) | Q(linee__due_at__lte=now)


def _line_due_filter(now):
    return Q(review_attempts=0) | Q(due_at__isnull=True) | Q(due_at__lte=now)


def _numbered_related_line_filter(prefix):
    return Q(**{f"{prefix}numero__isnull": False}) & Q(**{f"{prefix}numero__gt": 0})


def _numbered_line_filter():
    return Q(numero__isnull=False) & Q(numero__gt=0)


def _has_valid_line_number(line):
    return line.numero is not None and line.numero > 0


def _serialize_due_opening_line(line):
    if not _has_valid_line_number(line):
        return None
    return {
        "kind": "opening",
        "kind_label": "Apertura",
        "title": line.root.nome,
        "subtitle": f"Linea {line.numero}",
        "preview": line.titolo or pgn_preview(line.pgn, 10),
        "status": due_label(line),
        "difficulty": line.difficolta,
        "mistakes": line.mistakes,
        "accuracy": line.accuracy,
        "train_url": reverse("line_training", args=[line.root_id, line.numero]),
        "detail_url": reverse("line_detail", args=[line.root_id, line.numero]),
        "due_at": line.due_at,
    }


def _serialize_due_finale_line(line):
    if not _has_valid_line_number(line):
        return None
    return {
        "kind": "finale",
        "kind_label": "Finale",
        "title": line.capitolo.nome,
        "subtitle": f"Linea {line.numero}",
        "preview": line.titolo or pgn_preview(line.pgn, 10),
        "status": due_label(line),
        "difficulty": line.difficolta,
        "mistakes": line.mistakes,
        "accuracy": line.accuracy,
        "train_url": reverse("finale_line_training", args=[line.capitolo_id, line.numero]),
        "detail_url": reverse("finale_line_detail", args=[line.capitolo_id, line.numero]),
        "due_at": line.due_at,
    }


def _sort_due_entries(entries):
    def sort_key(item):
        due_at = item["due_at"]
        return (due_at is not None, due_at or timezone.now(), -item["mistakes"], item["title"].lower())

    return sorted(entries, key=sort_key)


def main_menu(request):
    items = [
        ('Aperture','opening_list','book','Studio','Costruisci il repertorio e allena le tue varianti.'),
        ('Le mie partite','games_list','chart','Analisi','Rivedi le partite, confronta le mosse e salva le posizioni utili.'),
        ('Finali','finali_list','brand','Studio','Tecniche, posizioni teoriche ed esercizi pratici di finale.'),
        ('Matti','mates_list','brand','Allenamento','Riconosci gli schemi e trova il colpo conclusivo.'),
        ('Tattica','tattica','target','Allenamento','Allena combinazioni, motivi tattici e riconoscimento.'),
        ('Ripasso','ripasso','calendar','Allenamento','Ritrova le linee e le posizioni da rivedere.'),
        ('Prima di muovere','analisi_domande','book','Metodo','Una checklist rapida e le domande per valutare la tua mossa.'),
        ('Importa PGN o FEN','games_import','upload','Aggiungi materiale','Aggiungi partite da revisionare o una posizione da analizzare.'),
        ('Importa repertorio','import_pgn','book','Aggiungi materiale','Porta nuove linee PGN nella raccolta delle aperture.'),
    ]
    return render(request,'repertoire/main_menu.html',{'menu_items':[
        {'title':title,'url':reverse(route),'icon':icon,'key':route,'category':category,'description':description}
        for title,route,icon,category,description in items
    ]})


@ensure_csrf_cookie
def opening_list(request):
    query = request.GET.get("q", "")
    view_mode = request.GET.get("view", "card")
    sort_mode = request.GET.get("sort", "lines")
    now = timezone.now()
    numbered_opening_lines = OpeningLine.objects.filter(_numbered_line_filter())
    numbered_related_lines = _numbered_related_line_filter("linee__")

    openings = OpeningRoot.objects.annotate(
        num_linee=Count("linee", filter=numbered_related_lines, distinct=True),
        studied_linee=Count(
            "linee",
            filter=numbered_related_lines & Q(linee__completamenti__gt=0),
            distinct=True,
        ),
        due_linee=Count(
            "linee",
            filter=numbered_related_lines & _opening_due_filter(now),
            distinct=True,
        ),
    )
    if query:
        openings = openings.filter(nome__icontains=query)

    openings = list(openings)
    if sort_mode == "name":
        openings.sort(key=lambda opening: (not opening.preferito, opening.nome.lower()))
    else:
        sort_mode = "lines"
        openings.sort(key=lambda opening: (not opening.preferito, -opening.num_linee, -opening.due_linee, opening.nome.lower()))

    openings_data = []
    for opening in openings:
        board = chess.Board()
        try:
            if opening.moves:
                clean_moves = re.sub(r"\d+\.", "", opening.moves)
                for move in clean_moves.split():
                    if move not in ["1-0", "0-1", "1/2-1/2", "*"]:
                        board.push_san(move)
        except Exception:
            pass

        openings_data.append(
            {
                "obj": opening,
                "svg": chess.svg.board(
                    board,
                    size=220,
                    flipped=getattr(opening, "difesa", False),
                    colors={"square light": "#eeeed2", "square dark": "#769656"},
                ),
                "num_linee": opening.num_linee,
                "studied_linee": opening.studied_linee,
                "due_linee": opening.due_linee,
            }
        )

    return render(
        request,
        "repertoire/opening_list.html",
        {
            "openings": openings_data,
            "all_openings": list(OpeningRoot.objects.all().order_by("nome").values("nome", "difesa")),
            "query": query,
            "view_mode": view_mode if view_mode in {"card", "row"} else "card",
            "sort_mode": sort_mode,
            "total_opening_lines": numbered_opening_lines.count(),
            "trained_opening_lines": numbered_opening_lines.filter(completamenti__gt=0).count(),
        },
    )


def opening_detail(request, opening_id):
    opening = get_object_or_404(OpeningRoot, pk=opening_id)
    all_lines = list(
        OpeningLine.objects.filter(root=opening)
        .filter(_numbered_line_filter())
        .annotate(pgn_len=Length("pgn"))
        .order_by("pgn_len", "numero", "id")
    )
    tree_json = json.dumps(_build_move_tree(all_lines))
    completed = sum(1 for line in all_lines if line.completamenti > 0)
    due_count = sum(1 for line in all_lines if is_due(line))
    return render(
        request,
        "repertoire/opening_detail.html",
        {
            "opening": opening,
            "all_lines": all_lines,
            "tree_json": tree_json,
            "completed_lines": completed,
            "due_lines": due_count,
        },
    )


def _reset_opening_progress(lines):
    with transaction.atomic():
        # Keep event receipts: retrying an old saved attempt must not restore reset progress.
        line_ids = list(lines.select_for_update().order_by('pk').values_list('pk', flat=True))
        # Bound SQL Server parameters for large repertoires while keeping one atomic reset.
        for start in range(0, len(line_ids), 500):
            batch = line_ids[start:start + 500]
            OpeningLine.objects.filter(pk__in=batch).update(
                completamenti=0, last_reviewed=None, due_at=None,
                review_attempts=0, mistakes=0, accuracy=0,
            )
            OpeningLineMistake.objects.filter(line_id__in=batch).delete()


@require_http_methods(['GET', 'POST'])
def openings_reset_all_progress(request):
    lines = OpeningLine.objects.all()
    if request.method == 'POST':
        if request.POST.get('confirm') != 'reset_all':
            return HttpResponse('Conferma il reset di tutte le aperture dalla pagina di riepilogo.', status=400)
        _reset_opening_progress(lines)
        messages.success(request, 'Progressi azzerati per tutte le aperture. Puoi ricominciare ad allenarti.')
        return redirect('opening_list')
    return render(request, 'repertoire/openings_reset_all_progress.html', {
        'opening_count': OpeningRoot.objects.count(),
        'line_count': lines.filter(_numbered_line_filter()).count(),
        'completed_lines': lines.filter(_numbered_line_filter(), completamenti__gt=0).count(),
    })


@require_http_methods(['GET', 'POST'])
def opening_reset_progress(request, opening_id):
    opening = get_object_or_404(OpeningRoot, pk=opening_id)
    lines = OpeningLine.objects.filter(root=opening)
    if request.method == 'POST':
        if request.POST.get('confirm') != 'reset':
            return HttpResponse('Conferma il reset dalla pagina di riepilogo.', status=400)
        _reset_opening_progress(lines)
        messages.success(request, f'Progressi azzerati per {opening.nome}. Puoi ricominciare ad allenarti.')
        return redirect('opening_detail', opening_id=opening.pk)
    return render(request, 'repertoire/opening_reset_progress.html', {
        'opening': opening,
        'line_count': lines.filter(_numbered_line_filter()).count(),
        'completed_lines': lines.filter(_numbered_line_filter(), completamenti__gt=0).count(),
        'mistake_count': OpeningLineMistake.objects.filter(line__root=opening).count(),
    })


def line_detail(request, root_id, line_num):
    root = get_object_or_404(OpeningRoot, id=root_id)
    lines = list(OpeningLine.objects.filter(root=root).filter(_numbered_line_filter()).order_by("numero", "id"))

    line = get_object_or_404(OpeningLine, root=root, numero=line_num)
    position = next(i for i, candidate in enumerate(lines) if candidate.pk == line.pk)
    prev_line = lines[position - 1] if position else None
    next_line = lines[position + 1] if position + 1 < len(lines) else None

    return render(
        request,
        "repertoire/line_detail.html",
        {
            "root": root,
            "line": line,
            "prev_line": prev_line,
            "next_line": next_line,
            "total_lines": len(lines),
            "line_position": position + 1,
        },
    )


def analisi_domande(request):
    from .thinking import QUESTION_GROUPS, QUICK_CHECKS
    return render(request, "repertoire/analisi_domande.html", {
        'quick_checks':QUICK_CHECKS,'question_groups':QUESTION_GROUPS,
        'question_count':sum(len(group['questions']) for group in QUESTION_GROUPS),
    })


def minigiochi(request):
    return render(request, "repertoire/minigiochi.html")


@require_POST
def toggle_opening_favorite(request, pk):
    opening = get_object_or_404(OpeningRoot, pk=pk)
    opening.preferito = not opening.preferito
    opening.save(update_fields=["preferito"])
    return JsonResponse({"preferito": opening.preferito})


def download_opening_lines(request, pk):
    root = get_object_or_404(OpeningRoot, pk=pk)
    lines = root.linee.all().order_by("numero")
    content = ""
    for line in lines:
        content += " ".join(line.pgn.split()) + "\r\n"
    response = HttpResponse(content, content_type="text/plain; charset=utf-8")
    filename = f"{root.nome.replace(' ', '_').lower()}.txt"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@ensure_csrf_cookie
def line_training(request, root_id, numero):
    line = get_object_or_404(OpeningLine, root_id=root_id, numero=numero)
    prev_line = OpeningLine.objects.filter(root_id=root_id, numero__lt=numero).order_by("-numero").first()
    next_line = OpeningLine.objects.filter(root_id=root_id, numero__gt=numero).order_by("numero").first()
    return render(
        request,
        "repertoire/line_training.html",
        {
            "line": line,
            "prev_line": prev_line,
            "next_line": next_line,
            "training_event_url": reverse("line_training_event", args=[root_id, numero]),
        },
    )


@require_POST
def line_training_event(request, root_id, numero):
    line = get_object_or_404(OpeningLine, root_id=root_id, numero=numero)
    return _handle_training_event(request, line, OpeningLineMistake)


def import_pgn(request):
    openings = OpeningRoot.objects.all().order_by("nome")

    if request.method != "POST":
        return render(request, "repertoire/import_pgn.html", {"openings": openings, "include_variations": False})

    pgn_text = request.POST.get("pgn_text", "").strip()
    if "pgn_file" in request.FILES and not pgn_text:
        pgn_text = request.FILES["pgn_file"].read().decode("utf-8", errors="replace")

    if not pgn_text:
        return render(
            request,
            "repertoire/import_pgn.html",
            {
                "openings": openings,
                "error": "Nessun PGN fornito.",
                "include_variations": request.POST.get("include_variations") == "on",
            },
        )

    new_root_name = request.POST.get("new_root_name", "").strip()
    root_id = request.POST.get("root_id", "").strip()
    include_variations = request.POST.get("include_variations") == "on"

    try:
        parsed_lines = extract_pgn_lines(pgn_text, include_variations=include_variations)
    except ValueError as exc:
        return render(request, "repertoire/import_pgn.html", {
            "openings": openings, "error": str(exc), "include_variations": include_variations,
        })

    if new_root_name:
        root, _ = OpeningRoot.objects.get_or_create(nome=new_root_name)
    elif root_id:
        root = get_object_or_404(OpeningRoot, pk=root_id)
    else:
        return render(
            request,
            "repertoire/import_pgn.html",
            {
                "openings": openings,
                "error": "Seleziona o crea un'apertura di destinazione.",
                "include_variations": include_variations,
            },
        )

    if not parsed_lines:
        return render(
            request,
            "repertoire/import_pgn.html",
            {
                "openings": openings,
                "error": "Nessuna linea trovata nel PGN.",
                "include_variations": include_variations,
            },
        )

    existing_lines = list(OpeningLine.objects.filter(root=root).order_by("numero"))
    existing_normalized = {normalize_pgn(line.pgn) or line.pgn: line for line in existing_lines}
    next_number = (OpeningLine.objects.filter(root=root).aggregate(max_num=Max("numero"))["max_num"] or 0) + 1
    inserted_lines = []
    duplicate_lines = []

    for pgn in parsed_lines:
        normalized = normalize_pgn(pgn) or pgn
        if normalized in existing_normalized:
            duplicate_lines.append(pgn)
            continue

        line = OpeningLine.objects.create(
            root=root,
            numero=next_number,
            titolo=pgn_preview(pgn, 8),
            pgn=normalized,
        )
        inserted_lines.append(line)
        existing_normalized[normalized] = line
        next_number += 1

    if inserted_lines:
        for line in sorted(inserted_lines, key=lambda item: len(tokenize_pgn(item.pgn))):
            line.parent = trova_parent(line)
        OpeningLine.objects.bulk_update(inserted_lines, ["parent"])

    if not root.moves:
        root.moves = pgn_preview(parsed_lines[0], 6)[:50]
        root.save(update_fields=["moves"])

    return render(
        request,
        "repertoire/import_pgn.html",
        {
            "openings": openings,
            "success": f'Importate {len(inserted_lines)} nuove linee in "{root.nome}".',
            "root": root,
            "inserted": len(inserted_lines),
            "total_parsed": len(parsed_lines),
            "duplicates_count": len(duplicate_lines),
            "preview_lines": parsed_lines[:6],
            "imported_lines_preview": [line.pgn for line in inserted_lines[:6]],
            "include_variations": include_variations,
        },
    )


def home(request):
    difficolta = request.GET.get("difficolta", "tutte")
    if difficolta not in ("tutte", "facile", "media", "difficile"):
        difficolta = "tutte"

    now = timezone.now()
    opening_lines = OpeningLine.objects.filter(_numbered_line_filter())
    numbered_related_lines = _numbered_related_line_filter("linee__")

    total_lines = opening_lines.count()
    lines_studied = opening_lines.filter(completamenti__gt=0).count()
    total_completions = opening_lines.aggregate(total=Sum("completamenti"))["total"] or 0
    due_opening_count = OpeningLine.objects.filter(_numbered_line_filter()).filter(_line_due_filter(now)).count()
    due_final_count = FinaleLine.objects.filter(_numbered_line_filter()).filter(_line_due_filter(now)).count()

    openings = OpeningRoot.objects.annotate(
        total=Count("linee", filter=numbered_related_lines, distinct=True),
        studied=Count(
            "linee",
            filter=numbered_related_lines & Q(linee__completamenti__gt=0),
            distinct=True,
        ),
        due=Count(
            "linee",
            filter=numbered_related_lines & _opening_due_filter(now),
            distinct=True,
        ),
    )
    openings_progress = []
    for opening in openings:
        pct = round((opening.studied / opening.total) * 100) if opening.total else 0
        openings_progress.append(
            {
                "obj": opening,
                "total": opening.total,
                "studied": opening.studied,
                "due": opening.due,
                "pct": pct,
            }
        )
    openings_progress.sort(key=lambda item: (-item["due"], -item["pct"], item["obj"].nome.lower()))

    due_openings_qs = OpeningLine.objects.select_related("root").filter(_numbered_line_filter()).filter(_line_due_filter(now))
    if difficolta != "tutte":
        due_openings_qs = due_openings_qs.filter(difficolta=difficolta)

    due_openings = _sort_due_entries(
        filter(None, [_serialize_due_opening_line(line) for line in due_openings_qs.order_by("due_at", "-mistakes", "numero")[:12]])
    )[:12]
    due_finals = _sort_due_entries(
        filter(
            None,
            [
                _serialize_due_finale_line(line)
                for line in FinaleLine.objects.select_related("capitolo")
                .filter(_numbered_line_filter())
                .filter(_line_due_filter(now))
                .order_by("due_at", "-mistakes", "numero")[:8]
            ],
        )
    )[:8]

    fragile_lines = list(
        OpeningLine.objects.select_related("root")
        .filter(_numbered_line_filter())
        .filter(mistakes__gt=0)
        .order_by("-mistakes", "due_at", "numero")[:8]
    )

    return render(
        request,
        "repertoire/home.html",
        {
            "total_lines": total_lines,
            "lines_studied": lines_studied,
            "total_completions": total_completions,
            "due_today_total": due_opening_count + due_final_count + PersonalExercise.objects.filter(due_at__lte=now).count(),
            "personal_due": PersonalExercise.objects.select_related('game').filter(due_at__lte=now)[:6],
            "due_openings": due_openings,
            "due_finals": due_finals,
            "fragile_lines": fragile_lines,
            "openings_progress": openings_progress,
            "difficolta": difficolta,
        },
    )


def _fen_pieces(fen):
    white_symbols = {"K": "♔", "Q": "♕", "R": "♖", "B": "♗", "N": "♘", "P": "♙"}
    black_symbols = {"k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}
    parts = (fen or "").split()
    placement = parts[0] if parts else ""
    white_counts = {piece: 0 for piece in "KQRBNP"}
    black_counts = {piece: 0 for piece in "kqrbnp"}
    for char in placement:
        if char in white_counts:
            white_counts[char] += 1
        elif char in black_counts:
            black_counts[char] += 1
    white = [white_symbols[piece] for piece in "KQRBNP" for _ in range(white_counts[piece])]
    black = [black_symbols[piece] for piece in "kqrbnp" for _ in range(black_counts[piece])]
    return white, black


def finali_list(request):
    now = timezone.now()
    query = request.GET.get('q','').strip()[:200]
    capitoli = FinaleCapitolo.objects.prefetch_related('linee','posizioni')

    capitoli_data = []
    totals = {'chapters':0,'lines':0,'positions':0,'studied':0,'due':0}
    from django.utils.safestring import mark_safe
    specs = {item['name']:item for item in study_package()['chapters']}
    for capitolo in capitoli:
        prefetched_lines = [line for line in capitolo.linee.all() if line.parent_id is None and _has_valid_line_number(line)]
        positions = list(capitolo.posizioni.all())
        count = len(prefetched_lines)
        studied = sum(line.completamenti > 0 for line in prefetched_lines)
        due = sum(is_due(line, now) for line in prefetched_lines)
        totals['chapters'] += 1
        totals['lines'] += count
        totals['positions'] += len(positions)
        totals['studied'] += studied
        totals['due'] += due
        search = ' '.join([capitolo.nome,capitolo.descrizione or '']+[line.titolo or '' for line in prefetched_lines]+[position.titolo for position in positions])
        if query and query.casefold() not in search.casefold():
            continue
        first_line = prefetched_lines[0] if prefetched_lines else None
        fen = capitolo.fen_preview or (first_line.fen_start if first_line else positions[0].fen if positions else '')
        white_pieces, black_pieces = _fen_pieces(fen)
        preview = mark_safe(chess.svg.board(chess.Board(fen),size=200,coordinates=False,
                            colors={'square light':'#eeeed2','square dark':'#769656'})) if fen else ''
        capitoli_data.append(
            {
                "obj": capitolo,
                "white_pieces": white_pieces,
                "black_pieces": black_pieces,
                "num_linee": count,
                "num_posizioni": len(positions),
                "linee_studiate": studied,
                "due_linee": due,
                'preview':preview,
                'description':specs.get(capitolo.nome,{}).get('description') or capitolo.descrizione,
            }
        )
    practical = tactics.puzzle_queryset('finali')
    practice = {key:0 for key in ENDGAME_THEMES if key != 'endgame'}
    for tags in practical.values_list('themes',flat=True):
        for key in set(tags.split()) & practice.keys():
            practice[key] += 1
    return render(request, "repertoire/finali_list.html", {
        'capitoli':capitoli_data,'totals':totals,'query':query,
        'puzzle_count':practical.count(),'puzzle_due':tactics.due_puzzles(collection='finali').count(),
        'practice_groups':[{'key':key,'title':ENDGAME_THEMES[key][0],'description':ENDGAME_THEMES[key][1],'count':count} for key,count in practice.items()],
    })


def errori(request):
    kind = request.GET.get("kind", "tutti")
    if kind not in {"tutti", "aperture", "finali", "tattica"}:
        kind = "tutti"

    opening_errors = list(
        OpeningLineMistake.objects.select_related("line__root")
        .filter(line__numero__isnull=False, line__numero__gt=0)
        .order_by("-occurrence_count", "-last_seen")[:25]
    )
    final_errors = list(
        FinaleLineMistake.objects.select_related("line__capitolo")
        .filter(line__numero__isnull=False, line__numero__gt=0)
        .order_by("-occurrence_count", "-last_seen")[:25]
    )

    error_entries = []
    if kind in {"tutti", "aperture"}:
        for item in opening_errors:
            if not _has_valid_line_number(item.line):
                continue
            error_entries.append(
                {
                    "kind": "Apertura",
                    "title": item.line.root.nome,
                    "subtitle": f"Linea {item.line.numero}",
                    "wrong_move": item.wrong_move,
                    "expected_move": item.expected_move,
                    "fen": item.fen,
                    "occurrence_count": item.occurrence_count,
                    "last_seen": item.last_seen,
                    "train_url": reverse("line_training", args=[item.line.root_id, item.line.numero]),
                }
            )
    if kind in {"tutti", "finali"}:
        for item in final_errors:
            if not _has_valid_line_number(item.line):
                continue
            error_entries.append(
                {
                    "kind": "Finale",
                    "title": item.line.capitolo.nome,
                    "subtitle": f"Linea {item.line.numero}",
                    "wrong_move": item.wrong_move,
                    "expected_move": item.expected_move,
                    "fen": item.fen,
                    "occurrence_count": item.occurrence_count,
                    "last_seen": item.last_seen,
                    "train_url": reverse("finale_line_training", args=[item.line.capitolo_id, item.line.numero]),
                }
            )

    if kind in {"tutti", "tattica"}:
        failed_puzzles = (
            Puzzle.objects.filter(fail_count__gt=0).order_by("-fail_count", "-last_attempt_at")[:25]
        )
        for puzzle in failed_puzzles:
            last_error = puzzle.attempts.filter(success=False).order_by("-created_at").first()
            names = [tactics.THEMES[k]["nome"] for k in tactics.known_theme_keys(puzzle)][:2]
            error_entries.append(
                {
                    "kind": "Tattica",
                    "title": ", ".join(names) or "Puzzle",
                    "subtitle": f"Puzzle {puzzle.lichess_id} ({puzzle.rating})",
                    "wrong_move": (last_error.wrong_move if last_error else "") or "-",
                    "expected_move": (last_error.expected_move if last_error else "") or "-",
                    "fen": (last_error.error_fen if last_error else "") or puzzle.fen,
                    "occurrence_count": puzzle.fail_count,
                    "last_seen": puzzle.last_attempt_at or puzzle.created_at,
                    "train_url": reverse("tattica_allena") + f"?puzzle={puzzle.id}",
                }
            )

    error_entries.sort(key=lambda item: (-item["occurrence_count"], -item["last_seen"].timestamp()))

    return render(
        request,
        "repertoire/errori.html",
        {
            "kind": kind,
            "error_entries": error_entries[:40],
            "opening_error_count": OpeningLineMistake.objects.filter(line__numero__isnull=False, line__numero__gt=0).count(),
            "final_error_count": FinaleLineMistake.objects.filter(line__numero__isnull=False, line__numero__gt=0).count(),
            "tactic_error_count": Puzzle.objects.filter(fail_count__gt=0).count(),
        },
    )


def finali_chapter_detail(request, capitolo_id):
    capitolo = get_object_or_404(FinaleCapitolo, pk=capitolo_id)
    linee = list(capitolo.linee.filter(parent__isnull=True).filter(_numbered_line_filter()).order_by("numero", "id"))
    completed = sum(1 for line in linee if line.completamenti > 0)
    due_count = sum(1 for line in linee if is_due(line))
    spec = next((item for item in study_package()['chapters'] if item['name'] == capitolo.nome),None)
    theme = spec['theme'] if spec else 'pawnEndgame' if capitolo.nome == 'Attivazione del re' else ''
    return render(
        request,
        "repertoire/finali_chapter_detail.html",
        {
            "capitolo": capitolo,
            "linee": linee,
            "posizioni": capitolo.posizioni.all(),
            "completed_lines": completed,
            "due_lines": due_count,
            'practice_theme':theme,
            'practice_count':tactics.puzzle_queryset('finali').filter(themes__contains=tactics.theme_filter_value(theme)).count() if theme else 0,
        },
    )


def finale_line_detail(request, capitolo_id, line_num):
    capitolo = get_object_or_404(FinaleCapitolo, pk=capitolo_id)
    linee = list(
        FinaleLine.objects.filter(capitolo=capitolo, parent__isnull=True)
        .filter(_numbered_line_filter())
        .order_by("numero", "id")
    )

    line = get_object_or_404(FinaleLine, capitolo=capitolo, numero=line_num, parent__isnull=True)
    position = next(i for i, candidate in enumerate(linee) if candidate.pk == line.pk)
    prev_line = linee[position - 1] if position else None
    next_line = linee[position + 1] if position + 1 < len(linee) else None

    return render(
        request,
        "repertoire/finale_line_detail.html",
        {
            "capitolo": capitolo,
            "line": line,
            "prev_line": prev_line,
            "next_line": next_line,
            "total_lines": len(linee),
            "line_position": position + 1,
        },
    )


@ensure_csrf_cookie
def finale_line_training(request, capitolo_id, numero):
    capitolo = get_object_or_404(FinaleCapitolo, pk=capitolo_id)
    line = get_object_or_404(FinaleLine, capitolo=capitolo, numero=numero)
    prev_line = FinaleLine.objects.filter(capitolo=capitolo, numero__lt=numero).order_by("-numero").first()
    next_line = FinaleLine.objects.filter(capitolo=capitolo, numero__gt=numero).order_by("numero").first()
    return render(
        request,
        "repertoire/finale_line_training.html",
        {
            "capitolo": capitolo,
            "line": line,
            "prev_line": prev_line,
            "next_line": next_line,
            "training_event_url": reverse("finale_line_training_event", args=[capitolo_id, numero]),
        },
    )


@require_POST
def finale_line_training_event(request, capitolo_id, numero):
    capitolo = get_object_or_404(FinaleCapitolo, pk=capitolo_id)
    line = get_object_or_404(FinaleLine, capitolo=capitolo, numero=numero)
    return _handle_training_event(request, line, FinaleLineMistake)


def _handle_training_event(request, line, mistake_model):
    payload = _json_body(request)
    if payload is None:
        return JsonResponse({"ok": False, "error": "Payload non valido."}, status=400)
    key = payload.get('event_key')
    if key is not None and (not isinstance(key, str) or not re.fullmatch(r'[0-9a-f]{32}', key)):
        return JsonResponse({'ok': False, 'error': 'Identificativo del tentativo non valido.'}, status=400)
    scope = f'{mistake_model._meta.label_lower}:{line.pk}:{payload.get("event")}'
    with transaction.atomic():
        line = type(line).objects.select_for_update().get(pk=line.pk)
        receipt = TrainingEventReceipt.objects.filter(pk=key).first() if key else None
        if receipt:
            if receipt.scope != scope:
                return JsonResponse({'ok': False, 'error': 'Tentativo riferito a un altro esercizio.'}, status=400)
            return JsonResponse(receipt.response)
        response = _apply_training_event(payload, line, mistake_model)
        if key and response.status_code == 200:
            TrainingEventReceipt.objects.create(key=key, scope=scope, response=json.loads(response.content))
        return response


def _apply_training_event(payload, line, mistake_model):
    event = payload.get("event")
    if event == "mistake":
        wrong_move = str(payload.get("wrong_move") or "-").strip()[:30]
        expected_move = str(payload.get("expected_move") or "").strip()[:30]
        fen = str(payload.get("fen") or "").strip()
        try:
            move_index = max(0, min(10000, int(payload.get("move_index") or 0)))
            board = position_board(fen)
            board.parse_san(expected_move)
        except (ValueError, TypeError, ValidationError):
            return JsonResponse({"ok": False, "error": "Posizione, indice o mossa attesa non validi."}, status=400)
        side_to_train = payload.get("side_to_train", "w")
        if not isinstance(side_to_train, str) or side_to_train not in {'w', 'b'} or len(fen) > 255:
            return JsonResponse({"ok": False, "error": "Dati dell'errore non validi."}, status=400)

        if not expected_move or not fen:
            return JsonResponse({"ok": False, "error": "Fen e mossa attesa sono obbligatorie."}, status=400)

        with transaction.atomic():
            mistake, created = mistake_model.objects.get_or_create(
                line=line,
                fen=fen,
                wrong_move=wrong_move,
                expected_move=expected_move,
                move_index=move_index,
                side_to_train=side_to_train,
                defaults={"occurrence_count": 1},
            )
            if not created:
                mistake_model.objects.filter(pk=mistake.pk).update(
                    occurrence_count=F("occurrence_count") + 1,
                    last_seen=timezone.now(),
                )
                mistake.refresh_from_db(fields=["occurrence_count", "last_seen"])

        return JsonResponse({"ok": True, "occurrence_count": mistake.occurrence_count})

    if event == "completed":
        try:
            wrong_attempts = max(0, min(100000, int(payload.get("wrong_attempts") or 0)))
            correct_moves = max(0, min(10000, int(payload.get("correct_moves") or 0)))
            total_moves = max(0, min(10000, int(payload.get("total_moves") or 0)))
        except (ValueError, TypeError):
            return JsonResponse({"ok": False, "error": "Contatori non validi."}, status=400)
        if not correct_moves or not total_moves or correct_moves > total_moves:
            return JsonResponse({"ok": False, "error": "Sessione non completata."}, status=400)

        with transaction.atomic():
            line = type(line).objects.select_for_update().get(pk=line.pk)
            result = update_review_fields(line, wrong_attempts, correct_moves, total_moves)
            line.save(
                update_fields=[
                    "completamenti",
                    "last_reviewed",
                    "due_at",
                    "review_attempts",
                    "mistakes",
                    "accuracy",
                ]
            )

        return JsonResponse(
            {
                "ok": True,
                "completamenti": line.completamenti,
                "due_at": result["due_at"].isoformat() if result["due_at"] else None,
                "accuracy": line.accuracy,
                "mistakes": line.mistakes,
            }
        )

    return JsonResponse({"ok": False, "error": "Evento non supportato."}, status=400)


# ---------------------------------------------------------------------------
# Tattica
# ---------------------------------------------------------------------------

TATTICA_MODES = {"misto", "deboli", "ripasso"}


def _json_body(request):
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
        return payload if isinstance(payload, dict) else None
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def tattica(request):
    stats, confusioni = tactics.theme_stats()
    rating = tactics.current_rating()
    total_attempts = PuzzleAttempt.objects.count()
    solved = PuzzleAttempt.objects.filter(success=True).count()
    recent_errors = list(
        PuzzleAttempt.objects.select_related("puzzle").filter(success=False).order_by("-created_at")[:6]
    )
    for att in recent_errors:
        att.theme_names = [tactics.THEMES[k]["nome"] for k in tactics.known_theme_keys(att.puzzle)][:3]

    groups = []
    for group in (tactics.GROUP_MOTIVI, tactics.GROUP_MATTI, tactics.GROUP_ALTRO):
        items = [s for s in stats.values() if s["gruppo"] == group]
        groups.append({"nome": group, "temi": items})

    return render(
        request,
        "repertoire/tattica.html",
        {
            "rating": rating,
            "puzzle_total": Puzzle.objects.count(),
            "puzzle_nuovi": Puzzle.objects.filter(attempt_count=0).count(),
            "due_count": tactics.due_puzzles().count(),
            "total_attempts": total_attempts,
            "success_pct": round(100 * solved / total_attempts) if total_attempts else None,
            "weak": tactics.weak_themes(stats),
            "confusioni": confusioni[:5],
            "recent_errors": recent_errors,
            "groups": groups,
            "starter_themes": tactics.STARTER_THEMES,
            "theme_names": {k: v["nome"] for k, v in tactics.THEMES.items()},
            "difficulties": tactics.DIFFICULTIES,
            "suggested_difficulty": tactics.suggested_difficulty(rating),
        },
    )


def tattica_allena(request):
    collection = request.GET.get('raccolta') if request.GET.get('raccolta') in ('matti','finali') else ''
    allowed = MATE_KEYS if collection == 'matti' else ENDGAME_KEYS if collection == 'finali' else tactics.THEMES
    mode = request.GET.get("mode", "misto")
    if mode not in TATTICA_MODES:
        mode = "misto"
    theme = request.GET.get("tema") or ""
    if theme not in tactics.THEMES or theme not in allowed:
        theme = ""
    puzzle_id = request.GET.get("puzzle") or ""
    return render(
        request,
        "repertoire/tattica_allena.html",
        {
            'collection': collection,
            'collection_title': 'Allenamento finali' if collection == 'finali' else 'Allenamento matti',
            'collection_url': reverse('finali_list' if collection == 'finali' else 'mates_list') if collection else '',
            'collection_label': 'Finali' if collection == 'finali' else 'Matti',
            "mode": mode,
            "theme": theme,
            "theme_name": tactics.THEMES[theme]["nome"] if theme else "",
            "puzzle_id": puzzle_id if puzzle_id.isdigit() else "",
            "rating": tactics.current_rating(),
            "themes": [(k, v["nome"]) for k, v in tactics.THEMES.items() if k in allowed],
        },
    )


def tattica_api_next(request):
    collection = request.GET.get('raccolta') if request.GET.get('raccolta') in ('matti','finali') else ''
    allowed = MATE_KEYS if collection == 'matti' else ENDGAME_KEYS if collection == 'finali' else tactics.THEMES
    puzzle_id = request.GET.get("puzzle")
    if puzzle_id and puzzle_id.isdigit():
        puzzle = tactics.puzzle_queryset(collection).filter(pk=int(puzzle_id)).first()
        if puzzle:
            return JsonResponse({"ok": True, "puzzle": tactics.serialize_puzzle(puzzle, "singolo", collection)})
        if collection:
            return JsonResponse({'ok':True,'puzzle':None,'message':'Il puzzle non appartiene alla raccolta di '+collection+'.'})

    mode = request.GET.get("mode", "misto")
    if mode not in TATTICA_MODES:
        mode = "misto"
    theme = request.GET.get("tema") or None
    if theme not in tactics.THEMES or theme not in allowed:
        theme = None
    exclude = [int(x) for x in (request.GET.get("exclude") or "").split(",") if x.isdigit()][-200:]

    puzzle, effective_mode = tactics.select_next_puzzle(mode, theme, exclude, collection)
    if puzzle is None:
        if mode == "ripasso":
            msg = "Nessun puzzle da ripassare: ottimo lavoro!"
        else:
            msg = ('Hai completato gli esercizi disponibili per questa selezione. Torna alla raccolta '+('Finali' if collection == 'finali' else 'Matti')+' per scegliere un altro argomento.') if collection else "Hai finito i puzzle disponibili per questa selezione: scaricane altri dalla pagina Tattica."
        return JsonResponse({"ok": True, "puzzle": None, "message": msg})
    return JsonResponse({"ok": True, "puzzle": tactics.serialize_puzzle(puzzle, effective_mode, collection)})


def _attempt_response(attempt, replayed=False):
    return JsonResponse({
        "ok": True, "attempt_id": attempt.pk,
        "rating": attempt.rating_after if attempt.rating_after is not None else tactics.current_rating(),
        "rating_delta": getattr(attempt, "rating_delta", 0),
        "puzzle_rating": attempt.puzzle.rating,
        "due_at": attempt.puzzle.due_at.isoformat() if attempt.puzzle.due_at else None,
        "assisted": attempt.hint_used or attempt.solution_shown,
        "replayed": replayed,
        "themes": [tactics.theme_payload(k) for k in tactics.known_theme_keys(attempt.puzzle)],
    })


def _check_puzzle_trace(puzzle, payload):
    board = position_board(puzzle.fen)
    expected = puzzle.moves.split()
    board.push_uci(expected[0])
    trace = payload.get("played_moves", [])
    if not isinstance(trace, list) or len(trace) > 200:
        raise ValueError("Sequenza di mosse non valida.")
    for index, uci in enumerate(trace, 1):
        if not isinstance(uci, str) or index >= len(expected):
            raise ValueError("Sequenza di mosse non valida.")
        board.push_uci(uci)
        if uci != expected[index] and not board.is_checkmate():
            raise ValueError("La sequenza non corrisponde alla soluzione.")
    if payload.get("success") is True and not (payload.get("hint_used") is True or payload.get("solution_shown") is True):
        if not trace or not (len(trace) == len(expected) - 1 or board.is_checkmate()):
            raise ValueError("Il puzzle non è ancora stato risolto.")


@require_POST
def tattica_api_result(request):
    payload = _json_body(request)
    if payload is None:
        return JsonResponse({"ok": False, "error": "Payload non valido."}, status=400)
    try:
        token = signing.loads(payload.get("attempt_token", ""), salt='tactic-attempt', max_age=86400)
        if token['puzzle'] != int(payload.get('puzzle_id')):
            raise ValueError('Puzzle e tentativo non corrispondono.')
        time_ms = max(0, min(86400000, int(payload.get("time_ms") or 0))) or None
        move_index = max(0, min(200, int(payload.get("move_index") or 0)))
    except (signing.BadSignature, ValueError, TypeError, KeyError):
        return JsonResponse({"ok": False, "error": "Tentativo non valido o scaduto. Ricarica il puzzle."}, status=400)

    with transaction.atomic():
        puzzle = get_object_or_404(Puzzle.objects.select_for_update(), pk=token['puzzle'])
        previous = PuzzleAttempt.objects.filter(submission_key=token['key']).select_related('puzzle').first()
        if previous:
            return _attempt_response(previous, replayed=True)
        try:
            _check_puzzle_trace(puzzle, payload)
        except (ValueError, ValidationError, IndexError):
            return JsonResponse({"ok": False, "error": "La sequenza di mosse non è una soluzione valida."}, status=400)
        assisted = payload.get('hint_used') is True or payload.get('solution_shown') is True
        success = payload.get('success') is True and not assisted
        first_attempt = puzzle.attempt_count == 0
        rating_before = tactics.current_rating()
        rating_after = None
        if first_attempt and not assisted:
            rated_count = PuzzleAttempt.objects.filter(rating_after__isnull=False).count()
            rating_after = tactics.updated_rating(rating_before, puzzle.rating, success, rated_count)
        now = timezone.now()
        attempt = PuzzleAttempt.objects.create(
            submission_key=token['key'], puzzle=puzzle, success=success,
            first_attempt=first_attempt, is_review=puzzle.due_at is not None,
            solution_shown=payload.get('solution_shown') is True,
            hint_used=payload.get('hint_used') is True,
            time_ms=time_ms, move_index=move_index,
            wrong_move=str(payload.get('wrong_move') or '')[:20],
            expected_move=str(payload.get('expected_move') or '')[:20],
            error_fen=str(payload.get('error_fen') or '')[:120],
            rating_after=rating_after,
        )
        puzzle.attempt_count += 1
        puzzle.success_count += int(success)
        puzzle.fail_count += int(not success)
        puzzle.last_attempt_at = now
        tactics.apply_review_schedule(puzzle, success, now)
        puzzle.save()
        attempt.rating_delta = (rating_after - rating_before) if rating_after is not None else 0
        return _attempt_response(attempt)


@require_POST
def tattica_api_guess(request):
    payload = _json_body(request)
    if payload is None:
        return JsonResponse({"ok": False, "error": "Payload non valido."}, status=400)
    try:
        attempt_id = int(payload.get('attempt_id'))
    except (ValueError, TypeError):
        return JsonResponse({'ok': False, 'error': 'Tentativo non valido.'}, status=400)
    attempt = get_object_or_404(PuzzleAttempt.objects.select_related("puzzle"), pk=attempt_id)
    guess = payload.get("guess") or ""
    target = payload.get("target") or ""
    collection = payload.get('collection') if payload.get('collection') in ('matti','finali') else ''
    if (not isinstance(guess, str) or guess not in tactics.THEMES
            or (collection == 'matti' and guess not in PATTERNS)
            or (collection == 'finali' and guess in MATE_KEYS)
            or target != tactics.quiz_options(attempt.puzzle, collection=collection)[0]):
        return JsonResponse({"ok": False, "error": "Tema sconosciuto."}, status=400)

    correct = guess in tactics.theme_keys(attempt.puzzle)
    attempt.guess_theme = guess
    attempt.guess_target = target
    attempt.guess_correct = correct
    attempt.save(update_fields=["guess_theme", "guess_target", "guess_correct"])
    return JsonResponse({"ok": True, "correct": correct})


@require_POST
def tattica_scarica(request):
    payload = _json_body(request)
    if payload is None:
        return JsonResponse({"ok": False, "error": "Payload non valido."}, status=400)
    theme = payload.get("tema")
    if not isinstance(theme, str) or theme not in tactics.THEMES:
        return JsonResponse({"ok": False, "error": "Tema sconosciuto."}, status=400)
    difficulty = payload.get("difficulty")
    if difficulty not in tactics.DIFFICULTIES:
        difficulty = tactics.suggested_difficulty(tactics.current_rating())
    try:
        count = min(25, max(1, int(payload.get("count") or 10)))
    except (TypeError, ValueError):
        count = 10

    try:
        added = tactics.download_theme_puzzles(theme, count=count, difficulty=difficulty)
    except tactics.LichessRateLimited as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=429)
    except tactics.LichessError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=502)

    total = Puzzle.objects.filter(themes__contains=tactics.theme_filter_value(theme)).count()
    return JsonResponse({"ok": True, "added": added, "total": total})
