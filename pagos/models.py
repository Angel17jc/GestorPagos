from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from personas.models import Persona
from tarjetas.models import Tarjeta


class Movimiento(models.Model):
    """Dinero que se movió. No se edita ni se borra: si hay un error, se anula."""

    fecha = models.DateField()
    monto = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    nota = models.CharField(max_length=100, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    anulado_en = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        abstract = True
        ordering = ["fecha", "pk"]

    @property
    def anulado(self):
        return self.anulado_en is not None

    @property
    def aplicable(self):
        """La parte que reduce deudas registradas."""
        return self.monto

    def anular(self):
        if not self.anulado:
            self.anulado_en = timezone.now()
            self.save(update_fields=["anulado_en"])

    def reactivar(self):
        self.anulado_en = None
        self.save(update_fields=["anulado_en"])


class PagoTarjetaQuerySet(models.QuerySet):
    def de(self, usuario):
        return self.filter(tarjeta__dueno=usuario)


class PagoTarjeta(Movimiento):
    """Lo que se le paga al banco."""

    tarjeta = models.ForeignKey(Tarjeta, on_delete=models.PROTECT, related_name="pagos")
    cargos = models.DecimalField(
        "intereses y comisiones",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text="La parte del pago que no corresponde a tus compras. Si no hay, deja 0.",
    )

    objects = PagoTarjetaQuerySet.as_manager()

    class Meta(Movimiento.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(monto__gt=0), name="pago_monto_positivo"),
            models.CheckConstraint(
                condition=models.Q(cargos__gte=0, cargos__lte=models.F("monto")),
                name="pago_cargos_validos",
                violation_error_message="Los intereses y comisiones no pueden superar el monto.",
            ),
        ]

    def __str__(self):
        return f"Pago a {self.tarjeta}"

    @property
    def aplicable(self):
        return self.monto - self.cargos


class CobroQuerySet(models.QuerySet):
    def de(self, usuario):
        return self.filter(persona__dueno=usuario)


class Cobro(Movimiento):
    """Lo que devuelve un familiar."""

    persona = models.ForeignKey(Persona, on_delete=models.PROTECT, related_name="cobros")

    objects = CobroQuerySet.as_manager()

    class Meta(Movimiento.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(monto__gt=0), name="cobro_monto_positivo"),
        ]

    def __str__(self):
        return f"Cobro a {self.persona}"
