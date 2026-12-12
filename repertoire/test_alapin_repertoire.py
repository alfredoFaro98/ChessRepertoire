from pathlib import Path
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import OpeningLine, OpeningRoot
from .opening_annotations import extract_opening_records, opening_annotations


class AlapinRepertoireTests(TestCase):
    def test_all_white_lines_and_comments_import_once_without_resetting_existing_progress(self):
        path = Path(__file__).parent / 'data' / 'alapin-repertorio-bianco.pgn'
        records = extract_opening_records(path.read_text(encoding='utf-8-sig'), include_variations=True)
        self.assertEqual(len(records), 44)
        self.assertTrue(all(not record['black'] for record in records))
        self.assertEqual(sum(bool(note['comment']) for record in records for note in opening_annotations(record['pgn'])), 93)
        root = OpeningRoot.objects.create(nome='Alapin Sicilian', difesa=False)
        existing = OpeningLine.objects.create(root=root, numero=1, pgn='1.e4 c5 2.c3 g6', completamenti=3)
        for _ in range(2):
            call_command('import_opening_repertoire', str(path), name=root.nome, stdout=StringIO())
        self.assertEqual(root.linee.count(), 45)
        existing.refresh_from_db()
        self.assertEqual(existing.completamenti, 3)
        self.assertFalse(root.linee.exclude(pk=existing.pk).filter(flipped=True).exists())
        imported = root.linee.get(numero=2)
        self.assertEqual(imported.note, '1. 2...d5 3.exd5 Qxd5 4.d4')
        response = self.client.get(reverse('line_training', args=[root.pk, imported.numero]))
        self.assertContains(response, 'L\u0027idea dell\u0027Alapin')
        self.assertFalse(response.context['line'].root.difesa)
