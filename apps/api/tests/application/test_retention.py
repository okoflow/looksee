"""Retention rules: which records expire, when, and who may change the policy."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from api.application import retention
from api.application.auth import Account
from api.application.errors import PermissionDeniedError
from api.application.retention import (
    RetainedKind,
    RetentionPolicy,
    RetentionRule,
    purge_expired,
    run_retention_loop,
    update_retention_policy,
)

NOW = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)


class StopLoopError(Exception):
    pass


class MemoryRetentionSettings:
    def __init__(self, policy=None):
        self.policy = policy or RetentionPolicy()
        self.reads = 0

    async def get(self):
        self.reads += 1
        return self.policy

    async def save(self, changes):
        self.policy = replace(self.policy, **changes)
        return self.policy


def account(role):
    return Account(
        id=uuid4(),
        email=f"{role}@example.com",
        name=role,
        password_hash="hash",
        role=role,
        created_at=NOW,
    )


def recording_rule(kind, removed=0):
    cutoffs = []

    async def purge(cutoff):
        cutoffs.append(cutoff)
        return removed

    return RetentionRule(kind, purge), cutoffs


def test_default_policy_keeps_everything_for_thirty_days():
    policy = RetentionPolicy()

    assert [policy.days(kind) for kind in RetainedKind] == [30, 30, 30]


async def test_enabled_rule_purges_before_its_cutoff():
    rule, cutoffs = recording_rule(RetainedKind.ALERTS, removed=4)

    removed = await purge_expired([rule], RetentionPolicy(alerts_days=30), now=NOW)

    assert cutoffs == [NOW - timedelta(days=30)]
    assert removed == {RetainedKind.ALERTS: 4}


async def test_zero_days_keeps_records_forever():
    rule, cutoffs = recording_rule(RetainedKind.SNAPSHOTS)

    removed = await purge_expired([rule], RetentionPolicy(snapshots_days=0), now=NOW)

    assert cutoffs == []
    assert removed == {}


async def test_each_rule_uses_its_own_period():
    snapshots, snapshot_cutoffs = recording_rule(RetainedKind.SNAPSHOTS)
    alerts, alert_cutoffs = recording_rule(RetainedKind.ALERTS)

    await purge_expired(
        [snapshots, alerts], RetentionPolicy(snapshots_days=7, alerts_days=90), now=NOW
    )

    assert snapshot_cutoffs == [NOW - timedelta(days=7)]
    assert alert_cutoffs == [NOW - timedelta(days=90)]


async def test_owner_saves_a_new_policy():
    settings = MemoryRetentionSettings()
    policy = RetentionPolicy(snapshots_days=7, alerts_days=0, deliveries_days=14)

    saved = await update_retention_policy(
        settings, account("owner"), {"snapshots_days": 7, "alerts_days": 0, "deliveries_days": 14}
    )

    assert saved == policy
    assert settings.policy == policy


async def test_member_cannot_change_the_policy():
    settings = MemoryRetentionSettings()

    with pytest.raises(PermissionDeniedError):
        await update_retention_policy(settings, account("member"), {"alerts_days": 1})

    assert settings.policy == RetentionPolicy()


async def test_loop_reads_the_policy_every_tick_and_survives_a_failed_one(monkeypatch):
    settings = MemoryRetentionSettings(RetentionPolicy(alerts_days=1))
    cutoffs = []

    async def flaky(cutoff):
        cutoffs.append(cutoff)
        if len(cutoffs) == 1:
            raise RuntimeError("database unavailable")
        return 0

    sleeps = 0

    async def fake_sleep(seconds):
        nonlocal sleeps
        sleeps += 1
        settings.policy = replace(settings.policy, alerts_days=5)
        if sleeps == 2:
            raise StopLoopError

    monkeypatch.setattr(retention.asyncio, "sleep", fake_sleep)

    with pytest.raises(StopLoopError):
        await run_retention_loop(60, [RetentionRule(RetainedKind.ALERTS, flaky)], settings)

    assert settings.reads == 2
    assert len(cutoffs) == 2
    assert cutoffs[0] - cutoffs[1] > timedelta(days=3)
