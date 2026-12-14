import copy
from datetime import timedelta
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .italian_package import italian_package, validate_italian_package
from .models import OpeningLine, OpeningRoot
from .opening_study import is_italian_root, italian_study_plan, move_sequence


BASE = '1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. c3 Nf6 5. d4'
LONG = BASE + ' exd4 6. cxd4 Bb4+ 7. Nc3'
EXTRA = '1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. d3 Nf6 5. O-O'


class ItalianStudyTests(TestCase):
    def setUp(self):
        self.root = OpeningRoot.objects.create(nome='Gioco Italiano', moves='1.e4 e5 2.Nf3 Nc6 3.Bc4')

    def line(self, number, pgn, **fields):
        return OpeningLine.objects.create(root=self.root, numero=number, pgn=pgn, **fields)

    def test_short_base_precedes_its_continuations_without_renumbering_records(self):
        continuation = self.line(1, LONG)
        base = self.line(50, BASE)
        sibling = self.line(2, BASE + ' exd4 6. cxd4 Bb4+ 7. Bd2')
        extra = self.line(3, EXTRA)
        plan = italian_study_plan(self.root)
        self.assertEqual(plan.lines[0].pk, base.pk)
        self.assertLess(plan.position(base), plan.position(continuation))
        self.assertLess(plan.position(base), plan.position(sibling))
        self.assertIn('Continua la linea 1', next(item for item in plan.lines if item.pk == continuation.pk).study_relation)
        self.assertEqual([item.pk for item in plan.path_for(extra)], [extra.pk])
        self.assertNotIn(extra.pk, [item.pk for item in plan.path_for(base)])
        self.assertEqual(list(self.root.linee.order_by('numero').values_list('numero', flat=True)), [1, 2, 3, 50])
        for route in ('line_training', 'line_detail'):
            page = self.client.get(reverse(route, args=[self.root.pk, 50]))
            self.assertEqual(page.status_code, 200)
            self.assertIsNone(page.context['prev_line'])
            self.assertIn(page.context['next_line'].pk, (continuation.pk, sibling.pk))

    def test_duplicate_progress_is_counted_once_and_both_original_urls_remain_valid(self):
        now = timezone.now()
        base = self.line(50, BASE)
        first = self.line(1, LONG, completamenti=2, review_attempts=2, last_reviewed=now-timedelta(hours=1), due_at=now-timedelta(minutes=1))
        duplicate = self.line(8, LONG, completamenti=3, review_attempts=3, last_reviewed=now, due_at=now+timedelta(days=2))
        plan = italian_study_plan(self.root)
        self.assertEqual(len(plan.lines), 2)
        self.assertEqual(len(plan.raw_lines), 3)
        self.assertEqual(plan.completed, 1)
        self.assertEqual(plan.due, 1)
        canonical = next(item for item in plan.lines if item.pk == first.pk)
        self.assertEqual(canonical.study_completamenti, 5)
        self.assertEqual(plan.aliases[duplicate.pk], first.pk)
        for route in ('line_training', 'line_detail'):
            page = self.client.get(reverse(route, args=[self.root.pk, duplicate.numero]))
            self.assertEqual(page.status_code, 200)
            self.assertEqual(page.context['line'].pk, duplicate.pk)
            self.assertEqual(page.context['prev_line'].pk, base.pk)
            self.assertIsNone(page.context['next_line'])
        archive = self.client.get(reverse('opening_list'))
        self.assertEqual(archive.context['total_opening_lines'], 2)
        self.assertEqual(archive.context['trained_opening_lines'], 1)
        self.assertEqual(archive.context['openings'][0]['num_linee'], 2)
        self.assertEqual(OpeningLine.objects.get(pk=first.pk).completamenti, 2)
        self.assertEqual(OpeningLine.objects.get(pk=duplicate.pk).completamenti, 3)

    def test_main_path_finishes_before_optional_extras_and_groups_render_closed(self):
        main = self.line(1, BASE)
        self.line(2, EXTRA)
        self.line(3, '1. e4 e5 2. Nf3 d6 3. d4')
        page = self.client.get(reverse('line_training', args=[self.root.pk, main.numero]))
        self.assertIsNone(page.context['next_line'])
        detail = self.client.get(reverse('opening_detail', args=[self.root.pk]))
        self.assertContains(detail, 'data-grouped="true"')
        self.assertContains(detail, 'data-study-group="piano" open')
        self.assertContains(detail, 'data-study-group="pianissimo">')
        self.assertNotContains(detail, 'data-study-group="pianissimo" open')
        self.assertEqual([group['id'] for group in detail.context['study_groups']], ['piano', 'pianissimo', 'before-italian'])

    def test_other_openings_keep_their_saved_numeric_order_and_custom_titles(self):
        other = OpeningRoot.objects.create(nome='Siciliana', moves='1.e4 c5')
        OpeningLine.objects.create(root=other, numero=2, pgn='1.e4 c5 2.Nf3', titolo='Mio titolo')
        OpeningLine.objects.create(root=other, numero=1, pgn='1.e4 c5')
        self.assertFalse(is_italian_root(other))
        self.assertIsNone(italian_study_plan(other))
        page = self.client.get(reverse('opening_detail', args=[other.pk]))
        self.assertEqual([line.numero for line in page.context['all_lines']], [1, 2])
        self.assertContains(page, 'Mio titolo')
        self.assertNotContains(page, 'data-grouped="true"')


