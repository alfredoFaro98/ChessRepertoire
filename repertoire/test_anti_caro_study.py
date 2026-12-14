import copy
import io

import chess
import chess.pgn
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .anti_caro_package import anti_caro_package, check_existing_choices, validate_anti_caro_package
from .models import OpeningLine, OpeningRoot
from .opening_annotations import opening_annotations
from .opening_study import FANTASY_PREFIX, anti_caro_family, is_anti_caro_root, move_sequence, opening_study_plan
from .training_alternatives import line_positions


BASE = '1.e4 c6 2.d4 d5 3.f3'
ACCEPTED = BASE + ' dxe4 4.fxe4 e5 5.Nf3'
E6 = BASE + ' e6 4.Nc3'


class FantasyContentTests(SimpleTestCase):
    def test_whole_repertoire_is_legal_annotated_and_unambiguous_in_transpositions(self):
        package = anti_caro_package()
        self.assertGreaterEqual(len(package['lines']), 150)
        self.assertGreaterEqual(sum(line['kind'] == 'base' for line in package['lines']), 20)
        choices = {}
        groups = set()
        for spec in package['lines']:
            game = chess.pgn.read_game(io.StringIO(spec['pgn']))
            self.assertFalse(game.errors)
            sequence, _ = move_sequence(spec['pgn'])
            self.assertEqual(sequence[:5], FANTASY_PREFIX)
            self.assertTrue(len(sequence) % 2)
            self.assertTrue(any(note['comment'] for note in opening_annotations(spec['pgn'])))
            groups.add(anti_caro_family(sequence))
            for ply, (position, move) in enumerate(line_positions(spec['pgn'])):
                if ply % 2 == 0:
                    self.assertEqual(choices.setdefault(position, move), move, spec['title'])
        self.assertTrue({'fantasy-e5','fantasy-gambit','fantasy-nf6','fantasy-e6','fantasy-g6',
                         'fantasy-qb6','fantasy-counter','fantasy-early-nf6'} <= groups)

    def test_conflicting_white_choice_in_same_position_is_rejected(self):
        package = copy.deepcopy(anti_caro_package())
        package['lines'] = [dict(package['lines'][0], pgn=ACCEPTED, group='fantasy-e5'),
                            dict(package['lines'][1], pgn=BASE + ' dxe4 4.fxe4 e5 5.Nc3', group='fantasy-e5')]
        with self.assertRaisesMessage(ValidationError, 'conflitto'):
            validate_anti_caro_package(package)

    def test_different_move_orders_do_not_hide_a_conflict_with_saved_content(self):
        saved = OpeningLine(pgn=BASE + ' dxe4 4.fxe4 e6 5.Nf3 Nf6 6.Bd3')
        candidate = BASE + ' dxe4 4.fxe4 Nf6 5.Nf3 e6 6.e5'
        with self.assertRaisesMessage(ValidationError, 'risposta diversa'):
            check_existing_choices([saved], {'lines':[{'pgn':candidate}]})


