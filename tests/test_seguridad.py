import re
from datetime import timedelta
from io import StringIO

import pytest
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import (
    format_hotp_value,
    hotp_value,
    yield_hotp_counters_from_time,
)
from cryptography.fernet import InvalidToken
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from cuentas.adaptadores import DosPasosAdapter
from cuentas.models import Invitacion

CLAVE = "clave-inventada-123"
ENTRAR = "/cuenta/login/"
SEGUNDO_PASO = "/cuenta/2fa/authenticate/"


@pytest.fixture
def ana(db):
    return get_user_model().objects.create_user("ana", password=CLAVE)


@pytest.fixture
def jefa(db, con_dos_pasos):
    jefa = get_user_model().objects.create_superuser("jefa", password=CLAVE)
    con_dos_pasos(jefa)
    return jefa


@pytest.fixture
def admin_client(jefa):
    cliente = Client()
    cliente.force_login(jefa)
    return cliente


def codigo(secreto):
    return format_hotp_value(hotp_value(secreto, next(iter(yield_hotp_counters_from_time()))))


def entrar(cliente, usuario="ana", clave=CLAVE, **extra):
    return cliente.post(ENTRAR, {"login": usuario, "password": clave}, **extra)


def dentro(cliente):
    return cliente.get(reverse("inicio")).status_code == 200


# --- Límite de intentos


def test_bloquea_la_cuenta_tras_cinco_fallos_aunque_cambie_la_ip(client, ana):
    for n in range(5):
        entrar(client, clave="mala", REMOTE_ADDR=f"10.0.0.{n}")
    respuesta = entrar(client, REMOTE_ADDR="10.0.0.99")  # ahora con la contraseña correcta
    assert "Demasiados intentos" in respuesta.content.decode()
    assert not dentro(client)


def test_bloquea_la_ip_que_prueba_muchas_cuentas(client, ana):
    for n in range(10):
        entrar(client, usuario=f"cuenta{n}", clave="mala")
    entrar(client)
    assert not dentro(client)


def test_no_se_puede_falsear_la_ip(client, ana):
    for n in range(10):
        entrar(client, usuario=f"cuenta{n}", clave="mala", HTTP_X_FORWARDED_FOR=f"1.2.3.{n}")
    entrar(client, HTTP_X_FORWARDED_FOR="9.9.9.9")
    assert not dentro(client)


def test_el_error_no_revela_si_la_cuenta_existe(client, ana):
    def errores(usuario):
        return entrar(client, usuario=usuario, clave="mala").context["form"].errors.as_text()

    assert errores("ana") == errores("nadie")


# --- Verificación en dos pasos


def test_la_contrasena_no_basta_con_dos_pasos(client, ana, con_dos_pasos):
    secreto = con_dos_pasos(ana)
    assert entrar(client).url == SEGUNDO_PASO
    assert not dentro(client)
    client.post(SEGUNDO_PASO, {"code": "000000"})
    assert not dentro(client)
    client.post(SEGUNDO_PASO, {"code": codigo(secreto)})
    assert dentro(client)


def test_un_codigo_no_sirve_dos_veces(client, ana, con_dos_pasos):
    usado = codigo(con_dos_pasos(ana))
    entrar(client)
    client.post(SEGUNDO_PASO, {"code": usado})
    otro = Client()
    entrar(otro)
    otro.post(SEGUNDO_PASO, {"code": usado})
    assert not dentro(otro)


def test_limita_los_intentos_de_codigo(client, ana, con_dos_pasos):
    secreto = con_dos_pasos(ana)
    entrar(client)
    for _ in range(6):
        client.post(SEGUNDO_PASO, {"code": "000000"})
    client.post(SEGUNDO_PASO, {"code": codigo(secreto)})
    assert not dentro(client)


