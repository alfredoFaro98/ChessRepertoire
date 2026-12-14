"""Study paths group related moves without renumbering or rewriting saved lines."""
from collections import defaultdict
from dataclasses import dataclass

import chess

from .utils import is_due, tokenize_pgn


ITALIAN_PREFIX = ('e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1c4')
GROUPS = (
    ('piano', 'Giuoco Piano · c3 e d4', 'Il percorso principale: centro aperto e sviluppo rapido contro …Bc5.', False),
    ('two-knights', 'Due Cavalli · attacco con d4', 'Il percorso principale contro …Nf6: aprire il centro con iniziativa.', False),
    ('evans', 'Gambetto Evans · alternativa aggressiva', 'Il sacrificio b4 per guadagnare tempi e costruire il centro.', False),
    ('secondary', 'Altre risposte del Nero', 'Preparazione contro difese secondarie dopo 3.Bc4.', False),
    ('pianissimo', 'Giuoco Pianissimo', 'Un percorso aggiuntivo con d3 e manovre di preparazione.', True),
    ('before-italian', 'Deviazioni prima dell’Italiana', 'Philidor, Damiano, Petrov e le altre risposte iniziali già presenti.', True),
    ('invalid', 'Linee da verificare', 'Queste sequenze richiedono un controllo prima dell’allenamento.', True),
)
GROUP_TITLES = {key: title for key, title, _, _ in GROUPS}
CARO_PREFIX = ('e2e4', 'c7c6')
CARO_MAIN = CARO_PREFIX + ('d2d4', 'd7d5')
FANTASY_PREFIX = CARO_MAIN + ('f2f3',)
ANTI_CARO_GROUPS = (
    ('fantasy-base', 'Fantasy · posizione di partenza', 'Impara la sequenza comune: e4, d4 e f3 per sostenere il centro.', False),
    ('fantasy-e5', 'Accettata · …e5 e …Bg4', 'Riprendi con fxe4, sviluppa Nf3 e prepara alfiere e arrocco.', False),
    ('fantasy-gambit', 'Accettata · gambetto con …exd4', 'Attività dei pezzi e pressione su f7 dopo il cambio del centro.', False),
    ('fantasy-nf6', 'Accettata · …Nf6 ed e5', 'Guadagna spazio attaccando il cavallo e impara le risposte ai suoi ritiri.', False),
    ('fantasy-accepted-other', 'Accettata · altre difese', 'Sviluppo contro le altre risposte dopo dxe4 e fxe4.', False),
    ('fantasy-e6', 'Contro 3…e6', 'Sviluppa Nc3 e riconosci quando chiudere il centro o cambiare i pedoni.', False),
    ('fantasy-qb6', 'Contro 3…Qb6', 'Proteggi il centro e rispondi alla pressione sulla diagonale e sul pedone b2.', False),
    ('fantasy-g6', 'Contro 3…g6', 'Sviluppo e attacco contro il fianchetto del Nero.', False),
    ('fantasy-counter', 'Contro 3…e5', 'Il controgambetto: difendi il re mentre il Nero cerca attività sul centro.', False),
    ('fantasy-early-nf6', 'Contro 3…Nf6', 'Spazio con e5 prima che il Nero cambi il pedone d5.', False),
    ('fantasy-other', 'Altre risposte del Nero', 'Le deviazioni meno comuni presenti nel repertorio.', False),
    ('fantasy-outside', 'Altre linee salvate', 'Contenuti esterni al percorso Fantasy, conservati separatamente.', True),
    ('invalid', 'Linee da verificare', 'Queste sequenze richiedono un controllo prima dell’allenamento.', True),
)
CARO_GROUPS = (
    ('caro-base', 'Posizione di partenza', 'La struttura iniziale con …c6 e …d5.', False),
    ('caro-advance', 'Avanzata · 3…c5', 'Il tuo percorso principale: pressione sul centro contro c3, dxc5 e Nf3.', False),
    ('caro-knights', 'Contro Nc3 e Nd2 · …Nf6', 'Le continuazioni con …dxe4 e …Nf6, comprese le risposte secondarie.', False),
    ('caro-exchange', 'Variante di Cambio', 'Sviluppo contro Bd3, Nf3 e Nc3 dopo exd5 cxd5.', False),
    ('caro-panov', 'Attacco Panov · c4', 'Le diramazioni del centro aperto con c4 e …Nf6.', False),
    ('caro-two-knights', 'Variante dei Due Cavalli', 'Le risposte già presenti contro Nc3 e Nf3 senza d4.', False),
    ('caro-fantasy', 'Variante Fantasy · f3', 'Il percorso con …dxe4 e …e5 e le alternative già presenti.', False),
    ('caro-bc4', 'Uscita anticipata di alfiere · 2.Bc4', 'Sviluppo e contrattacco centrale con …d5.', False),
    ('caro-other', 'Altre risposte del Bianco', 'Le eventuali deviazioni dai rami principali.', False),
    ('caro-bf5', 'Avanzata · alternativa con 3…Bf5', 'Un percorso separato dall’Avanzata con …c5 che stai già studiando.', True),
    ('caro-outside', 'Linee esterne alla Caro-Kann', 'Sequenze che non iniziano con 1.e4 c6.', True),
    ('invalid', 'Linee da verificare', 'Queste sequenze richiedono un controllo prima dell’allenamento.', True),
)


