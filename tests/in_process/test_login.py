"""POST /login y el comando create_admin."""
from unittest import mock

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from accounts import services
from accounts.models import RefreshToken, User
from accounts.tokens import decode_access_token

pytestmark = pytest.mark.django_db

PASSWORD = "lecturas2026"


@pytest.fixture
def ana():
    return services.create_user("Ana", "ana@example.com", PASSWORD, roles=["user"])


@pytest.fixture
def login(anon, api):
    return lambda identifier, password=PASSWORD: anon.post(
        f"{api}/login", {"identifier": identifier, "password": password}, format="json")


@pytest.mark.parametrize("identifier", ["ana@example.com", "ANA@example.com", "Ana", "ana"])
def test_entra_con_email_o_usuario(ana, login, identifier):
    res = login(identifier)
    assert res.status_code == 200
    assert res["Cache-Control"] == "no-store"
    body = res.json()
    assert set(body) == {"accessToken", "tokenType", "expiresIn", "refreshToken", "refreshExpiresIn"}
    assert (body["tokenType"], body["expiresIn"], body["refreshExpiresIn"]) == ("Bearer", 900, 604800)
    claims = decode_access_token(body["accessToken"])
    assert (claims["sub"], claims["username"], claims["roles"]) == (str(ana.pk), "Ana", ["user"])


def test_el_token_del_login_sirve_en_una_ruta_protegida(ana, login, anon, api):
    token = login("ana").json()["accessToken"]
    res = anon.get(f"{api}/users", {"ids": str(ana.pk)}, HTTP_AUTHORIZATION=f"Bearer {token}")
    assert res.status_code == 200


def test_mismo_error_si_falla_el_usuario_o_la_contrasena(ana, login):
    responses = [login("ana", "otra-clave-1"), login("nadie"), login("nadie@example.com")]
    assert [r.status_code for r in responses] == [401] * 3
    assert len({r.content for r in responses}) == 1
    assert responses[0].json()["code"] == "INVALID_CREDENTIALS"


def test_sin_cuenta_tambien_se_calcula_un_hash(login):
    with mock.patch("accounts.services.make_password") as hasher:
        login("nadie")
    hasher.assert_called_once_with(PASSWORD)


def test_una_cuenta_eliminada_no_entra(ana, login):
    User.objects.update(status=User.Status.DELETED)
    assert login("ana").json()["code"] == "INVALID_CREDENTIALS"


def test_exigir_el_email_verificado(ana, login, settings):
    settings.REQUIRE_EMAIL_VERIFICATION = True
    res = login("ana")
    assert (res.status_code, res.json()["code"]) == (403, "EMAIL_NOT_VERIFIED")
    # Con la contraseña mal no se dice en qué estado está la cuenta.
    assert login("ana", "otra-clave-1").status_code == 401
    User.objects.update(status=User.Status.ACTIVE)
    assert login("ana").status_code == 200


@pytest.mark.parametrize("body", [{}, {"identifier": "ana"}, {"identifier": "ana", "password": "x", "otro": 1}])
def test_cuerpo_no_valido_422(anon, api, body):
    res = anon.post(f"{api}/login", body, format="json")
    assert (res.status_code, res.json()["code"]) == (422, "VALIDATION_ERROR")


def test_del_refresh_token_solo_se_guarda_el_hash(ana, login):
    tokens = [login("ana").json()["refreshToken"] for _ in range(2)]
    saved = list(RefreshToken.objects.all())
    assert {s.token_hash for s in saved} == {services.hash_refresh_token(t) for t in tokens}
    assert not {s.token_hash for s in saved} & set(tokens)
    assert len({s.session_id for s in saved}) == 2
    for s in saved:
        assert s.user_id == ana.pk and s.used_at is None
        assert 604700 < (s.expires_at - timezone.now()).total_seconds() <= 604800


def create_admin(*passwords, username="jefa", email="jefa@example.com"):
    with mock.patch("accounts.management.commands.create_admin.getpass", side_effect=passwords):
        call_command("create_admin", username=username, email=email)


def test_create_admin(login, settings):
    settings.REQUIRE_EMAIL_VERIFICATION = True  # Nace activa: entra aunque se exija verificar.
    create_admin(PASSWORD, PASSWORD)
    assert decode_access_token(login("jefa").json()["accessToken"])["roles"] == ["admin"]


@pytest.mark.parametrize(("passwords", "error"), [
    ((PASSWORD, "otra-clave-1"), "no coinciden"),
    (("corta", "corta"), "password"),
    ((PASSWORD, PASSWORD), "Ese nombre de usuario ya existe"),
])
def test_create_admin_con_errores(ana, passwords, error):
    with pytest.raises(CommandError, match=error):
        create_admin(*passwords, username="ana")
    assert User.objects.count() == 1
