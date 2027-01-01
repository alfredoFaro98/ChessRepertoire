"""Login e progressi personali.

Le colonne dei progressi nel catalogo restano nel database con il loro nome e non vengono toccate: cambia solo il nome
nel codice (old_*). Il loro contenuto si copia nelle tabelle nuove senza proprietario; lo prende il primo account.
"""
import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q

REVIEW = ('completamenti', 'last_reviewed', 'due_at', 'review_attempts', 'mistakes', 'accuracy')
PUZZLE = ('favorite', 'attempt_count', 'success_count', 'fail_count', 'last_attempt_at', 'review_streak', 'due_at')
OWNED = ('finalelinemistake', 'openinglinemistake', 'mateexamplecompletion', 'playedgame', 'puzzleattempt',
         'tacticsession', 'tacticspreference', 'thinkingtip', 'trainingeventreceipt')
MISTAKE = ['line', 'fen', 'wrong_move', 'expected_move', 'move_index', 'side_to_train']


def old(name, default=None, index=False, kind=models.PositiveIntegerField):
    options = {'db_column': name, 'editable': False}
    options.update({'blank': True, 'null': True} if default is None else {'default': default})
    if index:
        options['db_index'] = True
    return (models.DateTimeField if default is None else kind)(**options)


def renamed(model, name, **options):
    return [migrations.RenameField(model, name, 'old_' + name), migrations.AlterField(model, 'old_' + name, old(name, **options))]


def review_columns(model):
    return [operation for name, options in (
        ('completamenti', {'default': 0}), ('last_reviewed', {}), ('due_at', {}), ('review_attempts', {'default': 0}),
        ('mistakes', {'default': 0}), ('accuracy', {'default': 0, 'kind': models.FloatField}),
    ) for operation in renamed(model, name, **options)]


def owner():
    return models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='repertoire.account')


def key():
    return ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID'))


def item(model):
    return ('item', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='personal', to=model))


def review_fields():
    return [('completamenti', models.PositiveIntegerField(default=0)), ('last_reviewed', models.DateTimeField(blank=True, null=True)),
            ('due_at', models.DateTimeField(blank=True, null=True)), ('review_attempts', models.PositiveIntegerField(default=0)),
            ('mistakes', models.PositiveIntegerField(default=0)), ('accuracy', models.FloatField(default=0))]


def copy_progress(apps, schema_editor):
    def copy(source, target, names, condition):
        rows, progress = [], apps.get_model('repertoire', target)
        for values in apps.get_model('repertoire', source).objects.filter(condition).values_list('pk', *('old_' + name for name in names)):
            rows.append(progress(item_id=values[0], **dict(zip(names, values[1:]))))
        progress.objects.bulk_create(rows, batch_size=100)
    trained = Q(old_completamenti__gt=0) | Q(old_review_attempts__gt=0) | Q(old_mistakes__gt=0) | Q(old_last_reviewed__isnull=False) | Q(old_due_at__isnull=False)
    copy('OpeningRoot', 'OpeningFavorite', ('preferito',), Q(old_preferito=True))
    copy('OpeningLine', 'OpeningLineProgress', REVIEW, trained)
    copy('FinaleLine', 'FinaleLineProgress', REVIEW, trained)
    copy('Puzzle', 'PuzzleProgress', PUZZLE, Q(old_attempt_count__gt=0) | Q(old_favorite=True) | Q(old_due_at__isnull=False))


