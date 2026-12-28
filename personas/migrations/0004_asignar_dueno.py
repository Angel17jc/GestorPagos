from django.db import migrations

from comun.migraciones import asignar_dueno


class Migration(migrations.Migration):
    dependencies = [("personas", "0003_dueno")]
    operations = [migrations.RunPython(asignar_dueno("personas", "persona"), migrations.RunPython.noop)]
