from dataclasses import replace

import pytest

from api.application.retention import RetentionPolicy
from api.entrypoints.http.dependencies import get_retention_settings
from api.main import app


class MemoryRetentionSettings:
    def __init__(self):
        self.policy = RetentionPolicy()

    async def get(self):
        return self.policy

    async def save(self, changes):
        self.policy = replace(self.policy, **changes)
        return self.policy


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


def test_patch_changes_only_the_submitted_period(client, owner, retention_settings):
    retention_settings.policy = RetentionPolicy(snapshots_days=90, deliveries_days=14)

    response = client.patch("/settings/retention", json={"alerts_days": 0})

    assert response.status_code == 200
    assert response.json() == {"snapshots_days": 90, "alerts_days": 0, "deliveries_days": 14}
    assert client.patch("/settings/retention", json={}).json() == response.json()


@pytest.mark.parametrize(
    "changes", [{"alerts_days": None}, {"unknown_days": 0}, {"alerts_days": -1}]
)
def test_patch_rejects_invalid_changes(client, owner, retention_settings, changes):
    response = client.patch("/settings/retention", json=changes)

    assert response.status_code == 422
    assert retention_settings.policy == RetentionPolicy()
