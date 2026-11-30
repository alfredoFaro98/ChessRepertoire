import json
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from repertoire.models import OpeningLine, FinaleLine, FinalePosizione, FinaleCapitolo, Puzzle, PlayedGame, GamePositionAnalysis, PersonalExercise
from repertoire.validation import position_board


class Command(BaseCommand):
    help = 'Controlla legalità delle posizioni, soluzioni e gerarchie senza modificare i dati.'

    def add_arguments(self, parser):
        parser.add_argument('--json', action='store_true')
        parser.add_argument('--fail-on-error', action='store_true')

    def handle(self, **options):
        issues, counts = [], {}
        for model in (OpeningLine, FinaleLine, FinalePosizione, FinaleCapitolo, Puzzle, PlayedGame, GamePositionAnalysis, PersonalExercise):
            counts[model.__name__] = model.objects.count()
            for item in model.objects.all():
                try:
                    if model is FinaleCapitolo:
                        if item.fen_preview:
                            position_board(item.fen_preview)
                    else:
                        item.clean()
                except (ValidationError, ValueError) as exc:
                    issues.append({'model': model.__name__, 'id': item.pk, 'title': str(item), 'error': str(exc)})
        report = {'counts': counts, 'issues': issues, 'ok': not issues}
        if options['json']:
            self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            for issue in issues:
                self.stdout.write(f"{issue['model']} #{issue['id']}: {issue['error']}")
            self.stdout.write(f"Controllati {sum(counts.values())} elementi: {len(issues)} problemi.")
        if issues and options['fail_on_error']:
            raise CommandError(f'{len(issues)} problemi nei dati di studio.')
