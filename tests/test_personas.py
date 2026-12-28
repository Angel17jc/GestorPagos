import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from personas.models import Persona
from personas.telefonos import normalizar


@pytest.fixture
def rosa(db):
    return Persona.objects.create(nombre="Rosa", whatsapp="+593990000000")


@pytest.mark.parametrize(
    "texto",
    [
        "0990000000",
        "099 000 0000",
        "099-000-0000",
        "990000000",
        "+593 99 000 0000",
        "00593990000000",
    ],
)
def test_normaliza_celulares_de_ecuador(texto):
    assert normalizar(texto) == "+593990000000"


def test_admite_otros_paises_con_prefijo():
    assert normalizar("+34 600 000 000") == "+34600000000"


@pytest.mark.parametrize("texto", ["123", "hola", "09900000001", "+999 123456789", "099 000"])
def test_rechaza_telefonos_invalidos(texto):
    with pytest.raises(ValidationError):
        normalizar(texto)


def test_crear_persona(sesion):
    respuesta = sesion.post(
        reverse("personas:crear"), {"nombre": " Rosa ", "whatsapp": "099 000 0000"}, follow=True
    )
    persona = Persona.objects.get()
    assert (persona.nombre, persona.whatsapp) == ("Rosa", "+593990000000")
    assert "+593 99 000 0000" in respuesta.content.decode()


def test_el_whatsapp_es_opcional(sesion):
    sesion.post(reverse("personas:crear"), {"nombre": "Rosa", "whatsapp": ""})
    assert Persona.objects.get().whatsapp == ""
    assert "Sin WhatsApp" in sesion.get(reverse("personas:lista")).content.decode()


@pytest.mark.parametrize(
    ("datos", "campo"),
    [({"nombre": ""}, "nombre"), ({"nombre": "Luis", "whatsapp": "123"}, "whatsapp")],
)
def test_rechaza_datos_invalidos(sesion, datos, campo):
    respuesta = sesion.post(reverse("personas:crear"), datos)
    assert campo in respuesta.context["form"].errors
    assert not Persona.objects.exists()


def test_nombre_repetido_sin_distinguir_mayusculas(sesion, rosa):
    respuesta = sesion.post(reverse("personas:crear"), {"nombre": "ROSA"})
    assert "Ya tienes a alguien con ese nombre" in respuesta.content.decode()


def test_editar(sesion, rosa):
    url = reverse("personas:editar", args=[rosa.pk])
    sesion.post(url, {"nombre": "Rosa M.", "whatsapp": rosa.whatsapp})
    rosa.refresh_from_db()
    assert (rosa.nombre, rosa.whatsapp) == ("Rosa M.", "+593990000000")


def test_archivar_y_restaurar(sesion, rosa):
    sesion.post(reverse("personas:archivar", args=[rosa.pk]))
    assert not Persona.objects.activas().exists()
    assert "Archivados (1)" in sesion.get(reverse("personas:lista")).content.decode()
    sesion.post(reverse("personas:restaurar", args=[rosa.pk]))
    assert Persona.objects.activas().get() == rosa


@pytest.mark.parametrize("accion", ["archivar", "restaurar"])
def test_archivar_y_restaurar_exigen_post(sesion, rosa, accion):
    assert sesion.get(reverse(f"personas:{accion}", args=[rosa.pk])).status_code == 405


def test_no_se_puede_borrar_desde_el_admin(admin_client, rosa):
    respuesta = admin_client.post(
        reverse("admin:personas_persona_delete", args=[rosa.pk]), {"post": "yes"}
    )
    assert respuesta.status_code == 403
    assert Persona.objects.exists()


def test_la_base_de_datos_rechaza_telefonos_sin_formato(rosa):
    with pytest.raises(IntegrityError), transaction.atomic():
        Persona.objects.filter(pk=rosa.pk).update(whatsapp="0990000000")


def test_exige_sesion(client):
    assert client.get(reverse("personas:lista")).url.startswith(reverse("login"))
