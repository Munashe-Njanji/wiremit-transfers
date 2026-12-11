import pytest
from fastapi.testclient import TestClient

from app.application.services.transfer_service import TransferService
from app.main import create_app
from tests.fakes import FakeUnitOfWork, Store


@pytest.fixture()
def store():
    return Store()


@pytest.fixture()
def service(store):
    return TransferService(lambda: FakeUnitOfWork(store))


@pytest.fixture()
def client(store):
    app = create_app(lambda: FakeUnitOfWork(store=store))
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
