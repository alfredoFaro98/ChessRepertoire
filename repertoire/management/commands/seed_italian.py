from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from repertoire.italian_package import italian_package
from repertoire.models import OpeningLine, OpeningRoot
from repertoire.opening_study import is_italian_root, move_sequence


class Command(BaseCommand):
    help = 'Completa l’Italiana aggressiva senza riscrivere linee, numeri o progressi esistenti.'

    def add_arguments(self, parser):
        parser.add_argument('--root-id', type=int)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, **options):
        try:
            package = italian_package()
        except (ValidationError, ValueError, KeyError) as exc:
            raise CommandError(f'Pacchetto Italiano non valido: {exc}') from exc
        with transaction.atomic():
            if options['root_id']:
                try:
                    root = OpeningRoot.objects.select_for_update().get(pk=options['root_id'])
                except OpeningRoot.DoesNotExist as exc:
                    raise CommandError('Raccolta richiesta non trovata.') from exc
                if not is_italian_root(root):
                    raise CommandError('La raccolta richiesta non è un’Italiana per il Bianco.')
            else:
                root = OpeningRoot.objects.select_for_update().filter(nome=package['name']).first()
                if root is None:
                    if options['dry_run']:
                        self.stdout.write(f"Da aggiungere: raccolta {package['name']} e {len(package['lines'])} linee.")
                        return
                    root = OpeningRoot.objects.create(nome=package['name'], moves=package['moves'],
                                                      descrizione=package['description'], difesa=False)
                if not is_italian_root(root):
                    raise CommandError('La raccolta omonima non parte dall’Italiana per il Bianco.')
            existing = list(root.linee.order_by('numero', 'pk'))
            known, titles = set(), set()
            for line in existing:
                try:
                    known.add(move_sequence(line.pgn)[0])
                except (ValueError, TypeError):
                    pass
                if line.titolo:
                    titles.add(line.titolo)
            number = max((line.numero or 0 for line in existing), default=0) + 1
            added, skipped = 0, 0
            for spec in package['lines']:
                sequence = move_sequence(spec['pgn'])[0]
                if sequence in known or spec['title'] in titles:
                    skipped += 1
                    continue
                line = OpeningLine(root=root, numero=number, titolo=spec['title'], pgn=spec['pgn'],
                                   note=spec['notes'], difficolta=spec['difficulty'], flipped=False)
                line.full_clean()
                if not options['dry_run']:
                    line.save()
                known.add(sequence); titles.add(spec['title'])
                added += 1; number += 1
            verb = 'Da aggiungere' if options['dry_run'] else 'Aggiunte'
            self.stdout.write(self.style.SUCCESS(f'{verb}: {added} linee; già presenti: {skipped}. Progressi esistenti conservati.'))
