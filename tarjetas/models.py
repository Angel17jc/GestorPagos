import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

DIA_DEL_MES = [MinValueValidator(1), MaxValueValidator(31)]


def validar_sin_numero_de_tarjeta(texto):
    """Rechaza 12 dígitos o más, aunque vayan separados por espacios, puntos o guiones."""
    if re.search(r"(?:\d[\s.\-]*){12,}", texto):
        raise ValidationError("No escribas el número de la tarjeta. Usa un nombre.")


class TarjetaQuerySet(models.QuerySet):
    def activas(self):
        return self.filter(archivada_en__isnull=True)

    def archivadas(self):
        return self.filter(archivada_en__isnull=False)


class Tarjeta(models.Model):
    """Tarjeta de crédito. A propósito, no guarda ni su número ni sus códigos."""

    alias = models.CharField(
        max_length=60,
        validators=[validar_sin_numero_de_tarjeta],
        help_text="Un nombre para reconocerla. No escribas su número.",
    )
    banco = models.CharField(max_length=60, validators=[validar_sin_numero_de_tarjeta])
    cupo = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    saldo_inicial = models.DecimalField(
        "deuda actual",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Lo que ya debes y no vas a registrar como compras.",
    )
    dia_corte = models.PositiveSmallIntegerField("día de corte", validators=DIA_DEL_MES)
    dia_pago = models.PositiveSmallIntegerField("día máximo de pago", validators=DIA_DEL_MES)
    avanza_al_facturar = models.BooleanField(
        "la cuota avanza sola",
        default=False,
        help_text="Actívalo si el banco pasa de la cuota 3/12 a la 4/12 aunque no hayas pagado.",
    )
    creada_en = models.DateTimeField(auto_now_add=True)
    archivada_en = models.DateTimeField(null=True, blank=True, editable=False)

    objects = TarjetaQuerySet.as_manager()

    class Meta:
        ordering = [Lower("alias")]
        constraints = [
            models.UniqueConstraint(
                Lower("alias"),
                name="tarjeta_alias_unico",
                violation_error_message="Ya tienes una tarjeta con ese alias, activa o archivada.",
            ),
            models.CheckConstraint(condition=models.Q(cupo__gt=0), name="tarjeta_cupo_positivo"),
            models.CheckConstraint(
                condition=models.Q(saldo_inicial__gte=0), name="tarjeta_saldo_no_negativo"
            ),
            models.CheckConstraint(
                condition=models.Q(dia_corte__range=(1, 31), dia_pago__range=(1, 31)),
                name="tarjeta_dias_validos",
            ),
        ]

    def __str__(self):
        return self.alias

    @property
    def ocupado(self):
        # Las compras y los pagos se sumarán aquí (issues #5 y #6).
        return self.saldo_inicial

    @property
    def disponible(self):
        """Puede ser negativo: algunos bancos permiten pasarse del cupo."""
        return self.cupo - self.ocupado

    @property
    def excedido(self):
        return max(-self.disponible, Decimal("0"))

    @property
    def porcentaje_ocupado(self):
        return int(self.ocupado * 100 / self.cupo)

    @property
    def archivada(self):
        return self.archivada_en is not None

    def archivar(self):
        if not self.archivada:
            self.archivada_en = timezone.now()
            self.save(update_fields=["archivada_en"])

    def restaurar(self):
        self.archivada_en = None
        self.save(update_fields=["archivada_en"])
