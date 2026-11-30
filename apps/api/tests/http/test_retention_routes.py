import pytest

from api.application.retention import RetentionPolicy
from api.entrypoints.http.dependencies import get_retention_settings
from api.main import app


class MemoryRetentionSettings:
    def __init__(self):
        self.policy = RetentionPolicy()

    async def get(self):
        return self.policy

    async def save(self, policy):
        self.policy = policy
        return policy


@pytest.fixture
def retention_settings(client):
    settings = MemoryRetentionSettings()
    app.dependency_overrides[get_retention_settings] = lambda: settings

    return settings


def test_defaults_to_thirty_days(client, owner, retention_settings):
    response = client.get("/settings/retention")

    assert response.status_code == 200
    assert response.json() == {"snapshots_days": 30, "alerts_days": 30, "deliveries_days": 30}


def test_owner_updates_the_policy(client, owner, retention_settings):
    body = {"snapshots_days": 7, "alerts_days": 0, "deliveries_days": 90}

    response = client.put("/settings/retention", json=body)

    assert response.status_code == 200
    assert response.json() == body
    assert retention_settings.policy == RetentionPolicy(
        snapshots_days=7, alerts_days=0, deliveries_days=90
    )


@pytest.mark.parametrize("days", [-1, 3651])
def test_rejects_days_out_of_range(client, owner, retention_settings, days):
    body = {"snapshots_days": days, "alerts_days": 30, "deliveries_days": 30}

    response = client.put("/settings/retention", json=body)

    assert response.status_code == 422
    assert retention_settings.policy == RetentionPolicy()
