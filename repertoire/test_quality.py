import json
import chess
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from .models import OpeningRoot, OpeningLine, FinaleCapitolo, FinaleLine, FinalePosizione, PuzzleAttempt
from .test_tactics import make_puzzle
from . import tactics
from .validation import position_board, san_line


class StudyValidationTests(TestCase):
    def test_missing_and_adjacent_kings_are_rejected(self):
        for fen in ['8/8/8/8/P7/8/7k/8 w - - 0 1', '8/8/8/8/8/8/4k3/4K3 w - - 0 1']:
            with self.assertRaises(ValidationError): position_board(fen)

    def test_illegal_opening_move_is_rejected(self):
        with self.assertRaises(ValidationError):
            san_line('1.e4 d5 2.exd5 Qxd5 3.Nc3 Qd8 4.d4 g6 5.Bf5')

    def test_compact_pgn_moves_are_counted(self):
        line = OpeningLine(pgn='1.e4 c6 2.d4 d5 3.e5')
        self.assertEqual(line.count_moves(), 5)

    def test_csv_import_rejects_illegal_solution(self):
        with self.assertRaises(tactics.LichessError):
            tactics.puzzle_fields_from_csv({'PuzzleId':'bad','FEN':chess.STARTING_FEN,'Moves':'e2e4 e7e3'})

    def test_model_clean_rejects_a_parent_cycle(self):
        root=OpeningRoot.objects.create(nome='Cycle')
        line=OpeningLine.objects.create(root=root,numero=1,pgn='1.e4')
        line.parent=line
        with self.assertRaises(ValidationError): line.clean()

    def test_numbered_routes_use_stored_numbers(self):
        root=OpeningRoot.objects.create(nome='Gaps')
        OpeningLine.objects.create(root=root,numero=1,pgn='1.e4')
        target=OpeningLine.objects.create(root=root,numero=8,pgn='1.d4')
        response=self.client.get(reverse('line_detail',args=[root.pk,8]))
        self.assertEqual(response.context['line'].pk,target.pk)
        self.assertEqual(response.context['prev_line'].numero,1)
        self.assertEqual(self.client.get(reverse('line_detail',args=[root.pk,2])).status_code,404)

    def test_finale_routes_use_stored_numbers(self):
        chapter=FinaleCapitolo.objects.create(nome='Gaps')
        target=FinaleLine.objects.create(capitolo=chapter,numero=7,fen_start=chess.STARTING_FEN,pgn='1.e4')
        response=self.client.get(reverse('finale_line_detail',args=[chapter.pk,7]))
        self.assertEqual(response.context['line'].pk,target.pk)
        self.assertEqual(self.client.get(reverse('finale_line_detail',args=[chapter.pk,1])).status_code,404)

    def test_theory_positions_are_visible_even_without_training_lines(self):
        chapter = FinaleCapitolo.objects.create(nome='Theory only')
        position = FinalePosizione.objects.create(capitolo=chapter, titolo='Stallo', fen='7k/8/6KP/8/8/8/8/8 w - - 0 1', note='Dopo 1.h7 è stallo.')
        response = self.client.get(reverse('finali_chapter_detail', args=[chapter.pk]))
        self.assertContains(response, f'id="theoryBoard{position.pk}"')
        self.assertContains(response, position.note)
        self.assertContains(response, 'Muove il Bianco')
        self.assertNotContains(response, 'Nessuna linea o posizione ancora')

    def test_invalid_import_does_not_create_partial_opening(self):
        with self.assertLogs('chess.pgn',level='ERROR'):
            response=self.client.post(reverse('import_pgn'),{'new_root_name':'Invalid','pgn_text':'1. e4 e5 2. Bh6'})
        self.assertEqual(response.status_code,200)
        self.assertFalse(OpeningRoot.objects.filter(nome='Invalid').exists())

    def test_training_rejects_malformed_payloads(self):
        root=OpeningRoot.objects.create(nome='Validation')
        OpeningLine.objects.create(root=root,numero=1,pgn='1.e4')
        url=reverse('line_training_event',args=[root.pk,1])
        for payload in [[],None,{'event':'completed','correct_moves':'bad'}, {'event':'completed','correct_moves':0,'total_moves':1}]:
            self.assertEqual(self.client.post(url,data=json.dumps(payload),content_type='application/json').status_code,400)


