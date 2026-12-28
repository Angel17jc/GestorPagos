import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

CLAVE = "clave-inventada-123"


@pytest.fixture
def usuario(db):
    return get_user_model().objects.create_user("ana", password=CLAVE)


def test_inicio_exige_sesion(client):
    respuesta = client.get(reverse("inicio"))
    assert respuesta.status_code == 302
    assert respuesta.url == f"{reverse('account_login')}?next=/"


def test_login_correcto_lleva_al_inicio(client, usuario):
    respuesta = client.post(
        reverse("account_login"), {"login": "ana", "password": CLAVE}, follow=True
    )
    assert respuesta.redirect_chain == [(reverse("inicio"), 302)]
    assert "Hola, ana" in respuesta.content.decode()


def test_login_incorrecto_muestra_error(client, usuario):
    respuesta = client.post(reverse("account_login"), {"login": "ana", "password": "otra"})
    assert respuesta.status_code == 200
    assert "no son correctos" in respuesta.content.decode()


def test_login_no_redirige_a_otro_sitio(client, usuario):
    respuesta = client.post(
        reverse("account_login"),
        {"login": "ana", "password": CLAVE, "next": "https://malicioso.example/"},
    )
    assert respuesta.url == reverse("inicio")


def test_salir_cierra_la_sesion(client, usuario):
    client.force_login(usuario)
    assert client.get(reverse("account_logout")).status_code == 200  # solo pregunta
    assert client.get(reverse("inicio")).status_code == 200
    client.post(reverse("account_logout"))
    assert client.get(reverse("inicio")).status_code == 302