def move_sequence(pgn):
    board = chess.Board()
    uci, san = [], []
    for token in tokenize_pgn(pgn):
        move = board.parse_san(token)
        uci.append(move.uci())
        san.append(board.san(move))
        board.push(move)
    if not uci:
        raise ValueError('Nessuna mossa nella linea.')
    return tuple(uci), san


def is_italian_root(root):
    if root.difesa:
        return False
    try:
        return move_sequence(root.moves)[0] == ITALIAN_PREFIX
    except (ValueError, TypeError):
        return False


def is_caro_root(root):
    if not root.difesa:
        return False
    try:
        return move_sequence(root.moves)[0] == CARO_PREFIX
    except (ValueError, TypeError):
        return False


def is_study_root(root):
    return is_italian_root(root) or is_caro_root(root) or is_anti_caro_root(root)


def is_anti_caro_root(root):
    if root.difesa:
        return False
    try:
        return move_sequence(root.moves)[0] in (CARO_PREFIX, FANTASY_PREFIX)
    except (ValueError, TypeError):
        return False


def anti_caro_family(sequence):
    if sequence[:min(len(sequence), 5)] != FANTASY_PREFIX[:min(len(sequence), 5)]:
        return 'fantasy-outside'
    if len(sequence) <= 5:
        return 'fantasy-base'
    reply = sequence[5]
    if reply == 'd5e4':
        if len(sequence) <= 7:
            return 'fantasy-base'
        fourth = sequence[7] if len(sequence) > 7 else ''
        if fourth == 'e7e5':
            return 'fantasy-gambit' if sequence[9:10] == ('e5d4',) else 'fantasy-e5'
        if fourth == 'g8f6':
            return 'fantasy-nf6'
        return 'fantasy-accepted-other'
    return {'e7e6': 'fantasy-e6', 'd8b6': 'fantasy-qb6', 'g7g6': 'fantasy-g6',
            'e7e5': 'fantasy-counter', 'g8f6': 'fantasy-early-nf6'}.get(reply, 'fantasy-other')


def caro_family(sequence):
    if sequence[:2] != CARO_PREFIX:
        return 'caro-outside'
    if len(sequence) <= 4 and sequence == CARO_MAIN[:len(sequence)]:
        return 'caro-base'
    if sequence[:4] == CARO_MAIN:
        third = sequence[4] if len(sequence) > 4 else ''
        reply = sequence[5] if len(sequence) > 5 else ''
        if third == 'e4e5':
            return 'caro-bf5' if reply == 'c8f5' else 'caro-advance'
        if third in ('b1c3', 'b1d2'):
            return 'caro-knights'
        if third == 'e4d5':
            # Also recognize delayed c4 after developing Nf3/Nc3.
            return 'caro-panov' if 'c2c4' in sequence[6:11:2] else 'caro-exchange'
        if third == 'f2f3':
            return 'caro-fantasy'
    if sequence[2:3] == ('f1c4',):
        return 'caro-bc4'
    if sequence[2:3] in (('b1c3',), ('g1f3',)):
        if 'd2d4' not in sequence[2:7:2] and all(move in sequence[2:7:2] for move in ('b1c3', 'g1f3')):
            return 'caro-two-knights'
    return 'caro-other'


