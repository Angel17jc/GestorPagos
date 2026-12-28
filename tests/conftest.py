import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def sesion(client, db):
    client.force_login(get_user_model().objects.create_user("ana"))
    return client
