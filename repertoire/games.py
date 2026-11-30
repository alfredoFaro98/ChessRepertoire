"""PGN archive, validated engine results and repertoire comparison."""
import hashlib
import io
import json
import re

import chess
import chess.pgn
from django.urls import reverse

from .models import OpeningLine
from .validation import position_board
from .utils import tokenize_pgn

MAX_IMPORT_BYTES = 2 * 1024 * 1024
CURRENT_ENGINE = 'Stockfish 19 WASM'
ENGINE_WORKER = 'vendor/stockfish/stockfish-19-single.js'


def clean_pasted_pgn(text):
    text = text.lstrip('\ufeff').strip()
    text = re.sub(r'^```(?:pgn)?\s*\n|\n```\s*$', '', text, flags=re.I)
    text = re.sub(r'\\[ \t]*\r?\n', '\n', text)
    return re.sub(r'\\([.:_#*\[\]()])', r'\1', text).strip()


def parse_games(text):
    if not isinstance(text, str) or len(text.encode('utf-8')) > MAX_IMPORT_BYTES:
        raise ValueError('Il PGN deve avere dimensione massima di 2 MB.')
    stream = io.StringIO(clean_pasted_pgn(text))
    parsed = []
    while True:
        try:
            game = chess.pgn.read_game(stream)
        except (ValueError, RecursionError) as exc:
            raise ValueError('Non riesco a leggere il PGN completo.') from exc
        if game is None:
            break
        if len(parsed) >= 100:
            raise ValueError('Importa al massimo 100 partite alla volta.')
        if game.errors:
            raise ValueError(f'Partita {len(parsed)+1}: contiene mosse non legali ({game.errors[0]}).')
        if game.headers.get('Variant', 'Standard').lower() not in {'standard', 'chess', 'normal'}:
            raise ValueError('Sono supportate le partite di scacchi standard.')
        board = position_board(game.board().fen(en_passant='fen'))
        moves = [move.uci() for move in game.mainline_moves()]
        if len(moves) > 1000 or (not moves and 'FEN' not in game.headers):
            raise ValueError('Inserisci le mosse della partita oppure importa una posizione FEN.')
        headers = dict(game.headers)
        if len(headers) > 100 or any(len(k) > 100 or len(v) > 4096 for k, v in headers.items()):
            raise ValueError('Intestazioni PGN troppo lunghe.')
        result = headers.get('Result', '*')
        if result not in {'1-0', '0-1', '1/2-1/2', '*'}:
            raise ValueError('Risultato della partita non riconosciuto.')
        identity = {key:headers.get(key, '') for key in ('White', 'Black', 'Date', 'Round', 'Site', 'Link')}
        start_fen = board.fen(en_passant='fen')
        identity.update(moves=moves, fen=start_fen)
        fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        parsed.append(dict(fingerprint=fingerprint, pgn=game.accept(chess.pgn.StringExporter(headers=True, variations=True, comments=True)),
                           headers=headers, moves=moves, start_fen=start_fen, white=headers.get('White', '?')[:200],
                           black=headers.get('Black', '?')[:200], played_on=headers.get('Date', '')[:32], result=result))
    if not parsed:
        raise ValueError('Nessuna partita trovata: incolla un PGN con le mosse.')
    return parsed


def parse_import(text, position_title=''):
    """Recognize a bare FEN before passing ordinary PGN to the game parser."""
    if not isinstance(text,str) or len(text.encode('utf-8')) > MAX_IMPORT_BYTES:
        raise ValueError('Il PGN o la FEN deve avere dimensione massima di 2 MB.')
    cleaned = re.sub(r'^```(?:fen|pgn)?\s*\n|\n```\s*$', '', text.lstrip('\ufeff').strip(), flags=re.I)
    cleaned = re.sub(r'^FEN:\s*', '', cleaned, flags=re.I).strip()
    first = cleaned.split()[0] if cleaned else ''
    if first.count('/') != 7:
        return parse_games(text)
    if len(cleaned.split()) != 6:
        raise ValueError('La FEN deve avere 6 campi: pezzi, tratto, arrocco, en passant e due contatori.')
    board = position_board(cleaned)
    game = chess.pgn.Game()
    game.setup(board)
    game.headers.update(Event=position_title.strip() or f'Posizione FEN · mossa {board.fullmove_number}',
                        White='Bianco', Black='Nero', Result='*', SetUp='1', FEN=board.fen(en_passant='fen'))
    return parse_games(game.accept(chess.pgn.StringExporter(headers=True, variations=False, comments=False)))


def game_frames(game):
    board = position_board(game.start_fen)
    if not isinstance(game.moves,list) or not 0 <= len(game.moves) <= 1000:
        raise ValueError('Elenco delle mosse non valido.')
    frames = [{'fen':board.fen(), 'ply':0}]
    moves = []
    for index, uci in enumerate(game.moves):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves: raise ValueError(f'Mossa non legale: {uci}.')
        moves.append({'uci':uci, 'san':board.san(move), 'side':'w' if board.turn else 'b',
                      'label':f'{board.fullmove_number}{"." if board.turn else "..."} {board.san(move)}'})
        board.push(move)
        frames.append({'fen':board.fen(), 'ply':index+1})
    return frames, moves


def integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError('Valore numerico non valido.')
    return value


