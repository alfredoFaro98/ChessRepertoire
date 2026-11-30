import json
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max

from repertoire import tactics
from repertoire.endgame_catalog import DATA_DIR, ENDGAME_KEYS, study_package, teaching_line, validate_topic
from repertoire.models import FinaleCapitolo, FinaleLine, FinalePosizione, Puzzle
from repertoire.validation import puzzle_line


class Command(BaseCommand):
    help = 'Aggiunge lezioni ed esercizi di finale verificati, conservando contenuti e progressi esistenti.'

    def handle(self, **options):
        package = study_package()
        prepared=[]
        for chapter in package['chapters']:
            for topic in chapter['topics']:
                validate_topic(topic)
                prepared.append((chapter,topic,[teaching_line(topic,mirror) for mirror in (False,True)]))
        puzzles=[]
        rows=json.loads((DATA_DIR/'endgames-puzzles.json').read_text(encoding='utf-8'))
        for row in rows:
            tags=set(row['Themes'].split())
            board=puzzle_line(row['FEN'],row['Moves'])
            if not tags & ENDGAME_KEYS or any('mate' in key.lower() for key in tags) or board.is_checkmate():
                raise CommandError('Il pacchetto finali contiene un puzzle estraneo o di matto.')
            puzzles.append(tactics.puzzle_fields_from_csv(row))

        counts={'chapters':0,'lines':0,'positions':0,'puzzles':0}
        with transaction.atomic():
            next_order=(FinaleCapitolo.objects.aggregate(value=Max('ordine'))['value'] or 0)+1
            chapters={}
            for spec in package['chapters']:
                chapter,created=FinaleCapitolo.objects.get_or_create(nome=spec['name'],defaults={
                    'descrizione':spec['description'],'ordine':next_order,
                    'fen_preview':spec['topics'][0]['fen'],
                })
                counts['chapters']+=int(created)
                next_order+=int(created)
                chapters[spec['key']]=chapter
            for spec,topic,variants in prepared:
                chapter=chapters[spec['key']]
                for values in variants:
                    number=(chapter.linee.aggregate(value=Max('numero'))['value'] or 0)+1
                    _,created=FinaleLine.objects.get_or_create(
                        capitolo=chapter,titolo=values['titolo'],fen_start=values['fen_start'],
                        defaults={key:value for key,value in values.items() if key not in ('titolo','fen_start','outcome')} | {'numero':number},
                    )
                    counts['lines']+=int(created)
                _,created=FinalePosizione.objects.get_or_create(capitolo=chapter,titolo=topic['title'],fen=topic['fen'],defaults={
                    'note':variants[0]['note'],'difficolta':topic['difficulty'],'ordine':(chapter.posizioni.aggregate(value=Max('ordine'))['value'] or 0)+1,
                })
                counts['positions']+=int(created)
            for values in puzzles:
                _,created=Puzzle.objects.get_or_create(lichess_id=values['lichess_id'],defaults=values)
                counts['puzzles']+=int(created)
        self.stdout.write(self.style.SUCCESS(
            f"Aggiunti {counts['chapters']} capitoli, {counts['lines']} linee, "
            f"{counts['positions']} posizioni e {counts['puzzles']} puzzle. Contenuti e progressi esistenti conservati."
        ))
