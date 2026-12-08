from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .models import OpeningLine, OpeningRoot
from .opening_study import caro_family, caro_study_plan, is_caro_root, move_sequence, opening_study_plan


ADVANCE = '1.e4 c6 2.d4 d5 3.e5 c5 4.c3 Nc6'
CONTINUATION = ADVANCE + ' 5.Nf3 cxd4 6.cxd4 Bg4'
ALTERNATIVE = '1.e4 c6 2.d4 d5 3.e5 Bf5'


class CaroClassificationTests(SimpleTestCase):
    def test_existing_families_and_delayed_panov_are_recognized_from_moves(self):
        cases = {
            'caro-base': '1.e4 c6 2.d4 d5',
            'caro-advance': ADVANCE,
            'caro-bf5': ALTERNATIVE,
            'caro-knights': '1.e4 c6 2.d4 d5 3.Nd2 dxe4 4.Nxe4 Nf6',
            'caro-exchange': '1.e4 c6 2.d4 d5 3.exd5 cxd5 4.Bd3 Nc6',
            'caro-panov': '1.e4 c6 2.d4 d5 3.exd5 cxd5 4.Nf3 Nf6 5.c4',
            'caro-two-knights': '1.e4 c6 2.Nf3 d5 3.Nc3 Bg4',
            'caro-fantasy': '1.e4 c6 2.d4 d5 3.f3 dxe4',
            'caro-bc4': '1.e4 c6 2.Bc4 d5',
            'caro-other': '1.e4 c6 2.d3 d5',
            'caro-outside': '1.d4 d5',
        }
        for expected, pgn in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(caro_family(move_sequence(pgn)[0]), expected)


class CaroStudyTests(TestCase):
    def setUp(self):
        self.root = OpeningRoot.objects.create(nome='Caro-Kann', moves='1.e4 c6', difesa=True)

    def line(self, number, pgn, **fields):
        return OpeningLine.objects.create(root=self.root, numero=number, pgn=pgn, **fields)

    def test_group_order_continuations_and_both_navigation_routes_agree_without_writes(self):
        long = self.line(1, CONTINUATION, completamenti=4, note='Nota personale')
        base = self.line(20, ADVANCE, titolo='La mia base')
        start = self.line(50, '1.e4 c6 2.d4 d5', titolo='Prova')
        panov = self.line(3, '1.e4 c6 2.d4 d5 3.exd5 cxd5 4.c4 Nf6')
        extra = self.line(2, ALTERNATIVE, titolo='dd')
        before = list(self.root.linee.order_by('pk').values())
        plan = opening_study_plan(self.root)
        self.assertEqual([item.pk for item in plan.lines], [start.pk, base.pk, long.pk, panov.pk, extra.pk])
        self.assertEqual([item.study_index for item in plan.lines], [1, 2, 3, 4, 5])
        self.assertEqual(plan.completed, 1)
        self.assertIn('Continua la linea 2', plan.lines[2].study_relation)
        self.assertEqual(plan.lines[1].study_title, 'La mia base')
        self.assertNotIn('Prova', plan.lines[0].study_title)
        self.assertNotIn('dd', plan.lines[-1].study_title)
        self.assertEqual([item.pk for item in plan.path_for(start)], [start.pk, base.pk, long.pk, panov.pk])
        for route in ('line_training', 'line_detail'):
            page = self.client.get(reverse(route, args=[self.root.pk, base.numero]))
            self.assertEqual(page.status_code, 200)
            self.assertEqual(page.context['prev_line'].pk, start.pk)
            self.assertEqual(page.context['next_line'].pk, long.pk)
            last = self.client.get(reverse(route, args=[self.root.pk, panov.numero]))
            self.assertIsNone(last.context['next_line'])
        self.assertEqual(list(self.root.linee.order_by('pk').values()), before)

    def test_alternative_stays_separate_and_collapsed_and_original_urls_work(self):
        self.line(1, ADVANCE)
        base = self.line(9, ALTERNATIVE)
        continuation = self.line(2, ALTERNATIVE + ' 4.Nf3 e6 5.Be2 c5')
        page = self.client.get(reverse('opening_detail', args=[self.root.pk]))
        self.assertContains(page, 'data-study-group="caro-advance" open')
        self.assertContains(page, 'data-study-group="caro-bf5">')
        self.assertNotContains(page, 'data-study-group="caro-bf5" open')
        for route in ('line_training', 'line_detail'):
            first = self.client.get(reverse(route, args=[self.root.pk, base.numero]))
            self.assertIsNone(first.context['prev_line'])
            self.assertEqual(first.context['next_line'].pk, continuation.pk)
            last = self.client.get(reverse(route, args=[self.root.pk, continuation.numero]))
            self.assertEqual(last.context['prev_line'].pk, base.pk)
            self.assertIsNone(last.context['next_line'])

    def test_white_anti_caro_and_other_black_openings_keep_their_order(self):
        for name, moves, defence in [('Anti Caro Kann', '1.e4 c6', False), ('Francese', '1.e4 e6', True)]:
            root = OpeningRoot.objects.create(nome=name, moves=moves, difesa=defence)
            OpeningLine.objects.create(root=root, numero=2, pgn=moves, titolo='Titolo personale')
            OpeningLine.objects.create(root=root, numero=1, pgn=moves)
            self.assertFalse(is_caro_root(root))
            self.assertIsNone(caro_study_plan(root))
            self.assertIsNone(opening_study_plan(root))
            page = self.client.get(reverse('opening_detail', args=[root.pk]))
            self.assertEqual([line.numero for line in page.context['all_lines']], [1, 2])
            self.assertNotContains(page, 'data-grouped="true"')

    def test_invalid_or_unrelated_saved_lines_remain_available_outside_main_path(self):
        main = self.line(1, ADVANCE)
        bad = self.line(2, '1.e4 c6 2.Bh6')
        outside = self.line(3, '1.d4 d5')
        plan = caro_study_plan(self.root)
        self.assertEqual({item.pk for item in plan.lines}, {main.pk, bad.pk, outside.pk})
        self.assertEqual([item.pk for item in plan.path_for(main)], [main.pk])
        self.assertEqual([group['id'] for group in plan.groups], ['caro-advance', 'caro-outside', 'invalid'])
