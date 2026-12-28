"""POST /refresh, /logout y /logout-all."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import connection
from django.utils import timezone

from accounts import services
from accounts.models import RefreshToken, User
from accounts.tokens import decode_access_token

pytestmark = pytest.mark.django_db


@pytest.fixture
def ana():
    return services.create_user("Ana", "ana@example.com", "lecturas2026", roles=["user"])


@pytest.fixture
def new_session(ana):
    """Abre una sesión y devuelve su refresh token."""
    return lambda user=ana: services.open_session(user)["refresh_token"]


@pytest.fixture
def refresh(anon, api):
    return lambda token: anon.post(f"{api}/refresh", {"refreshToken": token}, format="json")


@pytest.fixture
def logout(anon, api):
    return lambda token: anon.post(f"{api}/logout", {"refreshToken": token}, format="json")


@pytest.fixture
def logout_all(anon, api):
    return lambda token: anon.post(f"{api}/logout-all", HTTP_AUTHORIZATION=f"Bearer {token}")


def used_ago(token, seconds):
    """Hace como si el token se hubiera usado hace `seconds` segundos."""
    changed = RefreshToken.objects.filter(token_hash=services.hash_refresh_token(token)).update(
        used_at=timezone.now() - timedelta(seconds=seconds))
    assert changed == 1


def assert_invalid(res):
    assert (res.status_code, res.json()["code"]) == (401, "INVALID_REFRESH_TOKEN")


# --- refresh --------------------------------------------------------------------


def test_cambia_el_refresh_token_por_un_par_nuevo(ana, new_session, refresh):
    old = new_session()
    res = refresh(old)
    assert res.status_code == 200
    assert res["Cache-Control"] == "no-store"
    body = res.json()
    assert set(body) == {"accessToken", "tokenType", "expiresIn", "refreshToken", "refreshExpiresIn"}
    assert body["refreshToken"] != old
    assert decode_access_token(body["accessToken"])["sub"] == str(ana.pk)
    # Sigue siendo la misma sesión, y el nuevo también sirve.
    assert len(set(RefreshToken.objects.values_list("session_id", flat=True))) == 1
    assert refresh(body["refreshToken"]).status_code == 200


def test_el_token_nuevo_lleva_los_roles_actuales(ana, new_session, refresh):
    token = new_session()
    User.objects.update(roles=["user", "admin"])
    assert decode_access_token(refresh(token).json()["accessToken"])["roles"] == ["user", "admin"]


def test_cada_renovacion_da_otros_7_dias(new_session, refresh):
    token = new_session()
    RefreshToken.objects.update(expires_at=timezone.now() + timedelta(minutes=1))
    new = refresh(token).json()["refreshToken"]
    saved = RefreshToken.objects.get(token_hash=services.hash_refresh_token(new))
    assert 604700 < (saved.expires_at - timezone.now()).total_seconds() <= 604800


@pytest.mark.parametrize("token", ["rt_inventado", "ñ", "x" * 5000])
def test_un_token_que_no_existe_401(refresh, token):
    assert_invalid(refresh(token))


def test_un_token_caducado_401(new_session, refresh):
    token = new_session()
    RefreshToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert_invalid(refresh(token))


def test_repetirlo_dentro_del_margen_vale(new_session, refresh):
    token = new_session()
    first = refresh(token).json()["refreshToken"]
    used_ago(token, 8)
    second = refresh(token).json()["refreshToken"]
    assert first != second
    assert [refresh(t).status_code for t in (first, second)] == [200, 200]


def test_repetirlo_no_alarga_el_margen(new_session, refresh):
    token = new_session()
    refresh(token)
    used_ago(token, 8)
    before = RefreshToken.objects.get(token_hash=services.hash_refresh_token(token)).used_at
    refresh(token)
    assert RefreshToken.objects.get(token_hash=services.hash_refresh_token(token)).used_at == before


def test_reutilizarlo_despues_cierra_todas_las_sesiones_de_esa_cuenta(new_session, refresh):
    luis = services.create_user("Luis", "luis@example.com", "lecturas2026", roles=["user"])
    stolen, other_device, from_luis = new_session(), new_session(), new_session(luis)
    current = refresh(stolen).json()["refreshToken"]
    used_ago(stolen, 11)
    assert_invalid(refresh(stolen))
    assert_invalid(refresh(current))
    assert_invalid(refresh(other_device))
    assert refresh(from_luis).status_code == 200


def test_una_cuenta_que_ya_no_puede_entrar_no_renueva(new_session, refresh, settings):
    token = new_session()
    settings.REQUIRE_EMAIL_VERIFICATION = True
    assert_invalid(refresh(token))
    User.objects.update(status=User.Status.DELETED)
    settings.REQUIRE_EMAIL_VERIFICATION = False
    assert_invalid(refresh(token))


@pytest.mark.django_db(transaction=True)
def test_varias_renovaciones_a_la_vez_valen_todas(new_session, refresh, monkeypatch):
    # Todas leen el token sin usar antes de que ninguna lo marque.
    token, threads = new_session(), 4
    all_read = Barrier(threads, timeout=30)
    can_enter = services._can_enter
    monkeypatch.setattr(services, "_can_enter", lambda user: all_read.wait() >= 0 and can_enter(user))

    def renew(_):
        try:
            return services.refresh_session(token)["refresh_token"]
        finally:
            connection.close()

    with ThreadPoolExecutor(threads) as pool:
        new = list(pool.map(renew, range(threads)))
    monkeypatch.undo()
    assert len(set(new)) == threads
    assert [refresh(t).status_code for t in new] == [200] * threads


@pytest.mark.parametrize("moment", ["antes", "después"])
@pytest.mark.parametrize("close", ["logout", "logout-all"])
def test_cerrar_sesion_mientras_se_renueva(ana, new_session, refresh, monkeypatch, close, moment):
    token = new_session()
    open_session = services.open_session

    def open_while_closing(*args):
        def close_now():
            services.logout(token) if close == "logout" else services.close_all_sessions(ana.pk)

        if moment == "antes":
            close_now()
        tokens = open_session(*args)
        if moment == "después":
            close_now()
        return tokens

    monkeypatch.setattr(services, "open_session", open_while_closing)
    assert_invalid(refresh(token))
    assert not RefreshToken.objects.exists()


# --- logout ---------------------------------------------------------------------


def test_logout_cierra_solo_esa_sesion(new_session, refresh, logout):
    old, other_device = new_session(), new_session()
    current = refresh(old).json()["refreshToken"]
    res = logout(current)
    assert (res.status_code, res.content) == (204, b"")
    assert_invalid(refresh(current))
    assert_invalid(refresh(old))  # Sin tomarlo por un robo: la otra sesión sigue abierta.
    assert refresh(other_device).status_code == 200


def test_logout_repetido_o_de_un_token_que_no_existe_204(new_session, logout):
    token = new_session()
    assert [logout(t).status_code for t in (token, token, "rt_inventado")] == [204] * 3


def test_logout_no_mira_el_jwt(new_session, anon, api):
    res = anon.post(f"{api}/logout", {"refreshToken": new_session()}, format="json",
                    HTTP_AUTHORIZATION="Bearer caducado")
    assert res.status_code == 204


def test_logout_all_cierra_todas_las_del_usuario(ana, new_session, refresh, logout_all):
    luis = services.create_user("Luis", "luis@example.com", "lecturas2026", roles=["user"])
    mine, from_luis = [new_session(), new_session()], new_session(luis)
    res = logout_all(services.open_session(ana)["access_token"])
    assert (res.status_code, res.content) == (204, b"")
    for token in mine:
        assert_invalid(refresh(token))
    assert refresh(from_luis).status_code == 200


def test_logout_all_pide_un_jwt(new_session, anon, api, logout_all):
    token = new_session()
    assert anon.post(f"{api}/logout-all").status_code == 401
    assert logout_all(token).status_code == 401  # El refresh token no vale como JWT.
    assert RefreshToken.objects.count() == 1


def test_logout_all_con_el_token_dummy_no_hace_nada(new_session, client, api):
    new_session()
    assert client.post(f"{api}/logout-all").status_code == 204
    assert RefreshToken.objects.count() == 1


# --- Común ----------------------------------------------------------------------


@pytest.mark.parametrize("path", ["refresh", "logout"])
@pytest.mark.parametrize("body", [{}, {"refreshToken": ""}, {"refreshToken": None}, {"refreshToken": ["a"]},
                                  {"refreshToken": "rt_x", "otro": 1}, []])
def test_cuerpo_no_valido_422(anon, api, path, body):
    res = anon.post(f"{api}/{path}", body, format="json")
    assert (res.status_code, res.json()["code"]) == (422, "VALIDATION_ERROR")


def test_caracteres_que_no_se_pueden_codificar_422(anon, api):
    res = anon.post(f"{api}/refresh", r'{"refreshToken": "\ud800"}', content_type="application/json")
    assert (res.status_code, res.json()["code"]) == (422, "VALIDATION_ERROR")


def test_mongo_borra_solo_los_tokens_caducados():
    index = connection.database["refresh_tokens"].index_information()["refresh_tokens_ttl"]
    assert index["key"] == [("expires_at", 1)]
    assert index["expireAfterSeconds"] == 0
