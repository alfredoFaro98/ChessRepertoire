"""Validation shared by the admin, importers and the study-data audit."""
import chess
from django.core.exceptions import ValidationError


def position_board(fen):
    try:
        board = chess.Board(fen)
    except (ValueError, TypeError) as exc:
        raise ValidationError('Posizione FEN non leggibile.') from exc
    if not board.is_valid():
        if board.king(chess.WHITE) is None or board.king(chess.BLACK) is None:
            reason = 'Devono essere presenti entrambi i re.'
        else:
            reason = 'Controlla la posizione dei re, gli scacchi e i diritti di arrocco.'
        raise ValidationError('Posizione non valida. ' + reason)
    return board


def san_line(pgn, fen=chess.STARTING_FEN):
    from .utils import tokenize_pgn
    board = position_board(fen)
    moves = tokenize_pgn(pgn)
    if not moves:
        raise ValidationError('Inserisci almeno una mossa.')
    for index, san in enumerate(moves):
        try:
            board.push_san(san)
        except ValueError as exc:
            raise ValidationError(f'Mossa {index + 1} non legale: {san}.') from exc
    return board


def puzzle_line(fen, moves):
    board = position_board(fen)
    sequence = moves.split() if isinstance(moves, str) else list(moves)
    if len(sequence) < 2:
        raise ValidationError('Il puzzle deve contenere la mossa iniziale e la soluzione.')
    for index, uci in enumerate(sequence):
        try:
            move = chess.Move.from_uci(uci)
            if move not in board.legal_moves:
                raise ValueError(uci)
            board.push(move)
        except (ValueError, TypeError) as exc:
            raise ValidationError(f'Mossa {index + 1} del puzzle non legale: {uci}.') from exc
    return board
