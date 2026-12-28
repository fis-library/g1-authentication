"""POST /register."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, local

import pytest
from django.db import connection
from django.utils import timezone

from accounts import services
from accounts.errors import ApiError
from accounts.models import User

pytestmark = pytest.mark.django_db

ANA = {"username": "Ana_Lectora", "email": "Ana@Example.com", "password": "lecturas2026", "acceptedTerms": True}


@pytest.fixture
def register(anon, api):
    return lambda **changes: anon.post(f"{api}/register", {**ANA, **changes}, format="json")


def test_crea_la_cuenta(register, api):
    before = timezone.now()
    res = register()
    assert res.status_code == 201
    user = User.objects.get()
    body = res.json()
    assert res["Location"] == f"{api}/users/{user.pk}"
    assert body.pop("createdAt").endswith("Z")
    assert body == {"id": str(user.pk), "username": "Ana_Lectora", "email": "ana@example.com",
                    "status": "PENDING_VERIFICATION"}
    assert user.roles == ["user"]
    assert (user.terms_accepted_at - before).total_seconds() > -1


def test_la_contrasena_se_guarda_cifrada(register):
    register()
    user = User.objects.get()
    assert ANA["password"] not in user.password
    assert user.check_password(ANA["password"])


@pytest.mark.parametrize(("changes", "code"), [
    ({"password": "corta1"}, "WEAK_PASSWORD"),
    ({"password": "sinnumeros"}, "WEAK_PASSWORD"),
    ({"username": "a"}, "INVALID_USERNAME"),
    ({"username": "con espacios"}, "INVALID_USERNAME"),
    ({"username": "ana@casa"}, "INVALID_USERNAME"),
    ({"acceptedTerms": False}, "TERMS_NOT_ACCEPTED"),
    ({"acceptedTerms": "yes"}, "TERMS_NOT_ACCEPTED"),
    ({"email": "no-es-un-email"}, "VALIDATION_ERROR"),
    ({"username": "a", "password": "x"}, "VALIDATION_ERROR"),
    ({"roles": ["admin"]}, "VALIDATION_ERROR"),
])
def test_datos_no_validos_422(register, changes, code):
    res = register(**changes)
    assert res.status_code == 422
    assert res.json()["code"] == code
    assert set(res.json()["details"]) == set(changes)
    assert not User.objects.exists()


def test_faltan_campos_422(anon, api):
    res = anon.post(f"{api}/register", {}, format="json")
    assert res.status_code == 422
    assert res.json()["code"] == "VALIDATION_ERROR"
    assert set(res.json()["details"]) == set(ANA)


@pytest.mark.parametrize("body", [[], "texto", None])
def test_un_cuerpo_que_no_es_un_objeto_422(anon, api, body):
    assert anon.post(f"{api}/register", body, format="json").status_code == 422


@pytest.mark.parametrize(("changes", "code"), [
    ({"username": "otra", "email": "ANA@example.com"}, "EMAIL_TAKEN"),
    ({"username": "ana_LECTORA", "email": "otra@example.com"}, "USERNAME_TAKEN"),
])
def test_repetidos_sin_distinguir_mayusculas_409(register, changes, code):
    register()
    res = register(**changes)
    assert res.status_code == 409
    assert res.json()["code"] == code
    assert User.objects.count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(("username", "email", "code"), [
    ("ana", "ana{}@example.com", "USERNAME_TAKEN"),
    ("ana{}", "ana@example.com", "EMAIL_TAKEN"),
])
def test_registros_a_la_vez_crean_una_sola_cuenta(monkeypatch, username, email, code):
    # Nadie guarda hasta que todos han visto libres el nombre y el email: así la carrera se da siempre.
    threads = 8
    all_checked = Barrier(threads, timeout=30)
    thread = local()
    check_not_taken = services._check_not_taken

    def check_and_wait(*args):
        check_not_taken(*args)
        if not hasattr(thread, "waited"):
            thread.waited = True
            all_checked.wait()

    monkeypatch.setattr(services, "_check_not_taken", check_and_wait)

    def create(i):
        try:
            services.create_user(username.format(i), email.format(i), "lecturas2026", roles=["user"])
            return "creada"
        except ApiError as exc:
            return exc.code
        finally:
            connection.close()

    with ThreadPoolExecutor(threads) as pool:
        results = list(pool.map(create, range(threads)))
    assert sorted(results) == sorted([code] * (threads - 1) + ["creada"])
    assert User.objects.count() == 1
