import pytest

from tests.conftest import PREFIX

PROTECTED = ["/users/me", "/users?ids=x", "/users/x", "/users/me/subscription", "/users/me/pricing-token"]


@pytest.mark.parametrize("path", PROTECTED)
def test_401_sin_token(client, path):
    r = client.get(f"{PREFIX}{path}")
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHORIZED"
    assert r.headers["WWW-Authenticate"].startswith("Bearer")


@pytest.mark.parametrize("header", ["Bearer abc", "Bearer dummy-", "Token dummy-1", "Bearer dummy-refresh-1"])
def test_401_con_token_no_valido(client, header):
    r = client.get(f"{PREFIX}/users/me", HTTP_AUTHORIZATION=header)
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHORIZED"


def test_bearer_dummy_identifica_al_usuario(client):
    r = client.get(f"{PREFIX}/users/me", HTTP_AUTHORIZATION="Bearer dummy-u-999")
    assert r.status_code == 200
    assert r.json()["id"] == "u-999"


def test_pricing_es_publico(client):
    assert client.get(f"{PREFIX}/pricing").status_code == 200
