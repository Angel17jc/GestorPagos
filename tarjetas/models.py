import re
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.functional import cached_property

from comun.archivable import Archivable, ArchivableQuerySet
from comun.dueno import ConDueno, ConDuenoQuerySet
from pagos.saldos import Deuda, calcular_saldos

from .ciclos import Ciclo, calcular_ciclo, entra_en, sumar_meses

DIA_DEL_MES = [MinValueValidator(1), MaxValueValidator(31)]


def validar_sin_numero_de_tarjeta(texto):
    """Rechaza 12 dígitos o más, aunque vayan separados por espacios, puntos o guiones."""
    if re.search(r"(?:\d[\s.\-]*){12,}", texto):
        raise ValidationError("No escribas el número de la tarjeta. Usa un nombre.")


class TarjetaQuerySet(ConDuenoQuerySet, ArchivableQuerySet):
    def con_detalle(self):
        """Trae todo lo que hace falta para calcular fechas y saldos sin más consultas."""
        return self.prefetch_related("estados", "pagos", "compras__cuotas")


class Tarjeta(ConDueno, Archivable):
    """Tarjeta de crédito. A propósito, no guarda ni su número ni sus códigos."""

    DEUDA_INICIAL = "inicial"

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
        "deuda inicial",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Lo que ya debías y no vas a registrar como compras. Los pagos la descuentan.",
    )
    dia_corte = models.PositiveSmallIntegerField("día de corte", validators=DIA_DEL_MES)
    dia_pago = models.PositiveSmallIntegerField("día máximo de pago", validators=DIA_DEL_MES)
    avanza_al_facturar = models.BooleanField(
        "la cuota avanza sola",
        default=False,
        help_text="Actívalo si el banco pasa de la cuota 3/12 a la 4/12 aunque no hayas pagado.",
    )
    creada_en = models.DateTimeField(auto_now_add=True)

    objects = TarjetaQuerySet.as_manager()

    class Meta:
        ordering = [Lower("alias")]
        constraints = [
            models.UniqueConstraint(
                "dueno",
                Lower("alias"),
                name="tarjeta_alias_unico_por_dueno",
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

    @cached_property
    def saldos(self):
        """Lo que falta pagar al banco de cada cuota y de la deuda inicial."""
        deudas = [Deuda(self.DEUDA_INICIAL, self.saldo_inicial, None)]
        deudas += [
            Deuda(cuota.pk, cuota.monto_sin_pagar_al_inicio, cuota.ciclo.corte)
            for compra in self.compras.all()
            for cuota in compra.cuotas.all()
        ]
        return calcular_saldos(
            deudas, [(p.fecha, p.aplicable) for p in self.pagos.all() if not p.anulado]
        )

    @property
    def facturado_pendiente(self):
        """Cuotas que el banco ya cobró y siguen sin pagarse."""
        return sum(
            (
                cuota.pendiente_banco
                for compra in self.compras.all()
                for cuota in compra.cuotas.all()
                if cuota.facturada
            ),
            Decimal("0"),
        )

    @property
    def ocupado(self):
        return self.saldos.total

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

    def ciclo(self, periodo):
        """Ciclo de un mes: el registrado si existe; si no, el calculado."""
        for estado in self.estados.all():
            if estado.periodo == periodo:
                return Ciclo(periodo, estado.fecha_corte, estado.fecha_pago)
        return calcular_ciclo(periodo, self.dia_corte, self.dia_pago)

    def _primer_ciclo(self, fecha, condicion):
        # Se empieza unos meses antes: un corte corregido puede caer en el mes
        # siguiente al suyo, y su pago hasta 60 días después.
        periodo = sumar_meses(fecha, -3)
        while not condicion(ciclo := self.ciclo(periodo)):
            periodo = sumar_meses(periodo, 1)
        return ciclo

    def ciclo_de(self, fecha):
        """Ciclo en el que entra una compra hecha en `fecha`."""
        return self._primer_ciclo(fecha, lambda ciclo: entra_en(fecha, ciclo.corte))

    @property
    def ciclo_abierto(self):
        return self.ciclo_de(timezone.localdate())

    @property
    def ciclo_por_pagar(self):
        """Ciclo cuya fecha máxima de pago es la más próxima, hoy incluido."""
        hoy = timezone.localdate()
        return self._primer_ciclo(hoy, lambda ciclo: ciclo.pago >= hoy)

    def cuotas_por_periodo(self):
        """Suma de las cuotas registradas que entran en cada corte."""
        totales = defaultdict(Decimal)
        for compra in self.compras.all():
            for cuota in compra.cuotas.all():
                totales[cuota.periodo] += cuota.monto
        return totales

    def _estado(self, periodo):
        return next((e for e in self.estados.all() if e.periodo == periodo), None)

    @property
    def estado_por_pagar(self):
        return self._estado(self.ciclo_por_pagar.periodo)

    def pendiente_de(self, periodo):
        """Lo que falta pagar de las cuotas registradas que entran en ese corte."""
        return sum(
            (
                cuota.pendiente_banco
                for compra in self.compras.all()
                for cuota in compra.cuotas.all()
                if cuota.periodo == periodo
            ),
            Decimal("0"),
        )

    def pendiente_segun_banco(self, periodo):
        """El total que informó el banco menos lo pagado desde ese corte, o None si no se anotó."""
        estado = self._estado(periodo)
        if estado is None or estado.total is None:
            return None
        pagado = sum(
            (p.monto for p in self.pagos.all() if not p.anulado and p.fecha >= estado.fecha_corte),
            Decimal("0"),
        )
        return max(estado.total - pagado, Decimal("0"))

    @property
    def vencido(self):
        """Lo que sigue sin pagarse aunque ya pasó su fecha máxima de pago."""
        hoy = timezone.localdate()
        cuotas = sum(
            (
                cuota.pendiente_banco
                for compra in self.compras.all()
                for cuota in compra.cuotas.all()
                if cuota.ciclo.pago < hoy
            ),
            Decimal("0"),
        )
        # El banco arrastra lo impago al siguiente total: basta con mirar el último vencido.
        anterior = sumar_meses(self.ciclo_por_pagar.periodo, -1)
        return max(cuotas, self.pendiente_segun_banco(anterior) or Decimal("0"))


class EstadoDeCuenta(models.Model):
    """Datos reales de un corte, tal como los informa el banco."""

    # Margen para fines de semana y feriados. Además, atrapa errores al escribir la fecha
    # e impide que los cortes de dos meses se crucen.
    MARGEN_CORTE = timedelta(days=10)
    MAXIMO_PARA_PAGAR = timedelta(days=60)

    tarjeta = models.ForeignKey(Tarjeta, on_delete=models.CASCADE, related_name="estados")
    periodo = models.DateField(editable=False)
    fecha_corte = models.DateField("fecha de corte")
    fecha_pago = models.DateField("fecha máxima de pago")
    minimo = models.DecimalField(
        "pago mínimo",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    total = models.DecimalField(
        "total a pagar",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        verbose_name = "estado de cuenta"
        verbose_name_plural = "estados de cuenta"
        ordering = ["-periodo"]
        constraints = [
            models.UniqueConstraint(fields=["tarjeta", "periodo"], name="estado_unico_por_mes"),
            models.CheckConstraint(
                condition=models.Q(periodo__day=1), name="estado_periodo_es_dia_uno"
            ),
            models.CheckConstraint(
                condition=models.Q(fecha_pago__gt=models.F("fecha_corte")),
                name="estado_pago_despues_del_corte",
                violation_error_message="El pago debe ser posterior al corte.",
            ),
            models.CheckConstraint(
                condition=models.Q(minimo__isnull=True) | models.Q(minimo__gte=0),
                name="estado_minimo_no_negativo",
            ),
            models.CheckConstraint(
                condition=models.Q(total__isnull=True) | models.Q(total__gte=0),
                name="estado_total_no_negativo",
            ),
        ]

    def __str__(self):
        return f"{self.tarjeta} {self.periodo:%m/%Y}"
