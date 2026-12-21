"""Connecting a discovered component to its vendor's MCP server, through the API."""

from typing import get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.contracts.connections import DeviceKind
from app.main import create_app

TOKEN = "fake-token-for-tests"
URL = "https://switch-mcp.lab.test/mcp"


def connect(client, component="SW-01", **change):
    body = {"kind": "cisco_switch", "url": URL, "token": TOKEN} | change
    return client.put(f"/api/components/{component}/connection", json=body)


def test_discovered_components_of_every_vendor_start_without_a_server(cfg):
    with TestClient(create_app(cfg)) as client:
        found = client.get("/api/components").json()
    # Discovery names a server by its maker. Reading it from inside its system is a kind that
    # a person chooses when connecting it.
    assert {c["kind"] for c in found} == set(get_args(DeviceKind)) - {"linux_server"}
    assert all(c["connection"] is None for c in found)
    assert {"SW-01", "NA-01", "SRV-01", "CP-01"} <= {c["id"] for c in found}


def test_every_discovered_component_is_a_device_of_the_lab_design_of_its_vendor(cfg):
    with TestClient(create_app(cfg)) as client:
        found = client.get("/api/components").json()
        design = client.get("/api/topology/architecture").json()
    models = {d["id"]: d["model"] for d in design["devices"]}
    # The Topology tab marks a connected component on the device with the same ID.
    assert {c["id"] for c in found} <= set(models)
    servers = {c["id"]: c["kind"] for c in found if c["kind"].endswith("_server")}
    assert servers and all(
        models[component].lower().startswith(kind.removesuffix("_server"))
        for component, kind in servers.items()
    )


def test_a_person_connects_replaces_and_removes_a_server_without_seeing_the_token(cfg):
    with TestClient(create_app(cfg)) as client:
        added = connect(client)
        listed = client.get("/api/components")
        replaced = connect(client, url="http://10.0.0.5:8080/mcp", token="another-fake-token")
        removed = client.delete("/api/components/SW-01/connection")
        after = client.get("/api/components").json()

    assert added.status_code == 200
    connection = added.json()["connection"]
    assert connection["url"] == URL and connection["token_set"] is True
    assert connection["kind"] == "cisco_switch"
    switch = next(c for c in listed.json() if c["id"] == "SW-01")
    assert switch["connection"]["url"] == URL
    assert replaced.json()["connection"]["url"] == "http://10.0.0.5:8080/mcp"
    # The token is stored, and no answer ever carries it.
    for response in (added, listed, replaced):
        assert TOKEN not in response.text and "another-fake-token" not in response.text
        assert 'token"' not in response.text.replace("token_set", "")
    assert removed.status_code == 204
    assert next(c for c in after if c["id"] == "SW-01")["connection"] is None


@pytest.mark.parametrize(
    "url",
    [
        "ftp://switch.lab.test/mcp",
        "switch.lab.test/mcp",
        "http:///mcp",
        "https://admin:secret@switch.lab.test/mcp",
        "http://switch.lab.test:port/mcp",
        "https://switch.lab.test/mcp#tools",
    ],
)
def test_only_a_plain_http_address_is_accepted(cfg, url):
    with TestClient(create_app(cfg)) as client:
        response = connect(client, url=url)
        listed = client.get("/api/components").json()
    assert response.status_code == 422
    assert "secret" not in response.text
    assert next(c for c in listed if c["id"] == "SW-01")["connection"] is None


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "cisco_switch", "url": URL, "token": "fake token with spaces"},
        {"kind": "cisco_switch", "url": URL, "token": ""},
        # A body that fails validation is not quoted back either.
        {"kind": "router", "url": URL, "token": "fake-token-in-a-bad-body"},
        {"url": URL, "token": "fake-token-in-a-bad-body"},
    ],
)
def test_a_rejected_token_is_never_quoted_back(cfg, body):
    with TestClient(create_app(cfg)) as client:
        response = client.put("/api/components/SW-01/connection", json=body)
    assert response.status_code == 422
    assert "fake" not in response.text


def test_an_unknown_component_cannot_be_connected(cfg):
    with TestClient(create_app(cfg)) as client:
        assert connect(client, component="SW-99").status_code == 404
        assert client.delete("/api/components/SW-99/connection").status_code == 404


def stored_tokens(cfg) -> list[str]:
    with create_engine(cfg.database_url).connect() as c:
        return [row.token for row in c.execute(text("select token from connections"))]


def test_the_token_is_encrypted_in_the_database(cfg):
    with TestClient(create_app(cfg)) as client:
        connect(client)
    (stored,) = stored_tokens(cfg)
    assert TOKEN not in stored


def test_a_server_that_needs_no_token_connects_without_one(cfg):
    body = {"kind": "netapp_storage", "url": "http://10.0.0.9:37595/mcp"}
    with TestClient(create_app(cfg.model_copy(update={"connection_key": None}))) as client:
        added = client.put("/api/components/NA-01/connection", json=body)
    assert added.status_code == 200
    assert added.json()["connection"]["token_set"] is False


def test_without_a_key_no_token_is_stored(cfg):
    with TestClient(create_app(cfg.model_copy(update={"connection_key": None}))) as client:
        response = connect(client)
    assert response.status_code == 503
    assert "CONNECTION_KEY" in response.json()["detail"] and TOKEN not in response.text
    assert stored_tokens(cfg) == []
