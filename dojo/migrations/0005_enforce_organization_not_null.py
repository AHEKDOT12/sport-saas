import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dojo', '0004_backfill_default_organization'),
    ]

    operations = [
        migrations.AlterField(
            model_name='achievement',
            name='organization',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='achievements', to='organizations.organization', verbose_name='Организация'),
        ),
        migrations.AlterField(
            model_name='group',
            name='organization',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='groups', to='organizations.organization', verbose_name='Организация'),
        ),
        migrations.AlterField(
            model_name='pointevent',
            name='organization',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='point_events', to='organizations.organization', verbose_name='Организация'),
        ),
        migrations.AlterField(
            model_name='profile',
            name='organization',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='profiles', to='organizations.organization', verbose_name='Организация'),
        ),
        migrations.AlterField(
            model_name='student',
            name='organization',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='students', to='organizations.organization', verbose_name='Организация'),
        ),
        migrations.AlterField(
            model_name='studentachievement',
            name='organization',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='student_achievements', to='organizations.organization', verbose_name='Организация'),
        ),
    ]
