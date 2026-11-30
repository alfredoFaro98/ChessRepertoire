"""Final-position thumbnails and evaluation sparklines for the game archive."""
import chess
import chess.svg

from . import games


def archive_preview(game, analyses):
    frames,_=games.game_frames(game)
    board=chess.Board(frames[-1]['fen'])
    image=chess.svg.board(board,size=180,coordinates=False,orientation=game.player_side!='b',
        lastmove=chess.Move.from_uci(game.moves[-1]) if game.moves else None,
        check=board.king(board.turn) if board.is_check() else None,
        colors={'square light':'#eeeed2','square dark':'#769656'})
    path=[];dots=[];connected=False;previous_engine=None;previous_ply=None
    for analysis in sorted(analyses,key=lambda item:item.ply):
        if not 0<=analysis.ply<len(frames) or (analysis.cp is None and analysis.mate is None):
            connected=False
            continue
        value=games.score_value({'cp':analysis.cp,'mate':analysis.mate},frames[analysis.ply]['fen'])
        x=analysis.ply*240/max(1,len(frames)-1)
        y=30-26*max(-600,min(600,value))/600
        same_engine=(previous_engine==analysis.engine or previous_engine=='Posizione conclusa' or analysis.engine=='Posizione conclusa')
        if previous_ply is None or analysis.ply!=previous_ply+1 or not same_engine:
            connected=False
        point={'x':f'{x:.2f}','y':f'{y:.2f}'}
        dots.append(point)
        path.append(('L' if connected else 'M')+' '+point['x']+' '+point['y'])
        connected=True;previous_ply=analysis.ply;previous_engine=analysis.engine
    return {'final_fen':board.fen(),'svg':image,'chart_path':' '.join(path),'chart_dots':dots,
            'has_chart':bool(dots) and not game.is_position,
            'chart_empty':'Posizione singola · nessun andamento' if game.is_position else 'Analisi da avviare',
            'position_label':'Posizione FEN' if game.is_position else 'Posizione finale'}
