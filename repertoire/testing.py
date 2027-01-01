"""I test sulle singole funzioni girano senza login, con i dati senza proprietario. Il login ha i suoi in test_accounts.py."""
from django.test import override_settings
from django.test.runner import DiscoverRunner


class Runner(DiscoverRunner):
    def run_suite(self, suite, **kwargs):
        with override_settings(CHESS_LOGIN=False):
            return super().run_suite(suite, **kwargs)
