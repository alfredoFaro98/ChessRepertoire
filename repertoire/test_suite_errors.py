from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase, override_settings
from django.urls import reverse

PAGE = {'HTTP_ACCEPT': 'text/html,application/xhtml+xml'}


class SuiteErrorsTests(TestCase):
    def setUp(self):
        self.client = Client(raise_request_exception=False)

    @override_settings(DEBUG=True)
    def test_unknown_address_shows_the_page_without_listing_urls(self):
        response = self.client.get('/non-esiste/<b>', **PAGE)
        self.assertContains(response, 'Pagina non trovata', status_code=404)
        self.assertNotContains(response, 'URLconf', status_code=404)
        self.assertNotContains(response, '<b>', status_code=404)

    def test_errors_raised_by_a_view(self):
        for error, status, title in ((PermissionDenied('x'), 403, 'Accesso non consentito'), (RuntimeError('dettaglio'), 500, 'Qualcosa non ha funzionato')):
            with patch('repertoire.home.greeting', side_effect=error), self.assertLogs('django', 'WARNING'):
                response = self.client.get(reverse('home'), **PAGE)
            self.assertContains(response, title, status_code=status)
            self.assertNotContains(response, 'dettaglio', status_code=status)

    def test_csrf_failure(self):
        response = Client(enforce_csrf_checks=True).post(reverse('home'), **PAGE)
        self.assertContains(response, 'aperta da troppo tempo', status_code=403)

    def test_javascript_calls_keep_the_original_response(self):
        self.assertNotContains(self.client.get('/non-esiste/'), 'ChessTrainer</p>', status_code=404)