def validated_analysis(payload, game):
    ply = integer(payload.get('ply'), 0, len(game.moves))
    frames, _ = game_frames(game)
    board = chess.Board(frames[ply]['fen'])
    if payload.get('fen') != board.fen():
        raise ValueError('La valutazione non corrisponde alla posizione della partita.')
    if board.is_game_over():
        return ply, dict(cp=None if board.is_checkmate() else 0, mate=0 if board.is_checkmate() else None,
                         pv=[], depth=0, movetime=0, engine='Posizione conclusa')
    cp, mate = payload.get('cp'), payload.get('mate')
    if (cp is None) == (mate is None):
        raise ValueError('Fornisci una valutazione oppure una distanza dal matto.')
    if cp is not None: integer(cp, -100000, 100000)
    if mate is not None: integer(mate, -1000, 1000)
    depth = integer(payload.get('depth'), 1, 100)
    movetime = integer(payload.get('movetime'), 100, 10000)
    pv = payload.get('pv')
    if not isinstance(pv, list) or not 1 <= len(pv) <= 16:
        raise ValueError('La variante principale deve contenere da 1 a 16 mosse.')
    for uci in pv:
        if not isinstance(uci, str): raise ValueError('Mossa non valida.')
        board.push_uci(uci)
    return ply, dict(cp=cp, mate=mate, pv=pv, depth=depth, movetime=movetime, engine=str(payload.get('engine') or 'Stockfish')[:100])


def analysis_payload(item):
    return {key:getattr(item,key) for key in ('ply','cp','mate','pv','depth','movetime','engine')}


def score_value(item, fen):
    if item['mate'] is None:
        return item['cp']
    if item['mate'] == 0:
        return -10000 if chess.Board(fen).turn else 10000
    return 10000 if item['mate'] > 0 else -10000


def san_variation(fen, pv):
    board = chess.Board(fen)
    result = []
    for uci in pv:
        move = chess.Move.from_uci(uci)
        result.append(board.san(move))
        board.push(move)
    return result


def review_moves(game, analyses=None):
    frames, moves = game_frames(game)
    analyses = {item.ply:analysis_payload(item) for item in game.analyses.all()} if analyses is None else analyses
    for index, move in enumerate(moves):
        before, after = analyses.get(index), analyses.get(index+1)
        move.update(ply=index+1, category='pending', quality='Da analizzare', loss=None, best='', pv=[], depth=None)
        if before and before['pv']:
            move['pv'] = san_variation(frames[index]['fen'], before['pv'])
            move['best'] = move['pv'][0]
        if before is None or after is None:
            continue
        # Scores from different engine generations are not comparable. A terminal
        # position has a deterministic result and can be compared with either.
        engines = {item.get('engine') for item in (before, after)} - {'Posizione conclusa'}
        if len(engines) > 1:
            continue
        sign = 1 if move['side'] == 'w' else -1
        loss = max(0, sign * (score_value(before, frames[index]['fen']) - score_value(after, frames[index+1]['fen'])))
        best = bool(before['pv']) and move['uci'] == before['pv'][0]
        mate = chess.Board(frames[index+1]['fen']).is_checkmate()
        if best or mate:
            loss = 0
        category, label = ('best','Migliore') if best or mate else ('good','Buona')
        for threshold, key, title in ((100,'inaccuracy','Imprecisione'), (200,'mistake','Errore'), (400,'blunder','Errore grave')):
            if loss >= threshold: category, label = key, title
        move.update(category=category, quality=label, loss=loss, depth=min(before['depth'], after['depth']) if after['pv'] else before['depth'])
    return moves


def repertoire_match(game):
    if game.is_position:
        return {'matched':False, 'message':'Una FEN descrive una singola posizione: senza le mosse precedenti non è possibile confrontare il percorso di apertura.'}
    if game.start_fen != chess.STARTING_FEN:
        return {'matched':False, 'message':'Confronto disponibile per partite dalla posizione iniziale standard.'}
    candidates = []
    root_sequences = {}
    for line in OpeningLine.objects.select_related('root').all():
        board = chess.Board()
        try:
            if line.root_id not in root_sequences:
                root_board = chess.Board()
                try: root_sequences[line.root_id] = [root_board.push_san(san).uci() for san in tokenize_pgn(line.root.moves)]
                except ValueError: root_sequences[line.root_id] = []
            root_moves = root_sequences[line.root_id]
            prefix = min(len(root_moves), len(game.moves))
            if game.moves[:prefix] != root_moves[:prefix]: continue
            sequence = [board.push_san(san).uci() for san in tokenize_pgn(line.pgn)]
        except ValueError:
            continue
        common = 0
        for actual, expected in zip(game.moves, sequence):
            if actual != expected: break
            common += 1
        if common >= 2: candidates.append((common, len(sequence), line, sequence))
    if not candidates:
        return {'matched':False, 'message':'Nessuna linea del repertorio coincide con le prime due semimosse.'}
    count, _, line, sequence = max(candidates, key=lambda item:(item[0], item[1]))
    frames, moves = game_frames(game)
    result = {'matched':True, 'opening':line.root.nome, 'covered_plies':count,
              'url':reverse('opening_detail',args=[line.root_id]), 'line_url':reverse('line_detail',args=[line.root_id,line.numero]) if line.numero and line.parent_id is None else None}
    if count == len(game.moves):
        result['message'] = 'Le mosse della partita coincidono fin qui con una linea del repertorio.'
    elif count == len(sequence):
        result['message'] = f'La preparazione copre fino a {moves[count-1]["label"]}; la linea memorizzata termina qui.'
    else:
        expected = sorted({seq[count] for common, _, _, seq in candidates if common == count and len(seq) > count})
        result.update(deviation_ply=count+1, side=moves[count]['side'], actual=moves[count]['label'], expected=san_variation(frames[count]['fen'], expected[:1]))
        # Alternatives are independent moves from the same position.
        result['expected'] = [san_variation(frames[count]['fen'], [uci])[0] for uci in expected]
        result['message'] = f'Prima deviazione: {moves[count]["label"]}, giocata dal {"Bianco" if moves[count]["side"] == "w" else "Nero"}. Uscire dal repertorio non significa commettere un errore.'
    return result