def family(sequence):
    if sequence[:5] != ITALIAN_PREFIX:
        return 'before-italian'
    third = sequence[5] if len(sequence) > 5 else ''
    fourth = sequence[6] if len(sequence) > 6 else ''
    fifth = sequence[8] if len(sequence) > 8 else ''
    if third == 'f8c5':
        if fourth == 'b2b4':
            return 'evans'
        if fourth == 'd2d3' or (fourth == 'c2c3' and fifth == 'd2d3'):
            return 'pianissimo'
        return 'piano'
    if third == 'g8f6':
        return 'pianissimo' if fourth == 'd2d3' else 'two-knights'
    return 'secondary'


def format_tail(sans, start=0, limit=8):
    output = []
    for index in range(start, min(len(sans), start + limit)):
        if index % 2 == 0:
            output.append(f'{index // 2 + 1}.')
        elif index == start:
            output.append(f'{index // 2 + 1}…')
        output.append(sans[index])
    if len(sans) > start + limit:
        output.append('…')
    return ' '.join(output)


def common_prefix(left, right):
    count = 0
    for a, b in zip(left, right):
        if a != b:
            break
        count += 1
    return count


def _prefix_order(items, sequences):
    """Walk the move trie: a base precedes its continuations; popular trunks first."""
    tree = {'lines': [], 'children': {}, 'size': 0}
    for line in items:
        node = tree
        node['size'] += 1
        for move in sequences[line.pk]:
            node = node['children'].setdefault(move, {'lines': [], 'children': {}, 'size': 0})
            node['size'] += 1
        node['lines'].append(line)

    def walk(node):
        yield from sorted(node['lines'], key=lambda line: (line.numero, line.pk))
        for _, child in sorted(node['children'].items(), key=lambda item: (-item[1]['size'], item[0])):
            yield from walk(child)

    return list(walk(tree))


@dataclass
class StudyPlan:
    lines: list
    groups: list
    aliases: dict
    raw_lines: list
    completed: int
    due: int

    def position(self, line):
        canonical = self.aliases.get(line.pk, line.pk)
        return next(index for index, item in enumerate(self.lines) if item.pk == canonical)

    def decorate_alias(self, line):
        canonical = self.lines[self.position(line)]
        for name in ('study_title', 'study_relation', 'study_preview', 'study_depth', 'study_extra', 'study_group', 'study_index'):
            setattr(line, name, getattr(canonical, name))

    def path_for(self, line):
        canonical = self.lines[self.position(line)]
        if canonical.study_extra:
            return [item for item in self.lines if item.study_group == canonical.study_group]
        return [item for item in self.lines if not item.study_extra]

    def navigation(self, line):
        canonical = self.aliases.get(line.pk, line.pk)
        path = self.path_for(line)
        index = next(i for i, item in enumerate(path) if item.pk == canonical)
        self.decorate_alias(line)
        return path, index


def _italian_label(key, sequence, title):
    label = title.split(' · ')[0]
    if key == 'before-italian':
        second = sequence[3] if len(sequence) > 3 else ''
        label = {'d7d6': 'Philidor', 'f7f6': 'Damiano', 'g8f6': 'Petrov', 'd7d5': 'Gambetto Elefante'}.get(second, 'Deviazione iniziale')
        if sequence[1:2] == ('c7c6',):
            label = 'Caro-Kann'
    elif key == 'secondary':
        third = sequence[5] if len(sequence) > 5 else ''
        label = {'f8e7': 'Difesa Ungherese', 'd7d6': 'Difesa di Parigi', 'h7h6': 'Contro 3…h6',
                 'c6d4': 'Gambetto Blackburne-Shilling', 'f7f6': 'Contro 3…f6'}.get(third, 'Risposta secondaria')
    return label


def _caro_label(key, sequence, title):
    return {
        'caro-base': 'Caro-Kann · posizione iniziale',
        'caro-advance': 'Avanzata con …c5',
        'caro-knights': 'Nc3/Nd2 con …Nf6',
        'caro-exchange': 'Cambio',
        'caro-panov': 'Panov',
        'caro-two-knights': 'Due Cavalli',
        'caro-fantasy': 'Fantasy',
        'caro-bc4': 'Contro 2.Bc4',
        'caro-bf5': 'Avanzata con …Bf5',
    }.get(key, title)


