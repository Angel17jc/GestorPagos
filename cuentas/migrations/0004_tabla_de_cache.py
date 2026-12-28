from django.core.management import call_command
from django.db import migrations


def crear_tabla(apps, schema_editor):
    """La necesita el límite de intentos. Si ya existe, no hace nada."""
    call_command("createcachetable", database=schema_editor.connection.alias, verbosity=0)


class Migration(migrations.Migration):
    dependencies = [("cuentas", "0003_invitacion")]
    operations = [migrations.RunPython(crear_tabla, migrations.RunPython.noop)]
