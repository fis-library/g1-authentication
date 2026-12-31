"""De la cuenta al perfil público, por HTTP: registro, login y las tres consultas."""
import json
import os
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

pytestmark = pytest.mark.e2e

API = os.environ.get("BASE_URL", "http://localhost:8000") + "/api/v1/authentication"


def call(path, body=None, token=None):
    """GET, o POST si lleva cuerpo. Devuelve el código y el JSON."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    try:
        with urlopen(Request(f"{API}/{path}", data=data, headers=headers), timeout=10) as res:
            return res.status, json.load(res)
    except HTTPError as error:
        return error.code, json.load(error)


@pytest.fixture(scope="module")
def ana():
    """Una cuenta nueva en cada ejecución: la base no se vacía entre una y otra."""
    username = f"Ana_{uuid.uuid4().hex[:12]}"
    status, account = call("register", {"username": username, "email": f"{username}@example.com",
                                        "password": "lecturas2026", "acceptedTerms": True})
    assert status == 201
    return account


@pytest.fixture(scope="module")
def token(ana):
    status, tokens = call("login", {"identifier": ana["username"], "password": "lecturas2026"})
    assert status == 200
    return tokens["accessToken"]


def test_nombre_y_avatar_por_ids(ana, token):
    status, body = call(f"users?ids={'0' * 24},{ana['id']}", token=token)
    assert status == 200
    assert body == {
        "items": [{"id": ana["id"], "username": ana["username"], "avatarUrl": None, "deleted": False}],
        "total": 1, "limit": 50, "offset": 0,
    }


def test_perfil_por_nombre_y_por_id(ana, token):
    status, body = call(f"users?username={ana['username'].lower()}", token=token)
    assert (status, body["total"]) == (200, 1)
    (profile,) = body["items"]
    assert set(profile) == {"id", "username", "avatar", "bio", "memberSince"}
    assert profile["username"] == ana["username"]
    assert call(f"users/{ana['id']}", token=token) == (200, profile)


def test_errores(ana, token):
    status, body = call("users", token=token)
    assert (status, body["code"]) == (400, "INVALID_FILTER")
    status, body = call(f"users/{'0' * 24}", token=token)
    assert (status, body["code"]) == (404, "USER_NOT_FOUND")


@pytest.mark.parametrize("prefix", [None, "dummy-"])
def test_hace_falta_un_jwt(ana, prefix):
    status, body = call(f"users/{ana['id']}", token=prefix and prefix + ana["id"])
    assert (status, body["code"]) == (401, "UNAUTHORIZED")
