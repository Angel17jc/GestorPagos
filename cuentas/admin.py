from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.usersessions.models import UserSession
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario

# Los agrega allauth. Muestran sesiones, direcciones IP y secretos de otras personas.
admin.site.unregister([Authenticator, EmailAddress, UserSession])


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    """Aquí solo se administran cuentas: los datos financieros no se registran a propósito."""

    def has_delete_permission(self, request, obj=None):
        # Una cuenta se desactiva. Además, la página de borrado listaría lo que contiene.
        return False
