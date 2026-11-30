import json
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from repertoire import tactics
from repertoire.mate_catalog import LENGTHS, PATTERNS
from repertoire.mate_views import DATA_DIR, example_data, lesson_catalog
from repertoire.models import Puzzle
from repertoire.validation import puzzle_line


class Command(BaseCommand):
    help = 'Installa il pacchetto verificato di matti senza modificare puzzle o progressi già presenti.'

    def handle(self, **options):
        rows = json.loads((DATA_DIR / 'mates-puzzles.json').read_text(encoding='utf-8'))
        fields = []
        counts = dict.fromkeys(list(PATTERNS) + list(LENGTHS),0)
        for row in rows:
            board = puzzle_line(row['FEN'],row['Moves'])
            if not board.is_checkmate():
                raise CommandError(f"Il puzzle {row['PuzzleId']} non termina in matto.")
            fields.append(tactics.puzzle_fields_from_csv(row))
            for key in set(row['Themes'].split()) & counts.keys():
                counts[key] += 1
        if not all(counts.values()):
            raise CommandError('Pacchetto incompleto: manca un tema.')
        for lesson in lesson_catalog().values():
            for index in range(len(lesson['drills'])):
                example_data(lesson,index)
        added = 0
        with transaction.atomic():
            for values in fields:
                _, created = Puzzle.objects.get_or_create(lichess_id=values['lichess_id'],defaults=values)
                added += int(created)
        self.stdout.write(self.style.SUCCESS(f'{added} puzzle aggiunti; {len(rows)} varianti e tutti gli esempi verificati fino al matto.'))
