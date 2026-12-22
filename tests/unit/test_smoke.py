import pytest
from django.test import Client

from domain.servizio_previsioni import stato_dominio


def test_dominio_indipendente():
    assert stato_dominio() == "domain-ready"


@pytest.mark.django_db
def test_django_admin_raggiungibile():
    client = Client()
    response = client.get("/admin/login/")
    assert response.status_code == 200
