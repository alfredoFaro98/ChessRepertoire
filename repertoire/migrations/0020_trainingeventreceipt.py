from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('repertoire', '0019_puzzleattempt_submission_key')]
    operations = [migrations.CreateModel(
        name='TrainingEventReceipt',
        fields=[
            ('key', models.CharField(max_length=32, primary_key=True, serialize=False)),
            ('scope', models.CharField(max_length=120)),
            ('response', models.JSONField()),
            ('created_at', models.DateTimeField(auto_now_add=True)),
        ],
    )]
