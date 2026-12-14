"""Validate the coherent Fantasy repertoire before it reaches the live collection."""
import json
from pathlib import Path

import chess
from django.core.exceptions import ValidationError

from .opening_study import FANTASY_PREFIX, anti_caro_family, move_sequence


DATA_FILE = Path(__file__).with_name('data') / 'anti-caro-fantasy.json'


def anti_caro_package():
    package = json.loads(DATA_FILE.read_text(encoding='utf-8'))
    validate_anti_caro_package(package)
    return package


def validate_anti_caro_package(package):
    if move_sequence(package['moves'])[0] != FANTASY_PREFIX[:2] or not package['lines']:
        raise ValidationError('Il pacchetto deve essere un’Anti Caro-Kann per il Bianco.')
    choices, sequences, titles, keys = {}, set(), set(), set()
    for spec in package['lines']:
        try:
            sequence, _ = move_sequence(spec['pgn'])
        except (ValueError, TypeError) as exc:
            raise ValidationError(f"Mosse non legali: {spec.get('key', '?')}.") from exc
        if sequence[:5] != FANTASY_PREFIX or len(sequence) % 2 != 1:
            raise ValidationError('Ogni linea deve partire dalla Fantasy e terminare dopo una mossa del Bianco.')
        if sequence in sequences or spec['title'] in titles or spec['key'] in keys:
            raise ValidationError('Linea, titolo o chiave duplicati nel pacchetto.')
        sequences.add(sequence); titles.add(spec['title']); keys.add(spec['key'])
        if spec['group'] != anti_caro_family(sequence):
            raise ValidationError('Gruppo non coerente con le mosse.')
        if not spec['notes'].strip() or spec['difficulty'] not in ('facile', 'media', 'difficile'):
            raise ValidationError('Guida o difficoltà mancanti.')
        if not spec.get('source_urls') or any(not url.startswith('https://') for url in spec['source_urls']):
            raise ValidationError('Fonti mancanti.')
        board = chess.Board()
        for uci in sequence:
            if board.turn:
                previous = choices.setdefault(board.epd(en_passant='legal'), uci)
                if previous != uci:
                    raise ValidationError(f"Risposte del Bianco in conflitto: {spec['key']}.")
            board.push_uci(uci)


def check_existing_choices(lines, package):
    """Existing user moves also constrain the import, including transpositions."""
    choices = {}
    for pgn in [line.pgn for line in lines] + [spec['pgn'] for spec in package['lines']]:
        board = chess.Board()
        for uci in move_sequence(pgn)[0]:
            if board.turn:
                position = board.epd(en_passant='legal')
                if choices.setdefault(position, uci) != uci:
                    raise ValidationError('Una linea esistente richiede una risposta diversa nella stessa posizione.')
            board.push_uci(uci)
