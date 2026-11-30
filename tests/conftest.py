import pytest

from hospital import config, security
from hospital.auth import User
from hospital.db import init_db


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Give every test its own database and encryption key."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "KEY_PATH", tmp_path / "secret.key")
    monkeypatch.delenv(config.FERNET_KEY_ENV, raising=False)
    security.get_fernet.cache_clear()
    init_db()
    yield
    security.get_fernet.cache_clear()


@pytest.fixture
def admin():
    return User(1, "admin", "admin")


@pytest.fixture
def doctor():
    return User(2, "Dr. Bob", "doctor")


@pytest.fixture
def receptionist():
    return User(3, "Alice_recep", "receptionist")
