from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Usuario propio desde el inicio: cambiarlo con datos ya creados es muy costoso."""

    mensaje_cobro = models.TextField(
        "mensaje de cobro", blank=True, help_text="Vacío: se usa el mensaje de fábrica."
    )

    class Meta(AbstractUser.Meta):
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
