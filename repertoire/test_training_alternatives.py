import chess
from django.test import TestCase, SimpleTestCase
from django.urls import reverse

from .models import OpeningRoot, OpeningLine, FinaleCapitolo, FinaleLine
from .training_alternatives import line_positions, training_alternatives


class PositionIdentityTests(SimpleTestCase):
    def test_irrelevant_en_passant_targets_and_counters_do_not_change_identity(self):
        one = dict((move, key) for key, move in line_positions('1.Nf3 a6 2.a4 b5'))
        two = dict((move, key) for key, move in line_positions('1.a4 a6 2.Nf3 b5'))
        self.assertEqual(one['b7b5'], two['b7b5'])
        first = line_positions('Kd2', '7k/8/8/8/8/8/8/4K3 w - - 0 1')[0][0]
        later = line_positions('Kd2', '7k/8/8/8/8/8/8/4K3 w - - 17 42')[0][0]
        self.assertEqual(first, later)

    def test_castling_rights_and_legal_en_passant_are_part_of_identity(self):
        loop = line_positions('1.Nf3 Nf6 2.Rg1 Rg8 3.Rh1 Rh8 4.Ng1 Ng8 5.e4')
        self.assertNotEqual(loop[0][0], loop[-1][0])
        ep = '7k/8/8/3pP3/8/8/8/7K w - d6 0 2'
        plain = ep.replace('d6', '-')
        self.assertNotEqual(line_positions('Kh2', ep)[0][0], line_positions('Kh2', plain)[0][0])

    def test_invalid_legacy_lines_are_not_used_as_evidence(self):
        with self.assertRaises(ValueError):
            chess.Board('not a fen')
        self.assertEqual(line_positions('e4', 'not a fen'), ())
        self.assertEqual(line_positions('1.e4 e5 2.Bh6'), ())


class TrainingAlternativesTests(TestCase):
    def setUp(self):
        self.root = OpeningRoot.objects.create(nome='Anti d4', difesa=True)
        self.current = OpeningLine.objects.create(root=self.root, numero=1, titolo='Classica', pgn='1.d4 d5 2.c4 e6')

    def test_other_line_is_recognized_from_exact_position_with_its_title(self):
        alt = OpeningLine.objects.create(root=self.root, numero=2, titolo='Indiana', pgn='1.d4 Nf6 {Alternativa} 2.c4 e6')
        board = chess.Board(); board.push_san('d4')
        index = training_alternatives(self.current)
        self.assertEqual(index[board.epd()]['g8f6'], {'number':2, 'title':'Indiana'})
        self.assertNotIn('d7d5', index[board.epd()])
        response = self.client.get(reverse('line_training', args=[self.root.pk, 1]))
        self.assertEqual(response.context['training_alternatives'], index)
        self.assertContains(response, 'training-alternatives')

    def test_same_move_in_another_position_or_collection_is_not_an_alternative(self):
        OpeningLine.objects.create(root=self.root, numero=2, pgn='1.e4 Nf6')
        other = OpeningRoot.objects.create(nome='Altra raccolta', difesa=True)
        OpeningLine.objects.create(root=other, numero=1, pgn='1.d4 Nf6')
        board = chess.Board(); board.push_san('d4')
        self.assertNotIn(board.epd(), training_alternatives(self.current))

    def test_transpositions_are_matched_even_with_a_different_move_order(self):
        self.current.pgn = '1.Nf3 Nf6 2.g3 g6 3.Bg2 Bg7'
        self.current.save()
        OpeningLine.objects.create(root=self.root, numero=2, titolo='Trasposizione', pgn='1.g3 g6 2.Nf3 Nf6 3.Bg2 d5')
        key = line_positions(self.current.pgn)[-1][0]
        self.assertIn('d7d5', training_alternatives(self.current)[key])

    def test_invalid_and_unnumbered_siblings_do_not_create_false_matches(self):
        OpeningLine.objects.create(root=self.root, numero=2, pgn='1.d4 Nf6 2.Bf5')
        OpeningLine.objects.create(root=self.root, numero=0, pgn='1.d4 c5')
        self.assertEqual(training_alternatives(self.current), {})

    def test_endgames_use_their_starting_fen_and_current_chapter(self):
        chapter = FinaleCapitolo.objects.create(nome='Re')
        fen = '7k/8/8/8/8/8/4K3/8 w - - 0 1'
        current = FinaleLine.objects.create(capitolo=chapter, numero=1, fen_start=fen, pgn='1.Kf3')
        FinaleLine.objects.create(capitolo=chapter, numero=2, titolo='Alternativa', fen_start=fen, pgn='1.Kd3')
        self.assertIn('e2d3', training_alternatives(current)[chess.Board(fen).epd()])
