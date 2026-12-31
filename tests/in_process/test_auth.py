import pytest

ANA = "675a1f0c2b9e4a0012345601"


def test_users_pide_token(anon, api):
    res = anon.get(f"{api}/users", {"ids": ANA})
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"
    assert res["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("header", ["Bearer", "Bearer abc", "Basic abc", f"Bearer dummy-{ANA}"])
def test_token_no_valido_401(anon, api, header):
    res = anon.get(f"{api}/users", {"ids": ANA}, HTTP_AUTHORIZATION=header)
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"
