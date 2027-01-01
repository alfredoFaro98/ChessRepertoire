import json
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from uuid import uuid4

from django.contrib.auth.hashers import make_password
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import accounts, tactics
from .models import (
    Account, FinaleCapitolo, FinaleLine, OpeningLine, OpeningLineMistake, OpeningLineProgress, OpeningRoot, PlayedGame,
    Puzzle, PuzzleAttempt, PuzzleProgress, TacticSession, ThinkingTip, TrainingEventReceipt,
)
from .personal import acting_as

PAGE = {'HTTP_ACCEPT': 'text/html'}
PASSWORD = 'parola di prova'
PGN = '[Event "Prova"]\n[White "Anna"]\n[Black "Bruno"]\n[Result "1-0"]\n\n1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0'


class FakeApollo:
    """Apollo finto: chi sta entrando, quali accessi valgono e se risponde."""
    url = 'http://apollo.test'

    def __init__(self):
        self.people, self.closed, self.up = {}, set(), True

    def add(self, name, admin=False):
        self.people[name] = {'id': str(uuid4()), 'userName': name, 'displayName': name.capitalize(), 'isAdmin': admin, 'session': 'sessione-' + name}
        return self.people[name]

    def is_up(self):
        return self.up

    def redeem(self, code):
        return self.people.get(code)

    def is_valid(self, session, apollo_id, is_admin):
        return session not in self.closed and any((who['session'], who['id'], who['isAdmin']) == (session, apollo_id, is_admin) for who in self.people.values())

    def forget(self, session):
        pass


class ApolloTestCase(TestCase):
    def setUp(self):
        self.apollo = FakeApollo()
        patcher = patch.object(accounts, 'apollo', self.apollo)
        patcher.start()
        self.addCleanup(patcher.stop)

    def arrive(self, name, client=None, back=''):
        """Il giro completo fino al ritorno da Apollo."""
        client = client or Client()
        address = client.get('/accedi' + back, **PAGE).url
        self.assertTrue(address.startswith('http://apollo.test/entra?app=chess-repertoire&state='), address)
        return client, client.get('/account/apollo', {'code': name, 'state': address.split('state=')[1]}, **PAGE)

    def enter(self, name):
        client, response = self.arrive(name)
        if response.url == '/collega':
            self.assertEqual(client.post('/account/collega/nuovo', {'conferma': 'on'}, **PAGE).url, '/')
        client.account_id = Account.objects.get(apollo_id=self.apollo.people[name]['id']).pk
        return client


