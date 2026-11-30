from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('repertoire', '0017_puzzle_puzzleattempt'),
    ]

    operations = [
        migrations.AlterField(
            model_name='openinglinemistake',
            name='fen',
            field=models.CharField(max_length=255),
        ),
        migrations.AlterField(
            model_name='finalelinemistake',
            name='fen',
            field=models.CharField(max_length=255),
        ),
    ]
