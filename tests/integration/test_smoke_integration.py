from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.integration
def test_health_endpoint_is_reachable_without_auth():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json().get("status") == "ok"


@pytest.mark.integration
def test_system_health_reports_database_connected(integration_client):
    # Report a host with a working exFAT runtime so the result depends on the
    # database, not on which kernel modules the CI runner image loads.
    healthy_inspector = SimpleNamespace(
        exfat_formatting_available=lambda: True,
        exfat_mount_runtime_available=lambda: True,
    )
    with patch(
        "app.routers.introspection.get_filesystem_runtime_inspector",
        return_value=healthy_inspector,
    ):
        response = integration_client.get("/introspection/system-health")
    assert response.status_code == 200
    data = response.json()
    assert data["database"] == "connected"
    assert data["status"] == "ok"
