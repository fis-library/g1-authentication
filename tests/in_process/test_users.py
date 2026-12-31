"""GET /users (?ids= y ?username=) y GET /users/{userId}."""
import pytest

from accounts import services
from accounts.models import User

pytestmark = pytest.mark.django_db

UNKNOWN = "0" * 24


def create(username, status=User.Status.ACTIVE, roles=("user",)):
    return services.create_user(username, f"{username}@privado.example", "lecturas2026", status=status,
                                roles=list(roles))


@pytest.fixture
def ana():
    return create("Ana_Lectora")


@pytest.fixture
def pepe():
    return create("pepe", status=User.Status.PENDING_VERIFICATION)


@pytest.fixture
def deleted():
    return create("borrada", status=User.Status.DELETED)


@pytest.fixture
def by_ids(client, api):
    return lambda *ids: client.get(f"{api}/users", {"ids": ",".join(str(i) for i in ids)})


@pytest.fixture
def by_username(client, api):
    return lambda username: client.get(f"{api}/users", {"username": username})


@pytest.fixture
def profile(client, api):
    return lambda user_id: client.get(f"{api}/users/{user_id}")


def summary(user):
    return {"id": str(user.pk), "username": user.username, "avatarUrl": None, "deleted": False}


def public_profile(user):
    user.refresh_from_db()  # MongoDB guarda la fecha con milisegundos.
    return {
        "id": str(user.pk),
        "username": user.username,
        "avatar": {"type": "initials"},
        "bio": None,
        "memberSince": user.created_at.isoformat().replace("+00:00", "Z"),
    }


def assert_error(res, status, code):
    assert (res.status_code, res.json()["code"]) == (status, code)


# --- ?ids= ------------------------------------------------------------------------


def test_ids_en_el_orden_pedido(by_ids, ana, pepe):
    res = by_ids(pepe.pk, ana.pk)
    assert res.status_code == 200
    assert res.json() == {"items": [summary(pepe), summary(ana)], "total": 2, "limit": 50, "offset": 0}


def test_ids_que_no_existen_se_omiten(by_ids, ana):
    body = by_ids(UNKNOWN, ana.pk).json()
    assert (body["items"], body["total"]) == ([summary(ana)], 1)
    assert by_ids(UNKNOWN).json() == {"items": [], "total": 0, "limit": 50, "offset": 0}


def test_ids_repetidos_salen_una_vez(by_ids, ana, pepe):
    assert by_ids(pepe.pk, ana.pk, pepe.pk).json()["items"] == [summary(pepe), summary(ana)]


def test_ids_de_una_cuenta_eliminada(by_ids, deleted):
    assert by_ids(deleted.pk).json()["items"] == [
        {"id": str(deleted.pk), "username": None, "avatarUrl": None, "deleted": True}]


def test_50_ids_en_una_sola_consulta(by_ids, django_assert_num_queries):
    users = User.objects.bulk_create([
        User(username=f"u{i}", username_key=f"u{i}", email=f"u{i}@privado.example", roles=["user"])
        for i in range(50)])
    ids = [str(user.pk) for user in reversed(users)]
    with django_assert_num_queries(1):
        res = by_ids(*ids)
    assert [item["id"] for item in res.json()["items"]] == ids


def test_mas_de_50_ids_400(by_ids):
    assert_error(by_ids(*(f"{i:024x}" for i in range(51))), 400, "TOO_MANY_IDS")


@pytest.mark.parametrize("bad", ["u-123", "675F1A2B3C4D5E6F7A8B9C0D", "0" * 23, "0" * 25])
def test_ids_mal_formados_400(by_ids, bad):
    res = by_ids(UNKNOWN, bad)
    assert_error(res, 400, "INVALID_PARAMETER")
    assert res.json()["details"] == {"ids": [bad]}


@pytest.mark.parametrize("empty", ["", ",", " "])
def test_ids_vacio_400(by_ids, empty):
    assert_error(by_ids(empty), 400, "INVALID_PARAMETER")


# --- ?username= -------------------------------------------------------------------


@pytest.mark.parametrize("written", ["Ana_Lectora", "ana_lectora", "ANA_LECTORA"])
def test_username_sin_distinguir_mayusculas(by_username, ana, written):
    res = by_username(written)
    assert res.status_code == 200
    assert res.json() == {"items": [public_profile(ana)], "total": 1, "limit": 1, "offset": 0}


@pytest.mark.parametrize("username", ["nadie", "Ana", "borrada"])
def test_username_que_no_existe_o_eliminado(by_username, ana, deleted, username):
    res = by_username(username)
    assert res.status_code == 200
    assert res.json() == {"items": [], "total": 0, "limit": 1, "offset": 0}


@pytest.mark.parametrize("username", ["", "ab", "a" * 21, "ana lectora", "ana@privado.example", "ana\n"])
def test_username_no_valido_400(by_username, username):
    assert_error(by_username(username), 400, "INVALID_PARAMETER")


# --- Filtros ----------------------------------------------------------------------


@pytest.mark.parametrize("filters", [
    {}, {"limit": 10}, {"ids": UNKNOWN, "username": "ana"},
    {"ids": [UNKNOWN, "1" * 24]}, {"username": ["ana", "pepe"]},
])
def test_hace_falta_un_solo_filtro(client, api, filters):
    assert_error(client.get(f"{api}/users", filters), 400, "INVALID_FILTER")


# --- /users/{userId} --------------------------------------------------------------


def test_perfil_publico(profile, ana):
    res = profile(ana.pk)
    assert res.status_code == 200
    assert res.json() == public_profile(ana)


@pytest.mark.parametrize("user_id", [UNKNOWN, "u-123", "me"])
def test_perfil_que_no_existe_404(profile, user_id):
    assert_error(profile(user_id), 404, "USER_NOT_FOUND")


def test_perfil_de_una_cuenta_eliminada_410(profile, deleted):
    assert_error(profile(deleted.pk), 410, "USER_DELETED")


def test_perfil_pide_token(anon, api, ana):
    assert_error(anon.get(f"{api}/users/{ana.pk}"), 401, "UNAUTHORIZED")


# --- Privacidad -------------------------------------------------------------------


@pytest.mark.parametrize("status", User.Status.values)
def test_nunca_salen_datos_privados(by_ids, by_username, profile, status):
    user = create("secreta", status=status, roles=["user", "admin"])
    for res in (by_ids(user.pk), by_username("secreta"), profile(user.pk)):
        text = res.content.decode()
        for private in ("privado.example", user.password, "admin", "PENDING_VERIFICATION", "ACTIVE"):
            assert private not in text


def test_el_email_y_la_contrasena_no_se_leen_de_la_base(ana):
    for user in (services.get_users([str(ana.pk)])[0], services.find_by_username("ana_lectora"),
                 services.get_public_user(ana.pk)):
        assert {"email", "password", "roles"} <= user.get_deferred_fields()


def test_las_cuentas_sin_verificar_son_visibles(by_ids, by_username, profile, pepe):
    assert by_ids(pepe.pk).json()["items"] == [summary(pepe)]
    assert by_username("pepe").json()["items"] == [public_profile(pepe)]
    assert profile(pepe.pk).json() == public_profile(pepe)
