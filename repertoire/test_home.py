from datetime import datetime, timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .home import GOAL_COOKIE, daily_goal, greeting
from .models import (
    FinaleCapitolo, FinaleLine, GamePositionAnalysis, MateExampleCompletion, OpeningLine, OpeningRoot, Puzzle, PuzzleAttempt,
)
from .test_games import make_game

FEN = 'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 1'


class HomeTests(TestCase):
    def setUp(self):
        self.now = timezone.now()

    def home(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        return response

    def card(self, key):
        return next(item for item in self.home().context['menu_items'] if item['key'] == key)

    def line(self, root, number, pgn, trained=None, due=None, title=''):
        return OpeningLine.objects.create(root=root, numero=number, pgn=pgn, titolo=title, last_reviewed=trained, due_at=due,
                                          review_attempts=int(trained is not None), completamenti=int(trained is not None))

    def puzzle(self, key, **values):
        return Puzzle.objects.create(lichess_id=key, fen=FEN, moves='f3f7 e8e7 f7e7', themes=' backRankMate mate ', **values)

    def test_empty_database_invites_to_import_without_invented_numbers(self):
        response = self.home()
        self.assertEqual(response.context['resume']['url'], reverse('import_pgn'))
        self.assertIn('iniziamo?', response.context['greeting'])
        self.assertEqual(response.context['daily']['solved'], 0)
        self.assertEqual(self.card('games_list')['figure'], 'Aggiungi la tua prima partita')
        self.assertEqual(self.card('tattica')['figure'], 'Inizia dal primo')

    def test_resume_follows_the_last_opening_trained_and_its_longest_overdue_line(self):
        old = OpeningRoot.objects.create(nome='Vecchia', moves='1. d4', preferito=True)
        self.line(old, 1, '1. d4 d5', self.now - timedelta(days=9), self.now - timedelta(days=8))
        root = OpeningRoot.objects.create(nome='Najdorf', moves='1. e4 c5', difesa=True)
        self.line(root, 1, '1. e4 c5 2. Nf3', self.now - timedelta(hours=5), self.now + timedelta(days=1), 'Attacco inglese')
        self.line(root, 2, '1. e4 c5 2. d4')
        self.line(root, 3, '1. e4 c5 2. c3', self.now - timedelta(days=3), self.now - timedelta(days=1))
        response = self.home()
        resume = response.context['resume']
        self.assertEqual(resume['title'], 'Najdorf')
        self.assertIn('2 varianti da ripassare', resume['text'])
        self.assertIn('Attacco inglese', resume['text'])
        self.assertEqual(resume['url'], reverse('line_training', args=[root.pk, 3]))
        self.assertContains(response, 'riprendiamo?')
        self.assertEqual(self.card('opening_list')['figure'], '3 varianti da ripassare')

    def test_duplicate_lines_of_a_study_repertoire_count_as_on_their_page(self):
        root = OpeningRoot.objects.create(nome='Caro', moves='1. e4 c6', difesa=True)
        self.line(root, 1, '1. e4 c6 2. d4 d5')
        self.line(root, 2, '1.e4 c6 2.d4 d5')
        page = self.client.get(reverse('opening_list'))
        self.assertEqual(page.context['openings'][0]['due_linee'], 1)
        self.assertEqual(self.card('opening_list')['figure'], '1 variante da ripassare')

    def test_all_reviewed_and_invalid_lines_do_not_break_the_page(self):
        root = OpeningRoot.objects.create(nome='Errata', moves='1. e4 zz')
        self.line(root, 1, 'non una mossa', self.now, self.now + timedelta(days=2))
        self.assertEqual(self.home().context['resume']['eyebrow'], 'Tutto in pari')
        self.assertEqual(self.card('opening_list')['figure'], 'Tutto ripassato')

    def test_endgame_card_shows_the_chapter_in_progress_and_the_next_lesson(self):
        first = FinaleCapitolo.objects.create(nome='Pedoni', ordine=1)
        tower = FinaleCapitolo.objects.create(nome='Torri', ordine=2)
        fen = '4k3/8/8/8/8/8/4P3/4K3 w - - 0 1'
        FinaleLine.objects.create(capitolo=first, numero=1, fen_start=fen, pgn='1. e4', titolo='Quadrato')
        FinaleLine.objects.create(capitolo=tower, numero=1, fen_start=fen, pgn='1. e4', titolo='Philidor', completamenti=1,
                                  review_attempts=1, last_reviewed=self.now, due_at=self.now - timedelta(hours=1))
        FinaleLine.objects.create(capitolo=tower, numero=2, fen_start=fen, pgn='1. e4', titolo='Lucena · colori invertiti')
        card = self.card('finali_list')
        self.assertEqual((card['figure'], card['note']), ('Torri, 1 su 2', 'Prossimo: Lucena'))
        self.assertEqual(self.home().context['resume']['url'], reverse('finale_line_training', args=[tower.pk, 1]))

    def test_puzzles_due_rating_and_mate_schemes(self):
        due = self.puzzle('due', due_at=self.now - timedelta(hours=1))
        self.puzzle('later', due_at=self.now + timedelta(days=1))
        PuzzleAttempt.objects.create(puzzle=due, success=False, rating_after=1640, created_at=self.now)
        card = self.card('tattica')
        self.assertEqual((card['figure'], card['note']), ('1 da rivedere', 'Rating 1640'))
        self.assertEqual(self.card('mates_list')['figure'], '1 schema da ripassare')
        self.assertIn('mode=ripasso', self.home().context['resume']['url'])

    def test_games_waiting_for_a_complete_analysis(self):
        game = make_game()
        self.assertEqual(self.card('games_list')['figure'], '1 da rivedere con Stockfish')
        GamePositionAnalysis.objects.bulk_create(GamePositionAnalysis(game=game, ply=ply, cp=0) for ply in range(len(game.moves) + 1))
        self.assertEqual(self.card('games_list')['figure'], '1 partita analizzata')

    def test_goal_counts_distinct_solved_puzzles_and_is_kept_by_the_browser(self):
        for index in range(6):
            puzzle = self.puzzle(f'p{index}')
            PuzzleAttempt.objects.create(puzzle=puzzle, success=index < 5, created_at=self.now)
        PuzzleAttempt.objects.create(puzzle=Puzzle.objects.get(lichess_id='p0'), success=True, created_at=self.now)
        daily = self.home().context['daily']
        self.assertEqual((daily['solved'], daily['goal'], daily['percent'], daily['reached']), (5, 20, 25, False))
        url = reverse('daily_goal')
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url, {'goal': '5'}), reverse('home'))
        self.assertContains(self.home(), 'Obiettivo raggiunto')
        for value, expected in (('9999', 200), ('1', 5), ('abc', 20)):
            self.client.post(url, {'goal': value})
            self.assertEqual(self.home().context['daily']['goal'], expected)
        self.client.cookies[GOAL_COOKIE] = 'manomesso'
        self.assertEqual(self.home().context['daily']['goal'], 20)

    def test_streak_survives_until_midnight_and_stops_at_the_first_gap(self):
        noon = timezone.make_aware(datetime(2027, 1, 6, 12))  # Wednesday
        puzzle = self.puzzle('serie')
        for days in (1, 2, 4):
            PuzzleAttempt.objects.create(puzzle=puzzle, success=False, created_at=noon - timedelta(days=days))
        daily = daily_goal(20, noon.date())
        self.assertEqual(daily['streak'], 2)
        self.assertIn('non fermarti oggi', daily['message'])
        self.assertEqual([day['state'] for day in daily['week']], ['done', 'done', 'today'] + ['future'] * 4)
        completion = MateExampleCompletion.objects.create(lesson_key='x', example_hash='y')
        MateExampleCompletion.objects.filter(pk=completion.pk).update(completed_at=noon)
        self.assertEqual(daily_goal(20, noon.date())['streak'], 3)

    def test_greeting_follows_the_local_time(self):
        self.assertEqual([greeting(hour) for hour in (4, 5, 12, 13, 17, 18)],
                         ['Buonasera', 'Buongiorno', 'Buongiorno', 'Buon pomeriggio', 'Buon pomeriggio', 'Buonasera'])
        with patch('repertoire.home.timezone.now', return_value=timezone.make_aware(datetime(2027, 1, 6, 21))):
            self.assertContains(self.home(), 'Buonasera')
