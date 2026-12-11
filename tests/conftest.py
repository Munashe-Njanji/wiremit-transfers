import pytest

from app.application.services.transfer_service import TransferService
from tests.fakes import FakeUnitOfWork, Store


@pytest.fixture()
def store():
    return Store()


@pytest.fixture()
def service(store):
    return TransferService(lambda: FakeUnitOfWork(store))


