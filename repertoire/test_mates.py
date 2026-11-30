import json
from datetime import timedelta
from io import StringIO
from unittest import mock

import chess
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from . import tactics
from .mate_catalog import EXTRA_PATTERNS, LENGTHS, PATTERNS
from .mate_views import DATA_DIR, example_data, example_hash, example_progress, lesson_catalog, training_progress
from .models import MateExampleCompletion, Puzzle, PuzzleAttempt
from .test_tactics import make_puzzle
from .validation import puzzle_line


class MateContentTests(TestCase):
    def test_all_topics_have_legal_examples_ending_in_checkmate(self):
        catalog=lesson_catalog()
        self.assertEqual(len(PATTERNS),19)
        self.assertEqual(len(EXTRA_PATTERNS),6)
        self.assertEqual(len(catalog),38)
        count=0
        for key,lesson in catalog.items():
            for index in range(len(lesson['drills'])):
                data=example_data(lesson,index)
                self.assertTrue(chess.Board(data['frames'][-1]).is_checkmate(),key)
                self.assertFalse(chess.Board(data['practiceFen']).is_checkmate(),key)
                self.assertTrue(any(chess.Board(data['practiceFen']).gives_check(move) for move in chess.Board(data['practiceFen']).legal_moves),key)
                count+=1
        self.assertEqual(count,119)

    def test_examples_are_distinct_games_and_each_source_follows_its_example(self):
        for key in list(PATTERNS)+list(LENGTHS):
            lesson=lesson_catalog()[key]
            self.assertEqual(len(lesson['drills']),3,key)
            data=[example_data(lesson,index) for index in range(3)]
            self.assertEqual(len({item['source'] for item in data}),3,key)
            self.assertEqual(len({item['frames'][0] for item in data}),3,key)
            self.assertEqual([len(item['moves']) for item in data],sorted(len(item['moves']) for item in data),key)

    def test_new_patterns_use_the_advertised_pieces_and_both_attacking_colours(self):
        expected={'blackburneMate':chess.BISHOP,'damianoMate':chess.QUEEN,'lolliMate':chess.QUEEN,
                  'anderssenMate':chess.ROOK,'grecoMate':chess.ROOK,'retiMate':chess.BISHOP}
        for key,piece_type in expected.items():
            lesson=lesson_catalog()[key]
            self.assertFalse(lesson['theme'])  # No invented Lichess tags or ratings.
            colours=set()
            for index in range(4):
                data=example_data(lesson,index)
                before=chess.Board(data['practiceFen'])
                colours.add(before.turn)
                move=chess.Move.from_uci(data['moves'][-1])
                self.assertEqual(before.piece_type_at(move.from_square),piece_type,key)
                after=chess.Board(data['frames'][-1])
                if key in ('damianoMate','lolliMate','anderssenMate','retiMate'):
                    support=chess.ROOK if key=='retiMate' else chess.PAWN
                    self.assertTrue(any(after.piece_type_at(square)==support for square in after.attackers(before.turn,move.to_square)),key)
            self.assertEqual(colours,{chess.WHITE,chess.BLACK},key)

    def test_bundled_puzzles_cover_every_schema_and_length_and_end_in_mate(self):
        rows=json.loads((DATA_DIR/'mates-puzzles.json').read_text(encoding='utf-8'))
        counts=dict.fromkeys(list(PATTERNS)+list(LENGTHS),0)
        self.assertEqual(len(rows),367)
        self.assertEqual(len({row['PuzzleId'] for row in rows}),len(rows))
        for row in rows:
            self.assertTrue(puzzle_line(row['FEN'],row['Moves']).is_checkmate(),row['PuzzleId'])
            for key in set(row['Themes'].split()) & counts.keys():counts[key]+=1
        self.assertTrue(all(count>=16 for count in counts.values()),counts)

    def test_seed_is_repeatable_and_preserves_existing_progress_and_rating(self):
        row=json.loads((DATA_DIR/'mates-puzzles.json').read_text(encoding='utf-8'))[0]
        fields=tactics.puzzle_fields_from_csv(row)
        puzzle=Puzzle.objects.create(**fields,attempt_count=3,success_count=2,fail_count=1,due_at=timezone.now())
        puzzle.rating=999;puzzle.save()
        call_command('seed_mates',stdout=StringIO())
        call_command('seed_mates',stdout=StringIO())
        self.assertEqual(Puzzle.objects.count(),367)
        puzzle.refresh_from_db()
        self.assertEqual((puzzle.attempt_count,puzzle.success_count,puzzle.fail_count,puzzle.rating),(3,2,1,999))
        self.assertIsNotNone(puzzle.due_at)


