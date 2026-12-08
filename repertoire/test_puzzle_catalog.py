import json
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.core import signing
from django.test import Client, TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from .models import Puzzle, PuzzleAttempt, PuzzleReport, TacticsPreference
from .puzzle_catalog import chesscom_fields, decode_tcn, import_chesscom, select_custom, session_config
from .tactics import current_rating, serialize_puzzle
from .test_tactics import make_puzzle


class CatalogTests(TestCase):
    def test_flag_is_separate_from_attempts_and_excludes_all_automatic_queues(self):
        from .tactics import select_next_puzzle
        puzzle = make_puzzle()
        puzzle.favorite = True
        puzzle.save()
        url = reverse('puzzle_report', args=[puzzle.pk])
        response = self.client.post(url, json.dumps({'active': True, 'note': 'La soluzione sembra incompleta.'}), content_type='application/json')
        self.assertTrue(response.json()['reported'])
        self.assertEqual(PuzzleAttempt.objects.count(), 0)
        puzzle.refresh_from_db()
        self.assertEqual(puzzle.attempt_count, 0)
        self.assertEqual(current_rating(), 1500)
        self.assertIsNone(select_next_puzzle()[0])
        for mode in ('nuovi', 'misto', 'preferiti', 'ripasso'):
            self.assertIsNone(select_custom(self.config(mode=mode))[0])
        direct = self.client.get(reverse('tattica_api_next'), {'puzzle': puzzle.pk}).json()['puzzle']
        self.assertTrue(direct['reported'])
        self.assertEqual(direct['report_note'], 'La soluzione sembra incompleta.')
        self.assertContains(self.client.get(reverse('puzzle_reports')), 'La soluzione sembra incompleta.')
        response = self.client.post(url, {'active': '0'})
        self.assertEqual(response.status_code, 302)
        report = PuzzleReport.objects.get()
        self.assertFalse(report.active)
        self.assertEqual(report.note, 'La soluzione sembra incompleta.')
        self.assertEqual(select_custom(self.config(mode='nuovi'))[0], puzzle)
        self.assertEqual(PuzzleAttempt.objects.count(), 0)

    def test_report_validates_payload_and_requires_post_and_csrf(self):
        puzzle = make_puzzle()
        url = reverse('puzzle_report', args=[puzzle.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(url, '{}', content_type='application/json').status_code, 403)
        for payload in ({'active': 'yes'}, {'active': True, 'note': 'x' * 1001}, [], {'active': False, 'note': 3}):
            response = self.client.post(url, json.dumps(payload), content_type='application/json')
            self.assertEqual(response.status_code, 400)
        self.assertEqual(PuzzleReport.objects.count(), 0)

    def test_large_import_batch_preserves_unicode_timestamps_and_defaults(self):
        from .puzzle_catalog import insert_catalog_batch
        original = make_puzzle('original')
        batch = [Puzzle(lichess_id=f'cc:{10000+i}', fen=original.fen, moves=original.moves,
                        position_key=original.position_key, source='chesscom', rating=100+i,
                        opening_tags='Prova à ♞' if i == 150 else '') for i in range(250)]
        insert_catalog_batch(batch)
        self.assertEqual(Puzzle.objects.count(), 251)
        sample = Puzzle.objects.get(lichess_id='cc:10150')
        self.assertEqual(sample.opening_tags, 'Prova à ♞')
        self.assertEqual(sample.rating, 250)
        self.assertEqual(sample.attempt_count, 0)
        self.assertIsNotNone(sample.created_at)
        self.assertIsNone(sample.last_attempt_at)
        self.assertFalse(sample.favorite)

    def test_theme_availability_aggregates_new_attempted_and_due_without_loading_catalogue(self):
        from .tactics import theme_stats
        first = make_puzzle('new', themes=('fork', 'pin'))
        second = make_puzzle('due', themes=('fork', 'pin'))
        second.attempt_count = 1
        second.due_at = timezone.now() - timedelta(days=1)
        second.save()
        make_puzzle('untagged', themes=())
        stats, _ = theme_stats()
        for theme in ('fork', 'pin'):
            self.assertEqual((stats[theme]['totale'], stats[theme]['nuovi'], stats[theme]['da_ripassare']), (2, 1, 1))

    def config(self, **changes):
        return session_config(dict(adaptive=False, cooldown=0, **changes))

    def test_decoder_matches_upstream_promotion_example(self):
        moves = decode_tcn('fnCunm6cdculgpBDowDnmnl{')
        self.assertEqual(moves[0], 'f1f2')
        self.assertEqual(moves[-1], 'd2c1q')
        with self.assertRaises(ValueError): decode_tcn('a')

    def test_import_validates_solution_deduplicates_position_and_preserves_stats(self):
        puzzle = make_puzzle()
        # g8f6 h5f7, using the repository's square encoding.
        def encoded(uci):
            import chess
            return ''.join(TCN[chess.parse_square(uci[i:i+2])] for i in (0, 2))
        from .puzzle_catalog import TCN
        row = {'id': 42, 'initialFen': puzzle.fen, 'tcnMoveList': ''.join(encoded(m) for m in puzzle.moves.split()), 'rating': 900, 'colorOfUser': 'white'}
        fields = chesscom_fields(row)
        self.assertEqual(fields['lichess_id'], 'cc:42')
        self.assertEqual(fields['position_key'], puzzle.position_key)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sample.json'
            path.write_text(json.dumps({'42': row}), encoding='utf-8')
            result = import_chesscom(path)
        self.assertEqual(result['added'], 0)
        self.assertEqual(result['duplicates'], 1)

    def test_only_new_excludes_equivalent_attempted_positions(self):
        first = make_puzzle('first')
        make_puzzle('duplicate')
        first.attempt_count = 1
        first.save()
        puzzle, _ = select_custom(self.config(mode='nuovi'))
        self.assertIsNone(puzzle)

    def test_session_excludes_positions_of_seen_ids(self):
        first = make_puzzle('first')
        make_puzzle('duplicate')
        self.assertIsNone(select_custom(self.config(mode='nuovi'), exclude_ids=[first.pk])[0])

    def test_errors_use_latest_outcome_and_cooldown(self):
        puzzle = make_puzzle()
        puzzle.attempt_count = 2
        puzzle.last_attempt_at = timezone.now() - timedelta(days=2)
        puzzle.save()
        PuzzleAttempt.objects.create(puzzle=puzzle, success=False, created_at=timezone.now()-timedelta(days=2))
        PuzzleAttempt.objects.create(puzzle=puzzle, success=True)
        self.assertIsNone(select_custom(self.config(mode='errori'))[0])
        self.assertEqual(select_custom(self.config(mode='consolidamento'))[0], puzzle)
        puzzle.last_attempt_at = timezone.now()
        puzzle.save()
        config = self.config(mode='consolidamento')
        config['cooldown'] = 1
        self.assertIsNone(select_custom(config)[0])

    def test_provider_ratings_are_independent_and_free_mode_is_signed(self):
        lichess = make_puzzle('L')
        cc = make_puzzle('cc:42')
        cc.source = 'chesscom'
        cc.save()
        PuzzleAttempt.objects.create(puzzle=lichess, rating_after=1600)
        PuzzleAttempt.objects.create(puzzle=cc, rating_after=1100)
        self.assertEqual(current_rating(), 1600)
        self.assertEqual(current_rating('chesscom'), 1100)
        payload = serialize_puzzle(cc, 'nuovi', rated=False)
        token = signing.loads(payload['attempt_token'], salt='tactic-attempt')
        self.assertFalse(token['rated'])
        response = self.client.post(reverse('tattica_api_result'), json.dumps({'puzzle_id': cc.pk,
            'attempt_token': payload['attempt_token'], 'success': True, 'played_moves': cc.moves.split()[1:]}), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['rating'], 1100)
        self.assertIsNone(PuzzleAttempt.objects.order_by('-id').first().rating_after)

    def test_explicit_puzzle_respects_free_session_and_rejects_bad_filters(self):
        puzzle = make_puzzle()
        url = reverse('tattica_api_next')
        data = self.client.get(url, {'custom': '1', 'puzzle': puzzle.pk, 'rated': ''}).json()['puzzle']
        self.assertFalse(signing.loads(data['attempt_token'], salt='tactic-attempt')['rated'])
        response = self.client.get(url, {'custom': '1', 'puzzle': puzzle.pk, 'min_rating': 'bad'})
        self.assertEqual(response.status_code, 400)

    def test_preferences_filters_and_favorites_round_trip(self):
        puzzle = make_puzzle()
        config = self.config(mode='nuovi')
        response = self.client.post(reverse('tactics_start'), config)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(TacticsPreference.objects.get().config['count'], 10)
        self.assertEqual(self.client.get(response.url).status_code, 200)
        response = self.client.post(reverse('puzzle_favorite', args=[puzzle.pk]), json.dumps({'favorite': True}), content_type='application/json')
        self.assertTrue(response.json()['favorite'])
        self.assertEqual(select_custom(self.config(mode='preferiti'))[0], puzzle)
        config['source'] = 'chesscom'
        self.assertIsNone(select_custom(config)[0])
        for route in ('tattica', 'tactics_history', 'tactics_import'):
            self.assertEqual(self.client.get(reverse(route)).status_code, 200)

    def test_import_upload_rejects_bad_json_and_missing_file(self):
        url = reverse('tactics_import')
        params = {'limit': 10, 'min_rating': 0, 'max_rating': 5000}
        response = self.client.post(url, params)
        self.assertContains(response, 'Scegli un file')
        params['catalog'] = SimpleUploadedFile('sample.json', b'true')
        self.assertContains(self.client.post(url, params), 'Il JSON deve contenere')

    def test_catalog_update_requires_csrf_and_cached_file_is_read_only(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse('puzzle_favorite', args=[1]), '{}', content_type='application/json').status_code, 403)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.local' / 'catalogs' / 'chesscom-puzzles-csv.zip'
            path.parent.mkdir(parents=True)
            import zipfile
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('puzzles.csv', 'id,initialFen,tcnMoveList,rating\n')
            content = path.read_bytes()
            with override_settings(BASE_DIR=Path(directory)):
                response = self.client.post(reverse('tactics_import'), {'limit': 10, 'min_rating': 0, 'max_rating': 5000, 'use_cached': '1'})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(path.read_bytes(), content)
