import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from comun.migraciones import asignar_dueno

ANTES = [("tarjetas", "0004_dueno"), ("personas", "0003_dueno")]


@pytest.fixture
def base_antigua(transactional_db):
    """La base justo antes de asignar dueños, y de vuelta al final."""
    ejecutor = MigrationExecutor(connection)
    ultimas = ejecutor.loader.graph.leaf_nodes()
    ejecutor.migrate(ANTES)
    viejas = ejecutor.loader.project_state(ANTES).apps
    yield viejas
    for modelo in (
        viejas.get_model("tarjetas", "Tarjeta"),
        viejas.get_model("personas", "Persona"),
    ):
        modelo.objects.all().delete()
    MigrationExecutor(connection).migrate(ultimas)


def crear_datos(viejas):
    viejas.get_model("tarjetas", "Tarjeta").objects.create(
        alias="Casa", banco="B", cupo=1, dia_corte=1, dia_pago=2
    )
    viejas.get_model("personas", "Persona").objects.create(nombre="Rosa")


def test_asigna_lo_existente_a_la_unica_cuenta(base_antigua):
    crear_datos(base_antigua)
    ana = get_user_model().objects.create_user("ana")
    ejecutor = MigrationExecutor(connection)
    ejecutor.migrate(ejecutor.loader.graph.leaf_nodes())
    assert apps.get_model("tarjetas", "Tarjeta").objects.get().dueno == ana
    assert apps.get_model("personas", "Persona").objects.get().dueno == ana


def test_con_varias_cuentas_elige_la_de_administracion_o_se_detiene(base_antigua):
    crear_datos(base_antigua)
    usuarios = get_user_model().objects
    usuarios.create_user("ana")
    usuarios.create_user("bea")
    asignar = asignar_dueno("tarjetas", "tarjeta")
    with pytest.raises(RuntimeError, match="a quién asignarlos"):
        asignar(base_antigua, None)
    jefa = usuarios.create_superuser("jefa")
    asignar(base_antigua, None)
    assert base_antigua.get_model("tarjetas", "Tarjeta").objects.get().dueno_id == jefa.pk