@override_settings(CHESS_LOGIN=True)
class LoginTests(ApolloTestCase):
    def setUp(self):
        super().setUp()
        self.apollo.add('alfa', admin=True)
        self.apollo.add('beta')

    def test_everything_needs_login_except_the_open_paths(self):
        self.assertRedirects(self.client.get('/'), '/accedi', fetch_redirect_response=False)
        self.assertRedirects(self.client.get('/openings/?q=a', **PAGE), '/accedi?returnUrl=%2Fopenings%2F%3Fq%3Da', fetch_redirect_response=False)
        for path in ('/openings/', '/tattica/api/next/', '/tips/', '/partite/', '/admin/'):
            self.assertEqual(self.client.get(path).status_code, 401, path)
        self.assertEqual(self.client.post('/tattica/api/risultato/', '{}', content_type='application/json').status_code, 401)
        for path in ('/health', '/manifest.webmanifest', '/service-worker.js'):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.assertEqual(self.client.get('/account').url, 'http://apollo.test/account')
        self.assertEqual(self.client.get('/utenti').url, 'http://apollo.test/utenti')

    def test_the_first_person_must_be_first_level(self):
        client, response = self.arrive('beta')
        self.assertEqual(client.get(response.url, **PAGE).status_code, 403)
        self.assertIn('errore', client.post('/account/collega/nuovo', {'conferma': 'on'}, **PAGE).url)
        self.assertFalse(Account.objects.exists())
        self.assertContains(self.enter('alfa').get('/'), 'Alfa')
        self.enter('beta')
        self.assertEqual(list(Account.objects.order_by('id').values_list('user_name', 'is_admin')), [('alfa', True), ('beta', False)])

    def test_the_return_works_once_in_the_browser_it_started_from(self):
        address = self.client.get('/accedi', **PAGE).url
        state = address.split('state=')[1]
        self.assertEqual(Client().get('/account/apollo', {'code': 'alfa', 'state': state}).status_code, 400)
        self.assertEqual(self.client.get('/account/apollo', {'code': 'inventato', 'state': state}).status_code, 400)
        self.assertEqual(self.client.get('/account/apollo', {'code': 'alfa', 'state': state}).status_code, 400)
        self.assertEqual(self.client.get('/account/apollo').status_code, 400)
        self.assertFalse(Account.objects.exists())

    def test_return_address_must_be_local(self):
        self.enter('alfa')
        for address, expected in (('/partite/', '/partite/'), ('//evil.example', '/'), ('https://evil.example', '/'), ('/%5Cevil.example', '/')):
            self.assertEqual(self.arrive('alfa', back='?returnUrl=' + address)[1].url, expected)

    def old_account(self, name='vecchio'):
        return Account.objects.create(user_name=name, display_name=name, password_hash=make_password(PASSWORD), stamp='x')

    def test_an_old_account_is_linked_with_its_password_and_keeps_its_data(self):
        old = self.old_account()
        with acting_as(old.pk):
            ThinkingTip.objects.create(text='Mio')
        client, response = self.arrive('beta')
        self.assertEqual(response.url, '/collega')
        self.assertIn('errore', client.post('/account/collega', {'userName': 'vecchio', 'password': 'sbagliata'}, **PAGE).url)
        self.assertEqual(client.post('/account/collega', {'userName': 'VECCHIO', 'password': PASSWORD}, **PAGE).url, '/')
        self.assertEqual([tip['text'] for tip in client.get('/tips/').json()['tips']], ['Mio'])
        old.refresh_from_db()
        self.assertEqual((old.user_name, old.password_hash, str(old.apollo_id)), ('beta', '', self.apollo.people['beta']['id']))
        self.assertEqual(self.arrive('beta')[1].url, '/')

    def test_first_level_links_the_only_old_admin_without_its_password(self):
        old, other = self.old_account(), self.old_account('altro')
        Account.objects.filter(pk=old.pk).update(is_admin=True)
        beta, _ = self.arrive('beta')
        self.assertNotContains(beta.get('/collega', **PAGE), 'Sì, è il mio')
        self.assertIn('errore', beta.post('/account/collega/mio', {'id': old.pk}, **PAGE).url)
        alfa, _ = self.arrive('alfa')
        self.assertContains(alfa.get('/collega', **PAGE), 'Sì, è il mio')
        self.assertIn('errore', alfa.post('/account/collega/mio', {'id': other.pk}, **PAGE).url)
        self.assertEqual(alfa.post('/account/collega/mio', {'id': old.pk}, **PAGE).url, '/')
        old.refresh_from_db()
        self.assertEqual((old.user_name, str(old.apollo_id)), ('alfa', self.apollo.people['alfa']['id']))

    def test_with_two_old_admins_the_password_is_needed(self):
        for name in ('uno', 'due'):
            Account.objects.filter(pk=self.old_account(name).pk).update(is_admin=True)
        alfa, _ = self.arrive('alfa')
        self.assertNotContains(alfa.get('/collega', **PAGE), 'Sì, è il mio')

    def test_five_wrong_passwords_stop_the_link(self):
        self.old_account()
        client, _ = self.arrive('beta')
        for _ in range(5):
            client.post('/account/collega', {'userName': 'vecchio', 'password': 'sbagliata'}, **PAGE)
        self.assertIn('errore', client.post('/account/collega', {'userName': 'vecchio', 'password': PASSWORD}, **PAGE).url)

    def test_starting_empty_needs_a_confirmation_and_never_takes_an_old_account(self):
        self.old_account('beta')
        client, _ = self.arrive('beta')
        self.assertIn('errore', client.post('/account/collega/nuovo', {}, **PAGE).url)
        client.post('/account/collega/nuovo', {'conferma': 'on'}, **PAGE)
        self.assertEqual(list(Account.objects.order_by('id').values_list('user_name', flat=True)), ['beta', 'beta-2'])

    def test_closing_or_changing_the_access_in_apollo_closes_it_here(self):
        alfa, beta = self.enter('alfa'), self.enter('beta')
        self.apollo.closed.add('sessione-beta')
        self.assertEqual(beta.get('/tips/').status_code, 401)
        self.assertEqual(alfa.get('/tips/').status_code, 200)
        self.apollo.people['alfa']['isAdmin'] = False
        self.assertEqual(alfa.get('/tips/').status_code, 401)

    def test_the_old_address_moves_to_localhost_before_entering(self):
        for path in ('/partite/', '/accedi'):
            response = self.client.get(path, HTTP_HOST='127.0.0.1:5076', **PAGE)
            self.assertContains(response, 'repertoire/js/localhost.js')
            self.assertContains(response, 'http://localhost:5076' + path)

    def test_apollo_off(self):
        self.apollo.up = False
        response = self.client.get('/accedi', **PAGE)
        self.assertContains(response, 'Apollo è spento', status_code=503)

    def test_only_first_level_changes_the_shared_catalogue(self):
        alfa, beta = self.enter('alfa'), self.enter('beta')
        for path in ('/import-pgn/', '/tattica/importa/', '/admin/'):
            self.assertEqual(beta.get(path, **PAGE).status_code, 403, path)
        self.assertNotContains(beta.get('/'), '/import-pgn/')
        self.assertContains(alfa.get('/'), '/import-pgn/')


