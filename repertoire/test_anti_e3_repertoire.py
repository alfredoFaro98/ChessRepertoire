from io import StringIO
from pathlib import Path

import chess
import chess.pgn
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import OpeningRoot
from .opening_annotations import opening_annotations, read_games


class AntiE3RepertoireTests(TestCase):
    def test_authored_lines_are_legal_consistent_and_explain_both_sides_of_each_decision(self):
        path = Path(__file__).parent / 'data' / 'anti-e3-vant-kruijs-nero.pgn'
        games = list(read_games(path.read_text(encoding='utf-8')))
        self.assertEqual(len(games), 20)
        self.assertEqual(len({game.headers['ChapterName'] for game in games}), 20)
        choices = {}
        for game in games:
            self.assertEqual(game.headers['Orientation'], 'black')
            moves = list(game.mainline_moves())
            self.assertEqual([move.uci() for move in moves[:2]], ['e2e3', 'd7d5'])
            self.assertEqual(len(moves) % 2, 0)
            board = game.board()
            for node in game.mainline():
                self.assertIn(node.move, board.legal_moves)
                if board.turn == chess.BLACK:
                    key = board.epd(en_passant='legal')
                    if key in choices:
                        self.assertEqual(choices[key], node.move)
                    choices[key] = node.move
                board.push(node.move)
            notes = opening_annotations(game.accept(chess.pgn.StringExporter(headers=False)))
            self.assertTrue(any(note['comment'] and note['ply'] % 2 for note in notes))
            self.assertTrue(any(note['comment'] and note['ply'] % 2 == 0 for note in notes))

        canonical = chess.Board()
        for san in 'd4 d5 c4 e6 Nc3 Nf6 Nf3 Be7 e3 O-O Be2 b6 O-O Bb7 b3 c5 Bb2 Nc6'.split():
            canonical.push_san(san)
        self.assertEqual(games[0].end().board().epd(), canonical.epd())

    def test_import_uses_black_training_and_preserves_a_repeated_imports_progress(self):
        path = Path(__file__).parent / 'data' / 'anti-e3-vant-kruijs-nero.pgn'
        call_command('import_opening_repertoire', str(path), name='Anti 1.e3', black=True, stdout=StringIO())
        root = OpeningRoot.objects.get(nome='Anti 1.e3')
        first = root.linee.get(numero=1)
        first.completamenti = 2
        first.save(update_fields=['completamenti'])
        call_command('import_opening_repertoire', str(path), name=root.nome, black=True, stdout=StringIO())
        first.refresh_from_db()
        self.assertEqual(first.completamenti, 2)
        self.assertTrue(root.difesa)
        self.assertEqual(root.linee.count(), 20)
        self.assertEqual(root.linee.filter(flipped=True).count(), 20)
        page = self.client.get(reverse('line_training', args=[root.pk, 1]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Occupa d5')
