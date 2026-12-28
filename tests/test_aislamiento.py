"""Nadie puede ver ni cambiar lo de otra cuenta."""

from datetime import date

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models import ProtectedError
from django.test import Client
from django.urls import URLResolver, get_resolver, reverse

from compras.models import Compra
from pagos.models import Cobro, PagoTarjeta
from personas.models import Persona
from tarjetas.models import EstadoDeCuenta, Tarjeta

VALORES = {"anio": [2027], "mes": [1], "tipo": ["tarjeta", "cobro"]}
SECRETOS = ["Tarjeta de Bea", "Banco de Bea", "Familiar de Bea", "Compra de Bea", "Nota de Bea"]


@pytest.fixture
def bea(db, hoy):
    """Otra cuenta, con al menos un registro de cada tipo."""
    bea = get_user_model().objects.create_user("bea")
    tarjeta = Tarjeta.objects.create(
        dueno=bea, alias="Tarjeta de Bea", banco="Banco de Bea", cupo=900, dia_corte=15, dia_pago=5
    )
    persona = Persona.objects.create(dueno=bea, nombre="Familiar de Bea", whatsapp="+593990000000")
    Compra(
        tarjeta=tarjeta,
        persona=persona,
        descripcion="Compra de Bea",
        fecha=date(2026, 12, 1),
        monto=77,
        num_cuotas=3,
    ).guardar_con_cuotas()
    PagoTarjeta.objects.create(tarjeta=tarjeta, fecha=date(2027, 1, 2), monto=7, nota="Nota de Bea")
    Cobro.objects.create(persona=persona, fecha=date(2027, 1, 2), monto=7, nota="Nota de Bea")
    tarjeta.estados.create(
        periodo=date(2027, 1, 1), fecha_corte=date(2027, 1, 15), fecha_pago=date(2027, 2, 5)
    )
    return bea


def rutas(resolver=None, prefijo=""):
    """Todas las direcciones de la aplicación, menos el panel de administración."""
    for patron in (resolver or get_resolver()).url_patterns:
        if isinstance(patron, URLResolver):
            if patron.app_name != "admin":
                espacio = f"{patron.namespace}:" if patron.namespace else ""
                yield from rutas(patron, prefijo + espacio)
        # Las de allauth solo actúan sobre quien inició sesión y tienen sus propias pruebas.
        elif not patron.callback.__module__.startswith("allauth."):
            yield prefijo + patron.name, list(patron.pattern.converters)


# No abren datos de una cuenta: sus permisos se comprueban en test_seguridad.py.
INVITACIONES = {"cuentas:aceptar", "cuentas:anular_invitacion", "cuentas:invitaciones"}
CON_ID = [(n, parametros) for n, parametros in rutas() if parametros and n not in INVITACIONES]
SIN_ID = [n for n, parametros in rutas() if not parametros and n not in INVITACIONES]


def direcciones(nombre, parametros):
    # Con todos los identificadores que existen no hay que saber a qué modelo pertenece cada ruta.
    modelos = (Tarjeta, Persona, Compra, PagoTarjeta, Cobro, EstadoDeCuenta)
    ids = {pk for modelo in modelos for pk in modelo.objects.values_list("pk", flat=True)}
    combinaciones = [{}]
    for parametro in parametros:
        valores = ids if parametro == "pk" else VALORES[parametro]
        combinaciones = [c | {parametro: v} for c in combinaciones for v in valores]
    return [reverse(nombre, kwargs=c) for c in combinaciones]


def foto():
    modelos = (Tarjeta, Persona, Compra, PagoTarjeta, Cobro, EstadoDeCuenta)
    return [list(modelo.objects.order_by("pk").values()) for modelo in modelos]


def test_se_encuentran_las_rutas():
    assert len(CON_ID) >= 15
    assert {"inicio", "compras:lista", "tarjetas:lista"} <= set(SIN_ID)


@pytest.mark.parametrize(("nombre", "parametros"), CON_ID)
def test_lo_ajeno_no_existe(sesion, bea, nombre, parametros):
    antes = foto()
    for url in direcciones(nombre, parametros):
        codigos = {sesion.get(url).status_code, sesion.post(url, {"mensaje": "x"}).status_code}
        # 405: esa vista no admite el método. Con el que sí admite debe responder 404.
        assert codigos in ({404}, {404, 405}), url
    assert foto() == antes


