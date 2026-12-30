"""Firma, validación y JWKS del token de acceso."""
import base64
import json
import time

import jwt
import pytest

from accounts import tokens
from accounts.authentication import BearerAuthentication
from accounts.keys import get_signing_key
from tests.conftest import new_pem

USER_ID = "675f1a2b3c4d5e6f7a8b9c0d"


def b64(data):
    return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")


def signed(key=None, alg="RS256", drop=None, **changes):
    """Un token como los de Auth, pero con los claims o la firma cambiados."""
    now = int(time.time())
    claims = {"sub": USER_ID, "username": "ana_lectora", "roles": ["user"],
              "iss": "buks-auth", "aud": "buks", "iat": now, "exp": now + 900, **changes}
    claims.pop(drop, None)
    return jwt.encode(claims, key or get_signing_key().private_key, algorithm=alg)


@pytest.fixture
def call(anon, api):
    """Llama a una ruta protegida con el token que se le pase."""
    return lambda token: anon.get(f"{api}/users", {"ids": USER_ID}, HTTP_AUTHORIZATION=f"Bearer {token}")


def test_claims_y_cabecera_del_contrato():
    before = int(time.time())
    token = tokens.create_access_token(USER_ID, "ana_lectora", ["admin"])
    claims = jwt.decode(token, options={"verify_signature": False})
    assert before <= claims["iat"] <= time.time()
    assert claims == {"sub": USER_ID, "username": "ana_lectora", "roles": ["admin"], "iss": "buks-auth",
                      "aud": "buks", "iat": claims["iat"], "exp": claims["iat"] + 900}
    assert jwt.get_unverified_header(token) == {"alg": "RS256", "typ": "JWT", "kid": get_signing_key().kid}


def test_token_valido_identifica_al_usuario(rf, call):
    token = tokens.create_access_token(USER_ID, "ana_lectora", ["admin"])
    assert call(token).status_code == 200
    user, _ = BearerAuthentication().authenticate(rf.get("/", HTTP_AUTHORIZATION=f"Bearer {token}"))
    assert (user.id, user.username, user.roles) == (USER_ID, "ana_lectora", ("admin",))


@pytest.mark.parametrize("changes", [
    {"exp": int(time.time()) - 60},
    {"iss": "otro"},
    {"aud": "otro"},
    *({"drop": claim} for claim in tokens.CLAIMS),
], ids=str)
def test_claims_no_validos_401(call, changes):
    res = call(signed(**changes))
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"


def test_firma_de_otra_clave_401(call):
    assert call(signed(key=new_pem())).status_code == 401


def test_roles_cambiados_a_mano_401(call):
    header, payload, signature = signed().split(".")
    claims = jwt.decode(f"{header}.{payload}.{signature}", options={"verify_signature": False})
    assert call(f"{header}.{b64({**claims, 'roles': ['admin']})}.{signature}").status_code == 401


def test_solo_se_acepta_rs256(call):
    assert call(signed(key="x" * 32, alg="HS256")).status_code == 401
    _, payload, _ = signed().split(".")
    assert call(f"{b64({'alg': 'none', 'typ': 'JWT'})}.{payload}.").status_code == 401


def test_dummy_rechazado_en_produccion(call, settings):
    settings.ALLOW_DUMMY_TOKEN = False
    assert call("dummy-u-123").status_code == 401
    assert call(signed()).status_code == 200


def test_jwks_publico_y_sin_datos_privados(anon, api):
    res = anon.get(f"{api}/.well-known/jwks.json")
    assert res.status_code == 200
    assert res["Cache-Control"] == "public, max-age=3600"
    (key,) = res.json()["keys"]
    assert set(key) == {"kty", "use", "alg", "kid", "n", "e"}  # Ni d, ni p, ni q.


def test_otro_micro_valida_solo_con_el_jwks(anon, api):
    token = tokens.create_access_token(USER_ID, "ana_lectora", ["user"])
    keys = jwt.PyJWKSet.from_dict(anon.get(f"{api}/.well-known/jwks.json").json())
    key = keys[jwt.get_unverified_header(token)["kid"]]
    claims = jwt.decode(token, key, algorithms=["RS256"], audience="buks", issuer="buks-auth")
    assert claims["sub"] == USER_ID