class ItalianPackageTests(SimpleTestCase):
    def test_package_is_legal_and_aggressive_lines_are_the_main_material(self):
        package = italian_package()
        self.assertGreaterEqual(len(package['lines']), 35)
        self.assertLessEqual(sum(line['group'] == 'pianissimo' for line in package['lines']), 6)
        self.assertGreaterEqual(sum(line['group'] in ('piano', 'two-knights', 'evans') for line in package['lines']), 25)

    def test_invalid_moves_wrong_groups_and_duplicates_are_rejected(self):
        for field in ('illegal', 'group', 'duplicate'):
            package = copy.deepcopy(italian_package())
            if field == 'illegal':
                package['lines'][0]['pgn'] = '1. e4 e5 2. Bh6'
            elif field == 'group':
                package['lines'][0]['group'] = 'pianissimo'
            else:
                package['lines'].append(copy.deepcopy(package['lines'][0]))
            with self.subTest(field=field), self.assertRaises(ValidationError):
                validate_italian_package(package)


class ItalianSeedTests(TestCase):
    def test_additive_import_is_idempotent_and_preserves_every_original_field(self):
        package = italian_package()
        root = OpeningRoot.objects.create(nome=package['name'], moves=package['moves'], descrizione='Le mie note')
        original = OpeningLine.objects.create(root=root, numero=77, pgn=package['lines'][0]['pgn'],
                                              titolo='Titolo personale', note='Nota personale', completamenti=8,
                                              review_attempts=10, mistakes=2, accuracy=80,
                                              due_at=timezone.now()+timedelta(days=2))
        before = OpeningLine.objects.values().get(pk=original.pk)
        call_command('seed_italian', stdout=StringIO())
        self.assertEqual(OpeningLine.objects.values().get(pk=original.pk), before)
        count = OpeningLine.objects.count()
        call_command('seed_italian', stdout=StringIO())
        self.assertEqual(OpeningLine.objects.count(), count)
        self.assertEqual(OpeningLine.objects.values().get(pk=original.pk), before)
        self.assertEqual(OpeningRoot.objects.get(pk=root.pk).descrizione, 'Le mie note')
        self.assertTrue(all(line.note for line in root.linee.exclude(pk=original.pk)))
        self.assertEqual(len({move_sequence(line.pgn)[0] for line in root.linee.all()}), count)

    def test_dry_run_changes_no_data(self):
        call_command('seed_italian', dry_run=True, stdout=StringIO())
        self.assertFalse(OpeningRoot.objects.exists())
        self.assertFalse(OpeningLine.objects.exists())
