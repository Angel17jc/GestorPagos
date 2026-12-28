from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from tarjetas.models import Tarjeta, validar_sin_numero_de_tarjeta

DATOS = {
    "alias": "Viajes",
    "banco": "Banco Ejemplo",
    "cupo": "1500.00",
    "saldo_inicial": "300.50",
    "dia_corte": "15",
    "dia_pago": "5",
}


@pytest.fixture
def tarjeta(ana):
    return Tarjeta.objects.create(
        dueno=ana, **DATOS | {"cupo": Decimal("1500"), "saldo_inicial": Decimal(0)}
    )


def test_crear_tarjeta(sesion):
    respuesta = sesion.post(reverse("tarjetas:crear"), DATOS | {"avanza_al_facturar": "on"})
    assert respuesta.status_code == 302
    tarjeta = Tarjeta.objects.get()
    assert (tarjeta.cupo, tarjeta.disponible) == (Decimal("1500.00"), Decimal("1199.50"))
    assert tarjeta.avanza_al_facturar


def test_la_cuota_no_avanza_sola_por_defecto(sesion):
    sesion.post(reverse("tarjetas:crear"), DATOS)
    assert not Tarjeta.objects.get().avanza_al_facturar


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("cupo", "0"),
        ("cupo", "-10"),
        ("cupo", "10.555"),
        ("saldo_inicial", "-1"),
        ("dia_corte", "0"),
        ("dia_corte", "32"),
        ("dia_pago", "32"),
        ("alias", ""),
        ("alias", "4111 1111 1111 1111"),
        ("banco", "4111-1111-1111-1111"),
    ],
)
def test_rechaza_datos_invalidos(sesion, campo, valor):
    respuesta = sesion.post(reverse("tarjetas:crear"), DATOS | {campo: valor})
    assert respuesta.status_code == 200
    assert campo in respuesta.context["form"].errors
    assert not Tarjeta.objects.exists()


def test_alias_repetido_sin_distinguir_mayusculas(sesion, tarjeta):
    respuesta = sesion.post(reverse("tarjetas:crear"), DATOS | {"alias": "VIAJES"})
    assert "Ya tienes una tarjeta con ese alias" in respuesta.content.decode()
    assert Tarjeta.objects.count() == 1


@pytest.mark.parametrize("texto", ["Visa 2026", "Mastercard 1234", "Banco 24 horas"])
def test_admite_numeros_cortos(texto):
    validar_sin_numero_de_tarjeta(texto)


@pytest.mark.parametrize("texto", ["4111111111111111", "Visa 4111.1111.1111.1111"])
def test_detecta_numeros_de_tarjeta(texto):
    with pytest.raises(ValidationError):
        validar_sin_numero_de_tarjeta(texto)


@pytest.mark.parametrize(
    "cambio", [{"cupo": 0}, {"saldo_inicial": -1}, {"dia_corte": 32}, {"dia_pago": 0}]
)
def test_la_base_de_datos_tambien_valida(tarjeta, cambio):
    with pytest.raises(IntegrityError), transaction.atomic():
        Tarjeta.objects.filter(pk=tarjeta.pk).update(**cambio)


def test_editar_conserva_los_decimales(sesion, tarjeta):
    url = reverse("tarjetas:editar", args=[tarjeta.pk])
    assert 'value="1500.00"' in sesion.get(url).content.decode()
    sesion.post(url, DATOS | {"cupo": "2000.75"})
    tarjeta.refresh_from_db()
    assert tarjeta.cupo == Decimal("2000.75")


def test_archivar_y_restaurar(sesion, tarjeta):
    sesion.post(reverse("tarjetas:archivar", args=[tarjeta.pk]))
    assert not Tarjeta.objects.activas().exists()
    assert "Archivadas (1)" in sesion.get(reverse("tarjetas:lista")).content.decode()
    sesion.post(reverse("tarjetas:restaurar", args=[tarjeta.pk]))
    assert Tarjeta.objects.activas().get() == tarjeta


@pytest.mark.parametrize("accion", ["archivar", "restaurar"])
def test_archivar_y_restaurar_exigen_post(sesion, tarjeta, accion):
    assert sesion.get(reverse(f"tarjetas:{accion}", args=[tarjeta.pk])).status_code == 405


def test_cupo_superado(sesion, tarjeta):
    Tarjeta.objects.filter(pk=tarjeta.pk).update(saldo_inicial=Decimal("1600"))
    tarjeta.refresh_from_db()
    assert (tarjeta.disponible, tarjeta.excedido) == (Decimal("-100"), Decimal("100"))
    assert "Cupo superado en $100,00" in sesion.get(reverse("inicio")).content.decode()


def test_inicio_muestra_solo_las_activas(sesion, tarjeta):
    assert "Viajes" in sesion.get(reverse("inicio")).content.decode()
    tarjeta.archivar()
    assert "Aún no hay tarjetas" in sesion.get(reverse("inicio")).content.decode()


@pytest.mark.parametrize("nombre", ["lista", "crear"])
def test_exige_sesion(client, nombre):
    respuesta = client.get(reverse(f"tarjetas:{nombre}"))
    assert respuesta.url.startswith(reverse("account_login"))
