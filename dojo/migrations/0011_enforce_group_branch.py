import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dojo', '0010_backfill_branches_and_memberships'),
    ]

    operations = [
        migrations.AlterField(
            model_name='group',
            name='branch',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='groups', to='organizations.branch', verbose_name='Филиал'),
        ),
    ]
