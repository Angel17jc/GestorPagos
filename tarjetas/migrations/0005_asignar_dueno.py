from django.db import migrations

from comun.migraciones import asignar_dueno


class Migration(migrations.Migration):
    dependencies = [("tarjetas", "0004_dueno")]
    operations = [migrations.RunPython(asignar_dueno("tarjetas", "tarjeta"), migrations.RunPython.noop)]
