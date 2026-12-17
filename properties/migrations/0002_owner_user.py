import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('properties', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # 1. Solo crea la columna (sin índice ni FK en el mismo ALTER TABLE)
        migrations.AddField(
            model_name='owner',
            name='user',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='owner_profile',
                to=settings.AUTH_USER_MODEL,
                verbose_name='Cuenta de acceso',
                db_index=False,
                db_constraint=False,
            ),
        ),
        # 2. Ahora que la columna ya existe, la convierte en OneToOneField
        migrations.AlterField(
            model_name='owner',
            name='user',
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='owner_profile',
                to=settings.AUTH_USER_MODEL,
                verbose_name='Cuenta de acceso',
            ),
        ),
    ]