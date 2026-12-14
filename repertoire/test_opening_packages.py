import copy
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from .models import OpeningLine, OpeningRoot
from .opening_packages import queens_gambit_package, validate_opening_package


class OpeningPackageValidationTests(SimpleTestCase):
    def test_all_lines_are_legal_consistent_and_end_after_black_response(self):
        package = queens_gambit_package()
        self.assertEqual([len(g['lines']) for g in package['groups']], [16, 16])
        self.assertEqual({g['moves'] for g in package['groups']},
                         {'1. d4 d5 2. c4 e6', '1. d4 d5 2. c4 c6'})

    def test_rejects_illegal_moves_wrong_roots_duplicates_and_missing_black_response(self):
        for change in ('illegal', 'prefix', 'duplicate', 'white-ending'):
            with self.subTest(change=change):
                package = copy.deepcopy(queens_gambit_package())
                line = package['groups'][0]['lines'][0]
                if change == 'illegal':
                    line['pgn'] += ' 7. Ke7'
                elif change == 'prefix':
                    line['pgn'] = line['pgn'].replace('2. c4 e6', '2. c4 c6')
                elif change == 'duplicate':
                    package['groups'][0]['lines'].append(copy.deepcopy(line))
                else:
                    line['pgn'] += ' 7. Rc1'
                with self.assertRaises(ValidationError):
                    validate_opening_package(package)

    def test_rejects_conflicting_black_choices_even_after_transposition(self):
        package = copy.deepcopy(queens_gambit_package())
        line = package['groups'][0]['lines'][5]
        line['pgn'] = line['pgn'].replace('7. Rc1 c6', '7. Rc1 b6')
        with self.assertRaisesMessage(ValidationError, 'trasposizione'):
            validate_opening_package(package)


class OpeningPackageImportTests(TestCase):
    def seed(self):
        call_command('seed_queens_gambit', stdout=StringIO())

    def test_repeat_import_preserves_personal_content_progress_and_line_ids(self):
        personal = OpeningRoot.objects.create(nome='Il mio repertorio', difesa=False)
        OpeningLine.objects.create(root=personal, numero=3, pgn='1. e4 e5', completamenti=7)
        self.seed()
        self.assertEqual(OpeningRoot.objects.count(), 3)
        self.assertEqual(OpeningLine.objects.count(), 33)
        root = OpeningRoot.objects.get(nome='Difesa Slava')
        self.assertTrue(root.difesa)
        self.assertEqual(list(root.linee.values_list('numero', flat=True)), list(range(1, 17)))
        self.assertTrue(all(root.linee.values_list('flipped', flat=True)))
        root.descrizione = 'La mia guida personale'
        root.save()
        line = root.linee.get(numero=1)
        line.titolo = 'Titolo personalizzato'
        line.note = 'Appunti personali'
        line.completamenti = 9
        line.review_attempts = 12
        line.mistakes = 3
        line.accuracy = 75
        line.last_reviewed = line.due_at = timezone.now()
        line.save()
        roots = list(OpeningRoot.objects.order_by('pk').values())
        lines = list(OpeningLine.objects.order_by('pk').values())
        self.seed()
        self.assertEqual(list(OpeningRoot.objects.order_by('pk').values()), roots)
        self.assertEqual(list(OpeningLine.objects.order_by('pk').values()), lines)

    def test_adds_after_existing_numbers_without_overwriting_edited_moves(self):
        group = queens_gambit_package()['groups'][0]
        root = OpeningRoot.objects.create(nome=group['name'], difesa=True)
        custom = OpeningLine.objects.create(root=root, numero=40, pgn='1. d4 d5',
                                           titolo=group['lines'][0]['title'], note='Modificata', completamenti=8)
        self.seed()
        custom.refresh_from_db()
        self.assertEqual(custom.pgn, '1. d4 d5')
        self.assertEqual(custom.completamenti, 8)
        self.assertEqual(root.linee.count(), 16)
        self.assertEqual(root.linee.order_by('-numero').first().numero, 55)

    def test_name_conflict_rolls_back_both_groups(self):
        OpeningRoot.objects.create(nome='Difesa Slava', difesa=False)
        with self.assertRaises(CommandError):
            self.seed()
        self.assertEqual(OpeningRoot.objects.count(), 1)
        self.assertFalse(OpeningLine.objects.exists())

    def test_black_repertoire_keeps_notes_and_escapes_titles_without_removed_guide_panels(self):
        self.seed()
        root = OpeningRoot.objects.get(nome='Difesa Slava')
        line = root.linee.get(numero=1)
        line.note += '\n<script>alert(1)</script>'
        line.titolo += ' <script>alert(1)</script>'
        line.save()
        for name in ('line_training', 'line_detail'):
            response = self.client.get(reverse(name, args=[root.pk, 1]))
            self.assertContains(response, escape(line.titolo))
            self.assertNotContains(response, 'Guida della linea')
            self.assertContains(response, '&lt;script&gt;alert(1)&lt;/script&gt;')
            self.assertNotContains(response, '<script>alert(1)</script>')
        response = self.client.get(reverse('line_training', args=[root.pk, 1]))
        self.assertContains(response, "const initialSide = 'b';")
        saved = OpeningLine.objects.get(pk=line.pk)
        self.assertEqual(saved.note, line.note)
        response = self.client.get(reverse('opening_detail', args=[root.pk]))
        self.assertContains(response, escape(line.titolo))
        self.assertEqual([item.numero for item in response.context['all_lines']], list(range(1, 17)))
