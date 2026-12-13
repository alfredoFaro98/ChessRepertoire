from pathlib import Path
from io import StringIO

import chess
import chess.pgn
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import OpeningRoot
from .opening_annotations import opening_annotations, read_games


class PhilidorRepertoireTests(TestCase):
    def test_lines_are_legal_and_choose_one_white_reply_even_after_transpositions(self):
        path = Path(__file__).parent / 'data' / 'anti-philidor-bianco.pgn'
        games = list(read_games(path.read_text(encoding='utf-8')))
        self.assertEqual(len(games), 25)
        choices = {}
        for game in games:
            self.assertEqual(game.headers['Orientation'], 'white')
            self.assertEqual([m.uci() for m in list(game.mainline_moves())[:5]],
                             ['e2e4', 'e7e5', 'g1f3', 'd7d6', 'd2d4'])
            board = game.board()
            for node in game.mainline():
                self.assertIn(node.move, board.legal_moves)
                if board.turn:
                    key = board.epd(en_passant='legal')
                    self.assertEqual(choices.setdefault(key, node.move), node.move)
                board.push(node.move)
            self.assertEqual(board.turn, chess.BLACK)
            notes = opening_annotations(game.accept(chess.pgn.StringExporter(headers=False)))
            self.assertTrue(any(note['comment'] and note['ply'] % 2 == 0 for note in notes))
            self.assertTrue(any(note['comment'] and note['ply'] % 2 for note in notes))
        photo = chess.Board()
        for san in 'e4 e5 Nf3 d6 d4 exd4 Nxd4 Nf6 Nc3 Nbd7 Bg5 Ne5 Qd2 Be7'.split():
            photo.push_san(san)
        nodes = list(games[0].mainline())
        self.assertEqual(nodes[13].board().fen(), photo.fen())
        self.assertEqual(nodes[14].move.uci(), 'e1c1')
        trap = next(game for game in games if 'scopre la donna' in game.headers['ChapterName'])
        self.assertFalse(trap.end().board().pieces(chess.QUEEN, chess.BLACK))
        self.assertEqual(trap.end().board().piece_at(chess.D8), chess.Piece(chess.BISHOP, chess.WHITE))

    def test_import_trains_white_and_keeps_progress_when_repeated(self):
        path = Path(__file__).parent / 'data' / 'anti-philidor-bianco.pgn'
        call_command('import_opening_repertoire', str(path), name='Anti Philidor', stdout=StringIO())
        root = OpeningRoot.objects.get(nome='Anti Philidor')
        root.linee.filter(numero=1).update(completamenti=2)
        call_command('import_opening_repertoire', str(path), name='Anti Philidor', stdout=StringIO())
        self.assertFalse(root.difesa)
        self.assertEqual(root.linee.count(), 25)
        self.assertFalse(root.linee.filter(flipped=True).exists())
        self.assertEqual(root.linee.get(numero=1).completamenti, 2)
        page = self.client.get(reverse('line_training', args=[root.pk, 1]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'posizione della tua foto')
