"""Bundled endgames: verified teaching lines and non-mating practical puzzles."""
import json
from functools import lru_cache
from pathlib import Path

import chess
from django.core.exceptions import ValidationError

DATA_DIR = Path(__file__).parent / 'data'
ENDGAME_THEMES = {
    'pawnEndgame': ('Finali di pedoni', 'Corse alla promozione, tempi del re e pedoni passati.'),
    'rookEndgame': ('Finali di torre', 'Attività delle torri, pedoni passati e risorse difensive.'),
    'bishopEndgame': ('Finali di alfiere', 'Diagonali, blocco e colore delle case di promozione.'),
    'knightEndgame': ('Finali di cavallo', 'Salti, forchette e blocco dei pedoni passati.'),
    'queenEndgame': ('Finali di donna', 'Scacchi, promozione e coordinazione tra donna e re.'),
    'queenRookEndgame': ('Donna e torre', 'Calcolo e conversione con i pezzi pesanti.'),
    'endgame': ('Finali misti', 'Posizioni pratiche della fase finale della partita.'),
}
ENDGAME_KEYS = frozenset(ENDGAME_THEMES)


def theme_entries():
    return {key: {'nome':title,'gruppo':'Altro','descrizione':description,
                  'segnali':['Controlla promozioni, scacchi e attività del re.'],'quiz':False}
            for key,(title,description) in ENDGAME_THEMES.items()}


@lru_cache(maxsize=1)
def study_package():
    return json.loads((DATA_DIR / 'endgames-lessons.json').read_text(encoding='utf-8'))


def result_winner(category, turn):
    if category == 'draw':
        return 'draw'
    if category not in ('win','loss'):
        raise ValidationError('Esito tablebase non definitivo.')
    colour = turn if category == 'win' else not turn
    return 'w' if colour else 'b'


def validate_topic(topic):
    """Replay every move and check the bundled probe at both ends of each ply."""
    from .validation import position_board
    board = position_board(topic['fen'])
    if len(board.piece_map()) > 7 or board.castling_rights or not topic['uci']:
        raise ValidationError('La lezione richiede da tre a sette pezzi senza arrocco.')
    if len(topic['proof']) != len(topic['uci']):
        raise ValidationError('Verifica tablebase incompleta.')
    for uci, proof in zip(topic['uci'],topic['proof']):
        if proof['fen'] != board.fen() or proof['move'] != uci:
            raise ValidationError('La verifica tablebase non corrisponde alla variante.')
        if result_winner(proof['category'],board.turn) != topic['winner']:
            raise ValidationError('La variante cambia l’esito iniziale.')
        try:
            board.push_uci(uci)
        except ValueError as exc:
            raise ValidationError('Mossa non legale nella lezione.') from exc
        if result_winner(proof['after_category'],board.turn) != topic['winner']:
            raise ValidationError('La mossa non mantiene l’esito teorico.')
    final = topic['final']
    if final['fen'] != board.fen() or result_winner(final['category'],board.turn) != topic['winner']:
        raise ValidationError('Esito finale incoerente con la verifica.')
    return board


def teaching_line(topic, mirrored=False):
    """Mirror ranks AND colours, preserving pawn direction and promotion rights."""
    original = chess.Board(topic['fen'])
    board = original.mirror() if mirrored else original.copy()
    fen = board.fen()
    sans = []
    for uci in topic['uci']:
        move = chess.Move.from_uci(uci)
        if mirrored:
            move = chess.Move(chess.square_mirror(move.from_square),chess.square_mirror(move.to_square),promotion=move.promotion)
        if move not in board.legal_moves:
            raise ValidationError('Trasformazione della lezione non legale.')
        prefix = f'{board.fullmove_number}.' if board.turn else f'{board.fullmove_number}...'
        sans.append(prefix+' '+board.san(move))
        board.push(move)
    winner = topic['winner']
    if mirrored and winner != 'draw':
        winner = 'b' if winner == 'w' else 'w'
    outcome = 'Patta con gioco corretto' if winner == 'draw' else ('Vince il Bianco' if winner == 'w' else 'Vince il Nero')
    note = topic['plan']
    if mirrored:
        note += '\nDisposizione a colori invertiti: applica lo stesso principio all’altro lato.'
    note += f'\nEsito iniziale: {outcome}. Posizione e ogni mossa verificate con le tablebase Syzygy di Lichess; la variante conserva l’esito.'
    note += '\nLa linea illustra una tecnica e può fermarsi prima della conclusione della partita. Nell’allenamento riproduci questa variante: altre mosse possono essere altrettanto corrette.'
    return {'fen_start':fen,'pgn':' '.join(sans),'note':note,'outcome':outcome,
            'flipped':chess.Board(fen).turn is False,
            'titolo':topic['title']+(' · colori invertiti' if mirrored else ''),
            'difficolta':topic['difficulty']}
