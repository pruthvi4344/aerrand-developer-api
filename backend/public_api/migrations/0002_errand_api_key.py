from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('public_api', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='errand',
            name='api_key_name',
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.AddField(
            model_name='errand',
            name='api_key_prefix',
            field=models.CharField(blank=True, max_length=24),
        ),
    ]
