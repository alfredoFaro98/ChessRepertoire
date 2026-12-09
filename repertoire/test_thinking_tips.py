import json

from django.test import Client, TestCase
from django.urls import reverse

from .models import OpeningLine, OpeningRoot, ThinkingTip


class ThinkingTipsTests(TestCase):
    def setUp(self):
        self.url = reverse('thinking_tips')

    def test_create_edit_and_load_from_another_page_or_client(self):
        response = self.client.post(self.url, {'text': '  Controlla gli scacchi.\nPoi le catture.  '}, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        tip = ThinkingTip.objects.get()
        self.assertEqual(tip.text, 'Controlla gli scacchi.\nPoi le catture.')
        created = tip.created_at
        data = response.json()['tip']
        self.assertEqual(data['url'], reverse('thinking_tip', args=[tip.pk]))
        response = self.client.post(data['url'], {'text': 'Cerca prima le minacce avversarie.'}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        tip.refresh_from_db()
        self.assertEqual(tip.text, 'Cerca prima le minacce avversarie.')
        self.assertEqual(tip.created_at, created)
        loaded = Client().get(self.url)
        self.assertEqual(loaded.json()['tips'], [response.json()['tip']])
        self.assertIn('no-store', loaded.headers['Cache-Control'])

    def test_invalid_and_oversized_text_does_not_change_saved_tips(self):
        tip = ThinkingTip.objects.create(text='Originale')
        for value in ('', ' \n ', 'x'*1001, None, 42, True, [], {}):
            for url in (self.url, reverse('thinking_tip', args=[tip.pk])):
                with self.subTest(value=value, url=url):
                    result = self.client.post(url, {'text': value}, content_type='application/json')
                    self.assertEqual(result.status_code, 400)
                    self.assertFalse(result.json()['ok'])
        for body in ('["tip"]', 'not json', '{}'):
            self.assertEqual(self.client.post(self.url, body, content_type='application/json').status_code, 400)
        self.assertEqual(list(ThinkingTip.objects.values_list('text', flat=True)), ['Originale'])
        accepted = self.client.post(self.url, {'text': 'x'*1000}, content_type='application/json')
        self.assertEqual(accepted.status_code, 201)

    def test_delete_only_removes_the_selected_tip_and_missing_ids_are_reported(self):
        tip = ThinkingTip.objects.create(text='Da eliminare')
        keep = ThinkingTip.objects.create(text='Da conservare')
        url = reverse('thinking_tip', args=[tip.pk])
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(list(ThinkingTip.objects.values_list('pk', flat=True)), [keep.pk])
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.post(url, {'text': 'Modifica'}, content_type='application/json').status_code, 404)
        self.assertEqual(self.client.get(reverse('thinking_tip', args=[keep.pk])).status_code, 405)

    def test_csrf_is_required_for_every_write(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(self.url, {'text': 'Non salvare'}, content_type='application/json').status_code, 403)
        self.assertEqual(client.get(reverse('home')).status_code, 200)
        token = client.cookies['csrftoken'].value
        saved = client.post(self.url, {'text': 'Salvato'}, content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(saved.status_code, 201)
        url = saved.json()['tip']['url']
        self.assertEqual(client.post(url, {'text': 'Non modificare'}, content_type='application/json').status_code, 403)
        self.assertEqual(client.delete(url).status_code, 403)
        self.assertEqual(ThinkingTip.objects.get().text, 'Salvato')

    def test_the_editor_is_available_in_the_global_modal_and_standalone_training(self):
        root = OpeningRoot.objects.create(nome='Test', moves='1.e4')
        line = OpeningLine.objects.create(root=root, numero=1, pgn='1.e4 e5')
        for route, args in [('home', []), ('tattica_allena', []), ('line_training', [root.pk, line.numero])]:
            page = self.client.get(reverse(route, args=args))
            self.assertContains(page, 'id="thinkingTipForm"', count=1)
            self.assertContains(page, 'I tuoi tips')
            self.assertContains(page, 'thinking-tips.js')
            self.assertContains(page, 'data-url="'+self.url+'"')
        self.assertEqual(ThinkingTip.objects.count(), 0)