def test_codigo_de_recuperacion_de_un_solo_uso(client, ana, con_dos_pasos):
    con_dos_pasos(ana)
    recuperacion = Authenticator.objects.get(user=ana, type="recovery_codes").wrap()
    un_codigo = recuperacion.get_unused_codes()[0]
    entrar(client)
    client.post(SEGUNDO_PASO, {"code": un_codigo})
    assert dentro(client)
    otro = Client()
    entrar(otro)
    otro.post(SEGUNDO_PASO, {"code": un_codigo})
    assert not dentro(otro)


def test_el_secreto_se_guarda_cifrado(ana, con_dos_pasos, settings):
    secreto = con_dos_pasos(ana)
    guardado = Authenticator.objects.get(user=ana, type="totp").data["secret"]
    assert secreto not in guardado
    adaptador = DosPasosAdapter()
    anterior, settings.SECRET_KEY = settings.SECRET_KEY, "otra-clave"
    with pytest.raises(InvalidToken):
        adaptador.decrypt(guardado)
    settings.SECRET_KEY_FALLBACKS = [anterior]
    assert adaptador.decrypt(guardado) == secreto


def test_cambiar_el_segundo_paso_pide_la_contrasena(sesion):
    respuesta = sesion.get(reverse("mfa_activate_totp"))
    assert respuesta.url.startswith(reverse("account_reauthenticate"))


# --- Administración


def test_el_panel_exige_dos_pasos(client, db, con_dos_pasos):
    jefa = get_user_model().objects.create_superuser("jefa", password=CLAVE)
    client.force_login(jefa)
    respuesta = client.get("/admin/", follow=True)
    assert respuesta.redirect_chain[-1][0] == reverse("mfa_index")
    assert client.get("/admin/cuentas/usuario/").status_code == 302
    con_dos_pasos(jefa)
    assert client.get("/admin/").status_code == 200


def test_el_panel_no_tiene_un_login_propio(client, jefa):
    respuesta = client.get("/admin/login/")
    assert respuesta.url.startswith(ENTRAR)
    client.post("/admin/login/", {"username": "jefa", "password": CLAVE})
    assert client.get("/admin/").status_code == 302


def test_una_cuenta_normal_no_entra_al_panel(sesion, ana, con_dos_pasos):
    con_dos_pasos(ana)
    assert sesion.get("/admin/", follow=True).status_code == 403


# --- Invitaciones


def invitar(admin_client):
    respuesta = admin_client.post(reverse("cuentas:invitaciones"), {"para": "Rosa"})
    return respuesta.context["enlace"]


def crear(cliente, enlace, usuario="rosa", clave="otra-inventada-987"):
    datos = {"username": usuario, "password1": clave, "password2": clave}
    return cliente.post(enlace, datos)


def test_no_hay_registro_publico(client, db):
    datos = {"username": "intruso", "password1": CLAVE, "password2": CLAVE}
    client.post(reverse("account_signup"), datos)
    assert not get_user_model().objects.exists()


def test_una_invitacion_crea_una_sola_cuenta_normal(client, admin_client):
    enlace = invitar(admin_client)
    assert crear(client, enlace).url == ENTRAR
    rosa = get_user_model().objects.get(username="rosa")
    assert not (rosa.is_staff or rosa.is_superuser)
    entrar(client, "rosa", "otra-inventada-987")
    assert dentro(client)
    assert crear(Client(), enlace, "luis").status_code == 404
    assert not get_user_model().objects.filter(username="luis").exists()


def test_la_clave_solo_se_muestra_una_vez_y_se_guarda_su_huella(admin_client):
    clave = invitar(admin_client).rstrip("/").rsplit("/", 1)[1]
    assert clave not in str(Invitacion.objects.values().get())
    assert clave not in admin_client.get(reverse("cuentas:invitaciones")).content.decode()


def test_invitacion_caducada_anulada_o_inventada(client, admin_client):
    caducada, anulada = invitar(admin_client), invitar(admin_client)
    ultima = Invitacion.objects.latest("pk")
    admin_client.post(reverse("cuentas:anular_invitacion", args=[ultima.pk]))
    Invitacion.objects.update(caduca_en=timezone.now() - timedelta(seconds=1))
    for enlace in (caducada, anulada, reverse("cuentas:aceptar", args=["inventada"])):
        assert crear(client, enlace).status_code == 404
    assert get_user_model().objects.count() == 1