class MateCollectionTests(TestCase):
    def setUp(self):
        self.other=make_puzzle('other',themes=('fork',))
        self.mate=make_puzzle('mate',themes=('fork','mate','backRankMate','mateIn1'))

    def test_catalogue_and_lessons_expose_all_categories_and_training(self):
        response=self.client.get(reverse('mates_list'))
        self.assertContains(response,'Matto del corridoio')
        self.assertContains(response,'Matto di Légal')
        self.assertContains(response,'Matto di Vuković')
        self.assertContains(response,'Re, alfiere e cavallo contro re')
        self.assertContains(response,'Matto di Blackburne')
        self.assertContains(response,'Matto di Cozio')
        self.assertEqual(response.context['pattern_count'],25)
        self.assertEqual(response.context['puzzle_count'],1)
        self.assertContains(response,'raccolta=matti')
        detail=self.client.get(reverse('mate_detail',args=['kingQueen'])+'?esempio=3')
        self.assertEqual(detail.context['example'],3)
        self.assertContains(detail,'Prova il matto finale')
        self.assertEqual(self.client.get(reverse('mate_detail',args=['missing'])).status_code,404)

    def test_each_example_links_its_own_game_and_alias_is_searchable(self):
        detail=self.client.get(reverse('mate_detail',args=['backRankMate'])+'?esempio=1')
        source=lesson_catalog()['backRankMate']['drills'][1]['source']
        self.assertContains(detail,f'href="{source}"')
        self.assertEqual(detail.context['example'],1)
        detail=self.client.get(reverse('mate_detail',args=['dovetailMate']))
        self.assertContains(detail,'Matto di Cozio')
        detail=self.client.get(reverse('mate_detail',args=['retiMate']))
        self.assertContains(detail,'Matto di Réti')
        self.assertNotContains(detail,'Esempio da partita Lichess')

    def test_progress_uses_latest_distinct_unassisted_solutions_with_time_and_review(self):
        second=make_puzzle('second',themes=('mate','backRankMate','smotheredMate'))
        second.due_at=timezone.now()-timedelta(days=1)
        second.save()
        PuzzleAttempt.objects.create(puzzle=self.other,success=True,time_ms=1000)
        PuzzleAttempt.objects.create(puzzle=self.mate,success=True,time_ms=90000)
        PuzzleAttempt.objects.create(puzzle=self.mate,success=False,time_ms=10000)
        overall,by_theme=training_progress()
        self.assertEqual((overall['total'],overall['seen'],overall['solved']),(2,1,0))
        self.assertIsNone(overall['mean_seconds'])
        for flags in ({'hint_used':True},{'solution_shown':True}):
            PuzzleAttempt.objects.create(puzzle=self.mate,success=True,time_ms=5000,**flags)
            self.assertEqual(training_progress()[0]['solved'],0)
        PuzzleAttempt.objects.create(puzzle=self.mate,success=True,time_ms=20000)
        overall,by_theme=training_progress()
        self.assertEqual((overall['solved'],overall['percent'],overall['mean_seconds'],overall['due']),(1,50,20,1))
        self.assertEqual((by_theme['backRankMate']['solved'],by_theme['backRankMate']['seen']),(1,1))
        self.assertEqual(by_theme['smotheredMate']['solved'],0)
        response=self.client.get(reverse('mates_list'))
        self.assertContains(response,'Puzzle risolti senza aiuti')
        self.assertContains(response,'20 s')
        self.assertContains(response,'1 da ripassare')

    def test_all_selection_modes_remain_in_mate_collection(self):
        for mode in ('misto','deboli'):
            puzzle,_=tactics.select_next_puzzle(mode=mode,collection='matti')
            self.assertEqual(puzzle.pk,self.mate.pk)
        self.other.due_at=self.mate.due_at=timezone.now()
        self.other.save();self.mate.save()
        puzzle,_=tactics.select_next_puzzle(mode='ripasso',collection='matti')
        self.assertEqual(puzzle.pk,self.mate.pk)
        self.assertIsNone(tactics.select_next_puzzle(collection='matti',exclude_ids=[self.mate.pk])[0])

    def test_api_cannot_open_an_unrelated_puzzle_or_theme_in_mate_mode(self):
        response=self.client.get(reverse('tattica_api_next'),{'raccolta':'matti','puzzle':self.other.pk})
        self.assertIsNone(response.json()['puzzle'])
        response=self.client.get(reverse('tattica_api_next'),{'raccolta':'matti','tema':'fork'})
        self.assertEqual(response.json()['puzzle']['id'],self.mate.pk)
        response=self.client.get(reverse('tattica_allena'),{'raccolta':'matti','tema':'fork'})
        self.assertEqual(response.context['theme'],'')
        self.assertNotIn('fork',[key for key,_ in response.context['themes']])
        self.assertContains(response,'Raccolta di matti')
        self.assertContains(response,'collection: COLLECTION')

    def test_mate_quiz_prioritizes_mating_schema_and_accepts_it_server_side(self):
        data=tactics.serialize_puzzle(self.mate,'misto',collection='matti')
        self.assertEqual(data['quiz_target'],'backRankMate')
        self.assertTrue(all(item['key'] in PATTERNS for item in data['quiz_options']))
        attempt=PuzzleAttempt.objects.create(puzzle=self.mate,success=True)
        response=self.client.post(reverse('tattica_api_guess'),data=json.dumps({
            'attempt_id':attempt.pk,'guess':'backRankMate','target':'backRankMate','collection':'matti',
        }),content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.json()['correct'])
        attempt.refresh_from_db()
        self.assertEqual(attempt.guess_target,'backRankMate')


