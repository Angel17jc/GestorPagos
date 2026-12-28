from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import Prefetch
from django.utils import timezone
from django.utils.functional import cached_property

from personas.models import Persona
from tarjetas.ciclos import sumar_meses
from tarjetas.models import Tarjeta

from .reparto import CENTAVO, repartir

MAXIMO_CUOTAS = 60


class CompraQuerySet(models.QuerySet):
    def de(self, usuario):
        return self.filter(tarjeta__dueno=usuario)

    def con_detalle(self):
        """Trae todo lo que hace falta para calcular cuotas y saldos sin más consultas.

        No usa `select_related`: crearía una tarjeta distinta por compra, y cada una
        repetiría el cálculo de sus saldos.
        """
        return self.prefetch_related(
            "cuotas",
            Prefetch("tarjeta", Tarjeta.objects.con_detalle()),
            Prefetch("persona", Persona.objects.con_detalle()),
        )


class Compra(models.Model):
    """Compra con tarjeta, a una o varias cuotas.

    El corte de cada cuota no se guarda: se calcula con la fecha de la compra, y así
    corregir las fechas de una tarjeta corrige también sus compras.
    """

    tarjeta = models.ForeignKey(Tarjeta, on_delete=models.PROTECT, related_name="compras")
    persona = models.ForeignKey(
        Persona,
        verbose_name="quién compró",
        on_delete=models.PROTECT,
        related_name="compras",
        null=True,
        blank=True,
    )
    descripcion = models.CharField("descripción", max_length=100)
    fecha = models.DateField("fecha de compra")
    monto = models.DecimalField(
        "precio", max_digits=10, decimal_places=2, validators=[MinValueValidator(CENTAVO)]
    )
    num_cuotas = models.PositiveSmallIntegerField(
        "número de cuotas",
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(MAXIMO_CUOTAS)],
        help_text="Escribe 1 si no la diferiste.",
    )
    valor_cuota = models.DecimalField(
        "valor de cada cuota",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(CENTAVO)],
        help_text="Solo si tiene intereses. Si lo dejas vacío, se divide el precio.",
    )
    # Punto de partida de una compra que ya estaba en marcha al registrarla.
    cuotas_pagadas = models.PositiveSmallIntegerField("cuotas que ya pagaste al banco", default=0)
    cuotas_reembolsadas = models.PositiveSmallIntegerField(
        "cuotas que ya te pagó tu familiar", default=0
    )
    creada_en = models.DateTimeField(auto_now_add=True)

    objects = CompraQuerySet.as_manager()

    class Meta:
        ordering = ["-fecha", "-pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(monto__gt=0), name="compra_monto_positivo"),
            models.CheckConstraint(
                condition=models.Q(num_cuotas__range=(1, MAXIMO_CUOTAS)),
                name="compra_num_cuotas_valido",
            ),
            models.CheckConstraint(
                condition=models.Q(cuotas_pagadas__lte=models.F("num_cuotas")),
                name="compra_pagadas_hasta_num_cuotas",
                violation_error_message="No puede haber más cuotas pagadas que cuotas.",
            ),
            models.CheckConstraint(
                condition=models.Q(cuotas_reembolsadas__lte=models.F("num_cuotas")),
                name="compra_reembolsadas_hasta_num_cuotas",
                violation_error_message="No puede haber más cuotas reembolsadas que cuotas.",
            ),
            models.CheckConstraint(
                condition=models.Q(cuotas_reembolsadas=0) | models.Q(persona__isnull=False),
                name="compra_reembolso_exige_persona",
                violation_error_message="Una compra tuya no tiene reembolsos.",
            ),
        ]

    def __str__(self):
        return self.descripcion

    @transaction.atomic
    def guardar_con_cuotas(self):
        """Guarda la compra y rehace sus cuotas a partir del precio."""
        if self.persona is not None and self.persona.dueno_id != self.tarjeta.dueno_id:
            raise ValueError("La tarjeta y el familiar pertenecen a cuentas distintas.")
        self.save()
        self.cuotas.all().delete()
        if self.valor_cuota is not None:
            montos = [self.valor_cuota] * self.num_cuotas
        else:
            montos = repartir(self.monto, self.num_cuotas)
        Cuota.objects.bulk_create(
            Cuota(compra=self, numero=n, monto=monto) for n, monto in enumerate(montos, 1)
        )

    @cached_property
    def primer_periodo(self):
        return self.tarjeta.ciclo_de(self.fecha).periodo

    @property
    def total(self):
        """Lo que se termina pagando, con intereses si los hay."""
        return sum((cuota.monto for cuota in self.cuotas.all()), Decimal("0"))

    @property
    def facturadas(self):
        return sum(cuota.facturada for cuota in self.cuotas.all())

    @property
    def pagadas(self):
        return sum(cuota.pagada for cuota in self.cuotas.all())

    @property
    def reembolsadas(self):
        return sum(cuota.reembolsada for cuota in self.cuotas.all())

    @property
    def por_pagar(self):
        """Cuotas que el banco ya cobró y siguen sin pagarse."""
        return sum(cuota.facturada and not cuota.pagada for cuota in self.cuotas.all())

    @property
    def deuda_banco(self):
        return sum((c.pendiente_banco for c in self.cuotas.all()), Decimal("0"))

    @property
    def deuda_persona(self):
        """Lo que falta que devuelva el familiar, incluidas las cuotas futuras."""
        return sum((c.pendiente_persona for c in self.cuotas.all()), Decimal("0"))

    @property
    def terminada(self):
        return not self.deuda_banco and not self.deuda_persona


class Cuota(models.Model):
    compra = models.ForeignKey(Compra, on_delete=models.CASCADE, related_name="cuotas")
    numero = models.PositiveSmallIntegerField()
    monto = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["numero"]
        constraints = [
            models.UniqueConstraint(fields=["compra", "numero"], name="cuota_unica_por_compra"),
            models.CheckConstraint(condition=models.Q(monto__gt=0), name="cuota_monto_positivo"),
        ]

    def __str__(self):
        return f"{self.compra} {self.numero}/{self.compra.num_cuotas}"

    @property
    def periodo(self):
        return sumar_meses(self.compra.primer_periodo, self.numero - 1)

    @property
    def ciclo(self):
        return self.compra.tarjeta.ciclo(self.periodo)

    # Los tres estados son independientes: el banco puede cobrar una cuota que nadie ha pagado.

    @property
    def facturada(self):
        return self.ciclo.corte <= timezone.localdate()

    @property
    def monto_sin_pagar_al_inicio(self):
        return Decimal("0") if self.numero <= self.compra.cuotas_pagadas else self.monto

    @property
    def monto_sin_reembolsar_al_inicio(self):
        return Decimal("0") if self.numero <= self.compra.cuotas_reembolsadas else self.monto

    @property
    def pendiente_banco(self):
        return self.compra.tarjeta.saldos.pendientes[self.pk]

    @property
    def pendiente_persona(self):
        """Cero si la compra es propia: nadie la devuelve."""
        if self.compra.persona_id is None:
            return Decimal("0")
        return self.compra.persona.saldos.pendientes[self.pk]

    @property
    def pagada(self):
        return not self.pendiente_banco

    @property
    def reembolsada(self):
        return self.compra.persona_id is not None and not self.pendiente_persona

    @property
    def pagado_en_parte(self):
        return 0 < self.pendiente_banco < self.monto

    @property
    def reembolsado_en_parte(self):
        return 0 < self.pendiente_persona < self.monto
