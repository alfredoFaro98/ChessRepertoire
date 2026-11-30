import copy
import json
from io import StringIO

import chess
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import tactics
from .endgame_catalog import DATA_DIR, ENDGAME_KEYS, study_package, teaching_line, validate_topic
from .mate_catalog import MATE_KEYS
from .models import FinaleCapitolo, FinaleLine, FinalePosizione, Puzzle, PuzzleAttempt
from .test_tactics import make_puzzle
from .validation import puzzle_line, san_line


class EndgameContentTests(TestCase):
    def test_every_lesson_has_a_consistent_tablebase_proof_and_legal_colour_mirror(self):
        package=study_package()
        topics=[topic for chapter in package['chapters'] for topic in chapter['topics']]
        self.assertEqual(len(package['chapters']),9)
        self.assertEqual(len(topics),32)
        self.assertEqual(len({topic['key'] for topic in topics}),32)
        self.assertIn('draw',{topic['winner'] for topic in topics})
        self.assertIn('b',{topic['winner'] for topic in topics})
        for topic in topics:
            final=validate_topic(topic)
            original=teaching_line(topic)
            mirrored=teaching_line(topic,True)
            self.assertEqual(san_line(original['pgn'],original['fen_start']).fen(),final.fen(),topic['key'])
            transformed=san_line(mirrored['pgn'],mirrored['fen_start'])
            # Swapping the moving colour changes which ply increments the full
            # move number; piece placement, turn and rule state must match.
            self.assertEqual(transformed.fen().split()[:5],final.mirror().fen().split()[:5],topic['key'])
            self.assertNotEqual(chess.Board(original['fen_start']).turn,chess.Board(mirrored['fen_start']).turn)
            self.assertIn('altre mosse',original['note'].lower())

    def test_corrupted_proof_or_outcome_is_rejected(self):
        topic=study_package()['chapters'][0]['topics'][0]
        for change in ('winner','move','fen','final'):
            broken=copy.deepcopy(topic)
            if change=='winner':broken['winner']='draw'
            elif change=='final':broken['final']['category']='draw'
            else:broken['proof'][0][change]='bad'
            with self.assertRaises(ValidationError):validate_topic(broken)

    def test_named_techniques_show_their_critical_moves(self):
        topics={topic['key']:topic for chapter in study_package()['chapters'] for topic in chapter['topics']}
        lucena=teaching_line(topics['lucena'])
        self.assertTrue(lucena['pgn'].startswith('1. Re4'))
        self.assertTrue(lucena['pgn'].endswith('Rg4'))
        self.assertIn('Re8+',teaching_line(topics['philidor'])['pgn'])
        self.assertEqual(topics['philidor']['winner'],'draw')
        self.assertEqual(topics['reti']['winner'],'draw')
        self.assertEqual(topics['saavedra']['uci'][0],'c7c8r')
        self.assertIn('c8=R',teaching_line(topics['saavedra'])['pgn'])
        self.assertEqual(topics['wrong-bishop']['winner'],'draw')
        self.assertEqual(topics['right-bishop']['winner'],'w')

    def test_practical_package_has_forty_non_mating_endings_in_each_category(self):
        rows=json.loads((DATA_DIR/'endgames-puzzles.json').read_text(encoding='utf-8'))
        self.assertEqual(len(rows),240)
        self.assertEqual(len({row['PuzzleId'] for row in rows}),240)
        counts={key:0 for key in ENDGAME_KEYS if key!='endgame'}
        for row in rows:
            tags=set(row['Themes'].split())
            self.assertFalse(any('mate' in key.lower() for key in tags))
            self.assertLessEqual(len(chess.Board(row['FEN']).piece_map()),14)
            self.assertFalse(puzzle_line(row['FEN'],row['Moves']).is_checkmate())
            for key in tags & counts.keys():counts[key]+=1
        self.assertTrue(all(count>=40 for count in counts.values()),counts)

    def test_seed_is_additive_repeatable_and_keeps_study_and_puzzle_progress(self):
        spec=study_package()['chapters'][0]
        chapter=FinaleCapitolo.objects.create(nome=spec['name'],descrizione='Le mie note',ordine=5)
        custom=FinaleLine.objects.create(capitolo=chapter,numero=40,titolo='Personale',
            fen_start='7k/8/8/8/8/8/P7/K7 w - - 0 1',pgn='1. a3',completamenti=9)
        row=json.loads((DATA_DIR/'endgames-puzzles.json').read_text(encoding='utf-8'))[0]
        puzzle=Puzzle.objects.create(**tactics.puzzle_fields_from_csv(row),attempt_count=3,success_count=2,fail_count=1)
        puzzle.rating=999;puzzle.due_at=timezone.now();puzzle.save()
        call_command('seed_endgames',stdout=StringIO())
        self.assertEqual(FinaleLine.objects.count(),65)
        self.assertEqual(FinalePosizione.objects.count(),32)
        self.assertEqual(Puzzle.objects.count(),240)
        new=chapter.linee.exclude(pk=custom.pk).first()
        new.completamenti=7;new.note='Appunti personali';new.save()
        call_command('seed_endgames',stdout=StringIO())
        self.assertEqual(FinaleLine.objects.count(),65)
        self.assertEqual(FinaleCapitolo.objects.count(),9)
        new.refresh_from_db();custom.refresh_from_db();chapter.refresh_from_db();puzzle.refresh_from_db()
        self.assertEqual((new.completamenti,new.note),(7,'Appunti personali'))
        self.assertEqual(custom.completamenti,9)
        self.assertEqual(chapter.descrizione,'Le mie note')
        self.assertEqual((puzzle.rating,puzzle.attempt_count,puzzle.success_count),(999,3,2))
        self.assertIsNotNone(puzzle.due_at)
        for chapter in FinaleCapitolo.objects.all():
            numbers=list(chapter.linee.values_list('numero',flat=True))
            self.assertEqual(len(numbers),len(set(numbers)))
        for line in FinaleLine.objects.all():line.clean()