class FantasyStudyTests(TestCase):
    def setUp(self):
        self.root = OpeningRoot.objects.create(nome='Anti Caro Kann', moves='1.e4 c6')

    def line(self, number, pgn, **kwargs):
        return OpeningLine.objects.create(root=self.root, numero=number, pgn=pgn, **kwargs)

    def test_short_bases_precede_continuations_and_training_follows_the_path(self):
        long = self.line(1, ACCEPTED + ' Bg4 6.Bc4')
        base = self.line(30, BASE, titolo='Provino', completamenti=3)
        intermediate = self.line(20, ACCEPTED)
        next_group = self.line(2, E6)
        outside = self.line(3, '1.e4 c6 2.Nf3 d5 3.Nc3')
        before = list(self.root.linee.order_by('pk').values())
        plan = opening_study_plan(self.root)
        self.assertTrue(is_anti_caro_root(self.root))
        self.assertEqual([x.pk for x in plan.lines], [base.pk, intermediate.pk, long.pk, next_group.pk, outside.pk])
        self.assertEqual(plan.completed, 1)
        self.assertIn('Continua la linea 2', plan.lines[2].study_relation)
        self.assertNotIn('Provino', plan.lines[0].study_title)
        page = self.client.get(reverse('opening_detail', args=[self.root.pk]))
        self.assertContains(page, 'data-study-group="fantasy-base" open')
        self.assertContains(page, 'data-study-group="fantasy-e6" open')
        self.assertContains(page, 'data-study-group="fantasy-outside">')
        for route in ('line_training','line_detail'):
            response = self.client.get(reverse(route, args=[self.root.pk, intermediate.numero]))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context['next_line'].pk, long.pk)
            self.assertEqual(response.context['prev_line'].pk, base.pk)
        end = self.client.get(reverse('line_training', args=[self.root.pk, long.numero]))
        self.assertEqual(end.context['training_next_line'].pk, next_group.pk)
        last = self.client.get(reverse('line_training', args=[self.root.pk, outside.numero]))
        self.assertIsNone(last.context['training_next_line'])
        self.assertEqual(list(self.root.linee.order_by('pk').values()), before)

    def test_import_twice_preserves_progress_user_content_and_record_identity(self):
        original = self.line(1, BASE, titolo='La mia base', note='Nota personale',
                             completamenti=7, review_attempts=9, accuracy=88, mistakes=2)
        before = OpeningLine.objects.filter(pk=original.pk).values().get()
        call_command('seed_anti_caro', root_id=self.root.pk, stdout=io.StringIO())
        count = self.root.linee.count()
        self.assertEqual(count, len(anti_caro_package()['lines']))
        call_command('seed_anti_caro', root_id=self.root.pk, stdout=io.StringIO())
        self.assertEqual(self.root.linee.count(), count)
        self.assertEqual(OpeningLine.objects.filter(pk=original.pk).values().get(), before)
        self.assertTrue(all(not line.flipped for line in self.root.linee.all()))
        for route in ('line_training','line_detail'):
            self.assertEqual(self.client.get(reverse(route, args=[self.root.pk,1])).status_code,200)

    def test_placeholder_is_enriched_without_resetting_progress(self):
        original = self.line(1, BASE, titolo='Provino', completamenti=5)
        call_command('seed_anti_caro', root_id=self.root.pk, stdout=io.StringIO())
        original.refresh_from_db()
        self.assertEqual(original.completamenti,5)
        self.assertTrue(original.note)
        self.assertNotEqual(original.titolo,'Provino')
        self.assertTrue(any(item['comment'] for item in opening_annotations(original.pgn)))

    def test_dry_run_and_rejected_conflict_leave_database_untouched(self):
        original = self.line(1, BASE, titolo='Provino')
        before = list(self.root.linee.values())
        call_command('seed_anti_caro', root_id=self.root.pk, dry_run=True, stdout=io.StringIO())
        self.assertEqual(list(self.root.linee.values()),before)
        original.pgn = BASE + ' dxe4 4.Nc3'
        original.save()
        before = list(self.root.linee.values())
        with self.assertRaises(CommandError):
            call_command('seed_anti_caro', root_id=self.root.pk, stdout=io.StringIO())
        self.assertEqual(list(self.root.linee.values()),before)

    def test_black_caro_is_not_selected_and_new_collection_can_be_seeded(self):
        black = OpeningRoot.objects.create(nome='Caro-Kann', moves='1.e4 c6', difesa=True)
        self.assertFalse(is_anti_caro_root(black))
        with self.assertRaises(CommandError):
            call_command('seed_anti_caro', root_id=black.pk, stdout=io.StringIO())
        self.root.delete()
        call_command('seed_anti_caro', dry_run=True, stdout=io.StringIO())
        self.assertFalse(OpeningRoot.objects.filter(nome='Anti Caro Kann').exists())
        call_command('seed_anti_caro', stdout=io.StringIO())
        self.assertEqual(OpeningRoot.objects.get(nome='Anti Caro Kann').linee.count(),len(anti_caro_package()['lines']))