class ReliablePuzzleResultTests(TestCase):
    def setUp(self):
        self.puzzle=make_puzzle()
        self.payload={'puzzle_id':self.puzzle.pk,'attempt_token':tactics.serialize_puzzle(self.puzzle,'misto')['attempt_token'], 'success':True,'played_moves':['h5f7']}

    def post(self,payload):
        return self.client.post(reverse('tattica_api_result'),data=json.dumps(payload),content_type='application/json')

    def test_repeated_submission_is_saved_once(self):
        first=self.post(self.payload).json()
        second=self.post(self.payload).json()
        self.assertEqual(first['attempt_id'],second['attempt_id'])
        self.assertTrue(second['replayed'])
        self.assertEqual(PuzzleAttempt.objects.count(),1)
        self.puzzle.refresh_from_db()
        self.assertEqual(self.puzzle.attempt_count,1)

    def test_success_requires_the_actual_complete_solution(self):
        for trace in [[],['h5e5'],['a1a8']]:
            self.assertEqual(self.post(dict(self.payload,played_moves=trace)).status_code,400)
        self.assertEqual(PuzzleAttempt.objects.count(),0)

    def test_tampered_token_is_rejected(self):
        self.assertEqual(self.post(dict(self.payload,attempt_token='invalid')).status_code,400)
        other=make_puzzle('other')
        self.assertEqual(self.post(dict(self.payload,puzzle_id=other.pk)).status_code,400)

    def test_hint_does_not_change_rating_or_count_as_autonomous_success(self):
        response=self.post(dict(self.payload,hint_used=True)).json()
        self.assertEqual(response['rating'],1500)
        self.assertEqual(response['rating_delta'],0)
        self.assertTrue(response['assisted'])
        self.puzzle.refresh_from_db()
        self.assertEqual(self.puzzle.success_count,0)
        self.assertIsNotNone(self.puzzle.due_at)

    def test_quiz_cannot_record_a_fabricated_target(self):
        attempt=self.post(self.payload).json()['attempt_id']
        response=self.client.post(reverse('tattica_api_guess'),data=json.dumps({'attempt_id':attempt,'guess':'pin','target':'pin'}),content_type='application/json')
        self.assertEqual(response.status_code,400)

    def test_non_object_json_is_rejected(self):
        for value in [[],None,'invalid',7]: self.assertEqual(self.post(value).status_code,400)


class TrainingReceiptTests(TestCase):
    def setUp(self):
        self.root=OpeningRoot.objects.create(nome='Reliable training')
        self.line=OpeningLine.objects.create(root=self.root,numero=1,pgn='1.e4 e5')
        self.url=reverse('line_training_event',args=[self.root.pk,1])

    def post(self,payload):
        return self.client.post(self.url,data=json.dumps(payload),content_type='application/json')

    def test_duplicate_completion_does_not_increment_progress(self):
        payload={'event':'completed','event_key':'a'*32,'correct_moves':1,'wrong_attempts':0,'total_moves':1}
        first=self.post(payload)
        second=self.post(payload)
        self.assertEqual(first.json(),second.json())
        self.line.refresh_from_db()
        self.assertEqual(self.line.completamenti,1)

    def test_duplicate_mistake_is_not_logged_twice(self):
        payload={'event':'mistake','event_key':'b'*32,'fen':chess.STARTING_FEN,'expected_move':'e4','wrong_move':'d4'}
        self.post(payload);self.post(payload)
        self.assertEqual(self.line.mistake_entries.get().occurrence_count,1)

    def test_direct_training_navigation_initializes_csrf(self):
        from django.test import Client
        client=Client(enforce_csrf_checks=True)
        response=client.get(reverse('line_training',args=[self.root.pk,1]))
        self.assertIn('csrftoken',response.cookies)
        result=client.post(self.url,data=json.dumps({'event':'completed','correct_moves':1,'total_moves':1}),content_type='application/json',HTTP_X_CSRFTOKEN=response.cookies['csrftoken'].value)
        self.assertEqual(result.status_code,200)