class ApolloClientTests(TestCase):
    """Le risposte di Apollo, con la rete finta."""
    def client_answering(self, *answers):
        client = accounts.Apollo()
        client._send = Mock(side_effect=answers)
        return client

    def test_answers_are_kept_for_a_while_and_an_unreachable_apollo_does_not_close_anything(self):
        client = self.client_answering({'valid': True, 'id': 'a', 'isAdmin': False}, {'valid': False}, OSError(), OSError())
        self.assertTrue(client.is_valid('s', 'a', False))
        self.assertTrue(client.is_valid('s', 'a', False))
        self.assertEqual(client._send.call_count, 1)
        self.assertFalse(client.is_valid('s', 'a', True))
        client.forget('s')
        self.assertFalse(client.is_valid('s', 'a', False))
        client.forget('s')
        self.assertTrue(client.is_valid('s', 'a', False))
        self.assertIsNone(client.redeem('codice'))

    def test_a_refused_key_closes_the_access(self):
        client = self.client_answering(HTTPError('', 401, '', {}, None))
        self.assertFalse(client.is_valid('s', 'a', False))


@override_settings(CHESS_LOGIN=True)
class PersonalDataTests(ApolloTestCase):
    def setUp(self):
        super().setUp()
        # Dati nati prima del login: senza proprietario.
        self.root = OpeningRoot.objects.create(nome='Spagnola', moves='1. e4 e5', preferito=True)
        self.line = OpeningLine.objects.create(root=self.root, numero=1, pgn='1. e4 e5 2. Nf3 Nc6', completamenti=4, review_attempts=4, last_reviewed=timezone.now())
        self.puzzle = Puzzle.objects.create(lichess_id='p1', fen='r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3',
                                            moves='f6e4 h5f7', rating=1500, themes=' mateIn1 ', favorite=True, attempt_count=2, fail_count=1)
        ThinkingTip.objects.create(text='Guarda gli scacchi')
        self.apollo.add('alfa', admin=True)
        self.apollo.add('beta')
        self.alfa, self.beta = self.enter('alfa'), self.enter('beta')

    def send(self, client, url, **data):
        return client.post(url, json.dumps(data), content_type='application/json')

    def test_first_account_inherits_and_the_second_starts_empty(self):
        self.assertFalse(any(model.everyone.filter(owner__isnull=True).exists() for model in accounts.owned_models()))
        self.assertEqual([tip['text'] for tip in self.alfa.get('/tips/').json()['tips']], ['Guarda gli scacchi'])
        self.assertEqual(self.beta.get('/tips/').json()['tips'], [])
        for client, studied, favorite in ((self.alfa, 1, True), (self.beta, 0, False)):
            page = client.get(reverse('opening_list'), **PAGE)
            self.assertEqual(page.context['trained_opening_lines'], studied)
            self.assertEqual(page.context['openings'][0]['obj'].preferito, favorite)
            self.assertEqual(page.context['openings'][0]['studied_linee'], studied)
        self.assertEqual(self.alfa.get(reverse('tattica')).context['puzzle_nuovi'], 0)
        self.assertEqual(self.beta.get(reverse('tattica')).context['puzzle_nuovi'], 1)

    def test_training_a_line_changes_only_its_own_progress(self):
        url = reverse('line_training_event', args=[self.root.pk, 1])
        key = 'a' * 32
        response = self.send(self.beta, url, event='completed', wrong_attempts=1, correct_moves=2, total_moves=2, event_key=key)
        self.assertEqual(response.json()['completamenti'], 1)
        # Ripetere l'invio non conta due volte; lo stesso invio fatto da un altro viene rifiutato.
        self.assertEqual(self.send(self.beta, url, event='completed', wrong_attempts=1, correct_moves=2, total_moves=2, event_key=key).json()['completamenti'], 1)
        self.assertEqual(self.send(self.alfa, url, event='completed', wrong_attempts=1, correct_moves=2, total_moves=2, event_key=key).status_code, 400)
        mistake = dict(event='mistake', wrong_move='d4', expected_move='e4', fen='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', move_index=0, side_to_train='w')
        self.assertEqual(self.send(self.beta, url, **mistake).json()['occurrence_count'], 1)
        self.assertEqual(self.send(self.alfa, url, **mistake).json()['occurrence_count'], 1)
        self.assertEqual(self.send(self.beta, url, **mistake).json()['occurrence_count'], 2)
        with acting_as(self.alfa.account_id):
            self.assertEqual(OpeningLine.objects.get(pk=self.line.pk).completamenti, 4)
        with acting_as(self.beta.account_id):
            self.assertEqual(OpeningLine.objects.get(pk=self.line.pk).completamenti, 1)
            self.assertEqual(OpeningLineMistake.objects.get().occurrence_count, 2)

        self.beta.post(reverse('opening_reset_progress', args=[self.root.pk]), {'confirm': 'reset'})
        with acting_as(self.beta.account_id):
            self.assertEqual(OpeningLine.objects.get(pk=self.line.pk).completamenti, 0)
            self.assertFalse(OpeningLineMistake.objects.exists())
        with acting_as(self.alfa.account_id):
            self.assertEqual(OpeningLine.objects.get(pk=self.line.pk).completamenti, 4)
            self.assertEqual(OpeningLineMistake.objects.count(), 1)

    def solve(self, client, token):
        return self.send(client, reverse('tattica_api_result'), attempt_token=token, puzzle_id=self.puzzle.pk, success=True, played_moves=['h5f7'], time_ms=4000)

    def test_puzzles_rating_and_sessions_are_separate(self):
        session = self.send(self.beta, reverse('tactics_session_begin'), key='b' * 32, config={}).json()
        offered = self.beta.get(reverse('tattica_api_next'), {'session_token': session['session_token']}).json()['puzzle']
        self.assertEqual((offered['id'], offered['favorite'], offered['is_review']), (self.puzzle.pk, False, False))
        self.assertEqual(self.solve(self.alfa, offered['attempt_token']).status_code, 400)
        solved = self.solve(self.beta, offered['attempt_token']).json()
        self.assertGreater(solved['rating'], tactics.START_RATING)
        self.assertEqual(solved['session']['correct'], 1)
        self.assertIsNone(self.beta.get(reverse('tattica_api_next')).json()['puzzle'])
        with acting_as(self.alfa.account_id):
            self.assertEqual(tactics.current_rating(), tactics.START_RATING)
            self.assertEqual(Puzzle.objects.get().attempt_count, 2)
            self.assertFalse(PuzzleAttempt.objects.exists() or TacticSession.objects.exists())
        self.assertEqual(self.alfa.get(reverse('tactics_sessions'), {'id': 'b' * 32}, **PAGE).status_code, 404)
        self.assertEqual(self.alfa.get(reverse('tattica_api_next'), {'session_token': session['session_token']}).status_code, 400)
        self.assertEqual(self.send(self.alfa, reverse('tactics_session_begin'), key='b' * 32, config={}).status_code, 400)
        self.assertEqual(self.send(self.alfa, reverse('tattica_api_guess'), attempt_id=solved['attempt_id'], guess='fork', target='fork').status_code, 404)

    def test_favorites_are_separate(self):
        self.send(self.beta, reverse('puzzle_favorite', args=[self.puzzle.pk]), favorite=True)
        self.send(self.alfa, reverse('puzzle_favorite', args=[self.puzzle.pk]), favorite=False)
        self.assertTrue(self.beta.post(reverse('toggle_opening_favorite', args=[self.root.pk])).json()['preferito'])
        self.assertFalse(self.alfa.post(reverse('toggle_opening_favorite', args=[self.root.pk])).json()['preferito'])
        for client, puzzle, opening in ((self.alfa, False, False), (self.beta, True, True)):
            with acting_as(client.account_id):
                self.assertEqual((Puzzle.objects.get().favorite, OpeningRoot.objects.get().preferito), (puzzle, opening))

    def test_each_person_has_their_own_games_even_when_the_game_is_the_same(self):
        for client in (self.alfa, self.beta):
            self.assertIn('imported=1', client.post(reverse('games_import'), {'pgn_text': PGN}).url)
        self.assertEqual(PlayedGame.everyone.count(), 2)
        game = PlayedGame.everyone.get(owner=self.alfa.account_id)
        for name in ('game_detail', 'game_download', 'game_delete'):
            self.assertEqual(self.beta.get(reverse(name, args=[game.pk]), **PAGE).status_code, 404, name)
        self.assertEqual(self.beta.post(reverse('game_delete', args=[game.pk]), {'confirm': 'delete'}, **PAGE).status_code, 404)
        self.assertEqual(self.send(self.beta, reverse('game_settings', args=[game.pk]), side='w', notes='x').status_code, 404)
        self.assertEqual(self.send(self.beta, reverse('game_analysis', args=[game.pk])).status_code, 404)
        self.assertEqual(self.beta.get(reverse('games_list')).context['total_games'], 1)

    def test_tips_are_private(self):
        tip = ThinkingTip.everyone.get()
        self.assertEqual(self.send(self.beta, reverse('thinking_tip', args=[tip.pk]), text='Altro').status_code, 404)
        self.assertEqual(self.beta.delete(reverse('thinking_tip', args=[tip.pk])).status_code, 404)

    def test_every_page_opens_for_both(self):
        chapter = FinaleCapitolo.objects.create(nome='Re e pedone')
        FinaleLine.objects.create(capitolo=chapter, numero=1, fen_start='4k3/8/4K3/4P3/8/8/8/8 w - - 0 1', pgn='1. Kd6')
        pages = ['home', 'courses', 'puzzle_path', 'tactics_sessions', 'tactics_history', 'puzzle_reports', 'mates_list', 'games_list', 'games_import',
                 'opening_list', 'openings_reset_all_progress', 'minigiochi', 'finali_list', 'errori', 'tattica', 'tattica_allena']
        addresses = [reverse(name) for name in pages] + [
            reverse('opening_detail', args=[self.root.pk]), reverse('line_detail', args=[self.root.pk, 1]), reverse('line_training', args=[self.root.pk, 1]),
            reverse('finali_chapter_detail', args=[chapter.pk]), reverse('finale_line_detail', args=[chapter.pk, 1]), reverse('finale_line_training', args=[chapter.pk, 1])]
        for client in (self.alfa, self.beta):
            for address in addresses:
                self.assertEqual(client.get(address, **PAGE).status_code, 200, address)


