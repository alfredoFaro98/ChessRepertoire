"""Keep PGN teaching notes attached to their move, separately from move identity."""
import io

import chess
import chess.pgn

NAG_SYMBOLS = {1:'!', 2:'?', 3:'!!', 4:'??', 5:'!?', 6:'?!', 10:'=', 13:'∞',
               14:'⩲', 15:'⩱', 16:'±', 17:'∓', 18:'+−', 19:'−+'}


def read_games(text):
    stream = io.StringIO(text or '')
    while (game := chess.pgn.read_game(stream)) is not None:
        if game.errors:
            raise ValueError('Il PGN contiene mosse non legali: ' + str(game.errors[0]))
        if game.board().fen() != chess.STARTING_FEN:
            raise ValueError('Per le aperture importa una partita dalla posizione iniziale standard.')
        yield game


def extract_opening_records(text, include_variations=False):
    records = []
    for game in read_games(text):
        def collect(node, path):
            if not node.variations:
                if path:
                    result = chess.pgn.Game()
                    result.comment = game.comment
                    target = result
                    for source in path:
                        target = target.add_variation(source.move)
                        target.comment = source.comment
                        target.starting_comment = source.starting_comment
                        target.nags = set(source.nags)
                    pgn = result.accept(chess.pgn.StringExporter(headers=False, variations=False, comments=True, columns=None))
                    black = game.headers.get('Orientation', '').lower() == 'black'
                    records.append({'pgn':pgn, 'title':game.headers.get('ChapterName', ''),
                                    'section':game.headers.get('White' if black else 'Black', ''),
                                    'black':black})
                return
            for child in node.variations if include_variations else node.variations[:1]:
                collect(child, path + [child])
        collect(game, [])
    return records


def opening_annotations(pgn):
    try:
        game = next(read_games(pgn), None)
    except ValueError:
        # Legacy lines with invalid moves still open for inspection.
        return []
    if game is None:
        return []
    positions = [{'ply':0, 'label':'Posizione iniziale', 'comment':game.comment, 'symbols':[]}]
    board = game.board()
    for ply, node in enumerate(game.mainline(), 1):
        label = f'{board.fullmove_number}{"." if board.turn else "…"} {board.san(node.move)}'
        positions.append({'ply':ply, 'label':label, 'comment':node.comment,
                          'symbols':[NAG_SYMBOLS.get(nag, f'${nag}') for nag in sorted(node.nags)]})
        board.push(node.move)
    return positions
