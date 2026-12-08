from django.test import TestCase
from django.urls import reverse
from django.utils.html import escape

from .models import OpeningLine, OpeningRoot
from .test_games import make_game
from .thinking import QUESTION_GROUPS, QUICK_CHECKS


class ThinkingModalTests(TestCase):
    def test_checklist_is_a_global_tool_instead_of_a_page_or_menu_entry(self):
        self.assertEqual(self.client.get('/analisi-domande/').status_code, 404)
        response = self.client.get(reverse('home'))
        self.assertNotIn('analisi_domande', [item['key'] for item in response.context['menu_items']])
        self.assertEqual(len(response.context['menu_items']), 7)
        self.assertNotContains(response, 'href="/analisi-domande/')
        self.assertContains(response, 'id="thinkingOpen"', count=1)
        self.assertContains(response, '<dialog id="thinkingDialog"', count=1)
        self.assertNotContains(response, 'thinkingDialog" class="thinking-dialog" open')

    def test_all_teaching_questions_are_preserved_inside_the_compact_modal(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'data-thinking-check', count=len(QUICK_CHECKS))
        for _, question, hint in QUICK_CHECKS:
            self.assertContains(response, escape(question))
            self.assertContains(response, escape(hint))
        for group in QUESTION_GROUPS:
            self.assertContains(response, escape(group['title']))
            for question, explanation in group['questions']:
                self.assertContains(response, escape(question))
                self.assertContains(response, escape(explanation))
        self.assertNotContains(response, 'class="games-card thinking-group"')

    def test_modal_is_available_once_on_normal_review_and_standalone_training_pages(self):
        root = OpeningRoot.objects.create(nome='Studio modale')
        line = OpeningLine.objects.create(root=root, numero=1, pgn='1. e4 e5')
        game = make_game()
        pages = [reverse(route) for route in ('opening_list', 'games_list',
                                              'games_import', 'tattica', 'finali_list', 'mates_list', 'minigiochi')]
        pages += [reverse('line_training', args=[root.pk, line.numero]), reverse('game_detail', args=[game.pk])]
        for url in pages:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'id="thinkingOpen"', count=1)
                self.assertContains(response, '<dialog id="thinkingDialog"', count=1)
                self.assertContains(response, 'thinking-modal.js', count=1)
                self.assertContains(response, 'thinking-modal.css', count=1)
                self.assertNotContains(response, 'href="/analisi-domande/')
