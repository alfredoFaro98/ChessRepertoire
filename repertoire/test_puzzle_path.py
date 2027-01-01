import json

from django.test import TestCase
from django.urls import reverse

from . import puzzle_path
from .models import Puzzle, PuzzleAttempt, TacticSession
from .test_tactics import make_puzzle


class PathRulesTests(TestCase):
    def run_moves(self, outcomes):
        game = puzzle_path.new_game()
        for success in outcomes:
            puzzle_path.play(game, success)
        return game

    def test_success_advances_error_stays_and_knight_jumps(self):
        self.assertEqual(self.run_moves([True, True])['position'], 2)
        self.assertEqual(self.run_moves([True, False])['position'], 1)
        game = self.run_moves([True, True, True])
        self.assertEqual((game['position'], game['skipped']), (4, [4]))
        # After an error on the knight square the pawn advances by one only.
        self.assertEqual(self.run_moves([True, True, False, True])['position'], 3)

    def test_ten_clean_solutions_give_three_stars_and_replay_keeps_the_best(self):
        game = self.run_moves([True] * 10)
        self.assertEqual((game['position'], game['stars']), (12, 3))
        puzzle_path.play(game, False)
        self.assertEqual((game['position'], game['errors'], game['stars']), (0, 1, 3))
        self.assertEqual([puzzle_path.stars_for(n) for n in (0, 1, 2, 3)], [3, 2, 2, 1])

    def test_levels_open_by_rating_and_by_completion(self):
        self.assertEqual(puzzle_path.highest_open({}, None), 1)
        self.assertEqual(puzzle_path.highest_open({}, 1640), 16)
        self.assertEqual(puzzle_path.highest_open({}, 100), 1)
        self.assertEqual(puzzle_path.highest_open({}, 9999), puzzle_path.LEVELS)
        done = self.run_moves([True] * 10)
        self.assertEqual(puzzle_path.highest_open({4: done}, None), 5)
        self.assertEqual(puzzle_path.current_level({4: done}, 4, 5), 5)


class PathFlowTests(TestCase):
    def setUp(self):
        for i in range(24):
            make_puzzle(f'L{i}', rating=500 + i * 5)
        # Same position everywhere in the fixture: give each its own identity.
        for puzzle in Puzzle.objects.all():
            Puzzle.objects.filter(pk=puzzle.pk).update(position_key=f'key{puzzle.pk}')

    def post(self, name, payload):
        return self.client.post(reverse(name), json.dumps(payload), content_type='application/json')

    def begin(self, level=1, key='a' * 32):
        return self.post('tactics_session_begin', {'key': key, 'percorso': level})

    def solve(self, token, success=True):
        puzzle = self.client.get(reverse('tattica_api_next'), {'session_token': token}).json()['puzzle']
        return self.post('tattica_api_result', {'puzzle_id': puzzle['id'], 'attempt_token': puzzle['attempt_token'],
                                                'success': success, 'played_moves': puzzle['moves'][1:] if success else []}).json()

    def test_play_a_whole_level(self):
        token = self.begin().json()['session_token']
        self.assertEqual(self.solve(token)['path']['position'], 1)
        failed = self.solve(token, False)['path']
        self.assertEqual((failed['position'], failed['errors']), (1, 1))
        for _ in range(9):
            data = self.solve(token)
        self.assertTrue(data['path']['completed'])
        self.assertEqual((data['path']['run_stars'], data['path']['next_level']), (2, 2))
        self.assertEqual(PuzzleAttempt.objects.values('puzzle').distinct().count(), 11)
        page = self.client.get(reverse('puzzle_path'))
        self.assertEqual(page.context['path']['level'], 2)
        self.assertEqual(self.client.get(reverse('puzzle_path'), {'livello': 1}).context['path']['stars'], 2)

    def test_progress_survives_a_new_session(self):
        self.solve(self.begin().json()['session_token'])
        token = self.begin(key='b' * 32).json()['session_token']
        self.assertEqual(self.solve(token)['path']['position'], 2)
        self.assertContains(self.client.get(reverse('puzzle_path')), 'Gioca la casella 3')

    def test_closed_and_invalid_levels_are_refused(self):
        for level in (30, 0, 99, 'x', []):
            self.assertEqual(self.begin(level).status_code, 400)
        self.assertEqual(TacticSession.objects.count(), 0)
        self.assertRedirects(self.client.get(reverse('tattica_allena'), {'percorso': 30}), reverse('puzzle_path'))
        self.assertEqual(self.client.get(reverse('puzzle_path'), {'livello': 30}).context['path']['level'], 1)

    def test_other_training_does_not_move_the_pawn(self):
        token = self.post('tactics_session_begin', {'key': 'c' * 32, 'config': {'mode': 'misto'}}).json()['session_token']
        self.assertIsNone(self.solve(token)['path'])
        self.assertEqual(puzzle_path.progress(), ({}, None))

    def test_pages_render(self):
        for name, params in (('puzzle_path', {}), ('tattica', {}), ('tattica_allena', {'percorso': 1}), ('tattica_allena', {})):
            self.assertEqual(self.client.get(reverse(name), params).status_code, 200)

    def test_empty_catalogue(self):
        Puzzle.objects.all().delete()
        self.assertContains(self.client.get(reverse('puzzle_path')), 'Scarica i primi puzzle')
        token = self.begin().json()['session_token']
        self.assertIsNone(self.client.get(reverse('tattica_api_next'), {'session_token': token}).json()['puzzle'])
