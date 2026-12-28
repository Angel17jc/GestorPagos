from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone


@pytest.fixture
def sesion(client, db):
    client.force_login(get_user_model().objects.create_user("ana"))
    return client


@pytest.fixture
def hoy(monkeypatch):
    """Fija la fecha actual en el 10 de enero de 2027; `hoy(fecha)` la cambia."""

    def fijar(fecha):
        monkeypatch.setattr(timezone, "localdate", lambda *a, **k: fecha)

    fijar(date(2027, 1, 10))
    return fijar
