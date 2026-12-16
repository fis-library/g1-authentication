from accounts.fixtures import ANA_ID, DELETED_ID, MACONDO_ID, PEPE_ID
from tests.conftest import PREFIX

UNKNOWN_ID = "675a1f0c2b9e4a00123456ff"


def test_me_con_la_forma_del_contrato(auth_client):
    r = auth_client.get(f"{PREFIX}/users/me")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"id", "username", "email", "pendingEmail", "bio", "avatar", "authMethods",
                         "roles", "status", "memberSince", "plan"}
    assert body["id"] == ANA_ID and body["status"] == "ACTIVE" and body["roles"] == ["user"]
    assert body["avatar"]["type"] == "upload"


def test_users_por_ids(auth_client):
    r = auth_client.get(f"{PREFIX}/users?ids={ANA_ID},{DELETED_ID},{UNKNOWN_ID}")
    assert r.status_code == 200
    body = r.json()
    assert (body["total"], body["limit"], body["offset"]) == (2, 50, 0)
    ana, borrado = body["items"]
    assert set(ana) == {"id", "username", "avatarUrl", "deleted"} and ana["deleted"] is False
    assert borrado == {"id": DELETED_ID, "username": None, "avatarUrl": None, "deleted": True}


def test_users_por_username(auth_client):
    body = auth_client.get(f"{PREFIX}/users?username=lectora_macondo").json()
    assert body["items"][0]["id"] == MACONDO_ID and body["limit"] == 1
    assert auth_client.get(f"{PREFIX}/users?username=nadie").json()["items"] == []


def test_users_filtros_invalidos(auth_client):
    def code(query):
        r = auth_client.get(f"{PREFIX}/users{query}")
        return r.status_code, r.json()["code"]

    assert code("") == (400, "INVALID_FILTER")
    assert code(f"?ids={ANA_ID}&username=b") == (400, "INVALID_FILTER")
    assert code("?ids=u-123") == (400, "INVALID_PARAMETER")
    many = ",".join(f"{i:024x}" for i in range(51))
    assert code(f"?ids={many}") == (400, "TOO_MANY_IDS")


def test_perfil_publico(auth_client):
    basic = auth_client.get(f"{PREFIX}/users/{PEPE_ID}").json()
    assert basic["avatar"]["type"] == "initials" and basic["bio"] is None
    r = auth_client.get(f"{PREFIX}/users/{UNKNOWN_ID}")
    assert r.status_code == 404 and r.json()["code"] == "USER_NOT_FOUND"
    r = auth_client.get(f"{PREFIX}/users/{DELETED_ID}")
    assert r.status_code == 410 and r.json()["code"] == "USER_DELETED"


VALID = {"username": "nuevo_lector", "email": "nuevo@example.com", "password": "secreta123", "acceptedTerms": True}


def test_registro(client):
    r = client.post(f"{PREFIX}/register", VALID, format="json")
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {"id", "username", "email", "status", "createdAt"}
    assert body["status"] == "PENDING_VERIFICATION"
    assert r.headers["Location"] == f"{PREFIX}/users/{body['id']}"


def test_registro_errores(client):
    cases = [
        ({"password": "corta"}, 422, "WEAK_PASSWORD"),
        ({"username": "x"}, 422, "INVALID_USERNAME"),
        ({"acceptedTerms": False}, 422, "TERMS_NOT_ACCEPTED"),
        ({"email": "no-es-email"}, 422, "VALIDATION_ERROR"),
        ({"email": "ana.lectora@gmail.com"}, 409, "EMAIL_TAKEN"),
        ({"username": "ana_lectora"}, 409, "USERNAME_TAKEN"),
    ]
    for change, code, error in cases:
        r = client.post(f"{PREFIX}/register", {**VALID, **change}, format="json")
        assert (r.status_code, r.json()["code"]) == (code, error), change


def test_validation_error_con_details_en_camel_case(client):
    r = client.post(f"{PREFIX}/register", {"username": "a"}, format="json")
    assert r.status_code == 422
    assert "acceptedTerms" in r.json()["details"]


def test_login_refresh_logout(client):
    r = client.post(f"{PREFIX}/login", {"identifier": "ana_lectora", "password": "x"}, format="json")
    assert r.status_code == 200
    tokens = r.json()
    assert set(tokens) == {"accessToken", "tokenType", "expiresIn", "refreshToken", "refreshExpiresIn"}
    assert tokens["accessToken"] == f"dummy-{ANA_ID}" and tokens["expiresIn"] == 900

    r = client.post(f"{PREFIX}/refresh", {"refreshToken": tokens["refreshToken"]}, format="json")
    assert r.status_code == 200 and r.json()["accessToken"] == f"dummy-{ANA_ID}"

    bad = client.post(f"{PREFIX}/refresh", {"refreshToken": "otro"}, format="json")
    assert bad.status_code == 401 and bad.json()["code"] == "INVALID_REFRESH_TOKEN"

    assert client.post(f"{PREFIX}/logout", {"refreshToken": "lo-que-sea"}, format="json").status_code == 204
    assert client.post(f"{PREFIX}/logout", {}, format="json").status_code == 422


def test_login_errores(client):
    r = client.post(f"{PREFIX}/login", {"identifier": "nadie", "password": "x"}, format="json")
    assert r.status_code == 401 and r.json()["code"] == "INVALID_CREDENTIALS"
    r = client.post(f"{PREFIX}/login", {"identifier": "sin_verificar", "password": "x"}, format="json")
    assert r.status_code == 403 and r.json()["code"] == "EMAIL_NOT_VERIFIED"


def test_logout_all_necesita_token(client, auth_client):
    assert client.post(f"{PREFIX}/logout-all").status_code == 401
    assert auth_client.post(f"{PREFIX}/logout-all").status_code == 204


def test_pricing_suscripcion_y_token(client, auth_client):
    pricing = client.get(f"{PREFIX}/pricing").json()
    assert set(pricing) == {"version", "currency", "plans", "addOns", "features"}
    assert [p["name"] for p in pricing["plans"]] == ["BASIC", "MEDIUM", "ADVANCED"]
    assert {"displayName", "valueType", "highlighted"} <= set(pricing["features"][0])
    assert "catalogue.monthlyBookAdditions" in pricing["plans"][0]["features"]  # claves sin camelizar

    sub = auth_client.get(f"{PREFIX}/users/me/subscription").json()
    assert sub["plan"] == "MEDIUM" and sub["status"] == "ACTIVE"
    assert sub["addOns"] == {"notifications.telegramBot": 1}
    assert sub["billing"]["monthlyTotal"] == 3.98
    assert sub["usage"][0] == {"feature": "catalogue.monthlyBookAdditions", "section": "catalogue",
                               "used": 1, "limit": 3, "period": "MONTHLY"}

    token = auth_client.get(f"{PREFIX}/users/me/pricing-token").json()
    assert token["pricingToken"].count(".") == 2 and token["expiresAt"].endswith("Z")
