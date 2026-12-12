from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .models import OpeningLine, OpeningRoot
from .opening_annotations import extract_opening_records, opening_annotations
from .utils import normalize_pgn

PGN = '''[Event "Lezione"]
[White "Sezione: centro"]
[Orientation "black"]
[ChapterName "Difendi il centro"]

{Prima di iniziare.} 1. d4 {Quale struttura vuoi?} d5 $1 {Controlla e4.} 2. c4 e6 {Sostieni d5.} *
'''


class AnnotationParsingTests(SimpleTestCase):
    def test_white_repertoire_keeps_the_opponents_header_as_its_section(self):
        record, = extract_opening_records(PGN.replace('[Orientation "black"]', '[Orientation "white"]')
            .replace('[White "Sezione: centro"]', '[White "Titolo capitolo"]\n[Black "Sezione: centro"]'))
        self.assertFalse(record['black'])
        self.assertEqual(record['section'], 'Sezione: centro')

    def test_import_retains_title_orientation_initial_and_move_comments_and_nags(self):
        record, = extract_opening_records(PGN)
        self.assertEqual(record['title'], 'Difendi il centro')
        self.assertTrue(record['black'])
        notes = opening_annotations(record['pgn'])
        self.assertEqual(notes[0]['comment'], 'Prima di iniziare.')
        self.assertEqual(notes[1]['comment'], 'Quale struttura vuoi?')
        self.assertEqual(notes[2]['comment'], 'Controlla e4.')
        self.assertEqual(notes[2]['label'], '1… d5')
        self.assertEqual(notes[2]['symbols'], ['!'])
        self.assertEqual(notes[4]['comment'], 'Sostieni d5.')
        self.assertEqual(normalize_pgn(record['pgn']), '1. d4 d5 2. c4 e6')

    def test_variation_comments_stay_on_their_own_branch(self):
        records = extract_opening_records('1.d4 d5 {Simmetria} (1...Nf6 {Flessibile} 2.c4) 2.c4 *', True)
        self.assertEqual(len(records), 2)
        self.assertEqual(opening_annotations(records[0]['pgn'])[2]['comment'], 'Simmetria')
        self.assertEqual(opening_annotations(records[1]['pgn'])[2]['comment'], 'Flessibile')
        self.assertEqual(len(extract_opening_records('1.d4 d5 (1...Nf6) *')), 1)

    def test_invalid_moves_are_rejected_before_import(self):
        with self.assertLogs('chess.pgn', level='ERROR'), self.assertRaises(ValueError):
            extract_opening_records('1.e4 e5 2.Bh6 *')


class AnnotationImportTests(TestCase):
    def test_upload_and_views_preserve_safe_comment_data_and_existing_progress(self):
        root = OpeningRoot.objects.create(nome='Anti d4', difesa=True)
        response = self.client.post(reverse('import_pgn'), {'root_id':root.pk, 'pgn_text':PGN})
        self.assertEqual(response.status_code, 200)
        line = root.linee.get()
        self.assertEqual(line.titolo, 'Difendi il centro')
        self.assertTrue(line.flipped)
        self.assertIn('{ Controlla e4. }', line.pgn)
        line.completamenti = 3
        line.save()
        self.client.post(reverse('import_pgn'), {'root_id':root.pk, 'pgn_text':PGN})
        self.assertEqual(root.linee.count(), 1)
        line.refresh_from_db()
        self.assertEqual(line.completamenti, 3)
        response = self.client.get(reverse('opening_detail', args=[root.pk]))
        self.assertNotContains(response, 'Controlla e4.')
        self.assertEqual(response.context['all_lines'][0].display_pgn, '1. d4 d5 2. c4 e6')
        for route in ['line_detail', 'line_training']:
            response = self.client.get(reverse(route, args=[root.pk, line.numero]))
            self.assertContains(response, 'opening-annotations')
            self.assertContains(response, 'Controlla e4.')
            self.assertEqual(response.context['opening_annotations'][2]['symbols'], ['!'])

    def test_new_collection_uses_the_black_orientation_from_the_pgn(self):
        self.client.post(reverse('import_pgn'), {'new_root_name':'Repertorio Nero', 'pgn_text':PGN})
        line = OpeningLine.objects.get()
        self.assertTrue(line.root.difesa)
        self.assertTrue(line.flipped)

    def test_command_is_repeatable_and_keeps_all_annotations(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'repertoire.pgn'
            path.write_text(PGN, encoding='utf-8')
            for _ in range(2):
                call_command('import_opening_repertoire', str(path), name='Anti d4', black=True, stdout=StringIO())
        line = OpeningLine.objects.get()
        self.assertTrue(line.root.difesa)
        self.assertEqual(len([p for p in opening_annotations(line.pgn) if p['comment']]), 4)
