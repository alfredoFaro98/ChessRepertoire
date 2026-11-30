import io
import json
from datetime import timedelta

import chess
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from . import games
from .game_views import GameImportForm
from .models import PlayedGame, GamePositionAnalysis, PersonalExercise, PersonalExerciseAttempt, OpeningRoot, OpeningLine

PGN = '''[Event "Test"]
[White "Alice"]
[Black "Bob"]
[Date "2026.11.29"]
[Result "*"]
[TimeControl "600"]

1. e4 {Un commento} e5 2. Nf3 Nc6 *'''

FEN = 'r1b1r1k1/p2p2pp/3q4/1ppP1p2/N1R1n3/1P1QPN2/1P4PP/R5K1 w - b6 0 22'


def make_game(text=PGN):
    return PlayedGame.objects.create(**games.parse_games(text)[0])


class GameImportTests(TestCase):
    def test_bare_fen_preserves_all_fields_and_has_one_frame(self):
        values=games.parse_import(FEN,'Posizione da studiare')[0]
        game=PlayedGame.objects.create(**values)
        game.full_clean()
        self.assertTrue(game.is_position)
        self.assertEqual(game.start_fen,FEN)
        self.assertEqual(game.display_title,'Posizione da studiare')
        self.assertEqual(len(games.game_frames(game)[0]),1)
        self.assertIn('b6 0 22',game.pgn)
        self.assertEqual(games.parse_games(game.pgn)[0]['start_fen'],FEN)

    def test_fen_import_reopens_duplicate_and_accepts_a_fen_file(self):
        first=self.client.post(reverse('games_import'),{'pgn_text':FEN})
        self.assertEqual(first.status_code,302)
        game=PlayedGame.objects.get()
        self.assertEqual(game.player_side,'w')
        upload=SimpleUploadedFile('position.fen',FEN.encode())
        self.client.post(reverse('games_import'),{'pgn_file':upload})
        self.assertEqual(PlayedGame.objects.count(),1)
        page=self.client.get(reverse('game_detail',args=[game.pk]))
        self.assertContains(page,'Valutazione della posizione')
        self.assertTrue(page.context['game_data']['is_position'])

    def test_invalid_and_incomplete_fen_are_rejected(self):
        for text in [FEN.replace('R5K1','R7'),FEN.rsplit(' ',1)[0]]:
            response=self.client.post(reverse('games_import'),{'pgn_text':text})
            self.assertEqual(response.status_code,200)
        self.assertEqual(PlayedGame.objects.count(),0)

    def test_copied_markdown_and_headers_survive(self):
        escaped = PGN.replace('\n', '\\\n').replace('1.', '1\\.')
        parsed = games.parse_games('```pgn\n'+escaped+'\n```')[0]
        self.assertEqual(len(parsed['moves']),4)
        self.assertEqual(parsed['headers']['TimeControl'],'600')
        self.assertIn('Un commento',parsed['pgn'])

    def test_bulk_import_is_atomic_when_a_later_game_is_invalid(self):
        text=PGN+'\n\n[White "Illegal"]\n\n1. e4 e5 2. Bh6 *'
        with self.assertLogs('chess.pgn',level='ERROR'):
            response=self.client.post(reverse('games_import'),{'pgn_text':text})
        self.assertEqual(response.status_code,200)
        self.assertEqual(PlayedGame.objects.count(),0)

    def test_duplicate_import_preserves_notes_and_analysis(self):
        first=self.client.post(reverse('games_import'),{'pgn_text':PGN,'player_side':'b'})
        self.assertEqual(first.status_code,302)
        game=PlayedGame.objects.get()
        game.notes='Appunti personali'; game.save()
        self.client.post(reverse('games_import'),{'pgn_text':PGN})
        self.assertEqual(PlayedGame.objects.count(),1)
        game.refresh_from_db()
        self.assertEqual(game.player_side,'b')
        self.assertEqual(game.notes,'Appunti personali')

    def test_file_import_and_nickname_choose_each_side(self):
        other=PGN.replace('[White "Alice"]','[White "Bob"]').replace('[Black "Bob"]','[Black "Alice"]')
        upload=SimpleUploadedFile('games.pgn',(PGN+'\n\n'+other).encode())
        response=self.client.post(reverse('games_import'),{'pgn_file':upload,'nickname':'alice'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(set(PlayedGame.objects.values_list('player_side',flat=True)),{'w','b'})

    def test_empty_oversized_and_unsupported_variant_are_rejected(self):
        for text in ['', 'a'*(games.MAX_IMPORT_BYTES+1), PGN.replace('[Event "Test"]','[Variant "Atomic"]')]:
            with self.assertRaises(ValueError): games.parse_games(text)

    def test_import_retains_legal_custom_start(self):
        text='[SetUp "1"]\n[FEN "7k/8/6KP/8/8/8/8/8 w - - 0 1"]\n\n1. h7 1/2-1/2'
        game=make_game(text)
        self.assertEqual(game.moves,['h6h7'])
        self.assertFalse(games.repertoire_match(game)['matched'])


class GameDeleteTests(TestCase):
    def setUp(self):
        self.game=make_game()
        self.other=make_game(PGN.replace('[White "Alice"]','[White "Carol"]'))
        self.url=reverse('game_delete',args=[self.game.pk])
        for game,key in [(self.game,'a'*32),(self.other,'b'*32)]:
            GamePositionAnalysis.objects.create(game=game,ply=0,cp=0,pv=['e2e4'],depth=14)
            exercise=PersonalExercise.objects.create(game=game,ply=0,fen=game.start_fen,solution=['e2e4'],title='Ripasso')
            PersonalExerciseAttempt.objects.create(exercise=exercise,key=key,move='e2e4',success=True)

    def test_get_shows_confirmation_and_counts_without_deleting(self):
        response=self.client.get(self.url)
        self.assertContains(response,'Alice — Bob')
        self.assertContains(response,'1 posizioni analizzate · 1 esercizi personali collegati.')
        self.assertContains(response,'Elimina definitivamente')
        self.assertEqual(PlayedGame.objects.count(),2)

    def test_post_without_explicit_confirmation_does_not_delete(self):
        self.assertEqual(self.client.post(self.url).status_code,400)
        self.assertTrue(PlayedGame.objects.filter(pk=self.game.pk).exists())

    def test_confirmed_post_deletes_only_selected_game_and_its_related_records(self):
        response=self.client.post(self.url,{'confirm':'delete'},follow=True)
        self.assertContains(response,'Eliminata: Alice — Bob.')
        self.assertFalse(PlayedGame.objects.filter(pk=self.game.pk).exists())
        self.assertEqual(list(PlayedGame.objects.values_list('pk',flat=True)),[self.other.pk])
        self.assertEqual(GamePositionAnalysis.objects.get().game_id,self.other.pk)
        self.assertEqual(PersonalExercise.objects.get().game_id,self.other.pk)
        self.assertEqual(PersonalExerciseAttempt.objects.get().key,'b'*32)
        self.assertEqual(self.client.post(self.url,{'confirm':'delete'}).status_code,404)

    def test_delete_requires_csrf(self):
        client=Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(self.url,{'confirm':'delete'}).status_code,403)
        self.assertTrue(PlayedGame.objects.filter(pk=self.game.pk).exists())

    def test_filters_and_page_are_preserved_with_local_redirect(self):
        url=self.url+'?q=Alice%20%26%20Bob&result=*&page=2'
        response=self.client.get(url)
        self.assertEqual(response.context['return_url'],reverse('games_list')+'?q=Alice+%26+Bob&result=%2A&page=2')
        response=self.client.post(url,{'confirm':'delete'})
        self.assertEqual(response.url,reverse('games_list')+'?q=Alice+%26+Bob&result=%2A&page=2')

    def test_fen_can_be_deleted_and_archive_exposes_individual_delete_links(self):
        game=PlayedGame.objects.create(**games.parse_import(FEN)[0])
        url=reverse('game_delete',args=[game.pk])
        self.assertContains(self.client.get(reverse('games_list')),url)
        self.assertContains(self.client.get(url),'Eliminare questa posizione?')
        self.assertEqual(self.client.post(url,{'confirm':'delete'}).status_code,302)
        self.assertEqual(PlayedGame.objects.count(),2)


class GameAnalysisTests(TestCase):
    def setUp(self):
        self.game=make_game()
        self.url=reverse('game_analysis',args=[self.game.pk])
        self.payload={'ply':0,'fen':self.game.start_fen,'cp':25,'mate':None,'pv':['d2d4','d7d5'],'depth':14,'movetime':500,'engine':'Stockfish test'}

    def post(self,data):
        return self.client.post(self.url,data=json.dumps(data),content_type='application/json')

    def test_analysis_resumes_and_repeated_positions_are_upserts(self):
        self.assertEqual(self.post(self.payload).status_code,200)
        self.post(self.payload)
        self.assertEqual(self.game.analyses.count(),1)
        response=self.client.get(reverse('game_detail',args=[self.game.pk]))
        self.assertEqual(len(response.context['game_data']['analyses']),1)

    def test_invalid_fen_pv_scores_and_non_object_payload_are_rejected(self):
        for data in [[], dict(self.payload,fen='wrong'),dict(self.payload,pv=['e2e5']),dict(self.payload,cp=True),dict(self.payload,mate=2),dict(self.payload,ply=20),dict(self.payload,depth='14')]:
            self.assertEqual(self.post(data).status_code,400,data)
        self.assertFalse(self.game.analyses.exists())

    def test_shallower_result_does_not_replace_deeper_saved_result(self):
        self.post(self.payload)
        self.post(dict(self.payload,depth=7,cp=-400))
        self.assertEqual(self.game.analyses.get().cp,25)

    def test_current_engine_replaces_deeper_legacy_results_and_cannot_be_downgraded(self):
        legacy=dict(self.payload,engine='Stockfish 2018-11-29 Multi-Variant',depth=30)
        self.post(legacy)
        self.post(dict(self.payload,engine=games.CURRENT_ENGINE,depth=10,cp=40))
        self.assertEqual(self.game.analyses.get().engine,games.CURRENT_ENGINE)
        self.assertEqual(self.game.analyses.get().depth,10)
        self.post(dict(legacy,depth=40,cp=-500))
        self.assertEqual(self.game.analyses.get().cp,40)
        self.post(dict(self.payload,engine=games.CURRENT_ENGINE,depth=7,cp=-200))
        self.assertEqual(self.game.analyses.get().cp,40)

    def test_engine_upgrade_never_classifies_moves_using_incompatible_scores(self):
        rows={0:{'cp':80,'mate':None,'pv':['d2d4'],'depth':14,'engine':games.CURRENT_ENGINE},
              1:{'cp':-500,'mate':None,'pv':['e7e5'],'depth':14,'engine':'Stockfish 2018-11-29 Multi-Variant'}}
        self.assertEqual(games.review_moves(self.game,rows)[0]['category'],'pending')
        rows[1]['engine']=games.CURRENT_ENGINE
        self.assertEqual(games.review_moves(self.game,rows)[0]['category'],'blunder')

    def test_review_uses_full_stockfish_and_exposes_rotation_and_upgrade(self):
        response=self.client.get(reverse('game_detail',args=[self.game.pk]))
        self.assertEqual(response.context['game_data']['engine_name'],games.CURRENT_ENGINE)
        self.assertEqual(response.context['game_urls']['worker'],'/static/'+games.ENGINE_WORKER)
        self.assertContains(response,'Ruota scacchiera')
        self.assertContains(response,'Stockfish 19 completo')

    def test_move_quality_uses_the_side_who_moved(self):
        def info(cp,pv): return {'cp':cp,'mate':None,'pv':pv,'depth':14}
        moves=games.review_moves(self.game,{0:info(0,['d2d4']),1:info(-200,['b8c6']),2:info(250,['g1f3'])})
        self.assertEqual(moves[0]['category'],'mistake')
        self.assertEqual(moves[1]['category'],'blunder')
        self.assertEqual(moves[2]['category'],'pending')

    def test_playing_the_best_move_is_not_penalized_for_search_noise(self):
        rows={0:{'cp':80,'mate':None,'pv':['e2e4'],'depth':14},1:{'cp':0,'mate':None,'pv':['e7e5'],'depth':14}}
        self.assertEqual(games.review_moves(self.game,rows)[0]['loss'],0)

    def test_terminal_positions_have_deterministic_evaluation(self):
        game=make_game('1. f3 e5 2. g4 Qh4# 0-1')
        frames,_=games.game_frames(game)
        ply,values=games.validated_analysis({'ply':4,'fen':frames[4]['fen']},game)
        self.assertEqual(values['mate'],0)
        self.assertEqual(games.score_value(values,frames[4]['fen']),-10000)

    def test_notes_colour_export_and_archive_search(self):
        response=self.client.post(reverse('game_settings',args=[self.game.pk]),data=json.dumps({'side':'b','notes':'Tempo speso male'}),content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.assertContains(self.client.get(reverse('games_list')+'?q=Tempo'), 'Alice')
        self.assertContains(self.client.get(reverse('game_download',args=[self.game.pk])),'Un commento')

    def test_direct_entry_has_csrf_cookie(self):
        self.assertIn('csrftoken',self.client.get(reverse('game_detail',args=[self.game.pk])).cookies)


class GameArchiveCardTests(TestCase):
    def test_preview_uses_the_actual_final_position_including_captures(self):
        from .game_archive import archive_preview
        game=make_game('1. e4 d5 2. exd5 Qxd5 *')
        preview=archive_preview(game,[])
        board=chess.Board(preview['final_fen'])
        self.assertEqual(board.piece_at(chess.D5),chess.Piece(chess.QUEEN,chess.BLACK))
        self.assertIsNone(board.piece_at(chess.D8))
        self.assertIsNone(board.piece_at(chess.E4))
        self.assertIn('<svg',preview['svg'])
        self.assertFalse(preview['has_chart'])
        self.assertEqual(preview['chart_empty'],'Analisi da avviare')

    def test_graph_uses_white_perspective_and_breaks_at_missing_positions_or_engine_changes(self):
        from types import SimpleNamespace
        from .game_archive import archive_preview
        game=make_game()
        rows=[SimpleNamespace(ply=ply,cp=cp,mate=None,engine=engine) for ply,cp,engine in [
            (0,100,'Old'),(1,-100,'Old'),(3,600,'Old'),(4,-600,'New'),
        ]]
        preview=archive_preview(game,rows)
        self.assertTrue(preview['has_chart'])
        self.assertLess(float(preview['chart_dots'][0]['y']),30)
        self.assertGreater(float(preview['chart_dots'][1]['y']),30)
        self.assertEqual(preview['chart_path'].count('M'),3)
        self.assertEqual(preview['chart_path'].count('L'),1)
        terminal=make_game('1. f3 e5 2. g4 Qh4# 0-1')
        preview=archive_preview(terminal,[SimpleNamespace(ply=4,cp=None,mate=0,engine='Posizione conclusa')])
        self.assertEqual(preview['chart_dots'][0]['y'],'56.00')

    def test_archive_cards_keep_review_delete_and_filters_and_do_not_invent_a_fen_graph(self):
        from .game_archive import archive_preview
        game=make_game()
        position=PlayedGame.objects.create(**games.parse_import(FEN,'Posizione da studiare')[0])
        self.assertEqual(archive_preview(position,[])['final_fen'],chess.Board(FEN).fen())
        self.assertEqual(position.start_fen,FEN)
        self.assertFalse(archive_preview(position,[])['has_chart'])
        response=self.client.get(reverse('games_list'))
        self.assertContains(response,'game-archive-card',count=2)
        self.assertContains(response,'Posizione finale')
        self.assertContains(response,'Posizione singola · nessun andamento')
        self.assertContains(response,reverse('game_detail',args=[game.pk]))
        self.assertContains(response,reverse('game_delete',args=[game.pk]))
        self.assertContains(response,'aria-label="Elimina Alice — Bob"')
        response=self.client.get(reverse('games_list'),{'q':'Alice','result':'*'})
        self.assertContains(response,'game-archive-card',count=1)
        self.assertEqual(response.context['page'][0].pk,game.pk)


class RepertoireComparisonTests(TestCase):
    def test_an_unrelated_root_does_not_win_because_of_a_misfiled_line(self):
        correct=OpeningRoot.objects.create(nome='Caro-Kann',moves='1.e4 c6')
        wrong=OpeningRoot.objects.create(nome='Italian',moves='1.e4 e5')
        OpeningLine.objects.create(root=correct,numero=1,pgn='1.e4 c6 2.d4 d5')
        OpeningLine.objects.create(root=wrong,numero=1,pgn='1.e4 c6 2.Nf3 d5')
        self.assertEqual(games.repertoire_match(make_game('1.e4 c6 2.Nf3 d5 *'))['opening'],'Caro-Kann')

    def test_deviation_identifies_the_opponent_and_expected_alternative(self):
        root=OpeningRoot.objects.create(nome='Caro-Kann')
        OpeningLine.objects.create(root=root,numero=7,pgn='1.e4 c6 2.d4 d5')
        game=make_game('1. e4 c6 2. Nf3 d5 *')
        game.player_side='b'
        match=games.repertoire_match(game)
        self.assertEqual(match['deviation_ply'],3)
        self.assertEqual(match['side'],'w')
        self.assertEqual(match['expected'],['d4'])
        self.assertIn('/line/7/',match['line_url'])

    def test_end_of_preparation_is_not_reported_as_a_deviation(self):
        root=OpeningRoot.objects.create(nome='Open game')
        OpeningLine.objects.create(root=root,numero=1,pgn='1.e4 e5')
        match=games.repertoire_match(make_game())
        self.assertNotIn('deviation_ply',match)
        self.assertIn('termina qui',match['message'])


class PersonalExerciseTests(TestCase):
    def test_standalone_fen_can_be_analysed_and_saved_as_an_exercise(self):
        game=PlayedGame.objects.create(**games.parse_import(FEN)[0])
        frames,_=games.game_frames(game)
        board=chess.Board(frames[0]['fen'])
        move=next(iter(board.legal_moves)).uci()
        payload={'ply':0,'fen':frames[0]['fen'],'cp':20,'mate':None,'depth':14,'movetime':500,'pv':[move]}
        self.assertEqual(self.post(reverse('game_analysis',args=[game.pk]),payload).status_code,200)
        response=self.post(reverse('game_save_exercise',args=[game.pk]),{'ply':0})
        self.assertEqual(response.status_code,200)
        exercise=PersonalExercise.objects.get(game=game)
        exercise.full_clean()
        self.assertEqual(exercise.solution,[move])

    def setUp(self):
        self.game=make_game()
        GamePositionAnalysis.objects.create(game=self.game,ply=0,cp=0,pv=['d2d4','d7d5'],depth=14,movetime=500)
        self.save_url=reverse('game_save_exercise',args=[self.game.pk])

    def post(self,url,data): return self.client.post(url,data=json.dumps(data),content_type='application/json')

    def exercise(self):
        self.assertEqual(self.post(self.save_url,{'ply':0}).status_code,200)
        exercise=PersonalExercise.objects.get()
        page=self.client.get(reverse('personal_exercises')+f'?id={exercise.pk}')
        return exercise,page.context['exercise_data']

    def test_save_is_unique_and_answer_is_not_in_initial_exercise_payload(self):
        exercise,data=self.exercise()
        self.post(self.save_url,{'ply':0})
        self.assertEqual(PersonalExercise.objects.count(),1)
        self.assertNotIn('solution',data)
        self.assertContains(self.client.get(reverse('ripasso')),exercise.title)

    def test_correct_answer_is_scheduled_once_even_after_retry(self):
        exercise,data=self.exercise()
        payload={'token':data['token'],'action':'move','move':'d2d4'}
        url=reverse('personal_exercise_result',args=[exercise.pk])
        self.assertTrue(self.post(url,payload).json()['success'])
        self.post(url,payload)
        exercise.refresh_from_db()
        self.assertEqual(exercise.attempts,1)
        self.assertEqual(exercise.successes,1)
        self.assertEqual(PersonalExerciseAttempt.objects.count(),1)
        self.assertGreater(exercise.due_at,timezone.now()+timedelta(hours=23))

    def test_showing_solution_is_assisted_and_returns_to_review(self):
        exercise,data=self.exercise()
        result=self.post(reverse('personal_exercise_result',args=[exercise.pk]),{'token':data['token'],'action':'reveal'}).json()
        self.assertFalse(result['success'])
        self.assertTrue(result['assisted'])
        self.assertEqual(result['san'],['d4','d5'])
        exercise.refresh_from_db()
        self.assertEqual(exercise.streak,0)

    def test_wrong_legal_move_is_recorded_as_failure(self):
        exercise,data=self.exercise()
        result=self.post(reverse('personal_exercise_result',args=[exercise.pk]),{'token':data['token'],'action':'move','move':'e2e4'}).json()
        self.assertFalse(result['success'])

    def test_invalid_move_token_and_changed_solution_are_rejected(self):
        exercise,data=self.exercise()
        url=reverse('personal_exercise_result',args=[exercise.pk])
        self.assertEqual(self.post(url,{'token':data['token'],'action':'move','move':'e2e5'}).status_code,400)
        self.assertEqual(self.post(url,{'token':'bad','action':'reveal'}).status_code,400)
        exercise.solution=['e2e4'];exercise.save()
        self.assertEqual(self.post(url,{'token':data['token'],'action':'reveal'}).status_code,400)
        self.assertEqual(PersonalExerciseAttempt.objects.count(),0)

    def test_position_without_analysis_cannot_be_saved(self):
        self.assertEqual(self.post(self.save_url,{'ply':2}).status_code,400)
