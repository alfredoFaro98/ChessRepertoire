from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from repertoire.anti_caro_package import anti_caro_package, check_existing_choices
from repertoire.models import OpeningLine, OpeningRoot
from repertoire.opening_study import is_anti_caro_root, move_sequence


class Command(BaseCommand):
    help = 'Amplia l’Anti Caro-Kann con la Fantasy, conservando linee e progressi già presenti.'

    def add_arguments(self, parser):
        parser.add_argument('--root-id', type=int)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, **options):
        try:
            package = anti_caro_package()
            with transaction.atomic():
                roots = OpeningRoot.objects.select_for_update()
                if options['root_id']:
                    root = roots.get(pk=options['root_id'])
                else:
                    root = roots.filter(nome=package['name']).first()
                if root is not None and not is_anti_caro_root(root):
                    raise CommandError('La raccolta richiesta non è un’Anti Caro-Kann per il Bianco.')
                existing = list(root.linee.order_by('numero', 'pk')) if root else []
                check_existing_choices(existing, package)
                known = {move_sequence(line.pgn)[0]: line for line in existing}
                number = max((line.numero or 0 for line in existing), default=0) + 1
                if root is None:
                    root = OpeningRoot(nome=package['name'], moves=package['moves'],
                                       descrizione=package['description'], difesa=False)
                    if not options['dry_run']:
                        root.save()
                added = skipped = 0
                for spec in package['lines']:
                    sequence = move_sequence(spec['pgn'])[0]
                    if sequence in known:
                        previous = known[sequence]
                        if previous is not None and not previous.note and (previous.titolo or '').strip().casefold() in ('', 'provino', 'prova'):
                            if not options['dry_run']:
                                previous.titolo, previous.note = spec['title'], spec['notes']
                                previous.pgn, previous.difficolta = spec['pgn'], spec['difficulty']
                                previous.save(update_fields=['titolo', 'note', 'pgn', 'difficolta'])
                        skipped += 1
                        continue
                    line = OpeningLine(root=root, numero=number, titolo=spec['title'],
                                       pgn=spec['pgn'], note=spec['notes'],
                                       difficolta=spec['difficulty'], flipped=False)
                    # In dry-run a new root has no primary key: validate the package
                    # above and the line fields without requiring the unsaved FK.
                    line.full_clean(exclude=['root'] if root.pk is None else None)
                    if not options['dry_run']:
                        line.save()
                    known[sequence] = None
                    number += 1
                    added += 1
                if not options['dry_run']:
                    root.descrizione = package['description']
                    root.save(update_fields=['descrizione'])
                verb = 'Da aggiungere' if options['dry_run'] else 'Aggiunte'
                self.stdout.write(self.style.SUCCESS(
                    f'{verb}: {added} linee; già presenti: {skipped}. Progressi conservati.'))
        except (ValidationError, ValueError, KeyError, OpeningRoot.DoesNotExist) as exc:
            raise CommandError(f'Importazione Anti Caro-Kann non applicata: {exc}') from exc
