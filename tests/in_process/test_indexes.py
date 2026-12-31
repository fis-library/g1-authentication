"""Las búsquedas por campos únicos usan un índice, no recorren toda la colección."""
import json

import pytest
from django.db.models import QuerySet

from accounts import services
from accounts.models import RefreshToken, User

pytestmark = pytest.mark.django_db


def winning_plan(queryset):
    plan = json.loads(queryset.explain())
    if "stages" in plan:  # Al ordenar, MongoDB pone la búsqueda en la primera etapa.
        plan = plan["stages"][0]["$cursor"]
    return json.dumps(plan["queryPlanner"]["winningPlan"])


def assert_uses_index(plan, field):
    assert "COLLSCAN" not in plan
    assert '"stage": "IXSCAN"' in plan
    assert f'"keyPattern": {{"{field}": 1}}' in plan


def test_find_by_username_usa_el_indice(monkeypatch):
    # La consulta de verdad: first() ordena por id y se queda con uno.
    monkeypatch.setattr(QuerySet, "first", lambda queryset: winning_plan(queryset.order_by("pk")[:1]))
    assert_uses_index(services.find_by_username("ana"), "username_key")


@pytest.mark.parametrize(("model", "field"), [
    (User, "username_key"), (User, "email"), (RefreshToken, "token_hash"),
])
def test_buscar_por_un_campo_unico_usa_el_indice(model, field):
    assert_uses_index(winning_plan(model.objects.filter(**{field: "x"})), field)
