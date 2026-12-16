ANA = "675a1f0c2b9e4a0012345601"
PEPE = "675a1f0c2b9e4a0012345603"
DELETED = "675a1f0c2b9e4a0012345699"


def test_ids_devuelve_uno_por_id_en_el_orden_pedido(client, api):
    other = "0" * 24
    res = client.get(f"{api}/users", {"ids": f"{PEPE},{other},{ANA}"})
    assert res.status_code == 200
    body = res.json()
    assert set(body) == {"items", "total", "limit", "offset"}
    assert [u["id"] for u in body["items"]] == [PEPE, other, ANA]
    assert body["total"] == 3
    assert body["limit"] == 50 and body["offset"] == 0


def test_resumen_en_camel_case(client, api):
    items = client.get(f"{api}/users", {"ids": f"{ANA},{PEPE}"}).json()["items"]
    assert items[0] == {
        "id": ANA,
        "username": "ana_lectora",
        "avatarUrl": f"https://cdn.buks.example/avatars/{ANA}.jpg",
        "deleted": False,
    }
    assert items[1]["avatarUrl"] is None


def test_cuenta_eliminada(client, api):
    item = client.get(f"{api}/users", {"ids": DELETED}).json()["items"][0]
    assert item == {"id": DELETED, "username": None, "avatarUrl": None, "deleted": True}


def test_ids_obligatorio(client, api):
    res = client.get(f"{api}/users")
    assert res.status_code == 400
    body = res.json()
    assert body["code"] == "INVALID_PARAMETER"
    assert "ids" in body["details"]


def test_id_desconocido_devuelve_lector_inventado(client, api):
    """Los ids de los tokens dummy de otros grupos (p. ej. u-123) también tienen nombre."""
    items = client.get(f"{api}/users", {"ids": "u-123,675a1f0c2b9e4a00123456ab"}).json()["items"]
    assert items == [
        {"id": "u-123", "username": "lector_u_123", "avatarUrl": None, "deleted": False},
        {"id": "675a1f0c2b9e4a00123456ab", "username": "lector_3456ab", "avatarUrl": None, "deleted": False},
    ]


def test_lector_inventado_es_estable(client, api):
    first = client.get(f"{api}/users", {"ids": "u-123"}).json()
    assert client.get(f"{api}/users", {"ids": "u-123"}).json() == first


def test_ids_mal_formados_400(client, api):
    res = client.get(f"{api}/users", {"ids": "u 123,ok"})
    assert res.status_code == 400
    body = res.json()
    assert body["code"] == "INVALID_PARAMETER"
    assert body["details"] == {"ids": ["u 123"]}


def test_ids_como_mucho_50(client, api):
    ids = ",".join(f"{i:024x}" for i in range(51))
    res = client.get(f"{api}/users", {"ids": ids})
    assert res.status_code == 400
    assert res.json()["code"] == "TOO_MANY_IDS"
