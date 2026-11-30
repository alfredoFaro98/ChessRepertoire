from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('repertoire', '0018_indexable_mistake_fen')]
    operations = [migrations.AddField(
        model_name='puzzleattempt', name='submission_key',
        field=models.CharField(max_length=32, unique=True, null=True, blank=True),
    )]