class MateExampleCompletionTests(TestCase):
    def payload(self,key='blackburneMate',index=0):
        lesson=lesson_catalog()[key]
        return {'move':lesson['drills'][index]['moves'][-1],
                'example_hash':example_hash(lesson['drills'][index])}

    def complete(self,key='blackburneMate',index=0,payload=None):
        return self.client.post(reverse('mate_example_complete',args=[key,index]),
            json.dumps(payload if payload is not None else self.payload(key,index)),content_type='application/json')

    def test_completion_is_verified_saved_once_and_recovered_on_reopening(self):
        response=self.complete()
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['completed_count'],1)
        self.assertTrue(response.json()['created'])
        original_time=MateExampleCompletion.objects.get().completed_at
        response=self.complete()
        self.assertFalse(response.json()['created'])
        self.assertEqual(response.json()['completed_count'],1)
        self.assertEqual(MateExampleCompletion.objects.count(),1)
        self.assertEqual(MateExampleCompletion.objects.get().completed_at,original_time)
        detail=self.client.get(reverse('mate_detail',args=['blackburneMate']))
        self.assertTrue(detail.context['lesson_data']['completed'])
        self.assertEqual(detail.context['example_progress']['completed'],1)
        self.assertContains(detail,'Esempio 1 ✓')
        response=self.client.get(reverse('mates_list'))
        card=next(item for group in response.context['groups'] for item in group['items'] if item['key']=='blackburneMate')
        self.assertEqual(card['example_progress']['percent'],25)
        self.assertEqual(response.context['completed_example_count'],1)
        self.assertEqual(PuzzleAttempt.objects.count(),0)
        self.assertEqual(Puzzle.objects.count(),0)

    def test_looking_at_the_solution_does_not_save_and_wrong_moves_do_not_complete(self):
        self.client.get(reverse('mate_detail',args=['blackburneMate']))
        for move in ('d3e2','d3d4','0000','bad'):
            payload=self.payload();payload['move']=move
            self.assertEqual(self.complete(payload=payload).status_code,400,move)
        self.assertEqual(self.complete(payload=[]).status_code,400)
        self.assertEqual(self.complete(payload={}).status_code,400)
        payload=self.payload();payload['example_hash']='stale'
        self.assertEqual(self.complete(payload=payload).status_code,409)
        self.assertEqual(self.complete(key='missing',payload=self.payload()).status_code,404)
        self.assertEqual(self.complete(index=99,payload=self.payload()).status_code,404)
        self.assertEqual(self.client.get(reverse('mate_example_complete',args=['blackburneMate',0])).status_code,405)
        self.assertEqual(MateExampleCompletion.objects.count(),0)

    def test_any_real_mating_move_is_accepted_including_an_alternative_to_the_demonstration(self):
        lesson={'key':'kingQueen','drills':[{'fen':'7k/4Q3/6K1/8/8/8/8/8 w - - 0 1','moves':['e7g7']}]}
        with mock.patch('repertoire.mate_views.lesson_catalog',return_value={'kingQueen':lesson}):
            response=self.complete(key='kingQueen',payload={
                'move':'e7e8','example_hash':example_hash(lesson['drills'][0]),
            })
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['completed_count'],1)

    def test_all_cards_have_a_bar_and_puzzle_cards_keep_their_own_progress(self):
        puzzle=make_puzzle('mate',themes=('mate','backRankMate'))
        PuzzleAttempt.objects.create(puzzle=puzzle,success=True)
        self.complete('backRankMate',0)
        response=self.client.get(reverse('mates_list'))
        self.assertContains(response,'<progress ',count=len(lesson_catalog()))
        self.assertContains(response,'Puzzle risolti senza aiuti')
        self.assertContains(response,'Esempi guidati completati')
        card=next(item for group in response.context['groups'] for item in group['items'] if item['key']=='backRankMate')
        self.assertEqual(card['progress']['solved'],1)
        self.assertEqual(card['example_progress']['completed'],1)
        self.assertEqual(card['example_progress']['total'],3)
        self.assertEqual(PuzzleAttempt.objects.count(),1)

    def test_identity_survives_reordering_and_notes_but_does_not_mark_replaced_examples_complete(self):
        self.complete()
        lesson=dict(lesson_catalog()['blackburneMate'])
        drills=lesson['drills']
        lesson['drills']=[drills[1],drills[0],*drills[2:]]
        lesson['plan']='Nuove note'
        with mock.patch('repertoire.mate_views.lesson_catalog',return_value={'blackburneMate':lesson}):
            self.assertEqual(example_progress()['blackburneMate']['indices'],[1])
        lesson['drills']=[drills[1]]
        with mock.patch('repertoire.mate_views.lesson_catalog',return_value={'blackburneMate':lesson}):
            self.assertEqual(example_progress()['blackburneMate']['completed'],0)

    def test_completion_requires_csrf_and_detail_provides_the_cookie(self):
        client=Client(enforce_csrf_checks=True)
        url=reverse('mate_example_complete',args=['blackburneMate',0])
        self.assertEqual(client.post(url,json.dumps(self.payload()),content_type='application/json').status_code,403)
        response=client.get(reverse('mate_detail',args=['blackburneMate']))
        token=response.cookies['csrftoken'].value
        response=client.post(url,json.dumps(self.payload()),content_type='application/json',HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code,200)
