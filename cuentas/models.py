import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Usuario(AbstractUser):
    """Usuario propio desde el inicio: cambiarlo con datos ya creados es muy costoso."""

    mensaje_cobro = models.TextField(
        "mensaje de cobro", blank=True, help_text="Vacío: se usa el mensaje de fábrica."
    )

    class Meta(AbstractUser.Meta):
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"


def _huella(clave):
    return hashlib.sha256(clave.encode()).hexdigest()


class InvitacionQuerySet(models.QuerySet):
    def vigentes(self):
        return self.filter(usada_en__isnull=True, caduca_en__gt=timezone.now())

    def con_clave(self, clave):
        return self.vigentes().filter(huella=_huella(clave))


class Invitacion(models.Model):
    """Permiso de un solo uso para crear una cuenta.

    Solo se guarda la huella de la clave: leer la base de datos no permite usarla.
    """

    DURACION = timedelta(days=7)

    para = models.CharField("para quién", max_length=80)
    huella = models.CharField(max_length=64, unique=True, editable=False)
    creada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+", editable=False
    )
    creada_en = models.DateTimeField(auto_now_add=True)
    caduca_en = models.DateTimeField(editable=False)
    usada_en = models.DateTimeField(null=True, editable=False)

    objects = InvitacionQuerySet.as_manager()

    class Meta:
        ordering = ["-creada_en"]

    def __str__(self):
        return f"Invitación para {self.para}"

    @classmethod
    def crear(cls, para, creada_por):
        """Devuelve la invitación y su clave, que no se podrá volver a consultar."""
        clave = secrets.token_urlsafe(32)
        invitacion = cls.objects.create(
            para=para,
            creada_por=creada_por,
            huella=_huella(clave),
            caduca_en=timezone.now() + cls.DURACION,
        )
        return invitacion, clave
