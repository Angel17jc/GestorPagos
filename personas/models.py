from django.db import models
from django.db.models.functions import Lower

from comun.archivable import Archivable

from .telefonos import legible


class Persona(Archivable):
    """Familiar a quien se le presta una tarjeta."""

    nombre = models.CharField(max_length=80)
    whatsapp = models.CharField(
        "WhatsApp",
        max_length=16,
        blank=True,
        help_text="Opcional, pero hace falta para cobrarle por WhatsApp. Ejemplo: 099 000 0000.",
    )
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = [Lower("nombre")]
        constraints = [
            models.UniqueConstraint(
                Lower("nombre"),
                name="persona_nombre_unico",
                violation_error_message="Ya tienes a alguien con ese nombre, activo o archivado.",
            ),
            models.CheckConstraint(
                condition=models.Q(whatsapp="") | models.Q(whatsapp__regex=r"^\+[1-9][0-9]{6,14}$"),
                name="persona_whatsapp_internacional",
            ),
        ]

    def __str__(self):
        return self.nombre

    @property
    def whatsapp_legible(self):
        return legible(self.whatsapp) if self.whatsapp else ""