@pytest.mark.parametrize(("nombre", "parametros"), CON_ID)
def test_las_mismas_rutas_si_funcionan_para_su_duena(bea, nombre, parametros):
    """Sin esto, la prueba anterior pasaría aunque las direcciones estuvieran mal formadas."""
    cliente = Client()
    cliente.force_login(bea)
    respuestas = [cliente.post(url).status_code for url in direcciones(nombre, parametros)]
    # 405: vista de solo lectura, que también existe para su dueña.
    assert any(codigo in (200, 302, 405) for codigo in respuestas)


@pytest.mark.parametrize("nombre", SIN_ID)
def test_las_paginas_generales_no_muestran_lo_ajeno(sesion, bea, nombre):
    texto = sesion.get(reverse(nombre)).content.decode()
    assert not [secreto for secreto in SECRETOS if secreto in texto]


def test_el_inicio_no_suma_lo_ajeno(sesion, bea):
    contexto = sesion.get(reverse("inicio")).context
    assert (contexto["total_banco"], contexto["total_familiares"]) == (0, 0)
    assert not contexto["vencimientos"]


@pytest.mark.parametrize("campo", ["tarjeta", "persona"])
def test_no_se_puede_comprar_con_lo_ajeno(sesion, ana, bea, campo):
    propia = Tarjeta.objects.create(
        dueno=ana, alias="Mía", banco="B", cupo=100, dia_corte=1, dia_pago=20
    )
    datos = {
        "descripcion": "Intruso",
        "tarjeta": propia.pk,
        "persona": "",
        "fecha": "2027-01-05",
        "monto": "10",
        "num_cuotas": "1",
        "cuotas_pagadas": "0",
        "cuotas_reembolsadas": "0",
    }
    ajeno = {"tarjeta": Tarjeta, "persona": Persona}[campo].objects.get(dueno=bea)
    respuesta = sesion.post(reverse("compras:crear"), datos | {campo: ajeno.pk})
    assert campo in respuesta.context["form"].errors
    assert Compra.objects.count() == 1


def test_no_se_mezclan_cuentas_ni_desde_el_codigo(ana, bea):
    propia = Tarjeta.objects.create(
        dueno=ana, alias="Mía", banco="B", cupo=100, dia_corte=1, dia_pago=20
    )
    compra = Compra(tarjeta=propia, persona=Persona.objects.get(), fecha=date(2027, 1, 5), monto=10)
    with pytest.raises(ValueError, match="cuentas distintas"):
        compra.guardar_con_cuotas()


def test_no_se_puede_elegir_otro_dueno(sesion, ana, bea):
    datos = {"nombre": "Rosa", "whatsapp": "", "dueno": bea.pk}
    sesion.post(reverse("personas:crear"), datos)
    assert Persona.objects.get(nombre="Rosa").dueno == ana


def test_dos_cuentas_pueden_repetir_nombres(sesion, ana, bea):
    sesion.post(reverse("personas:crear"), {"nombre": "Familiar de Bea", "whatsapp": ""})
    datos = {
        "alias": "Tarjeta de Bea",
        "banco": "B",
        "cupo": "10",
        "saldo_inicial": "0",
        "dia_corte": "1",
        "dia_pago": "20",
    }
    sesion.post(reverse("tarjetas:crear"), datos)
    assert Persona.objects.de(ana).count() == Tarjeta.objects.de(ana).count() == 1


def test_la_administracion_solo_gestiona_cuentas(admin_client, admin_user, con_dos_pasos, bea):
    con_dos_pasos(admin_user)
    assert set(admin.site._registry) == {get_user_model(), Group}
    url = reverse("admin:cuentas_usuario_delete", args=[bea.pk])
    assert admin_client.post(url, {"post": "yes"}).status_code == 403


def test_no_se_borra_una_cuenta_con_datos(bea):
    with pytest.raises(ProtectedError):
        bea.delete()
