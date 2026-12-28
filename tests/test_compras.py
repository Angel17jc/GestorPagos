from datetime import date
from decimal import Decimal as D

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.urls import reverse

from compras.models import Compra
from compras.reparto import repartir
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
def comprar(tarjeta):
    def crear(**cambios):
        datos = {
            "tarjeta": tarjeta,
            "descripcion": "Refrigeradora",
            "fecha": date(2026, 9, 10),
            "monto": D("600"),
            "num_cuotas": 12,
        }
        compra = Compra(**datos | cambios)
        compra.guardar_con_cuotas()
        return Compra.objects.con_detalle().get(pk=compra.pk)

    return crear


@pytest.fixture
def datos(tarjeta):
    return {
        "descripcion": "Refrigeradora",
        "tarjeta": tarjeta.pk,
        "persona": "",
        "fecha": "2026-09-10",
        "monto": "600",
        "num_cuotas": "12",
        "valor_cuota": "",
        "cuotas_pagadas": "0",
        "cuotas_reembolsadas": "0",
    }


def test_repartir_pone_los_centavos_sobrantes_al_principio():
    assert repartir(D("100"), 3) == [D("33.34"), D("33.33"), D("33.33")]


def test_repartir_nunca_pierde_centavos():
    for centavos in (1, 60, 9999, 10000, 123457, 99999999):
        for partes in range(1, 61):
            monto = D(centavos) / 100
            cuotas = repartir(monto, partes)
            assert sum(cuotas) == monto
            assert max(cuotas) - min(cuotas) <= D("0.01")


def test_el_banco_marca_una_cuota_que_nadie_ha_pagado(comprar):
    # Cortes: 15 de septiembre, octubre, noviembre y diciembre -> 4 facturadas.
    compra = comprar(cuotas_pagadas=3)
    assert (compra.facturadas, compra.pagadas, compra.por_pagar) == (4, 3, 1)


def test_el_detalle_muestra_la_diferencia_con_el_banco(sesion, comprar):
    url = reverse("compras:detalle", args=[comprar(cuotas_pagadas=3).pk])
    assert "El banco marca 4/12, pagadas 3/12" in sesion.get(url).content.decode()


def test_si_la_tarjeta_no_avanza_sola_solo_se_ven_las_pagadas(sesion, tarjeta, comprar):
    compra = comprar(cuotas_pagadas=3)
    Tarjeta.objects.update(avanza_al_facturar=False)
    texto = sesion.get(reverse("compras:detalle", args=[compra.pk])).content.decode()
    assert "Pagadas 3/12" in texto
    assert "El banco marca" not in texto


def test_una_cuota_se_factura_el_dia_del_corte(comprar, hoy):
    compra = comprar()
    hoy(date(2027, 1, 14))
    assert compra.facturadas == 4
    hoy(date(2027, 1, 15))
    assert compra.facturadas == 5


def test_comprar_el_dia_del_corte_empieza_en_el_siguiente(comprar):
    primera = comprar(fecha=date(2026, 9, 15)).cuotas.all()[0]
    assert primera.ciclo.corte == date(2026, 10, 15)


def test_pagar_al_banco_y_reembolsar_son_independientes(comprar, rosa):
    compra = comprar(persona=rosa, cuotas_pagadas=4, cuotas_reembolsadas=1)
    assert (compra.deuda_banco, compra.deuda_persona) == (D("400"), D("550"))
    assert not compra.terminada


def test_una_compra_mia_no_genera_deuda_de_nadie(comprar):
    compra = comprar(cuotas_pagadas=12)
    assert compra.deuda_persona == 0
    assert compra.terminada


def test_intereses_segun_el_valor_de_la_cuota(comprar):
    compra = comprar(valor_cuota=D("55.10"))
    assert compra.total == D("661.20")


def test_la_compra_ocupa_cupo(tarjeta, comprar):
    Tarjeta.objects.update(saldo_inicial=100)
    comprar(cuotas_pagadas=3)
    tarjeta.refresh_from_db()
    assert (tarjeta.ocupado, tarjeta.disponible) == (D("550"), D("950"))


def test_corregir_un_corte_recoloca_la_compra(tarjeta, comprar):
    compra = comprar(fecha=date(2026, 12, 14))
    assert compra.primer_periodo == date(2026, 12, 1)
    tarjeta.estados.create(
        periodo=date(2026, 12, 1), fecha_corte=date(2026, 12, 12), fecha_pago=date(2027, 1, 5)
    )
    assert Compra.objects.get().primer_periodo == date(2027, 1, 1)


