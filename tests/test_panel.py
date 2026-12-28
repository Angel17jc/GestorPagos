from datetime import date
from decimal import Decimal as D

import pytest
from django.urls import reverse

from compras.models import Compra
from pagos.models import Cobro, PagoTarjeta
from personas.models import Persona
from tarjetas.models import Tarjeta


@pytest.fixture
def casa(ana, hoy):
    """Hoy es 10 de enero: el corte de diciembre venció el 5 y el de enero está abierto."""
    return Tarjeta.objects.create(
        dueno=ana, alias="Casa", banco="Banco A", cupo=1500, dia_corte=15, dia_pago=5
    )


@pytest.fixture
def rosa(ana):
    return Persona.objects.create(dueno=ana, nombre="Rosa")


def comprar(tarjeta, fecha, monto, cuotas=1, **extra):
    compra = Compra(
        tarjeta=tarjeta, descripcion="Algo", fecha=fecha, monto=monto, num_cuotas=cuotas, **extra
    )
    compra.guardar_con_cuotas()
    return compra


@pytest.fixture
def panel(sesion):
    return lambda: sesion.get(reverse("inicio"))


def test_sin_tarjetas_invita_a_crear_una(panel):
    assert "Aún no hay tarjetas" in panel().content.decode()


def test_fechas_ordenadas(panel, casa, ana):
    Tarjeta.objects.create(
        dueno=ana, alias="Viajes", banco="Banco B", cupo=800, dia_corte=28, dia_pago=12
    )
    eventos = panel().context["vencimientos"]
    assert [(e.fecha, e.tarjeta.alias, e.es_pago) for e in eventos] == [
        (date(2027, 1, 12), "Viajes", True),
        (date(2027, 1, 15), "Casa", False),
        (date(2027, 1, 28), "Viajes", False),
        (date(2027, 2, 5), "Casa", True),
    ]
    assert eventos[0].dias == 2


def test_el_pago_suma_las_cuotas_de_ese_corte(panel, casa):
    comprar(casa, date(2026, 12, 20), 90, 3)
    comprar(casa, date(2026, 12, 21), 10)
    pago = next(e for e in panel().context["vencimientos"] if e.es_pago)
    assert (pago.monto, pago.segun_banco) == (D(40), False)


def test_el_total_del_banco_manda_y_baja_con_los_pagos(panel, casa, hoy):
    hoy(date(2027, 1, 20))
    comprar(casa, date(2026, 12, 20), 90, 3)
    casa.estados.create(
        periodo=date(2027, 1, 1),
        fecha_corte=date(2027, 1, 15),
        fecha_pago=date(2027, 2, 5),
        total=D("42.50"),
    )
    PagoTarjeta.objects.create(tarjeta=casa, fecha=date(2027, 1, 14), monto=5)  # antes del corte
    PagoTarjeta.objects.create(tarjeta=casa, fecha=date(2027, 1, 18), monto=20)
    pago = next(e for e in panel().context["vencimientos"] if e.es_pago)
    assert (pago.monto, pago.segun_banco) == (D("22.50"), True)


def test_pago_vencido_hasta_que_se_paga(panel, casa):
    comprar(casa, date(2026, 12, 1), 50)
    respuesta = panel()
    assert [t.vencido for t in respuesta.context["vencidas"]] == [D(50)]
    assert "Pagos vencidos" in respuesta.content.decode()
    PagoTarjeta.objects.create(tarjeta=casa, fecha=date(2027, 1, 10), monto=50)
    assert not panel().context["vencidas"]


def test_un_pago_no_esta_vencido_el_mismo_dia(panel, casa, hoy):
    comprar(casa, date(2026, 12, 1), 50)
    hoy(date(2027, 1, 5))
    respuesta = panel()
    assert not respuesta.context["vencidas"]
    assert "hoy" in respuesta.content.decode()


def test_vence_un_estado_anotado_aunque_no_haya_compras(panel, casa):
    casa.estados.create(
        periodo=date(2026, 12, 1),
        fecha_corte=date(2026, 12, 15),
        fecha_pago=date(2027, 1, 5),
        total=80,
    )
    assert [t.vencido for t in panel().context["vencidas"]] == [D(80)]


def test_quien_debe_con_los_atrasados_primero(panel, casa, rosa, ana):
    luis = Persona.objects.create(dueno=ana, nombre="Luis")
    Persona.objects.create(dueno=ana, nombre="Marta")
    comprar(casa, date(2026, 12, 1), 120, 12, persona=rosa)  # una cuota vencida
    comprar(casa, date(2026, 12, 20), 500, persona=luis)  # debe más, pero aún no toca
    contexto = panel().context
    assert [(p.nombre, p.saldos.total, p.atrasado) for p in contexto["deudores"]] == [
        ("Rosa", D(120), D(10)),
        ("Luis", D(500), D(0)),
    ]
    assert contexto["total_familiares"] == D(620)
    Cobro.objects.create(persona=rosa, fecha=date(2027, 1, 10), monto=10)
    assert not panel().context["deudores"][1].atrasado


def test_proximos_meses(panel, casa, rosa):
    # Cuota 1 vencida el 5 de enero; las demás vencen de febrero en adelante.
    comprar(casa, date(2026, 12, 1), 120, 12, persona=rosa)
    comprar(casa, date(2026, 12, 20), 40, 2)
    contexto = panel().context
    assert [(m.periodo.month, m.total, m.de_familiares) for m in contexto["meses"]] == [
        (1, 0, 0),
        (2, 30, 10),
        (3, 30, 10),
        (4, 10, 10),
        (5, 10, 10),
        (6, 10, 10),
    ]
    assert [m.ancho for m in contexto["meses"]] == [0, 100, 100, 33, 33, 33]
    assert contexto["despues"] == D(60)


def test_los_totales_cuadran(panel, casa):
    """Vencido + próximos meses + después + deuda inicial = todo lo que se debe."""
    Tarjeta.objects.update(saldo_inicial=100)
    comprar(casa, date(2026, 11, 3), D("100.01"), 24)
    PagoTarjeta.objects.create(tarjeta=casa, fecha=date(2026, 12, 20), monto=3)
    c = panel().context
    partes = sum(t.vencido for t in c["vencidas"]) + sum(m.total for m in c["meses"])
    assert partes + c["despues"] + c["deuda_inicial"] == c["total_banco"] == D("197.01")


def test_una_tarjeta_archivada_cuenta_mientras_se_deba(panel, casa):
    comprar(casa, date(2026, 12, 20), 40)
    casa.archivar()
    contexto = panel().context
    assert contexto["total_banco"] == D(40)
    assert not contexto["tarjetas"]
    assert any(e.es_pago for e in contexto["vencimientos"])
    PagoTarjeta.objects.create(tarjeta=casa, fecha=date(2027, 1, 10), monto=40)
    assert not panel().context["vencimientos"]
