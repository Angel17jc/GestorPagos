from decimal import Decimal

from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.functional import cached_property

from comun.archivable import Archivable, ArchivableQuerySet
from comun.dueno import ConDueno, ConDuenoQuerySet
from pagos.saldos import Deuda, calcular_saldos

from .mensajes import calcular_cobro
from .telefonos import legible


class PersonaQuerySet(ConDuenoQuerySet, ArchivableQuerySet):
    def con_detalle(self):
        """Trae todo lo que hace falta para calcular lo que debe sin más consultas."""
        return self.prefetch_related("cobros", "compras__cuotas", "compras__tarjeta__estados")


class Persona(ConDueno, Archivable):
    """Familiar a quien se le presta una tarjeta."""

    nombre = models.CharField(max_length=80)
    whatsapp = models.CharField(
        "WhatsApp",
        max_length=16,
        blank=True,
        help_text="Opcional, pero hace falta para cobrarle por WhatsApp. Ejemplo: 099 000 0000.",
    )
    creada_en = models.DateTimeField(auto_now_add=True)
    recordada_en = models.DateTimeField(null=True, blank=True, editable=False)

    objects = PersonaQuerySet.as_manager()

    class Meta:
        ordering = [Lower("nombre")]
        constraints = [
            models.UniqueConstraint(
                "dueno",
                Lower("nombre"),
                name="persona_nombre_unico_por_dueno",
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

    @cached_property
    def saldos(self):
        """Lo que falta que devuelva de cada cuota."""
        deudas = [
            Deuda(cuota.pk, cuota.monto_sin_reembolsar_al_inicio, cuota.ciclo.corte)
            for compra in self.compras.all()
            for cuota in compra.cuotas.all()
        ]
        return calcular_saldos(
            deudas, [(c.fecha, c.aplicable) for c in self.cobros.all() if not c.anulado]
        )

    @property
    def facturado_pendiente(self):
        """Lo que ya debería haber devuelto, porque el banco ya lo cobró."""
        return sum(
            (
                cuota.pendiente_persona
                for compra in self.compras.all()
                for cuota in compra.cuotas.all()
                if cuota.facturada
            ),
            Decimal("0"),
        )

    @property
    def atrasado(self):
        """Lo que no devolvió antes de la fecha máxima para pagarle al banco."""
        hoy = timezone.localdate()
        return sum(
            (
                cuota.pendiente_persona
                for compra in self.compras.all()
                for cuota in compra.cuotas.all()
                if cuota.ciclo.pago < hoy
            ),
            Decimal("0"),
        )

    @property
    def cobro(self):
        """Lo que toca cobrarle ahora, o None si no debe nada."""
        cuotas = [cuota for compra in self.compras.all() for cuota in compra.cuotas.all()]
        return calcular_cobro(cuotas, timezone.localdate())
