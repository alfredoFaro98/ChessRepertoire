import json
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import courses
from .models import Puzzle, PuzzleAttempt, PuzzleReport, TacticSession
from .test_tactics import make_puzzle

KEY = courses.WOODPECKER


class CourseTests(TestCase):
    def setUp(self):
        for i in range(60):
            make_puzzle(f'C{i}', rating=800 + i * 7)
        # Same position everywhere in the fixture: give each its own identity.
        for puzzle in Puzzle.objects.all():
            Puzzle.objects.filter(pk=puzzle.pk).update(position_key=f'key{puzzle.pk}')

    def post(self, name, payload):
        return self.client.post(reverse(name), json.dumps(payload), content_type='application/json')

    def small(self, size=3, number=1):
        ids = list(Puzzle.objects.order_by('rating').values_list('pk', flat=True)[:size])
        return courses._create(KEY, number, 's' * 32, ids)

    def token(self):
        return self.post('tactics_session_begin', {'key': 'a' * 32, 'corso': KEY}).json()['session_token']

    def solve(self, token, success=True):
        puzzle = self.client.get(reverse('tattica_api_next'), {'session_token': token}).json()['puzzle']
        return self.post('tattica_api_result', {'puzzle_id': puzzle['id'], 'attempt_token': puzzle['attempt_token'],
                                                'success': success, 'played_moves': puzzle['moves'][1:] if success else []}).json()

    def test_series_is_new_unique_and_ordered(self):
        seen = Puzzle.objects.get(lichess_id='C5')
        Puzzle.objects.filter(pk=seen.pk).update(attempt_count=1)
        reported = Puzzle.objects.get(lichess_id='C6')
        PuzzleReport.objects.create(puzzle=reported, active=True)
        Puzzle.objects.filter(lichess_id='C7').update(position_key=seen.position_key or f'key{seen.pk}')
        ids = courses.build_series(50, 'giusta')
        self.assertEqual((len(ids), len(set(ids))), (50, 50))
        excluded = set(Puzzle.objects.filter(lichess_id__in=['C5', 'C6', 'C7']).values_list('pk', flat=True))
        self.assertFalse(excluded & set(ids))
        ratings = [Puzzle.objects.get(pk=pk).rating for pk in ids]
        self.assertEqual(ratings, sorted(ratings))

    def test_enrol_validates_and_does_not_replace_by_mistake(self):
        url = reverse('course_enrol', args=[KEY])
        for data in ({}, {'size': '7', 'difficulty': 'giusta'}, {'size': '50', 'difficulty': 'x'}):
            self.client.post(url, data)
        self.assertFalse(TacticSession.objects.exists())
        self.client.post(url, {'size': '50', 'difficulty': 'giusta'})
        first = courses.active_session(KEY)
        self.client.post(url, {'size': '50', 'difficulty': 'giusta'})
        self.assertEqual(courses.active_session(KEY).pk, first.pk)
        # The first series still has its puzzles unseen, so a replacement can be built.
        self.client.post(url, {'size': '50', 'difficulty': 'giusta', 'replace': '1'})
        self.assertNotEqual(courses.active_session(KEY).pk, first.pk)
        self.assertEqual(TacticSession.objects.filter(ended_at=None).count(), 1)

    def test_too_few_puzzles(self):
        Puzzle.objects.filter(rating__gt=830).delete()
        response = self.client.post(reverse('course_enrol', args=[KEY]), {'size': '50', 'difficulty': 'giusta'}, follow=True)
        self.assertContains(response, 'Non ci sono abbastanza puzzle')

    def test_cycle_advances_on_errors_survives_visits_and_repeats_the_same_order(self):
        session = self.small()
        token = self.token()
        self.assertEqual(self.solve(token, False)['course']['done'], 1)
        self.post('tactics_session_finish', {'session_token': token})  # Leaving does not close the cycle.
        token = self.token()
        self.assertEqual(self.solve(token)['course']['done'], 2)
        self.assertIsNone(courses.next_cycle(KEY))
        last = self.solve(token)
        self.assertTrue(last['course']['completed'] and last['session']['ended'])
        self.assertFalse(last['course']['finished'])
        self.assertIsNone(courses.active_session(KEY))
        order = list(PuzzleAttempt.objects.order_by('created_at', 'id').values_list('puzzle_id', flat=True))
        self.assertEqual(order, session.config['puzzles'])
        page = self.client.get(reverse('course_detail', args=[KEY]))
        self.assertContains(page, 'Ciclo 1 completato')
        self.assertEqual(len(page.context['wrong']), 1)
        self.client.post(reverse('course_next_cycle', args=[KEY]))
        self.client.post(reverse('course_next_cycle', args=[KEY]))
        self.assertEqual([s.config['ciclo'] for s in courses.sessions(KEY)], [1, 2])
        self.assertEqual(courses.active_session(KEY).config['puzzles'], session.config['puzzles'])

    def test_repeated_puzzle_counts_once_and_reported_one_is_skipped(self):
        session = self.small()
        ids = session.config['puzzles']
        for success in (False, True):
            PuzzleAttempt.objects.create(session=session, puzzle_id=ids[0], success=success)
        PuzzleReport.objects.create(puzzle_id=ids[1], active=True)
        state = courses.cycle_state(session)
        self.assertEqual((state['done'], state['correct'], state['total'], state['pending']), (1, 0, 2, [ids[2]]))

    def test_method_ends_in_one_day_or_at_the_seventh_cycle(self):
        now = timezone.now()
        for number, days, expected in ((1, 0, False), (2, 0, True), (3, 2, False), (7, 3, True)):
            session = self.small(2, number)
            for i, pk in enumerate(session.config['puzzles']):
                PuzzleAttempt.objects.create(session=session, puzzle_id=pk, success=True, created_at=now - timedelta(days=days * (1 - i)))
            self.assertEqual(courses.method_finished(courses.cycle_state(session)), expected, number)

    def test_pages_and_redirects(self):
        self.assertContains(self.client.get(reverse('courses')), 'Metodo Woodpecker')
        self.assertContains(self.client.get(reverse('course_detail', args=[KEY])), 'Crea la tua serie')
        self.assertEqual(self.client.get(reverse('course_detail', args=['altro'])).status_code, 404)
        train = reverse('tattica_allena')
        self.assertRedirects(self.client.get(train, {'corso': KEY}), reverse('course_detail', args=[KEY]))
        self.assertRedirects(self.client.get(train, {'corso': 'altro'}), reverse('courses'))
        self.assertEqual(self.post('tactics_session_begin', {'key': 'a' * 32, 'corso': KEY}).status_code, 400)
        self.assertEqual(self.post('tactics_session_begin', {'key': 'a' * 32, 'corso': ['x']}).status_code, 400)
        self.small()
        self.assertContains(self.client.get(train, {'corso': KEY}), 'Ciclo 1')
        self.assertContains(self.client.get(reverse('home')), 'Woodpecker, ciclo 1')
