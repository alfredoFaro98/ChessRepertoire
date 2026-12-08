from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('repertoire', '0027_tactic_training_sessions')]

    operations = [migrations.DeleteModel(name='PlayerProfile')]
