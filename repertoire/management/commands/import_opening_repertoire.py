from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max

from repertoire.models import OpeningLine, OpeningRoot
from repertoire.opening_annotations import extract_opening_records
from repertoire.utils import normalize_pgn, pgn_preview, trova_parent


class Command(BaseCommand):
    help = 'Importa un repertorio PGN conservando titoli, commenti e simboli senza azzerare i progressi.'

    def add_arguments(self, parser):
        parser.add_argument('path')
        parser.add_argument('--name', required=True)
        parser.add_argument('--black', action='store_true')
        parser.add_argument('--description', default='')
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, **options):
        try:
            records = extract_opening_records(Path(options['path']).read_text(encoding='utf-8-sig'), include_variations=True)
            if not records:
                raise ValueError('Nessuna linea nel PGN.')
            for record in records:
                record['identity'] = normalize_pgn(record['pgn'])
        except (OSError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
        black = options['black'] or all(record['black'] for record in records)
        if options['dry_run']:
            self.stdout.write(f"Verificate {len(records)} linee; lato {'Nero' if black else 'Bianco'}. Nessuna modifica applicata.")
            return
        created_lines = 0
        with transaction.atomic():
            root, _ = OpeningRoot.objects.get_or_create(nome=options['name'], defaults={
                'difesa':black, 'moves':pgn_preview(records[0]['pgn'], 4), 'descrizione':options['description']})
            if root.difesa != black:
                raise CommandError('Esiste già una raccolta con questo nome per l’altro colore.')
            existing = {normalize_pgn(line.pgn) for line in root.linee.all()}
            number = (root.linee.aggregate(value=Max('numero'))['value'] or 0) + 1
            inserted = []
            for record in records:
                if record['identity'] in existing:
                    continue
                section = record['section'] if record['section'] != '?' else ''
                line = OpeningLine(root=root, numero=number,
                    titolo=record['title'][:200] or pgn_preview(record['pgn']),
                    pgn=record['pgn'], note=section, flipped=black)
                line.full_clean()
                line.save()
                inserted.append(line)
                existing.add(record['identity'])
                number += 1
            for line in inserted:
                line.parent = trova_parent(line)
            if inserted:
                OpeningLine.objects.bulk_update(inserted, ['parent'])
            created_lines = len(inserted)
        self.stdout.write(self.style.SUCCESS(
            f'{root.nome}: aggiunte {created_lines} linee, {len(records)-created_lines} già presenti. ID raccolta: {root.pk}.'
        ))
