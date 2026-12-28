class DelUsuario:
    """Limita una vista genérica a lo de quien inició sesión: lo ajeno responde 404."""

    def get_queryset(self):
        return super().get_queryset().de(self.request.user)


class FormularioDelUsuario(DelUsuario):
    """Además, entrega el usuario al formulario."""

    def get_form_kwargs(self):
        return super().get_form_kwargs() | {"usuario": self.request.user}
