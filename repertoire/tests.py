import json

import chess
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import FinaleCapitolo, FinaleLine, OpeningLine, OpeningLineMistake, OpeningRoot, TrainingEventReceipt


class TrainingEventTests(TestCase):
    def setUp(self):
        self.root = OpeningRoot.objects.create(nome="Spagnola", difesa=False)
        self.line = OpeningLine.objects.create(
            root=self.root,
            numero=1,
            titolo="Linea principale",
            pgn="1. e4 e5 2. Nf3 Nc6 3. Bb5 a6",
        )

    def test_opening_training_event_tracks_mistakes_and_review_data(self):
        url = reverse("line_training_event", args=[self.root.id, self.line.numero])

        response = self.client.post(
            url,
            data=json.dumps(
                {
                    "event": "mistake",
                    "wrong_move": "d4",
                    "expected_move": "e4",
                    "fen": chess.STARTING_FEN,
                    "move_index": 0,
                    "side_to_train": "w",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(OpeningLineMistake.objects.count(), 1)
        self.assertEqual(OpeningLineMistake.objects.first().occurrence_count, 1)

        response = self.client.post(
            url,
            data=json.dumps(
                {
                    "event": "mistake",
                    "wrong_move": "d4",
                    "expected_move": "e4",
                    "fen": chess.STARTING_FEN,
                    "move_index": 0,
                    "side_to_train": "w",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(OpeningLineMistake.objects.count(), 1)
        self.assertEqual(OpeningLineMistake.objects.first().occurrence_count, 2)

        response = self.client.post(
            url,
            data=json.dumps(
                {
                    "event": "completed",
                    "wrong_attempts": 1,
                    "correct_moves": 3,
                    "total_moves": 4,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

        self.line.refresh_from_db()
        self.assertEqual(self.line.completamenti, 1)
        self.assertEqual(self.line.review_attempts, 1)
        self.assertEqual(self.line.mistakes, 1)
        self.assertEqual(self.line.accuracy, 75.0)
        self.assertIsNotNone(self.line.last_reviewed)
        self.assertIsNotNone(self.line.due_at)


class ImportPgnTests(TestCase):
    def test_import_pgn_can_expand_variations(self):
        root = OpeningRoot.objects.create(nome="Siciliana", difesa=True)
        url = reverse("import_pgn")
        pgn = """
[Event "Variation test"]

1. e4 e5 (1... c5 2. Nf3) 2. Nf3 Nc6 *
"""

        response = self.client.post(
            url,
            data={
                "root_id": root.id,
                "pgn_text": pgn,
                "include_variations": "on",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(OpeningLine.objects.filter(root=root).count(), 2)
        self.assertContains(response, "Prime linee riconosciute")


class ErrorPageTests(TestCase):
    def setUp(self):
        self.root = OpeningRoot.objects.create(nome="Caro-Kann", difesa=True)
        self.line = OpeningLine.objects.create(
            root=self.root,
            numero=1,
            titolo="Avanzata",
            pgn="1. e4 c6 2. d4 d5 3. e5",
            mistakes=4,
            review_attempts=1,
            accuracy=62.5,
        )

        self.capitolo = FinaleCapitolo.objects.create(nome="Re e pedone", ordine=1)
        self.finale = FinaleLine.objects.create(
            capitolo=self.capitolo,
            numero=1,
            titolo="Opposizione",
            fen_start="8/8/8/8/8/8/4k3/4K3 w - - 0 1",
            pgn="1. Kf2 Kd3 2. Kf3",
        )


    def test_error_page_lists_logged_errors(self):
        OpeningLineMistake.objects.create(
            line=self.line,
            fen=chess.STARTING_FEN,
            wrong_move="Nc3",
            expected_move="e4",
            move_index=0,
            side_to_train="w",
            occurrence_count=3,
        )

        response = self.client.get(reverse("errori"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Archivio Errori")
        self.assertContains(response, "Nc3")
        self.assertContains(response, "e4")



    def test_error_page_ignores_errors_for_lines_without_number(self):
        broken_line = OpeningLine.objects.create(
            root=self.root,
            numero=None,
            titolo="Senza numero",
            pgn="1. e4 c6",
        )
        OpeningLineMistake.objects.create(
            line=broken_line,
            fen=chess.STARTING_FEN,
            wrong_move="d4",
            expected_move="e4",
            move_index=0,
            side_to_train="w",
            occurrence_count=1,
        )

        response = self.client.get(reverse("errori"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Linea None")


class TrainingAndGamesPageTests(TestCase):
    def setUp(self):
        self.root = OpeningRoot.objects.create(nome="Inglese", difesa=False)
        self.line = OpeningLine.objects.create(
            root=self.root,
            numero=1,
            titolo="Sistema base",
            pgn="1. c4 e5 2. Nc3 Nc6 3. g3",
        )

    def test_training_page_shows_compact_completion_bar(self):
        response = self.client.get(reverse("line_training", args=[self.root.id, self.line.numero]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Completamento linea")
        self.assertContains(response, 'role="progressbar"')
        self.assertContains(response, 'id="progressPct"')
        self.assertNotContains(response, "Accuratezza")

    def test_minigiochi_page_is_available(self):
        response = self.client.get(reverse("minigiochi"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Minigiochi")
        self.assertContains(response, "Coordinate Rush")


class OpeningListSummaryTests(TestCase):
    def test_openings_page_shows_global_numbered_line_totals(self):
        root = OpeningRoot.objects.create(nome="Pirc", difesa=True)
        OpeningLine.objects.create(
            root=root,
            numero=1,
            titolo="Classica",
            pgn="1. e4 d6 2. d4 Nf6",
            completamenti=2,
        )
        OpeningLine.objects.create(
            root=root,
            numero=2,
            titolo="Austriaca",
            pgn="1. e4 d6 2. d4 Nf6 3. Nc3 g6 4. f4",
        )
        OpeningLine.objects.create(
            root=root,
            numero=None,
            titolo="Legacy",
            pgn="1. e4 d6 2. Nc3",
            completamenti=4,
        )

        response = self.client.get(reverse("opening_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "linee allenate")
        self.assertEqual(response.context["total_opening_lines"], 2)
        self.assertEqual(response.context["trained_opening_lines"], 1)
        self.assertEqual(response.context["openings"][0]["num_linee"], 2)
        self.assertEqual(response.context["openings"][0]["studied_linee"], 1)


class OpeningProgressTests(TestCase):
    def setUp(self):
        self.root = OpeningRoot.objects.create(nome='Spagnola', moves='1. e4 e5', preferito=True)
        self.line = OpeningLine.objects.create(
            root=self.root, numero=1, titolo='Principale', pgn='1. e4 e5', note='Piano da ricordare',
            flipped=True, difficolta='difficile', completamenti=5, review_attempts=5,
            last_reviewed=timezone.now(), due_at=timezone.now(), mistakes=3, accuracy=85,
        )
        self.child = OpeningLine.objects.create(root=self.root, numero=2, pgn='1. e4 c5', parent=self.line)
        self.legacy = OpeningLine.objects.create(root=self.root, numero=None, pgn='1. d4', completamenti=9)
        self.other = OpeningRoot.objects.create(nome='Pirc')
        self.other_line = OpeningLine.objects.create(root=self.other, numero=1, pgn='1. e4 d6', completamenti=2)
        self.error = OpeningLineMistake.objects.create(
            line=self.line, fen=chess.STARTING_FEN, wrong_move='d4', expected_move='e4', side_to_train='w',
        )
        self.other_error = OpeningLineMistake.objects.create(
            line=self.other_line, fen=chess.STARTING_FEN, wrong_move='d4', expected_move='e4', side_to_train='w',
        )
        self.url = reverse('opening_reset_progress', args=[self.root.pk])

    def test_progress_in_cards_rows_and_detail_counts_each_numbered_line_once(self):
        OpeningRoot.objects.create(nome='Vuota')
        for mode in ('card', 'row'):
            page = self.client.get(reverse('opening_list'), {'view': mode})
            self.assertContains(page, '<progress ', count=3)
            self.assertContains(page, '1/2 linee completate')
            self.assertContains(page, 'value="50"')
            self.assertContains(page, 'Nessuna linea da allenare')
            self.assertContains(page, 'value="0"')
        page = self.client.get(reverse('opening_detail', args=[self.root.pk]))
        self.assertContains(page, '1/2 linee completate')
        self.assertContains(page, 'value="50"')
        self.assertContains(page, self.url)

    def test_reset_requires_explicit_csrf_protected_confirmation(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get(self.url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Ricominciare questa apertura?')
        self.line.refresh_from_db()
        self.assertEqual(self.line.completamenti, 5)
        self.assertEqual(client.post(self.url, {'confirm': 'reset'}).status_code, 403)
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post(self.url, HTTP_X_CSRFTOKEN=token).status_code, 400)
        self.assertEqual(client.put(self.url, HTTP_X_CSRFTOKEN=token).status_code, 405)
        self.line.refresh_from_db()
        self.assertEqual(self.line.completamenti, 5)
        self.assertTrue(OpeningLineMistake.objects.filter(pk=self.error.pk).exists())
        self.assertEqual(self.client.get(reverse('opening_reset_progress', args=[9999999])).status_code, 404)
        response = client.post(self.url, {'confirm': 'reset'}, HTTP_X_CSRFTOKEN=token)
        self.assertRedirects(response, reverse('opening_detail', args=[self.root.pk]))

    def test_reset_clears_only_this_opening_progress_and_keeps_study_content(self):
        original = {line.pk: (line.pgn, line.note, line.titolo, line.numero, line.parent_id, line.flipped, line.difficolta)
                    for line in self.root.linee.all()}
        response = self.client.post(self.url, {'confirm': 'reset'}, follow=True)
        self.assertContains(response, 'Progressi azzerati per Spagnola')
        self.assertContains(response, '0/2 linee completate')
        self.assertContains(response, '2 da ripassare')
        for line in self.root.linee.all():
            self.assertEqual((line.completamenti, line.review_attempts, line.mistakes, line.accuracy), (0, 0, 0, 0))
            self.assertIsNone(line.last_reviewed)
            self.assertIsNone(line.due_at)
            self.assertEqual((line.pgn, line.note, line.titolo, line.numero, line.parent_id, line.flipped, line.difficolta), original[line.pk])
        self.assertEqual(self.root.linee.count(), 3)
        self.root.refresh_from_db()
        self.assertTrue(self.root.preferito)
        self.assertEqual(self.root.moves, '1. e4 e5')
        self.assertFalse(OpeningLineMistake.objects.filter(line__root=self.root).exists())
        self.other_line.refresh_from_db()
        self.assertEqual(self.other_line.completamenti, 2)
        self.assertTrue(OpeningLineMistake.objects.filter(pk=self.other_error.pk).exists())
        page = self.client.get(reverse('opening_list'))
        self.assertEqual(page.context['trained_opening_lines'], 1)

    def test_reset_all_requires_its_own_confirmation_and_csrf(self):
        url = reverse('openings_reset_all_progress')
        client = Client(enforce_csrf_checks=True)
        listing = client.get(reverse('opening_list'), {'q': self.root.nome})
        self.assertContains(listing, 'Resetta tutte')
        self.assertContains(listing, url)
        page = client.get(url, {'q': self.root.nome})
        self.assertEqual(page.context['opening_count'], 2)
        self.assertEqual(page.context['line_count'], 3)
        self.assertEqual(page.context['completed_lines'], 2)
        self.assertContains(page, 'comprese quelle escluse dalla ricerca')
        self.assertEqual(client.post(url, {'confirm': 'reset_all'}).status_code, 403)
        token = client.cookies['csrftoken'].value
        for confirmation in ('', 'reset'):
            self.assertEqual(client.post(url, {'confirm': confirmation}, HTTP_X_CSRFTOKEN=token).status_code, 400)
        self.assertEqual(client.put(url, HTTP_X_CSRFTOKEN=token).status_code, 405)
        self.line.refresh_from_db()
        self.other_line.refresh_from_db()
        self.assertEqual((self.line.completamenti, self.other_line.completamenti), (5, 2))
        self.assertEqual(OpeningLineMistake.objects.count(), 2)
        response = client.post(url, {'confirm': 'reset_all'}, HTTP_X_CSRFTOKEN=token)
        self.assertRedirects(response, reverse('opening_list'))

    def test_reset_all_keeps_content_and_other_training_with_a_large_repertoire(self):
        url = reverse('openings_reset_all_progress')
        OpeningLine.objects.bulk_create([
            OpeningLine(root=self.other, numero=i + 2, pgn='1. d4', completamenti=1, review_attempts=1)
            for i in range(501)
        ])
        chapter = FinaleCapitolo.objects.create(nome='Finale da conservare')
        finale = FinaleLine.objects.create(capitolo=chapter, numero=1, fen_start=chess.STARTING_FEN, pgn='1. e4', completamenti=3)
        TrainingEventReceipt.objects.create(key='c'*32, scope='old-completed-event', response={'ok': True})
        content = list(OpeningLine.objects.order_by('pk').values('pk', 'root_id', 'numero', 'pgn', 'note', 'parent_id', 'titolo', 'flipped', 'difficolta'))
        roots = list(OpeningRoot.objects.order_by('pk').values())
        response = self.client.post(url, {'confirm': 'reset_all'}, follow=True)
        self.assertContains(response, 'Progressi azzerati per tutte le aperture')
        self.assertEqual(response.context['trained_opening_lines'], 0)
        for line in OpeningLine.objects.all():
            self.assertEqual((line.completamenti, line.review_attempts, line.mistakes, line.accuracy), (0, 0, 0, 0))
            self.assertIsNone(line.due_at)
            self.assertIsNone(line.last_reviewed)
        self.assertFalse(OpeningLineMistake.objects.exists())
        self.assertEqual(list(OpeningLine.objects.order_by('pk').values(*content[0].keys())), content)
        self.assertEqual(list(OpeningRoot.objects.order_by('pk').values()), roots)
        finale.refresh_from_db()
        self.assertEqual(finale.completamenti, 3)
        self.assertTrue(TrainingEventReceipt.objects.filter(pk='c'*32).exists())
        self.assertRedirects(self.client.post(url, {'confirm': 'reset_all'}), reverse('opening_list'))

    def test_old_event_retries_do_not_restore_reset_progress_but_new_training_counts(self):
        event_url = reverse('line_training_event', args=[self.root.pk, self.line.numero])
        old = {'event': 'completed', 'event_key': 'a'*32, 'correct_moves': 1, 'total_moves': 1}
        self.assertEqual(self.client.post(event_url, json.dumps(old), content_type='application/json').status_code, 200)
        self.client.post(self.url, {'confirm': 'reset'})
        self.assertTrue(TrainingEventReceipt.objects.filter(pk=old['event_key']).exists())
        self.client.post(event_url, json.dumps(old), content_type='application/json')
        self.line.refresh_from_db()
        self.assertEqual(self.line.completamenti, 0)
        new = dict(old, event_key='b'*32)
        self.client.post(event_url, json.dumps(new), content_type='application/json')
        self.line.refresh_from_db()
        self.assertEqual(self.line.completamenti, 1)
        page = self.client.get(reverse('opening_detail', args=[self.root.pk]))
        self.assertContains(page, '1/2 linee completate')


class OpeningFavoriteTests(TestCase):
    def test_favorite_saves_from_a_fresh_page_and_survives_reload_in_both_views(self):
        root = OpeningRoot.objects.create(nome='Spagnola', difesa=False)
        OpeningRoot.objects.create(nome='Alekhine', difesa=True)
        url = reverse('toggle_opening_favorite', args=[root.pk])
        for mode, button in [('card', 'card-star-btn'), ('row', 'row-star-btn')]:
            with self.subTest(view=mode):
                client = Client(enforce_csrf_checks=True)
                page = client.get(reverse('opening_list'), {'view': mode})
                self.assertEqual(page.status_code, 200)
                self.assertIn('csrftoken', client.cookies)
                token = client.cookies['csrftoken'].value
                self.assertEqual(client.post(url).status_code, 403)
                response = client.post(url, HTTP_X_CSRFTOKEN=token)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {'preferito': True})
                root.refresh_from_db()
                self.assertTrue(root.preferito)
                page = client.get(reverse('opening_list'), {'view': mode})
                self.assertContains(page, f'class="{button} active" aria-pressed="true"')
                self.assertEqual(page.context['openings'][0]['obj'].pk, root.pk)
                self.assertEqual(client.post(url, HTTP_X_CSRFTOKEN=token).json(), {'preferito': False})
                root.refresh_from_db()
                self.assertFalse(root.preferito)
                page = client.get(reverse('opening_list'), {'view': mode})
                self.assertNotContains(page, f'class="{button} active"')
                self.assertEqual(client.get(url).status_code, 405)


class MainMenuTests(TestCase):
    def test_removed_player_progress_has_no_page_menu_or_links(self):
        self.assertEqual(self.client.get('/profilo/').status_code, 404)
        self.assertEqual(self.client.post('/profilo/', {'name': 'Alice'}).status_code, 404)
        response = self.client.get(reverse('home'))
        self.assertNotIn('player_profile', [item['key'] for item in response.context['menu_items']])
        for route in ('home', 'games_list', 'games_import', 'opening_list', 'tattica',
                      'tactics_history', 'tactics_sessions', 'puzzle_reports'):
            with self.subTest(route=route):
                page = self.client.get(reverse(route))
                self.assertEqual(page.status_code, 200)
                self.assertNotContains(page, 'href="/profilo/')
                self.assertNotContains(page, 'title="Andamento"')
                self.assertNotContains(page, 'profiles.css')

    def test_removed_review_dashboard_is_not_routable_or_linked(self):
        self.assertEqual(self.client.get('/ripasso/').status_code, 404)
        response = self.client.get(reverse('home'))
        self.assertNotContains(response, 'href="/ripasso/"')
        self.assertNotIn('ripasso', [item['key'] for item in response.context['menu_items']])
        for route in ('finali_list', 'opening_list', 'tattica'):
            page = self.client.get(reverse(route))
            self.assertEqual(page.status_code, 200)
            self.assertNotContains(page, 'href="/ripasso/')

    def test_home_opens_the_function_menu_and_keeps_openings_separate(self):
        response=self.client.get(reverse('home'))
        self.assertTemplateUsed(response,'repertoire/main_menu.html')
        self.assertEqual(len(response.context['menu_items']),7)
        self.assertContains(response,'Tutte le funzionalità')
        self.assertNotContains(response,'id="searchInput"')
        for route in ('opening_list','games_list','finali_list','mates_list','tattica',
                      'games_import','import_pgn'):
            self.assertIn(reverse(route),[item['url'] for item in response.context['menu_items']])
        self.assertContains(response,'aria-current="page" href="/" title="Menu principale"')
        self.assertNotContains(response,'aria-current="page" href="/openings/"')

    def test_openings_keep_their_own_route_and_active_navigation(self):
        response=self.client.get(reverse('opening_list'))
        self.assertTemplateUsed(response,'repertoire/opening_list.html')
        self.assertContains(response,'aria-current="page" href="/openings/" title="Aperture"')
        self.assertNotContains(response,'aria-current="page" href="/"')
