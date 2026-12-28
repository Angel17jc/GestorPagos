"""Reparte los pagos entre las deudas. Sin base de datos, para probarlo a fondo.

Los saldos nunca se guardan: se calculan repasando los pagos en orden. Así, anular un
pago o corregir una compra deja siempre las cuentas cuadradas.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Deuda:
    clave: object
    monto: Decimal
    # Fecha en la que el banco la factura. None: deuda sin fecha, anterior a usar la aplicación.
    corte: date | None


@dataclass(frozen=True)
class Saldos:
    pendientes: dict  # clave -> lo que falta pagar
    a_favor: Decimal  # lo pagado de más

    @property
    def total(self):
        return sum(self.pendientes.values(), Decimal("0"))


def _prioridad(deuda, fecha):
    """Primero lo ya facturado, luego la deuda sin fecha y al final lo futuro."""
    if deuda.corte is None:
        return (1, date.min)
    return (0 if deuda.corte <= fecha else 2, deuda.corte)


def calcular_saldos(deudas, pagos):
    """`pagos` son pares (fecha, monto) en orden. Cada uno cubre antes lo más antiguo.

    Lo facturado se decide con la fecha del pago, no con la de hoy: si no, el reparto de
    un pago viejo cambiaría solo con el paso del tiempo.
    """
    pendientes = {deuda.clave: deuda.monto for deuda in deudas}
    a_favor = Decimal("0")
    for fecha, monto in pagos:
        for deuda in sorted(deudas, key=lambda d: _prioridad(d, fecha)):
            usado = min(monto, pendientes[deuda.clave])
            pendientes[deuda.clave] -= usado
            monto -= usado
        a_favor += monto
    return Saldos(pendientes, a_favor)
