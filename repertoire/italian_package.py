"""Validation for the additive Italian opening study package."""
import json
from pathlib import Path

import chess
from django.core.exceptions import ValidationError

from .opening_study import ITALIAN_PREFIX, family, move_sequence


DATA_FILE = Path(__file__).with_name('data') / 'italian-repertoire.json'


def italian_package():
    package = json.loads(DATA_FILE.read_text(encoding='utf-8'))
    validate_italian_package(package)
    return package


def validate_italian_package(package):
    if move_sequence(package['moves'])[0] != ITALIAN_PREFIX or not package['lines']:
        raise ValidationError('Il pacchetto deve partire dall’Italiana e contenere linee.')
    keys, titles, sequences, choices = set(), set(), set(), {}
    for spec in package['lines']:
        try:
            sequence, notation = move_sequence(spec['pgn'])
        except (ValueError, TypeError) as exc:
            raise ValidationError(f"Sequenza non legale: {spec.get('key', '?')}.") from exc
        if sequence[:5] != ITALIAN_PREFIX or len(sequence) < 7:
            raise ValidationError(f"Prefisso o lunghezza errati: {spec['key']}.")
        if spec['key'] in keys or spec['title'] in titles or sequence in sequences:
            raise ValidationError(f"Linea duplicata nel pacchetto: {spec['key']}.")
        keys.add(spec['key']); titles.add(spec['title']); sequences.add(sequence)
        if spec['group'] != family(sequence):
            raise ValidationError(f"Gruppo non coerente con le mosse: {spec['key']}.")
        if spec['difficulty'] not in ('facile', 'media', 'difficile') or not spec['notes'].strip():
            raise ValidationError(f"Guida o difficoltà mancanti: {spec['key']}.")
        if not spec.get('source_urls') or any(not url.startswith('https://') for url in spec['source_urls']):
            raise ValidationError(f"Fonti mancanti: {spec['key']}.")
        if spec['group'] in ('piano', 'two-knights'):
            board = chess.Board()
            for uci in sequence:
                move = chess.Move.from_uci(uci)
                if board.turn == chess.WHITE:
                    position = board.epd()
                    previous = choices.setdefault(position, move)
                    if previous != move:
                        raise ValidationError(f"Scelte del Bianco incoerenti nel percorso principale: {spec['key']}.")
                board.push(move)
