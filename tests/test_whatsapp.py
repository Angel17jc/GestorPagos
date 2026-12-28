from datetime import date
from decimal import Decimal as D
from urllib.parse import parse_qs, urlsplit

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from compras.models import Compra
from cuentas.models import Usuario
from pagos.models import Cobro
from personas.mensajes import PLANTILLA, enlace, redactar, validar_plantilla
from personas.models import Persona
from tarjetas.models import Tarjeta

HOY = date(2027, 1, 10)


@pytest.fixture
def tarjeta(ana, hoy):
    return Tarjeta.objects.create(
        dueno=ana, alias="Casa", banco="Banco A", cupo=1500, dia_corte=15, dia_pago=5
    )


@pytest.fixture
def rosa(ana):
    return Persona.objects.create(dueno=ana, nombre="Rosa", whatsapp="+593990000000")


@pytest.fixture
def comprar(tarjeta, rosa):
    def crear(fecha, monto, cuotas=1, descripcion="Zapatos"):
        Compra(
            tarjeta=tarjeta,
            persona=rosa,
            descripcion=descripcion,
            fecha=fecha,
            monto=monto,
            num_cuotas=cuotas,
        ).guardar_con_cuotas()

    return crear


def ver_cobro():
    return Persona.objects.con_detalle().get().cobro


def test_cobra_lo_facturado_con_su_fecha_limite(comprar, hoy):
    hoy(date(2026, 12, 20))
    comprar(date(2026, 12, 1), 120, 12)
    cobro = ver_cobro()
    assert (cobro.monto, cobro.limite) == (D(10), date(2027, 1, 5))


def test_si_todo_esta_atrasado_no_hay_fecha_limite(comprar):
    comprar(date(2026, 11, 20), 50)
    comprar(date(2026, 11, 1), 30)
    cobro = ver_cobro()
    assert (cobro.monto, cobro.limite) == (D(80), None)


def test_sin_nada_facturado_cobra_el_proximo_pago(comprar):
    comprar(date(2026, 12, 20), 90, 3)
    cobro = ver_cobro()
    assert (cobro.monto, cobro.limite) == (D(30), date(2027, 2, 5))


def test_descuenta_lo_que_ya_devolvio(comprar, rosa):
    comprar(date(2026, 12, 1), 50)
    Cobro.objects.create(persona=rosa, fecha=HOY, monto=20)
    assert ver_cobro().monto == D(30)
    Cobro.objects.create(persona=rosa, fecha=HOY, monto=30)
    assert ver_cobro() is None


def test_mensaje_completo(comprar, hoy):
    hoy(date(2026, 12, 20))
    comprar(date(2026, 9, 10), 600, 12, "Refrigeradora")
    comprar(date(2026, 12, 1), 40)
    Cobro.objects.create(persona=Persona.objects.get(), fecha=HOY, monto=150)
    texto = redactar(PLANTILLA, "Rosa", ver_cobro(), date(2026, 12, 20))
    assert texto == (
        "Hola Rosa, te recuerdo el pago de la tarjeta: son $90,00. "
        "¿Me lo puedes pasar a más tardar el 5 de enero? ¡Gracias!\n\n"
        "- Refrigeradora (cuota 4/12): $50,00\n"
        "- Zapatos: $40,00"
    )


@pytest.mark.parametrize(
    ("dia", "plazo"),
    [(date(2027, 1, 5), "hoy"), (date(2027, 1, 6), "lo antes posible")],
)
def test_plazos(comprar, hoy, dia, plazo):
    hoy(dia)
    comprar(date(2026, 12, 1), 50)
    assert redactar("{fecha}", "Rosa", ver_cobro(), dia) == plazo


def test_un_detalle_largo_se_resume(comprar):
    for n in range(13):
        comprar(date(2026, 12, 1), 10, descripcion=f"Compra {n}")
    lineas = redactar("{detalle}", "Rosa", ver_cobro(), HOY).splitlines()
    assert (len(lineas), lineas[-1]) == (11, "- y 3 cuotas más")


def test_un_nombre_con_llaves_no_se_reemplaza(comprar):
    comprar(date(2026, 12, 1), 50)
    assert redactar("Hola {nombre}", "{monto}", ver_cobro(), HOY) == "Hola {monto}"


def test_enlace_conserva_tildes_saltos_y_simbolos():
    texto = "¿Qué tal? 100% & más\n- Año #1 + 2"
    url = urlsplit(enlace("+593990000000", texto))
    assert (url.scheme, url.netloc, url.path) == ("https", "wa.me", "/593990000000")
    assert parse_qs(url.query) == {"text": [texto]}


def test_abrir_whatsapp_registra_el_recordatorio(sesion, comprar, rosa):
    comprar(date(2026, 12, 1), 50)
    url = reverse("personas:recordar", args=[rosa.pk])
    assert "Hola Rosa" in sesion.get(url).content.decode()
    rosa.refresh_from_db()
    assert rosa.recordada_en is None  # mirar el mensaje no cuenta
    respuesta = sesion.post(url, {"mensaje": "Hola\r\nRosa"})
    assert respuesta.url == "https://wa.me/593990000000?text=Hola%0ARosa"
    rosa.refresh_from_db()
    assert rosa.recordada_en is not None
    assert "Último recordatorio" in sesion.get(reverse("inicio")).content.decode()


@pytest.mark.parametrize("mensaje", ["", "x" * 2001])
def test_rechaza_mensajes_vacios_o_enormes(sesion, comprar, rosa, mensaje):
    comprar(date(2026, 12, 1), 50)
    respuesta = sesion.post(reverse("personas:recordar", args=[rosa.pk]), {"mensaje": mensaje})
    assert "mensaje" in respuesta.context["form"].errors
    rosa.refresh_from_db()
    assert rosa.recordada_en is None


def test_sin_whatsapp_lleva_a_agregarlo(sesion, comprar, rosa):
    comprar(date(2026, 12, 1), 50)
    Persona.objects.update(whatsapp="")
    respuesta = sesion.get(reverse("personas:recordar", args=[rosa.pk]))
    assert respuesta.url == reverse("personas:editar", args=[rosa.pk])
    assert "recordar" not in sesion.get(reverse("personas:lista")).content.decode()


def test_sin_deuda_no_hay_nada_que_recordar(sesion, rosa):
    respuesta = sesion.get(reverse("personas:recordar", args=[rosa.pk]))
    assert respuesta.url == reverse("personas:lista")


def test_personalizar_el_mensaje(sesion, comprar, rosa):
    comprar(date(2026, 12, 1), 50)
    sesion.post(reverse("personas:mensaje"), {"mensaje_cobro": "Oye {nombre}, son {monto}"})
    assert Usuario.objects.get().mensaje_cobro == "Oye {nombre}, son {monto}"
    recordar = reverse("personas:recordar", args=[rosa.pk])
    assert "Oye Rosa, son $50,00" in sesion.get(recordar).content.decode()
    fabrica = PLANTILLA.replace("\n", "\r\n")
    sesion.post(reverse("personas:mensaje"), {"mensaje_cobro": fabrica})
    assert Usuario.objects.get().mensaje_cobro == ""
    assert "Hola Rosa" in sesion.get(recordar).content.decode()


def test_avisa_de_campos_desconocidos(sesion):
    respuesta = sesion.post(reverse("personas:mensaje"), {"mensaje_cobro": "Hola {nombe}"})
    assert "{nombe}" in str(respuesta.context["form"].errors)
    validar_plantilla(PLANTILLA)
    with pytest.raises(ValidationError):
        validar_plantilla("{}")
