from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('repertoire', '0031_accounts')]

    operations = [
        migrations.AddField('account', 'apollo_id', models.UUIDField(blank=True, null=True, unique=True)),
    ]
