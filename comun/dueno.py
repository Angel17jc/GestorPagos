from django.conf import settings
from django.db import models


class ConDuenoQuerySet(models.QuerySet):
    def de(self, usuario):
        """Solo lo de esa persona. Toda vista debe empezar por aquí."""
        return self.filter(dueno=usuario)


class ConDueno(models.Model):
    """Datos que pertenecen a una cuenta.

    Lo que cuelga de ellos (compras, pagos, estados de cuenta) hereda su dueño en vez de
    guardar otro, para que nunca puedan contradecirse.
    """

    dueno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="dueño",
        on_delete=models.PROTECT,
        related_name="+",
        editable=False,
    )

    class Meta:
        abstract = True
