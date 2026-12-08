import json
from datetime import timedelta

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import PuzzleAttempt, TacticSession
from .tactic_sessions import activity_chart
from .tactics import serialize_puzzle
from .test_tactics import make_puzzle


class TacticSessionTests(TestCase):
    def begin(self, key='a' * 32):
        response = self.client.post(reverse('tactics_session_begin'), json.dumps({'key': key, 'config': {'mode': 'misto'}, 'bounded': False}), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def attempt(self, session, name, success, **extra):
        puzzle = make_puzzle(name)
        token = serialize_puzzle(puzzle, 'misto', training_session=session)['attempt_token']
        payload = {'puzzle_id': puzzle.pk, 'attempt_token': token, 'success': success,
                   'played_moves': puzzle.moves.split()[1:] if success else [], **extra}
        response = self.client.post(reverse('tattica_api_result'), json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        return payload, response.json()

    def test_correct_error_streak_best_and_idempotent_save(self):
        self.begin()
        session = TacticSession.objects.get()
        for i, success in enumerate((True, True, False, True)):
            payload, data = self.attempt(session, f'P{i}', success)
        self.assertEqual({k: data['session'][k] for k in ('total', 'correct', 'errors', 'streak', 'best_streak')},
                         {'total': 4, 'correct': 3, 'errors': 1, 'streak': 1, 'best_streak': 2})
        response = self.client.post(reverse('tattica_api_result'), json.dumps(payload), content_type='application/json')
        self.assertTrue(response.json()['replayed'])
        self.assertEqual(response.json()['session']['total'], 4)
        self.assertEqual(PuzzleAttempt.objects.count(), 4)
        self.assertEqual(self.begin()['session']['best_streak'], 2)
        self.begin('b' * 32)
        self.assertEqual(TacticSession.objects.count(), 2)
        page = self.client.get(reverse('tactics_sessions'), {'id': session.pk})
        self.assertEqual(page.status_code, 200)
        self.assertEqual(len(page.context['attempts']), 4)

    def test_assisted_attempt_resets_streak_and_session_token_binds_next_puzzle(self):
        begun = self.begin()
        session = TacticSession.objects.get()
        self.attempt(session, 'correct', True)
        _, response = self.attempt(session, 'help', True, hint_used=True)
        self.assertEqual(response['session']['correct'], 1)
        self.assertEqual(response['session']['errors'], 1)
        self.assertEqual(response['session']['assisted'], 1)
        self.assertEqual(response['session']['streak'], 0)
        puzzle = make_puzzle('manual')
        data = self.client.get(reverse('tattica_api_next'), {'puzzle': puzzle.pk, 'session_token': begun['session_token']}).json()['puzzle']
        self.assertEqual(data['session_id'], session.pk)
        finish = self.client.post(reverse('tactics_session_finish'), json.dumps({'session_token': begun['session_token']}), content_type='application/json')
        self.assertTrue(finish.json()['session']['ended'])

    def test_activity_is_daily_exercise_volume_not_rating(self):
        puzzle = make_puzzle()
        now = timezone.now()
        PuzzleAttempt.objects.create(puzzle=puzzle, success=True, rating_after=900, created_at=now)
        PuzzleAttempt.objects.create(puzzle=puzzle, success=False, rating_after=4000, created_at=now)
        PuzzleAttempt.objects.create(puzzle=puzzle, success=True, created_at=now - timedelta(days=2))
        chart = activity_chart()
        self.assertEqual(len(chart['points']), 30)
        self.assertEqual((chart['total'], chart['correct'], chart['errors']), (3, 2, 1))
        self.assertEqual((chart['today']['total'], chart['today']['correct'], chart['today']['errors']), (2, 1, 1))
        self.assertEqual(chart['points'][-2]['total'], 0)

    def test_endpoints_validate_requests_and_use_csrf(self):
        self.assertEqual(self.client.get(reverse('tactics_session_begin')).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse('tactics_session_begin'), '{}', content_type='application/json').status_code, 403)
        response = self.client.post(reverse('tactics_session_begin'), json.dumps({'key': 'bad'}), content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(TacticSession.objects.count(), 0)
