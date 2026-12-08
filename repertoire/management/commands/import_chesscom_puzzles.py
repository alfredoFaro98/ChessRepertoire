import json
from pathlib import Path
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from repertoire.puzzle_catalog import import_chesscom


class Command(BaseCommand):
    help = 'Importa il catalogo Chess.com del repository IchNukeDichWeg, CSV/ZIP CSV o JSON campione.'

    def add_arguments(self, parser):
        parser.add_argument('--file')
        parser.add_argument('--download', action='store_true', help='Scarica lo ZIP CSV della release GitHub più recente, circa 220 MB.')
        parser.add_argument('--limit', type=int, default=12000)
        parser.add_argument('--min-rating', type=int, default=0)
        parser.add_argument('--max-rating', type=int, default=5000)
        parser.add_argument('--min-attempts', type=int, default=0)

    def handle(self, *args, **opts):
        if not 1 <= opts['limit'] <= 1000000 or not 0 <= opts['min_rating'] <= opts['max_rating'] <= 5000 or opts['min_attempts'] < 0:
            raise CommandError('Limite o filtri non validi.')
        path = opts['file']
        if opts['download']:
            path = settings.BASE_DIR / '.local' / 'catalogs' / 'chesscom-puzzles-csv.zip'
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                request = Request('https://api.github.com/repos/IchNukeDichWeg/chess.com-puzzles/releases/latest', headers={'User-Agent': 'ChessTrainer'})
                with urlopen(request, timeout=30) as response: release = json.load(response)
                asset = next(a for a in release['assets'] if a['name'] == 'puzzles-csv.zip')
                url = asset['browser_download_url']
                if not url.startswith('https://github.com/IchNukeDichWeg/chess.com-puzzles/releases/download/'):
                    raise CommandError('Indirizzo della release non riconosciuto.')
                temporary = path.with_suffix('.partial')
                self.stdout.write('Download catalogo CSV...')
                with urlopen(Request(url, headers={'User-Agent': 'ChessTrainer'}), timeout=60) as response, temporary.open('wb') as output:
                    while chunk := response.read(1024 * 1024): output.write(chunk)
                temporary.replace(path)
        if not path: raise CommandError('Indica --file oppure --download.')
        try:
            result = import_chesscom(path, opts['limit'], opts['min_rating'], opts['max_rating'], opts['min_attempts'],
                                     progress=lambda added, scanned: self.stdout.write(f'{added} aggiunti ({scanned} letti)') if added % 1000 == 0 else None)
        except (OSError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(str(result)))
