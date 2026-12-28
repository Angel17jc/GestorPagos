from datetime import date

import pytest
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
from django.contrib.auth import get_user_model
from django.utils import timezone


@pytest.fixture(autouse=True)
def contrasenas_rapidas(settings):
    """El cifrado real es lento a propósito, y las pruebas inician sesión cientos de veces."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def ana(db):
    return get_user_model().objects.create_user("ana")


@pytest.fixture
def sesion(client, ana):
    client.force_login(ana)
    return client


@pytest.fixture
def hoy(monkeypatch):
    """Fija la fecha actual en el 10 de enero de 2027; `hoy(fecha)` la cambia."""

    def fijar(fecha):
        monkeypatch.setattr(timezone, "localdate", lambda *a, **k: fecha)

    fijar(date(2027, 1, 10))
    return fijar


@pytest.fixture
def con_dos_pasos():
    """Activa la verificación en dos pasos y devuelve el secreto para generar códigos."""

    def activar(usuario):
        secreto = generate_totp_secret()
        TOTP.activate(usuario, secreto)
        RecoveryCodes.activate(usuario)
        return secreto

    return activar
