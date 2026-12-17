import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('properties', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # TiDB cannot add a column and a UNIQUE key in one ALTER TABLE,
        # so first add a plain nullable ForeignKey...
        migrations.AddField(
            model_name='owner',
            name='user',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='owner_profile', to=settings.AUTH_USER_MODEL,
                verbose_name='Cuenta de acceso'),
        ),
        # ...then turn it into a OneToOne (adds the unique key in a separate statement).
        migrations.AlterField(
            model_name='owner',
            name='user',
            field=models.OneToOneField(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='owner_profile', to=settings.AUTH_USER_MODEL,
                verbose_name='Cuenta de acceso'),
        ),
    ]