from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('repertoire', '0028_delete_playerprofile')]

    operations = [
        migrations.DeleteModel(name='PersonalExerciseAttempt'),
        migrations.DeleteModel(name='PersonalExercise'),
    ]
