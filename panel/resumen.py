"""Reúne tarjetas y familiares en lo que muestra la página de inicio."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from tarjetas.ciclos import sumar_meses
from tarjetas.models import Tarjeta

MESES = 6


@dataclass(frozen=True)
class Vencimiento:
    fecha: date
    tarjeta: Tarjeta
    es_pago: bool
    dias: int
    monto: Decimal = Decimal("0")
    minimo: Decimal | None = None
    segun_banco: bool = False


@dataclass
class Mes:
    periodo: date
    total: Decimal
    de_familiares: Decimal
    ancho: int = 0  # porcentaje respecto al mes más alto


def vencimientos(tarjetas, hoy):
    """Próximo corte y próximo pago de cada tarjeta, por fecha."""
    eventos = []
    for tarjeta in tarjetas:
        corte = tarjeta.ciclo_abierto.corte
        eventos.append(Vencimiento(corte, tarjeta, False, (corte - hoy).days))
        ciclo, estado = tarjeta.ciclo_por_pagar, tarjeta.estado_por_pagar
        segun_banco = tarjeta.pendiente_segun_banco(ciclo.periodo)
        eventos.append(
            Vencimiento(
                fecha=ciclo.pago,
                tarjeta=tarjeta,
                es_pago=True,
                dias=(ciclo.pago - hoy).days,
                monto=tarjeta.pendiente_de(ciclo.periodo) if segun_banco is None else segun_banco,
                minimo=estado.minimo if estado else None,
                segun_banco=segun_banco is not None,
            )
        )
    # El mismo día, primero los pagos: son los que tienen consecuencias.
    return sorted(eventos, key=lambda e: (e.fecha, not e.es_pago, e.tarjeta.alias.lower()))


def proximos_meses(tarjetas, hoy):
    """Cuotas sin pagar según el mes en que vence su pago, y lo que queda para después.

    Lo vencido no entra: se muestra aparte.
    """
    totales, familiares = defaultdict(Decimal), defaultdict(Decimal)
    for tarjeta in tarjetas:
        for compra in tarjeta.compras.all():
            for cuota in compra.cuotas.all():
                if cuota.pendiente_banco and cuota.ciclo.pago >= hoy:
                    mes = cuota.ciclo.pago.replace(day=1)
                    totales[mes] += cuota.pendiente_banco
                    if compra.persona_id is not None:
                        familiares[mes] += cuota.pendiente_banco
    meses = [
        Mes(periodo, totales[periodo], familiares[periodo])
        for periodo in (sumar_meses(hoy, n) for n in range(MESES))
    ]
    maximo = max(mes.total for mes in meses)
    for mes in meses:
        if mes.total:
            mes.ancho = max(1, int(mes.total * 100 / maximo))
    despues = sum(totales.values(), Decimal("0")) - sum(mes.total for mes in meses)
    return meses, despues


def resumir(tarjetas, personas, hoy):
    # Una tarjeta archivada sigue contando mientras se deba algo de ella.
    vivas = [t for t in tarjetas if not t.archivada or t.saldos.total]
    deudores = sorted(
        (p for p in personas if p.saldos.total),
        key=lambda p: (-p.atrasado, -p.saldos.total, p.nombre.lower()),
    )
    meses, despues = proximos_meses(vivas, hoy)
    return {
        "tarjetas": [t for t in tarjetas if not t.archivada],
        "vencidas": [t for t in vivas if t.vencido],
        "vencimientos": vencimientos(vivas, hoy),
        "deudores": deudores,
        "meses": meses,
        "despues": despues,
        "hay_cuotas": bool(despues or any(mes.total for mes in meses)),
        "deuda_inicial": sum(
            (t.saldos.pendientes[Tarjeta.DEUDA_INICIAL] for t in vivas), Decimal("0")
        ),
        "total_banco": sum((t.saldos.total for t in vivas), Decimal("0")),
        "total_familiares": sum((p.saldos.total for p in deudores), Decimal("0")),
    }
