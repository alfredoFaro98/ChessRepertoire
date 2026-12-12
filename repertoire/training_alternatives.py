"""Recognize replies stored in other lines, using legal position identity."""
from functools import lru_cache

import chess

from .models import OpeningLine
from .utils import tokenize_pgn


@lru_cache(maxsize=256)
def line_positions(pgn, fen=chess.STARTING_FEN):
    positions = []
    try:
        board = chess.Board(fen)
        if not board.is_valid():
            return ()
        for token in tokenize_pgn(pgn):
            move = board.parse_san(token)
            # Ignore counters, preserve turn and castling, and only retain an
            # en-passant square when a legal en-passant capture exists.
            positions.append((board.epd(en_passant='legal'), move.uci()))
            board.push(move)
    except ValueError:
        return ()
    return tuple(positions)


def training_alternatives(line):
    opening = isinstance(line, OpeningLine)
    start = chess.STARTING_FEN if opening else line.fen_start
    keys = {key for key, _ in line_positions(line.pgn, start)}
    if not keys:
        return {}
    siblings = line.root.linee if opening else line.capitolo.linee
    fields = ['numero', 'titolo', 'pgn'] + ([] if opening else ['fen_start'])
    rows = siblings.filter(numero__gt=0).exclude(pk=line.pk).order_by('numero', 'pk').values(*fields)
    index = {}
    for row in rows:
        try:
            positions = line_positions(row['pgn'], chess.STARTING_FEN if opening else row['fen_start'])
        except ValueError:
            continue
        for key, move in positions:
            if key in keys:
                index.setdefault(key, {}).setdefault(move, {'number':row['numero'], 'title':row['titolo'] or ''})
    return index