class Migration(migrations.Migration):
    dependencies = [('repertoire', '0030_thinking_tips')]

    operations = [
        migrations.CreateModel(
            name='Account',
            fields=[
                key(),
                ('user_name', models.CharField(max_length=60, unique=True)),
                ('display_name', models.CharField(max_length=80)),
                ('password_hash', models.CharField(max_length=200)),
                ('is_admin', models.BooleanField(default=False)),
                ('is_active', models.BooleanField(default=True)),
                ('failed_count', models.PositiveIntegerField(default=0)),
                ('locked_until', models.DateTimeField(blank=True, null=True)),
                ('stamp', models.CharField(max_length=32)),
                ('must_change_password', models.BooleanField(default=False)),
                ('last_login', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'ordering': ['display_name', 'id']},
        ),
        migrations.SeparateDatabaseAndState(database_operations=[], state_operations=[
            migrations.RemoveIndex('puzzle', 'puzzle_attempt_count_idx'),
            migrations.RemoveIndex('puzzle', 'puzzle_last_attempt_idx'),
            *renamed('openingroot', 'preferito', default=False, kind=models.BooleanField),
            *review_columns('openingline'),
            *review_columns('finaleline'),
            *renamed('puzzle', 'favorite', default=False, kind=models.BooleanField),
            *renamed('puzzle', 'attempt_count', default=0),
            *renamed('puzzle', 'success_count', default=0),
            *renamed('puzzle', 'fail_count', default=0),
            *renamed('puzzle', 'last_attempt_at'),
            *renamed('puzzle', 'review_streak', default=0),
            *renamed('puzzle', 'due_at', index=True),
            migrations.AddIndex('puzzle', models.Index(fields=['old_attempt_count'], name='puzzle_attempt_count_idx')),
            migrations.AddIndex('puzzle', models.Index(fields=['old_last_attempt_at'], name='puzzle_last_attempt_idx')),
        ]),
        migrations.CreateModel('OpeningFavorite', [key(), ('owner', owner()), item('repertoire.openingroot'), ('preferito', models.BooleanField(default=False))],
                               {'constraints': [models.UniqueConstraint(fields=('owner', 'item'), name='uniq_opening_favorite')]}),
        migrations.CreateModel('OpeningLineProgress', [key(), ('owner', owner()), item('repertoire.openingline'), *review_fields()],
                               {'constraints': [models.UniqueConstraint(fields=('owner', 'item'), name='uniq_opening_line_progress')]}),
        migrations.CreateModel('FinaleLineProgress', [key(), ('owner', owner()), item('repertoire.finaleline'), *review_fields()],
                               {'constraints': [models.UniqueConstraint(fields=('owner', 'item'), name='uniq_finale_line_progress')]}),
        migrations.CreateModel('PuzzleProgress', [
            key(), ('owner', owner()), item('repertoire.puzzle'),
            ('favorite', models.BooleanField(default=False)), ('attempt_count', models.PositiveIntegerField(default=0)),
            ('success_count', models.PositiveIntegerField(default=0)), ('fail_count', models.PositiveIntegerField(default=0)),
            ('last_attempt_at', models.DateTimeField(blank=True, null=True)), ('review_streak', models.PositiveIntegerField(default=0)),
            ('due_at', models.DateTimeField(blank=True, null=True)),
        ], {'constraints': [models.UniqueConstraint(fields=('owner', 'item'), name='uniq_puzzle_progress')],
            'indexes': [models.Index(fields=['owner', 'due_at'], name='puzzle_progress_due_idx')]}),
        *[migrations.AddField(model, 'owner', owner()) for model in OWNED],
        migrations.RemoveConstraint('openinglinemistake', 'uniq_opening_line_mistake'),
        migrations.AddConstraint('openinglinemistake', models.UniqueConstraint(fields=['owner', *MISTAKE], name='uniq_opening_line_mistake')),
        migrations.RemoveConstraint('finalelinemistake', 'uniq_finale_line_mistake'),
        migrations.AddConstraint('finalelinemistake', models.UniqueConstraint(fields=['owner', *MISTAKE], name='uniq_finale_line_mistake')),
        migrations.RemoveConstraint('mateexamplecompletion', 'uniq_mate_example_completion'),
        migrations.AddConstraint('mateexamplecompletion', models.UniqueConstraint(fields=['owner', 'lesson_key', 'example_hash'], name='uniq_mate_example_completion')),
        migrations.AlterField('playedgame', 'fingerprint', models.CharField(max_length=64)),
        migrations.AddConstraint('playedgame', models.UniqueConstraint(fields=['owner', 'fingerprint'], name='uniq_played_game')),
        migrations.RunPython(copy_progress, migrations.RunPython.noop),
    ]
