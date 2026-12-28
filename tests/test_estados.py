from datetime import date
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse

from compras.models import Compra
from tarjetas.models import EstadoDeCuenta, Tarjeta

ENERO = date(2027, 1, 1)


@pytest.fixture
def tarjeta(ana, hoy):
    return Tarjeta.objects.create(
        dueno=ana, alias="Viajes", banco="Banco Ejemplo", cupo=1500, dia_corte=15, dia_pago=5
    )


def registrar(tarjeta, corte, pago, periodo=ENERO, **montos):
    return tarjeta.estados.create(periodo=periodo, fecha_corte=corte, fecha_pago=pago, **montos)


def url_enero(tarjeta):
    return reverse("tarjetas:editar_estado", args=[tarjeta.pk, 2027, 1])


@pytest.mark.parametrize(
    ("compra", "corte"),
    [
        (date(2027, 1, 14), date(2027, 1, 15)),
        (date(2027, 1, 15), date(2027, 2, 15)),  # el mismo día del corte
        (date(2027, 1, 16), date(2027, 2, 15)),
        (date(2026, 12, 31), date(2027, 1, 15)),
    ],
)
def test_en_que_corte_entra_una_compra(tarjeta, compra, corte):
    assert tarjeta.ciclo_de(compra).corte == corte


def test_un_corte_adelantado_mueve_las_compras_al_siguiente(tarjeta):
    registrar(tarjeta, date(2027, 1, 13), date(2027, 2, 3))
    assert tarjeta.ciclo_de(date(2027, 1, 12)).corte == date(2027, 1, 13)
    assert tarjeta.ciclo_de(date(2027, 1, 13)).corte == date(2027, 2, 15)


def test_un_corte_que_se_retrasa_al_mes_siguiente(tarjeta):
    Tarjeta.objects.filter(pk=tarjeta.pk).update(dia_corte=31, dia_pago=20)
    tarjeta.refresh_from_db()
    registrar(tarjeta, date(2027, 2, 2), date(2027, 2, 20))
    assert tarjeta.ciclo_de(date(2027, 2, 1)).periodo == ENERO
    assert tarjeta.ciclo_de(date(2027, 2, 2)).corte == date(2027, 2, 28)


@pytest.mark.parametrize(
    ("fecha", "pago"),
    [
        (date(2027, 1, 5), date(2027, 1, 5)),  # vence hoy
        (date(2027, 1, 6), date(2027, 2, 5)),
        (date(2027, 1, 20), date(2027, 2, 5)),
    ],
)
def test_proximo_pago(tarjeta, hoy, fecha, pago):
    hoy(fecha)
    assert tarjeta.ciclo_por_pagar.pago == pago


def test_guardar_minimo_y_total(sesion, tarjeta):
    assert 'value="2027-01-15"' in sesion.get(url_enero(tarjeta)).content.decode()
    datos = {
        "fecha_corte": "2027-01-15",
        "fecha_pago": "2027-02-05",
        "minimo": "35.20",
        "total": "410.75",
    }
    assert sesion.post(url_enero(tarjeta), datos).status_code == 302
    sesion.post(url_enero(tarjeta), datos | {"total": "420.75"})
    assert tarjeta.estados.get().total == Decimal("420.75")
    assert "$420,75" in sesion.get(reverse("inicio")).content.decode()


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("fecha_corte", "2027-01-26"),
        ("fecha_corte", "2026-01-15"),
        ("fecha_corte", ""),
        ("fecha_pago", "2027-01-15"),
        ("fecha_pago", "2028-02-05"),
        ("minimo", "500"),
        ("total", "-1"),
    ],
)
def test_rechaza_estados_invalidos(sesion, tarjeta, campo, valor):
    datos = {
        "fecha_corte": "2027-01-15",
        "fecha_pago": "2027-02-05",
        "minimo": "35",
        "total": "400",
    }
    respuesta = sesion.post(url_enero(tarjeta), datos | {campo: valor})
    assert campo in respuesta.context["form"].errors
    assert not EstadoDeCuenta.objects.exists()


def test_cambiar_el_dia_de_corte_no_altera_lo_registrado(sesion, tarjeta):
    registrar(tarjeta, date(2027, 1, 15), date(2027, 2, 5))
    Tarjeta.objects.filter(pk=tarjeta.pk).update(dia_corte=28)
    datos = {"fecha_corte": "2027-01-15", "fecha_pago": "2027-02-05", "total": "90"}
    assert sesion.post(url_enero(tarjeta), datos).status_code == 302
    tarjeta.refresh_from_db()
    assert tarjeta.ciclo(ENERO).corte == date(2027, 1, 15)
    assert tarjeta.ciclo(date(2027, 2, 1)).corte == date(2027, 2, 28)


def test_la_lista_muestra_el_abierto_y_los_anteriores(sesion, tarjeta):
    filas = sesion.get(reverse("tarjetas:estados", args=[tarjeta.pk])).context["filas"]
    assert [f["ciclo"].corte.month for f in filas] == [2, 1, 12, 11, 10, 9, 8, 7]
    assert [f["etiqueta"] for f in filas] == ["próximo", "abierto"] + [""] * 6


@pytest.mark.parametrize(("anio", "mes"), [(2027, 0), (2027, 13), (0, 1), (99999, 1)])
def test_periodos_imposibles(sesion, tarjeta, anio, mes):
    url = f"/tarjetas/{tarjeta.pk}/estados/{anio}/{mes}/"
    assert sesion.get(url).status_code == 404


@pytest.mark.parametrize(
    "cambio",
    [
        {"periodo": date(2027, 1, 2)},
        {"fecha_pago": date(2027, 1, 15)},
        {"minimo": -1},
        {"total": -1},
    ],
)
def test_la_base_de_datos_tambien_valida(tarjeta, cambio):
    estado = registrar(tarjeta, date(2027, 1, 15), date(2027, 2, 5))
    with pytest.raises(IntegrityError), transaction.atomic():
        EstadoDeCuenta.objects.filter(pk=estado.pk).update(**cambio)


def test_inicio_no_consulta_de_mas(sesion, ana, tarjeta, django_assert_max_num_queries):
    for n in range(5):
        Tarjeta.objects.create(
            dueno=ana, alias=f"T{n}", banco="B", cupo=100, dia_corte=1, dia_pago=20
        )
    for otra in Tarjeta.objects.all():
        Compra(
            tarjeta=otra, descripcion="Algo", fecha=date(2026, 12, 1), monto=60, num_cuotas=3
        ).guardar_con_cuotas()
    with django_assert_max_num_queries(13):
        sesion.get(reverse("inicio"))
