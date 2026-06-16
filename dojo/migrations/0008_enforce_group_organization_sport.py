import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dojo', '0007_backfill_judo_sport'),
    ]

    operations = [
        migrations.AlterField(
            model_name='group',
            name='organization_sport',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='groups', to='organizations.organizationsport', verbose_name='Спортивное направление'),
        ),
    ]
