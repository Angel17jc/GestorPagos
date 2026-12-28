from datetime import date
from decimal import Decimal as D

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.urls import reverse

from compras.models import Compra
from pagos.models import Cobro, PagoTarjeta
from personas.models import Persona
from tarjetas.models import Tarjeta


@pytest.fixture
def tarjeta(ana, hoy):
    return Tarjeta.objects.create(
        dueno=ana,
        alias="Casa",
        banco="Banco A",
        cupo=1500,
        dia_corte=15,
        dia_pago=5,
        avanza_al_facturar=True,
    )


@pytest.fixture
def rosa(ana):
    return Persona.objects.create(dueno=ana, nombre="Rosa")


@pytest.fixture
def compra(tarjeta, rosa):
    """Doce cuotas de $50; al 10 de enero de 2027 hay cuatro facturadas."""
    compra = Compra(
        tarjeta=tarjeta,
        persona=rosa,
        descripcion="Refrigeradora",
        fecha=date(2026, 9, 10),
        monto=600,
        num_cuotas=12,
    )
    compra.guardar_con_cuotas()
    return compra


def ver(compra):
    return Compra.objects.con_detalle().get(pk=compra.pk)


def pagar(sesion, tarjeta, monto, **extra):
    datos = {"fecha": "2027-01-10", "monto": monto, "cargos": "0", "nota": ""} | extra
    return sesion.post(reverse("pagos:pagar_tarjeta", args=[tarjeta.pk]), datos)


def cobrar(sesion, persona, monto, **extra):
    datos = {"fecha": "2027-01-10", "monto": monto, "nota": ""} | extra
    return sesion.post(reverse("pagos:cobrar_persona", args=[persona.pk]), datos)


def test_pagar_al_banco_no_cambia_lo_que_debe_el_familiar(sesion, tarjeta, compra):
    assert pagar(sesion, tarjeta, "150").status_code == 302
    compra = ver(compra)
    assert (compra.pagadas, compra.reembolsadas, compra.por_pagar) == (3, 0, 1)
    assert (compra.deuda_banco, compra.deuda_persona) == (D(450), D(600))


def test_cobrar_al_familiar_no_paga_al_banco(sesion, rosa, compra):
    assert cobrar(sesion, rosa, "100").status_code == 302
    compra = ver(compra)
    assert (compra.pagadas, compra.reembolsadas) == (0, 2)
    assert (compra.deuda_banco, compra.deuda_persona) == (D(600), D(500))


def test_pago_parcial_a_la_cuota_mas_antigua(sesion, tarjeta, compra):
    pagar(sesion, tarjeta, "70")
    primera, segunda, tercera, *_ = ver(compra).cuotas.all()
    assert primera.pagada
    assert segunda.pagado_en_parte and segunda.pendiente_banco == D(30)
    assert tercera.pendiente_banco == D(50)
    texto = sesion.get(reverse("compras:detalle", args=[compra.pk])).content.decode()
    assert "Falta pagar $30,00" in texto
    assert "El banco marca 4/12, pagadas 1/12" in texto


def test_un_cobro_cubre_varias_compras_por_antiguedad(sesion, tarjeta, rosa, compra):
    otra = Compra(
        tarjeta=tarjeta, persona=rosa, descripcion="Zapatos", fecha=date(2026, 8, 1), monto=40
    )
    otra.guardar_con_cuotas()
    cobrar(sesion, rosa, "60")
    assert ver(otra).reembolsadas == 1
    assert ver(compra).deuda_persona == D(580)


def test_se_suma_a_las_cuotas_pagadas_antes_de_registrar_la_compra(sesion, tarjeta, compra):
    Compra.objects.update(cuotas_pagadas=3)
    pagar(sesion, tarjeta, "50")
    assert ver(compra).pagadas == 4


def test_los_intereses_no_reducen_la_deuda(sesion, tarjeta, compra):
    pagar(sesion, tarjeta, "55", cargos="5")
    tarjeta = Tarjeta.objects.get()
    assert tarjeta.ocupado == D(550)
    assert not tarjeta.saldos.a_favor


def test_el_pago_libera_cupo_y_descuenta_la_deuda_inicial(sesion, tarjeta):
    Tarjeta.objects.update(saldo_inicial=300)
    pagar(sesion, tarjeta, "120")
    assert Tarjeta.objects.get().disponible == D(1320)


