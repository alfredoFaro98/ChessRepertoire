from django.test import TestCase
from django.urls import reverse
from .models import OpeningRoot, OpeningLine
from .test_italian_study import BASE, EXTRA


class TrainingNavigationTests(TestCase):
    def test_training_color_comes_from_the_opening_even_if_line_orientation_differs(self):
        for black, expected in ((True, 'b'), (False, 'w')):
            with self.subTest(color=expected):
                root = OpeningRoot.objects.create(nome=f'Repertorio {expected}', difesa=black)
                OpeningLine.objects.create(root=root, numero=1, pgn='1.e4 c6 2.d4 d5', flipped=not black)
                response = self.client.get(reverse('line_training',args=[root.pk,1]))
                self.assertEqual(response.context['training_side'],expected)
                self.assertContains(response, f"const initialSide = '{expected}';")
                self.assertNotContains(response, 'id="asWhite"')
                self.assertNotContains(response, 'id="asBlack"')
                self.assertNotContains(response, 'id="sessionTarget"')
                self.assertNotContains(response, 'id="progressSummary"')
                self.assertContains(response, 'role="progressbar"')

    def test_numeric_gaps_still_link_to_the_next_saved_line(self):
        root = OpeningRoot.objects.create(nome='Difesa', difesa=True)
        OpeningLine.objects.create(root=root, numero=2, pgn='1.d4 d5')
        following = OpeningLine.objects.create(root=root, numero=8, pgn='1.d4 Nf6')
        response = self.client.get(reverse('line_training',args=[root.pk,2]))
        self.assertEqual(response.context['training_next_line'], following)
        self.assertContains(response, 'Vai alla prossima')
        button = response.content.decode().split('id="nextLineBtn"',1)[1].split('</button>',1)[0]
        self.assertNotIn('display:none', button)

    def test_the_end_of_a_section_offers_the_next_section_instead_of_a_dead_end(self):
        root = OpeningRoot.objects.create(nome='Italiana', moves='1.e4 e5 2.Nf3 Nc6 3.Bc4')
        OpeningLine.objects.create(root=root, numero=1, pgn=BASE)
        following = OpeningLine.objects.create(root=root, numero=2, pgn=EXTRA)
        response = self.client.get(reverse('line_training',args=[root.pk,1]))
        self.assertIsNone(response.context['next_line'])
        self.assertEqual(response.context['training_next_line'], following)
        self.assertContains(response, 'Prossima sezione')
        last = self.client.get(reverse('line_training',args=[root.pk,2]))
        self.assertIsNone(last.context['training_next_line'])
        self.assertNotContains(last, 'id="nextLineBtn"')
