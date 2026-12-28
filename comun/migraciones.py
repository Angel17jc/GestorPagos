def asignar_dueno(app, modelo):
    """Da un dueño a lo creado antes de que existiera la separación por cuentas."""

    def ejecutar(apps, schema_editor):
        sin_dueno = apps.get_model(app, modelo).objects.filter(dueno__isnull=True)
        if not sin_dueno.exists():
            return
        usuarios = apps.get_model("cuentas", "Usuario").objects
        candidatos = list(usuarios.all()[:2])
        if len(candidatos) != 1:
            candidatos = list(usuarios.filter(is_superuser=True)[:2])
        if len(candidatos) != 1:
            # Adivinar podría entregar los datos de una persona a otra.
            raise RuntimeError(
                "Hay datos sin dueño y no se sabe a quién asignarlos: deja una sola cuenta de "
                "administración (is_superuser) y vuelve a ejecutar migrate."
            )
        sin_dueno.update(dueno=candidatos[0])

    return ejecutar
