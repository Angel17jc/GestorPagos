from datetime import date
from decimal import Decimal as D
from itertools import permutations

from pagos.saldos import Deuda, calcular_saldos

ENERO, FEBRERO, MARZO = date(2027, 1, 15), date(2027, 2, 15), date(2027, 3, 15)
CUOTAS = [Deuda("ene", D(50), ENERO), Deuda("feb", D(50), FEBRERO), Deuda("mar", D(50), MARZO)]
INICIAL = Deuda("inicial", D(100), None)


def pendientes(deudas, *pagos):
    return calcular_saldos(deudas, [(fecha, D(monto)) for fecha, monto in pagos]).pendientes


def test_un_pago_parcial_cubre_primero_lo_mas_antiguo():
    for deudas in permutations(CUOTAS):  # el orden de entrada no importa
        assert pendientes(deudas, (MARZO, 70)) == {"ene": 0, "feb": 30, "mar": 50}


def test_varios_pagos_parciales_completan_una_cuota():
    assert pendientes(CUOTAS, (ENERO, 20), (ENERO, 30)) == {"ene": 0, "feb": 50, "mar": 50}


def test_lo_facturado_va_antes_que_la_deuda_inicial_y_esta_antes_que_lo_futuro():
    deudas = [*CUOTAS, INICIAL]
    assert pendientes(deudas, (ENERO, 80)) == {"ene": 0, "feb": 50, "mar": 50, "inicial": 70}
    assert pendientes(deudas, (ENERO, 160)) == {"ene": 0, "feb": 40, "mar": 50, "inicial": 0}


def test_lo_pagado_de_mas_queda_a_favor():
    saldos = calcular_saldos(CUOTAS, [(MARZO, D(170))])
    assert (saldos.total, saldos.a_favor) == (0, 20)


def test_sin_deudas_todo_queda_a_favor():
    assert calcular_saldos([], [(ENERO, D(10))]).a_favor == 10


def test_nunca_se_crea_ni_se_pierde_dinero():
    deudas = [*CUOTAS, INICIAL]
    for monto in range(0, 40000, 777):
        pago = D(monto) / 100
        saldos = calcular_saldos(deudas, [(ENERO, pago), (MARZO, pago)])
        assert D(250) - saldos.total + saldos.a_favor == pago * 2
