from io import StringIO
from pathlib import Path

import chess
import chess.pgn
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import OpeningRoot
from .opening_annotations import opening_annotations, read_games
from .opening_study import is_study_root


class ScotchGambitRepertoireTests(TestCase):
    def test_all_lines_reach_the_photo_and_choose_one_white_reply(self):
        path = Path(__file__).parent / 'data' / 'gambetto-scozzese-bianco.pgn'
        games = list(read_games(path.read_text(encoding='utf-8')))
        self.assertEqual(len(games), 21)
        self.assertEqual(len({game.headers['ChapterName'] for game in games}), 21)
        photo = chess.Board()
        for san in 'e4 e5 Nf3 Nc6 Bc4 Nf6 d4 exd4 O-O'.split():
            photo.push_san(san)
        choices = {}
        for game in games:
            self.assertEqual(game.headers['Orientation'], 'white')
            self.assertEqual(list(game.mainline())[8].board().fen(), photo.fen())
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

    def test_import_preserves_progress_and_uses_its_own_collection(self):
        path = Path(__file__).parent / 'data' / 'gambetto-scozzese-bianco.pgn'
        call_command('import_opening_repertoire', str(path), name='Gambetto Scozzese', stdout=StringIO())
        root = OpeningRoot.objects.get(nome='Gambetto Scozzese')
        first = root.linee.get(numero=1)
        first.completamenti = 3
        first.save(update_fields=['completamenti'])
        call_command('import_opening_repertoire', str(path), name=root.nome, stdout=StringIO())
        first.refresh_from_db()
        self.assertEqual(first.completamenti, 3)
        self.assertFalse(root.difesa)
        self.assertFalse(is_study_root(root))
        self.assertEqual(root.linee.count(), 21)
        self.assertFalse(root.linee.filter(flipped=True).exists())
        detail = self.client.get(reverse('opening_detail', args=[root.pk]))
        self.assertContains(detail, 'data-line-play', count=21)
        trainer = self.client.get(reverse('line_training', args=[root.pk, 1]))
        self.assertContains(trainer, 'la posizione della tua foto')
