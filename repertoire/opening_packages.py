"""Small, curated repertoires; importing them must never reset personal study."""
import json
from pathlib import Path

import chess
from django.core.exceptions import ValidationError

from .utils import tokenize_pgn
from .validation import san_line


DATA_FILE = Path(__file__).with_name('data') / 'queens-gambit-repertoires.json'


def queens_gambit_package():
    package = json.loads(DATA_FILE.read_text(encoding='utf-8'))
    validate_opening_package(package)
    return package


def validate_opening_package(package):
    """Validate complete lines, root prefixes and one Black reply per position.

    Position keys exclude move counters so that transpositions are checked too.
    Lines intentionally end after Black's response, ready for Black training.
    """
    names = set()
    keys = set()
    for group in package['groups']:
        if group['name'] in names or group['key'] in keys:
            raise ValidationError('Gruppo di aperture duplicato.')
        names.add(group['name'])
        keys.add(group['key'])
        prefix = tokenize_pgn(group['moves'])
        san_line(group['moves'])
        if len(group['moves']) > 50 or len(group['name']) > 100:
            raise ValidationError('Nome o mosse iniziali troppo lunghi.')
        choices = {}
        line_keys, titles, sequences = set(), set(), set()
        for line in group['lines']:
            moves = tokenize_pgn(line['pgn'])
            if moves[:len(prefix)] != prefix:
                raise ValidationError(f"Prefisso errato: {line['key']}.")
            sequence = tuple(moves)
            if line['key'] in line_keys or line['title'] in titles or sequence in sequences:
                raise ValidationError(f"Linea duplicata: {line['key']}.")
            line_keys.add(line['key'])
            titles.add(line['title'])
            sequences.add(sequence)
            if line['difficulty'] not in ('facile', 'media', 'difficile') or not line['notes'].strip():
                raise ValidationError(f"Dati didattici mancanti: {line['key']}.")
            board = san_line(line['pgn'])
            if board.turn != chess.WHITE or board.is_game_over():
                raise ValidationError(f"La linea deve terminare dopo una risposta del Nero: {line['key']}.")
            board = chess.Board()
            for san in moves:
                move = board.parse_san(san)
                if board.turn == chess.BLACK:
                    position = board.epd()
                    if position in choices and choices[position] != move:
                        raise ValidationError(f"Risposte del Nero incoerenti per trasposizione: {line['key']}.")
                    choices[position] = move
                board.push(move)
