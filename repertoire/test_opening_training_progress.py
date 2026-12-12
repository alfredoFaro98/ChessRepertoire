import hashlib
from html.parser import HTMLParser
from django.test import TestCase
from django.urls import reverse
from .models import OpeningLine, OpeningRoot
from .test_italian_study import BASE, LONG


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.nested = False

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.nested |= self.depth > 0
            self.depth += 1

    def handle_endtag(self, tag):
        if tag == 'a':
            self.depth -= 1


class OpeningTrainingProgressTests(TestCase):
    def test_each_line_has_separate_play_and_restart_without_nested_links(self):
        for name, pgns in [('Difesa nuova', ['1.d4 d5', '1.d4 Nf6']), ('Italiana', [LONG, BASE])]:
            root = OpeningRoot.objects.create(nome=name)
            for number, pgn in enumerate(pgns, 1):
                OpeningLine.objects.create(root=root, numero=number, pgn=pgn)
            response = self.client.get(reverse('opening_detail', args=[root.pk]))
            self.assertContains(response, 'data-line-play', count=2)
            self.assertContains(response, '?restart=1', count=2)
            self.assertContains(response, 'Nuovo giro')
            catalog = response.context['training_lines']
            self.assertEqual(len(catalog), 2)
            for item, line in zip(catalog, response.context['all_lines']):
                self.assertEqual(item['id'], line.pk)
                self.assertEqual(item['signature'], hashlib.sha256(line.pgn.encode()).hexdigest())
                trainer = self.client.get(item['url'])
                self.assertEqual(trainer.context['training_signature'], item['signature'])
            parser = Links()
            parser.feed(response.content.decode())
            self.assertFalse(parser.nested)
            self.assertEqual(parser.depth, 0)
            self.assertEqual(list(root.linee.values_list('completamenti', flat=True)), [0, 0])

    def test_empty_opening_does_not_offer_an_invalid_start_link(self):
        root = OpeningRoot.objects.create(nome='Vuota')
        response = self.client.get(reverse('opening_detail', args=[root.pk]))
        self.assertNotContains(response, 'id="openingTraining"')
