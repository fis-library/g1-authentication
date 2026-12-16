from unittest import mock

from tests.conftest import PREFIX


def test_health_ok_sin_tocar_la_bd(client):
    with mock.patch("core.views.check_mongodb") as check:
        r = client.get(f"{PREFIX}/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    check.assert_not_called()


def test_ready_ok_cuando_mongo_responde(client):
    with mock.patch("core.views.check_mongodb"):
        r = client.get(f"{PREFIX}/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_ready_503_cuando_mongo_falla(client):
    with mock.patch("core.views.check_mongodb", side_effect=Exception("sin conexión")):
        r = client.get(f"{PREFIX}/ready")
    assert r.status_code == 503
    body = r.json()
    assert body["code"] == "NOT_READY"
    assert body["details"] == {"checks": {"mongodb": "down"}}


def test_openapi_y_docs(client):
    schema = client.get(f"{PREFIX}/openapi.json")
    assert schema.status_code == 200
    assert f"{PREFIX}/users/me" in schema.json()["paths"]
    assert client.get(f"{PREFIX}/docs").status_code == 200


def test_ruta_inexistente_con_formato_de_error(client):
    r = client.get(f"{PREFIX}/no-existe")
    assert r.status_code == 404
    assert r.json()["code"] == "NOT_FOUND"
