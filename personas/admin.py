from django.contrib import admin

from .forms import PersonaForm
from .models import Persona


@admin.register(Persona)
class PersonaAdmin(admin.ModelAdmin):
    form = PersonaForm
    list_display = ["nombre", "whatsapp", "archivada_en"]

    def has_delete_permission(self, request, obj=None):
        # Borrar a alguien perdería el rastro de sus deudas: se archiva.
        return False
