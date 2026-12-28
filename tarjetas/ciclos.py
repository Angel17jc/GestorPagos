"""Cálculo de fechas de corte y de pago. Sin base de datos, para probarlo a fondo.

Cada ciclo se identifica por su *periodo*: el día 1 del mes en que toca el corte.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Ciclo:
    periodo: date
    corte: date
    pago: date


def sumar_meses(periodo, meses):
    indice = periodo.year * 12 + periodo.month - 1 + meses
    return date(indice // 12, indice % 12 + 1, 1)


def fecha_en_mes(periodo, dia):
    """El día pedido, o el último del mes si no existe (31 en febrero -> 28 o 29)."""
    return periodo.replace(day=min(dia, monthrange(periodo.year, periodo.month)[1]))


def calcular_ciclo(periodo, dia_corte, dia_pago):
    """El pago es la primera fecha con `dia_pago` posterior al corte."""
    corte = fecha_en_mes(periodo, dia_corte)
    pago = fecha_en_mes(periodo, dia_pago)
    if pago <= corte:
        pago = fecha_en_mes(sumar_meses(periodo, 1), dia_pago)
    return Ciclo(periodo, corte, pago)


def entra_en(fecha_compra, corte):
    """Una compra hecha el mismo día del corte pasa al siguiente estado de cuenta."""
    return fecha_compra < corte
