import chess
from django.test import TestCase
from django.urls import reverse

from .models import FinaleCapitolo, FinaleLine, OpeningLine, OpeningRoot
from .test_games import make_game


class SettingsModalTests(TestCase):
    def test_settings_is_a_single_global_dialog_on_base_and_standalone_pages(self):
        root = OpeningRoot.objects.create(nome='Impostazioni')
        line = OpeningLine.objects.create(root=root, numero=1, pgn='1. e4 e5')
        chapter = FinaleCapitolo.objects.create(nome='Finale impostazioni')
        endgame = FinaleLine.objects.create(capitolo=chapter, numero=1, fen_start=chess.STARTING_FEN, pgn='1. e4 e5')
        game = make_game()
        pages = [reverse(route) for route in ('home', 'opening_list', 'games_list', 'games_import',
                                              'tattica', 'finali_list', 'mates_list', 'minigiochi')]
        pages += [reverse('game_detail', args=[game.pk]), reverse('line_detail', args=[root.pk, line.numero]),
                  reverse('line_training', args=[root.pk, line.numero]),
                  reverse('finale_line_detail', args=[chapter.pk, endgame.numero]),
                  reverse('finale_line_training', args=[chapter.pk, endgame.numero])]
        for url in pages:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                for marker in ('id="suiteSettingsOpen"', 'id="settingsDialog"', 'id="settingsSave"',
                               'js/appearance.js', 'css/appearance.css', 'js/settings-modal.js', 'css/settings.css'):
                    self.assertContains(response, marker, count=1)
                self.assertNotContains(response, 'suiteThemeToggle')
                self.assertNotContains(response, 'darkToggle')
                self.assertNotContains(response, '>Tema chiaro<')

    def test_settings_has_four_accessible_tabs_preview_save_and_reset(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'role="tab"', count=4)
        self.assertContains(response, 'role="tabpanel"', count=4)
        self.assertContains(response, 'id="settingsPreviewBoard"')
        self.assertContains(response, 'aria-haspopup="dialog" aria-controls="settingsDialog"')
        self.assertContains(response, 'Ripristina predefiniti')
        self.assertNotContains(response, 'class="settings-dialog" open')
