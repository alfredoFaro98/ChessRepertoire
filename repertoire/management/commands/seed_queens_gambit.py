from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max, Q

from repertoire.models import OpeningLine, OpeningRoot
from repertoire.opening_packages import queens_gambit_package


class Command(BaseCommand):
    help = 'Aggiunge Rifiutato e Slava per il Nero senza modificare linee e progressi esistenti.'

    def handle(self, **options):
        try:
            package = queens_gambit_package()
        except (ValidationError, ValueError, KeyError) as exc:
            raise CommandError(f'Pacchetto aperture non valido: {exc}') from exc

        roots_created = lines_created = 0
        with transaction.atomic():
            for group in package['groups']:
                root, created = OpeningRoot.objects.get_or_create(nome=group['name'], defaults={
                    'moves': group['moves'], 'descrizione': group['description'], 'difesa': True,
                })
                roots_created += int(created)
                if not root.difesa:
                    raise CommandError(f"{root.nome}: esiste già un gruppo per il Bianco. Nessuna modifica applicata.")
                number = (root.linee.aggregate(value=Max('numero'))['value'] or 0) + 1
                for spec in group['lines']:
                    # Either identity survives a user editing the title OR the moves.
                    matches = list(root.linee.filter(Q(titolo=spec['title']) | Q(pgn=spec['pgn']))[:2])
                    if len(matches) > 1:
                        raise CommandError(f"{root.nome}: corrispondenza ambigua per {spec['title']}. Nessuna modifica applicata.")
                    if matches:
                        if not matches[0].numero:
                            raise CommandError(f"{root.nome}: linea esistente senza numero; assegnalo prima dell'importazione.")
                        continue
                    line = OpeningLine(root=root, numero=number, titolo=spec['title'], pgn=spec['pgn'],
                                       note=spec['notes'], flipped=True, difficolta=spec['difficulty'])
                    line.full_clean()
                    line.save()
                    number += 1
                    lines_created += 1
        self.stdout.write(self.style.SUCCESS(
            f'Aggiunti {roots_created} gruppi e {lines_created} linee. Contenuti e progressi esistenti conservati.'
        ))
