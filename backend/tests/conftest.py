import socket

import pytest
from cryptography.fernet import Fernet

from app.core.config import Settings


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    """Tests never read the developer's settings or reach a real service."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    for name in ("ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    connect = socket.socket.connect

    def refuse(self, address):
        # The live settings name real services, and one may be running on this computer.
        if self.family in (socket.AF_INET, socket.AF_INET6):
            raise ConnectionRefusedError(f"A test tried to connect to {address}")
        return connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.fixture
def cfg(tmp_path, request):
    """The live settings, as a person has them without a .env.

    A test marked `demo` gets the demo instead: its example incidents, the recorded
    measurements and the fixed rules.
    """
    url = "sqlite:///" + str(tmp_path / "test.db")
    key = Fernet.generate_key().decode()
    # A test that polls Grafana turns polling on and saves a monitoring server itself.
    return Settings(
        _env_file=None,
        demo=request.node.get_closest_marker("demo") is not None,
        database_url=url,
        agent_step_seconds=0,
        connection_key=key,
        grafana_polling=False,
    )


@pytest.fixture
def anyio_backend():
    return "asyncio"