class EndgameCollectionTests(TestCase):
    def setUp(self):
        self.other=make_puzzle('other',themes=('fork',))
        self.mate=make_puzzle('mate',themes=('endgame','rookEndgame','mate','mateIn1','backRankMate'))
        self.ending=make_puzzle('ending',themes=('endgame','rookEndgame','fork'))

    def test_every_selection_mode_excludes_mates_and_unrelated_puzzles(self):
        self.assertEqual(set(tactics.puzzle_queryset('finali').values_list('pk',flat=True)),{self.ending.pk})
        for mode in ('misto','deboli'):
            self.assertEqual(tactics.select_next_puzzle(mode=mode,collection='finali')[0].pk,self.ending.pk)
        for puzzle in (self.other,self.mate,self.ending):
            puzzle.due_at=timezone.now();puzzle.save()
        self.assertEqual(tactics.select_next_puzzle(mode='ripasso',collection='finali')[0].pk,self.ending.pk)
        self.assertIsNone(tactics.select_next_puzzle(collection='finali',exclude_ids=[self.ending.pk])[0])
        self.assertEqual(tactics.puzzle_queryset('matti').get().pk,self.mate.pk)

    def test_api_filters_collection_theme_direct_ids_and_recognition_quiz(self):
        for excluded in (self.other,self.mate):
            response=self.client.get(reverse('tattica_api_next'),{'raccolta':'finali','puzzle':excluded.pk})
            self.assertIsNone(response.json()['puzzle'])
        response=self.client.get(reverse('tattica_api_next'),{'raccolta':'finali','tema':'mateIn1'})
        self.assertEqual(response.json()['puzzle']['id'],self.ending.pk)
        data=response.json()['puzzle']
        self.assertEqual(data['quiz_target'],'fork')
        self.assertFalse(any(option['key'] in MATE_KEYS for option in data['quiz_options']))
        attempt=PuzzleAttempt.objects.create(puzzle=self.ending,success=True)
        response=self.client.post(reverse('tattica_api_guess'),json.dumps({
            'attempt_id':attempt.pk,'guess':'fork','target':'fork','collection':'finali',
        }),content_type='application/json')
        self.assertTrue(response.json()['correct'])

    def test_trainer_links_and_filters_stay_in_endgames(self):
        response=self.client.get(reverse('tattica_allena'),{'raccolta':'finali','tema':'mateIn1'})
        self.assertEqual(response.context['theme'],'')
        self.assertEqual({key for key,_ in response.context['themes']},ENDGAME_KEYS)
        self.assertContains(response,'Allenamento finali')
        self.assertContains(response,'raccolta=finali')
        self.assertNotContains(response,'raccolta=matti')
        self.assertContains(response,'Torna alla raccolta Finali')

    def test_library_search_progress_and_theory_only_chapter_preview(self):
        chapter=FinaleCapitolo.objects.create(nome='Torri: Philidor',descrizione='Barriera e difesa')
        line=FinaleLine.objects.create(capitolo=chapter,numero=1,titolo='Ponte di Lucena',
            fen_start='7k/8/8/8/8/8/P7/K7 w - - 0 1',pgn='1. a3',completamenti=2)
        FinaleLine.objects.create(capitolo=chapter,numero=None,parent=line,
            fen_start=line.fen_start,pgn='1. a4',completamenti=3)
        only=FinaleCapitolo.objects.create(nome='Solo teoria')
        FinalePosizione.objects.create(capitolo=only,titolo='Blocco',fen=line.fen_start)
        response=self.client.get(reverse('finali_list'))
        self.assertEqual(response.context['totals']['lines'],1)
        self.assertEqual(response.context['totals']['studied'],1)
        self.assertEqual(response.context['puzzle_count'],1)
        only_card=next(item for item in response.context['capitoli'] if item['obj'].pk==only.pk)
        self.assertTrue(only_card['preview'])
        response=self.client.get(reverse('finali_list'),{'q':'Lucena'})
        self.assertEqual([item['obj'].pk for item in response.context['capitoli']],[chapter.pk])
        response=self.client.get(reverse('finali_list'),{'q':'unfindable'})
        self.assertContains(response,'Nessun capitolo corrisponde')

    def test_new_study_pages_expose_notes_and_the_matching_practical_category(self):
        call_command('seed_endgames',stdout=StringIO())
        chapter=FinaleCapitolo.objects.get(nome='Finali di torre')
        response=self.client.get(reverse('finali_chapter_detail',args=[chapter.pk]))
        self.assertContains(response,'Philidor')
        self.assertContains(response,'raccolta=finali&amp;tema=rookEndgame')
        line=chapter.linee.get(titolo='Lucena: lo scudo sulla quarta')
        response=self.client.get(reverse('finale_line_detail',args=[chapter.pk,line.numero]))
        self.assertContains(response,'tablebase Syzygy')
        response=self.client.get(reverse('finale_line_training',args=[chapter.pk,line.numero]))
        self.assertContains(response,'altre mosse')
