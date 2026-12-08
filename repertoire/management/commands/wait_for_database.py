"""Wait for the real Django database at Windows logon, before runserver checks it."""
import math
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connections, DatabaseError


class Command(BaseCommand):
    help = 'Attende che il database configurato risponda, senza modificare dati.'
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument('--timeout', type=float, default=180)
        parser.add_argument('--interval', type=float, default=3)

    def handle(self, **options):
        timeout, interval = options['timeout'], options['interval']
        if not math.isfinite(timeout) or not math.isfinite(interval) or timeout <= 0 or interval <= 0:
            raise CommandError('Timeout e intervallo devono essere numeri positivi e finiti.')
        connection = connections['default']
        original_options = connection.settings_dict['OPTIONS']
        # SQL Server's normal retries can otherwise consume the entire startup window.
        connection.settings_dict['OPTIONS'] = {
            **original_options,
            'connection_timeout': max(1, min(3, math.ceil(timeout))),
            'connection_retries': 0,
            'query_timeout': 3,
        }
        deadline = time.monotonic() + timeout
        try:
            while True:
                try:
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT 1')
                        cursor.fetchone()
                    self.stdout.write(self.style.SUCCESS('Database pronto.'))
                    return
                except DatabaseError:
                    connection.close()
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise CommandError(f'Database non disponibile dopo {timeout:g} secondi.') from None
                    self.stdout.write('Database non ancora pronto; nuovo tentativo in corso.')
                    self.stdout.flush()
                    time.sleep(min(interval, remaining))
        finally:
            connection.close()
            connection.settings_dict['OPTIONS'] = original_options