def test_anular_y_reactivar(sesion, tarjeta, compra):
    pagar(sesion, tarjeta, "70")
    pagar(sesion, tarjeta, "30")
    ultimo = PagoTarjeta.objects.last()
    sesion.post(reverse("pagos:anular", args=["tarjeta", ultimo.pk]))
    assert [c.pendiente_banco for c in ver(compra).cuotas.all()][:3] == [0, 30, 50]
    sesion.post(reverse("pagos:reactivar", args=["tarjeta", ultimo.pk]))
    assert [c.pendiente_banco for c in ver(compra).cuotas.all()][:3] == [0, 0, 50]


def test_anular_un_cobro(sesion, rosa, compra):
    cobrar(sesion, rosa, "100")
    sesion.post(reverse("pagos:anular", args=["cobro", Cobro.objects.get().pk]))
    assert ver(compra).deuda_persona == D(600)
    assert "Anulado" in sesion.get(reverse("pagos:lista")).content.decode()


def test_un_pago_viejo_no_cambia_con_el_tiempo(sesion, tarjeta, compra, hoy):
    Tarjeta.objects.update(saldo_inicial=100)
    pagar(sesion, tarjeta, "230")  # 4 cuotas facturadas y $30 de la deuda inicial
    antes = Tarjeta.objects.get().saldos
    hoy(date(2027, 6, 1))
    assert Tarjeta.objects.get().saldos == antes
    assert antes.pendientes[Tarjeta.DEUDA_INICIAL] == D(70)


def test_lo_pagado_de_mas_cubre_la_siguiente_compra(sesion, tarjeta):
    pagar(sesion, tarjeta, "30")
    assert "Saldo a favor: $30,00" in sesion.get(reverse("inicio")).content.decode()
    Compra(
        tarjeta=tarjeta, descripcion="Libro", fecha=date(2027, 1, 10), monto=50
    ).guardar_con_cuotas()
    tarjeta = Tarjeta.objects.get()
    assert (tarjeta.ocupado, tarjeta.saldos.a_favor) == (D(20), 0)


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("monto", "0"),
        ("monto", "-5"),
        ("monto", ""),
        ("fecha", "2027-01-11"),
        ("fecha", "1999-12-31"),
        ("cargos", "-1"),
    ],
)
def test_rechaza_pagos_invalidos(sesion, tarjeta, campo, valor):
    respuesta = pagar(sesion, tarjeta, **{"monto": "10"} | {campo: valor})
    assert campo in respuesta.context["form"].errors
    assert not PagoTarjeta.objects.exists()


def test_los_cargos_no_superan_el_monto(sesion, tarjeta):
    respuesta = pagar(sesion, tarjeta, "10", cargos="11")
    assert "no pueden superar el monto" in respuesta.content.decode()


def test_la_lista_de_familiares_muestra_lo_que_deben(sesion, rosa, compra):
    texto = sesion.get(reverse("personas:lista")).content.decode()
    assert "Te debe $600,00" in texto
    assert "$200,00 ya facturados" in texto


def test_no_se_borra_a_quien_tiene_movimientos(sesion, tarjeta, rosa):
    pagar(sesion, tarjeta, "10")
    cobrar(sesion, rosa, "10")
    for objeto in (tarjeta, rosa):
        with pytest.raises(ProtectedError):
            objeto.delete()


@pytest.mark.parametrize("accion", ["anular", "reactivar"])
def test_anular_exige_post_y_un_tipo_conocido(sesion, tarjeta, accion):
    pagar(sesion, tarjeta, "10")
    pk = PagoTarjeta.objects.get().pk
    assert sesion.get(reverse(f"pagos:{accion}", args=["tarjeta", pk])).status_code == 405
    assert sesion.post(reverse(f"pagos:{accion}", args=["otro", pk])).status_code == 404


def test_la_base_de_datos_tambien_valida(sesion, tarjeta):
    pagar(sesion, tarjeta, "10")
    for cambio in ({"monto": 0}, {"cargos": 11}, {"cargos": -1}):
        with pytest.raises(IntegrityError), transaction.atomic():
            PagoTarjeta.objects.update(**cambio)