def test_los_estados_suman_las_cuotas_de_cada_corte(sesion, tarjeta, comprar):
    comprar()
    comprar(fecha=date(2026, 12, 20), monto=D("30.50"), num_cuotas=1)
    filas = sesion.get(reverse("tarjetas:estados", args=[tarjeta.pk])).context["filas"]
    assert [f["cuotas"] for f in filas] == [50, D("80.50"), 50, 50, 50, 50, 0, 0]


def test_registrar_desde_el_formulario(sesion, datos, rosa):
    cambios = {"persona": rosa.pk, "cuotas_pagadas": "3", "cuotas_reembolsadas": "2"}
    respuesta = sesion.post(reverse("compras:crear"), datos | cambios, follow=True)
    compra = Compra.objects.get()
    assert (compra.cuotas.count(), compra.total) == (12, D("600"))
    assert "Rosa te debe: $500,00" in respuesta.content.decode()


def test_editar_rehace_las_cuotas(sesion, datos, comprar):
    compra = comprar()
    sesion.post(reverse("compras:editar", args=[compra.pk]), datos | {"num_cuotas": "7"})
    compra = Compra.objects.get()
    assert (compra.cuotas.count(), compra.total) == (7, D("600"))


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("descripcion", ""),
        ("tarjeta", ""),
        ("fecha", "2027-01-11"),
        ("fecha", "0001-01-01"),
        ("monto", "0"),
        ("num_cuotas", "0"),
        ("num_cuotas", "61"),
        ("valor_cuota", "49.99"),
        ("cuotas_pagadas", "13"),
        ("cuotas_pagadas", "-1"),
        ("cuotas_reembolsadas", "1"),
    ],
)
def test_rechaza_datos_invalidos(sesion, datos, campo, valor):
    respuesta = sesion.post(reverse("compras:crear"), datos | {campo: valor})
    assert campo in respuesta.context["form"].errors
    assert not Compra.objects.exists()


def test_rechaza_mas_cuotas_que_centavos(sesion, datos):
    respuesta = sesion.post(reverse("compras:crear"), datos | {"monto": "0.05"})
    assert "num_cuotas" in respuesta.context["form"].errors


def test_solo_ofrece_activas_salvo_las_que_ya_usa(sesion, tarjeta, rosa, comprar):
    compra = comprar(persona=rosa)
    tarjeta.archivar()
    rosa.archivar()
    nueva = sesion.get(reverse("compras:crear")).context["form"]
    edicion = sesion.get(reverse("compras:editar", args=[compra.pk])).context["form"]
    assert not nueva.fields["tarjeta"].queryset.exists()
    assert not nueva.fields["persona"].queryset.exists()
    assert edicion.fields["tarjeta"].queryset.get() == tarjeta
    assert edicion.fields["persona"].queryset.get() == rosa


def test_no_se_borra_a_quien_tiene_compras(tarjeta, rosa, comprar):
    comprar(persona=rosa)
    for objeto in (rosa, tarjeta):
        with pytest.raises(ProtectedError):
            objeto.delete()


def test_borrar_pide_confirmacion(sesion, comprar):
    url = reverse("compras:borrar", args=[comprar().pk])
    sesion.get(url)
    assert Compra.objects.exists()
    sesion.post(url)
    assert not Compra.objects.exists()


def test_la_lista_separa_las_terminadas(sesion, comprar):
    comprar(descripcion="Pendiente")
    comprar(descripcion="Lista", cuotas_pagadas=12)
    contexto = sesion.get(reverse("compras:lista")).context
    assert [c.descripcion for c in contexto["pendientes"]] == ["Pendiente"]
    assert [c.descripcion for c in contexto["terminadas"]] == ["Lista"]


def test_la_lista_no_consulta_de_mas(sesion, comprar, rosa, django_assert_max_num_queries):
    for _ in range(5):
        comprar(persona=rosa)
    with django_assert_max_num_queries(16):
        sesion.get(reverse("compras:lista"))


@pytest.mark.parametrize(
    "cambio",
    [{"monto": 0}, {"num_cuotas": 0}, {"cuotas_pagadas": 13}, {"cuotas_reembolsadas": 1}],
)
def test_la_base_de_datos_tambien_valida(comprar, cambio):
    comprar()
    with pytest.raises(IntegrityError), transaction.atomic():
        Compra.objects.update(**cambio)


def test_las_cuotas_futuras_solo_dicen_sin_facturar(sesion, comprar, rosa):
    compra = comprar(persona=rosa, cuotas_pagadas=3, cuotas_reembolsadas=2)
    texto = sesion.get(reverse("compras:detalle", args=[compra.pk])).content.decode()
    assert texto.count("Sin facturar") == 8
    assert texto.count("Sin pagar al banco") == 1
    assert texto.count("No te la ha pagado") == 2
