from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    """Aquí solo se administran cuentas: los datos financieros no se registran a propósito."""

    def has_delete_permission(self, request, obj=None):
        # Una cuenta se desactiva. Además, la página de borrado listaría lo que contiene.
        return False