def _build_study_plan(root, lines, group_specs, classify, label_for, base_start, placeholders=()):
    if lines is None:
        lines = list(root.linee.filter(numero__gt=0).order_by('numero', 'pk'))
    raw_lines = list(lines)
    buckets, sequences, sans, aliases, peers = defaultdict(list), {}, {}, {}, defaultdict(list)
    representatives = {}
    for line in sorted(raw_lines, key=lambda item: (item.numero, item.pk)):
        line.root = root
        try:
            sequence, notation = move_sequence(line.pgn)
            key = sequence
            group = classify(sequence)
        except (ValueError, TypeError):
            sequence, notation, key, group = (), [], ('invalid', line.pk), 'invalid'
        canonical = representatives.setdefault(key, line)
        aliases[line.pk] = canonical.pk
        peers[canonical.pk].append(line)
        if canonical is not line:
            continue
        sequences[line.pk], sans[line.pk] = sequence, notation
        buckets[group].append(line)

    groups, ordered, completed, due = [], [], 0, 0
    for key, title, description, extra in group_specs:
        items = _prefix_order(buckets[key], sequences)
        if not items:
            continue
        seen = []
        for index, line in enumerate(items, 1):
            line.study_index = len(ordered) + index
            sequence, notation = sequences[line.pk], sans[line.pk]
            prefixes = [candidate for candidate in seen
                        if len(sequences[candidate.pk]) < len(sequence)
                        and sequence[:len(sequences[candidate.pk])] == sequences[candidate.pk]]
            parent = max(prefixes, key=lambda item: len(sequences[item.pk]), default=None)
            shared = common_prefix(sequence, sequences[seen[-1].pk]) if seen else 0
            if parent:
                start = len(sequences[parent.pk])
                relation = f'Continua la linea {parent.study_index} da {format_tail(notation, start, 1)}'
                depth = min(2, parent.study_depth + 1)
            elif seen and shared:
                start = shared
                relation = f'Diramazione della linea {seen[-1].study_index}: {format_tail(notation, start, 1)}'
                depth = 0
            else:
                start = min(base_start(key), max(0, len(notation) - 1))
                relation, depth = 'Linea base', 0
            generated = (not line.titolo or line.titolo.lstrip().startswith(('1.', '1 '))
                         or line.titolo.strip().casefold() in placeholders)
            label = label_for(key, sequence, title)
            line.study_title = f'{label} · {format_tail(notation, start, 2)}' if generated and notation else (line.titolo or label)
            line.study_relation = relation
            line.study_preview = format_tail(notation, start)
            line.study_depth = depth
            line.study_extra, line.study_group = extra, key
            variants = peers[line.pk]
            line.study_completamenti = sum(item.completamenti for item in variants)
            completed += int(any(item.completamenti > 0 for item in variants))
            reviewed = max(variants, key=lambda item: (
                item.last_reviewed.timestamp() if item.last_reviewed else 0,
                item.review_attempts, item.completamenti, item.pk,
            ))
            due += int(is_due(reviewed))
            seen.append(line)
        groups.append({'id': key, 'title': title, 'description': description, 'extra': extra, 'lines': items})
        ordered.extend(items)
    return StudyPlan(ordered, groups, aliases, raw_lines, completed, due)


def italian_study_plan(root, lines=None):
    if not is_italian_root(root):
        return None
    return _build_study_plan(root, lines, GROUPS, family, _italian_label,
                             lambda key: 2 if key == 'before-italian' else 5)


def caro_study_plan(root, lines=None):
    if not is_caro_root(root):
        return None
    return _build_study_plan(root, lines, CARO_GROUPS, caro_family, _caro_label,
                             lambda key: 2 if key in ('caro-base', 'caro-bc4', 'caro-two-knights', 'caro-outside') else 4,
                             placeholders=('prova', 'dd', 'advance variation', 'exchange variation'))


def opening_study_plan(root, lines=None):
    if is_italian_root(root):
        return italian_study_plan(root, lines)
    if is_anti_caro_root(root):
        labels = {key: title for key, title, _, _ in ANTI_CARO_GROUPS}
        return _build_study_plan(root, lines, ANTI_CARO_GROUPS, anti_caro_family,
                                 lambda key, sequence, title: labels.get(key, title),
                                 lambda key: 2 if key == 'fantasy-base' else 5,
                                 placeholders=('provino', 'prova'))
    return caro_study_plan(root, lines)


def linked_italian_roots(root):
    from django.db.models import Count
    from django.urls import reverse
    from .models import OpeningRoot
    if not is_italian_root(root):
        return []
    return [{'name': item.nome, 'url': reverse('opening_detail', args=[item.pk]), 'count': item.total}
            for item in OpeningRoot.objects.filter(nome__in=('Fried Liver Attack', 'Rousseau Gambit'))
            .exclude(pk=root.pk).annotate(total=Count('linee')).order_by('nome')]