@pytest.mark.parametrize("clave", ["corta", "once-letras", "837465019283", "password1234"])
def test_rechaza_contrasenas_debiles(client, admin_client, clave):
    respuesta = crear(client, invitar(admin_client), clave=clave)
    assert respuesta.context["form"].errors
    assert not get_user_model().objects.filter(username="rosa").exists()


def test_solo_la_administracion_invita(sesion, client, admin_client):
    invitar(admin_client)
    pk = Invitacion.objects.get().pk
    anular = reverse("cuentas:anular_invitacion", args=[pk])
    assert sesion.get(reverse("cuentas:invitaciones")).status_code == 404
    assert sesion.post(reverse("cuentas:invitaciones"), {"para": "x"}).status_code == 404
    assert sesion.post(anular).status_code == 404
    assert Invitacion.objects.count() == 1


# --- Sesiones


def test_cerrar_las_demas_sesiones(client, ana):
    otra = Client()
    for cliente in (client, otra):
        entrar(cliente)
        assert dentro(cliente)
    client.post(reverse("usersessions_list"))
    assert dentro(client)
    assert not dentro(otra)


def test_cambiar_la_contrasena_cierra_las_demas_sesiones(client, ana):
    otra = Client()
    entrar(client)
    entrar(otra)
    nueva = "nueva-inventada-456"
    datos = {"oldpassword": CLAVE, "password1": nueva, "password2": nueva}
    client.post(reverse("account_change_password"), datos)
    assert dentro(client)
    assert not dentro(otra)


# --- Navegador


def test_cabeceras(sesion):
    cabeceras = sesion.get(reverse("inicio")).headers
    csp = cabeceras["Content-Security-Policy"]
    assert "unsafe" not in csp
    assert "default-src 'none'" in csp and "frame-ancestors 'none'" in csp
    assert "no-store" in cabeceras["Cache-Control"]
    assert cabeceras["X-Content-Type-Options"] == "nosniff"


def test_las_paginas_cumplen_la_politica(sesion, client):
    """Un estilo o un script en línea dejaría de funcionar sin avisar."""
    for nombre in ("inicio", "cuentas:cuenta", "mfa_index", "usersessions_list", "personas:crear"):
        texto = sesion.get(reverse(nombre)).content.decode()
        assert not re.search(r"\sstyle=|<style|<script|\son\w+=", texto), nombre


def test_las_cookies_no_son_accesibles_desde_javascript(client, ana):
    entrar(client)
    cookie = client.cookies["sessionid"]
    assert cookie["httponly"] and cookie["samesite"] == "Lax"


# --- Recuperación


def test_quitar_dos_pasos_a_quien_perdio_todo(client, ana, con_dos_pasos):
    con_dos_pasos(ana)
    call_command("quitar_dos_pasos", "ana", stdout=StringIO())
    entrar(client)
    assert dentro(client)
    for usuario in ("ana", "nadie"):  # ya no lo tiene, y no existe
        with pytest.raises(CommandError):
            call_command("quitar_dos_pasos", usuario)


def test_los_codigos_de_recuperacion_solo_se_ven_al_crearlos(client, ana):
    entrar(client)
    activar = reverse("mfa_activate_totp")
    client.post(reverse("account_reauthenticate"), {"password": CLAVE})
    secreto = client.get(activar).context["form"].secret
    pagina = client.post(activar, {"code": codigo(secreto)}, follow=True)
    primero = (
        Authenticator.objects.get(user=ana, type="recovery_codes").wrap().get_unused_codes()[0]
    )
    assert primero in pagina.content.decode()
    assert primero not in client.get(reverse("mfa_view_recovery_codes")).content.decode()
