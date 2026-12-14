import chess
from django.test import TestCase
from django.urls import reverse
from .models import OpeningRoot, OpeningLine


class LineStudyTests(TestCase):
    def test_positions_handle_castling_en_passant_promotion_and_disambiguation(self):
        root=OpeningRoot.objects.create(nome='Studio mosse speciali')
        examples=[
            '1.e4 e5 2.Nf3 Nc6 3.Bc4 Nf6 4.O-O Nxe4',
            '1.e4 a6 2.e5 d5 3.exd6',
            '1.a4 h5 2.a5 h4 3.a6 h3 4.axb7 hxg2 5.bxa8=Q gxh1=Q',
            '1.Nf3 d5 2.d4 Nf6 3.Nbd2',
        ]
        for number,pgn in enumerate(examples,1):
            line=OpeningLine.objects.create(root=root,numero=number,pgn=pgn)
            response=self.client.get(reverse('line_detail',args=[root.pk,number]))
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.context['study_error'],'')
            frames=response.context['study_frames']
            for frame in frames:self.assertTrue(chess.Board(frame['fen']).is_valid())
            final=chess.Board(frames[-1]['fen'])
            if number==1:self.assertEqual(final.piece_at(chess.F1),chess.Piece(chess.ROOK,chess.WHITE))
            if number==2:self.assertIsNone(final.piece_at(chess.D5));self.assertEqual(final.piece_at(chess.D6),chess.Piece(chess.PAWN,chess.WHITE))
            if number==3:self.assertEqual(final.piece_at(chess.A8),chess.Piece(chess.QUEEN,chess.WHITE))
            if number==4:self.assertEqual(frames[-1]['from'],'b1')

    def test_invalid_legacy_line_can_still_be_inspected_to_its_last_valid_position(self):
        root=OpeningRoot.objects.create(nome='Da verificare',difesa=True)
        OpeningLine.objects.create(root=root,numero=1,pgn='1.e4 c6 2.Bh6')
        response=self.client.get(reverse('line_detail',args=[root.pk,1]))
        self.assertEqual(response.status_code,200)
        self.assertEqual(len(response.context['study_frames']),3)
        self.assertTrue(response.context['study_error'])
        self.assertContains(response,'data-side="black"')
