import pytest
from rest_framework.test import APIClient

from accounts.fixtures import ANA_ID

PREFIX = "/api/v1/authentication"


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def auth_client():
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer dummy-{ANA_ID}")
    return c
