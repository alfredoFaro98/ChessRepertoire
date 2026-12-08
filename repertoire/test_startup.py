from io import StringIO
from unittest.mock import MagicMock, call, patch

from django.core.management import call_command, CommandError
from django.db import OperationalError
from django.test import SimpleTestCase


class WaitForDatabaseTests(SimpleTestCase):
    def setUp(self):
        self.connection = MagicMock()
        self.original_options = {'driver': 'Configured driver', 'connection_timeout': 10, 'connection_retries': 1}
        self.connection.settings_dict = {'OPTIONS': self.original_options}
        self.output = StringIO()
        self.connection_patch = patch(
            'repertoire.management.commands.wait_for_database.connections', {'default': self.connection}
        )
        self.connection_patch.start()
        self.addCleanup(self.connection_patch.stop)

    def test_ready_database_is_queried_without_waiting(self):
        with patch('repertoire.management.commands.wait_for_database.time.sleep') as sleep:
            call_command('wait_for_database', stdout=self.output)
        self.connection.cursor.return_value.__enter__.return_value.execute.assert_called_once_with('SELECT 1')
        self.assertIn('Database pronto.', self.output.getvalue())
        sleep.assert_not_called()
        self.assertIs(self.connection.settings_dict['OPTIONS'], self.original_options)

    def test_delayed_sql_server_is_retried_until_it_becomes_available(self):
        context = MagicMock()
        self.connection.cursor.side_effect = [OperationalError('still starting'), OperationalError('recovering'), context]
        with patch('repertoire.management.commands.wait_for_database.time.sleep') as sleep, patch(
            'repertoire.management.commands.wait_for_database.time.monotonic', side_effect=[0, 1, 2]
        ):
            call_command('wait_for_database', timeout=30, interval=3, stdout=self.output)
        self.assertEqual(self.connection.cursor.call_count, 3)
        self.assertEqual(sleep.call_args_list, [call(3), call(3)])
        self.assertIn('Database pronto.', self.output.getvalue())
        self.assertIs(self.connection.settings_dict['OPTIONS'], self.original_options)

    def test_query_failure_is_retried_too(self):
        cursor = self.connection.cursor.return_value.__enter__.return_value
        cursor.execute.side_effect = [OperationalError('database recovering'), None]
        with patch('repertoire.management.commands.wait_for_database.time.sleep') as sleep:
            call_command('wait_for_database', stdout=self.output)
        sleep.assert_called_once()
        self.assertEqual(cursor.execute.call_count, 2)

    def test_timeout_returns_failure_without_exposing_connection_details(self):
        self.connection.cursor.side_effect = OperationalError('private connection details')
        with patch('repertoire.management.commands.wait_for_database.time.sleep') as sleep, patch(
            'repertoire.management.commands.wait_for_database.time.monotonic', side_effect=[0, 2, 6]
        ):
            with self.assertRaisesMessage(CommandError, 'Database non disponibile dopo 5 secondi.'):
                call_command('wait_for_database', timeout=5, interval=10, stdout=self.output)
        sleep.assert_called_once_with(3)
        self.assertNotIn('private connection details', self.output.getvalue())
        self.assertIs(self.connection.settings_dict['OPTIONS'], self.original_options)

    def test_invalid_limits_are_rejected_before_connecting(self):
        for key in ('timeout', 'interval'):
            for value in (0, -1, float('nan'), float('inf')):
                with self.subTest(key=key, value=value), self.assertRaises(CommandError):
                    call_command('wait_for_database', **{key: value}, stdout=self.output)
        self.connection.cursor.assert_not_called()

    def test_unexpected_error_is_not_swallowed_and_restores_configuration(self):
        self.connection.cursor.side_effect = ValueError('bad configuration')
        with self.assertRaisesMessage(ValueError, 'bad configuration'):
            call_command('wait_for_database', stdout=self.output)
        self.assertIs(self.connection.settings_dict['OPTIONS'], self.original_options)
