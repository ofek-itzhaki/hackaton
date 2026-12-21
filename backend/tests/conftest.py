import pytest
from cryptography.fernet import Fernet

from app.core.config import Settings


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    """Tests never read the developer's settings or reach a real service."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)


@pytest.fixture
def cfg(tmp_path):
    url = "sqlite:///" + str(tmp_path / "test.db")
    key = Fernet.generate_key().decode()
    # A test that polls Grafana turns polling on and saves a monitoring server itself.
    # The suite is written against the demo: its example incidents and recorded runs.
    return Settings(
        _env_file=None,
        demo=True,
        database_url=url,
        agent_step_seconds=0,
        connection_key=key,
        grafana_polling=False,
    )


@pytest.fixture
def anyio_backend():
    return "asyncio"