class PersonalFieldTests(TestCase):
    def test_progress_is_stored_apart_and_only_when_there_is_some(self):
        root = OpeningRoot.objects.create(nome='Prova')
        line = OpeningLine.objects.create(root=root, numero=1, pgn='1. e4')
        self.assertFalse(OpeningLineProgress.objects.exists())
        line.titolo, line.completamenti = 'Titolo', 2
        line.save()
        self.assertEqual(OpeningLineProgress.objects.get().completamenti, 2)
        self.assertEqual(OpeningLineMistake(line=line).line.completamenti, 2)
        self.assertEqual(OpeningLine._base_manager.get().completamenti, 2)
        self.assertEqual(OpeningLine.objects.filter(completamenti__gt=1).update(completamenti=0, note='Nota'), 1)
        line.refresh_from_db()
        self.assertEqual((line.completamenti, line.note, line.titolo), (0, 'Nota', 'Titolo'))

    def test_a_row_of_someone_else_cannot_be_saved(self):
        account = accounts.create(FakeApollo().add('alfa', admin=True))
        with acting_as(account.pk):
            receipt = TrainingEventReceipt.objects.create(key='c' * 32, scope='x', response={})
        with self.assertRaises(PermissionDenied):
            receipt.save()
        self.assertEqual(PuzzleProgress.objects.count(), 0)
