"""Periodic removal of stored evidence older than the owner's retention policy."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Protocol, TypedDict

from pydantic import ConfigDict, Field, with_config

from api.application.errors import PermissionDeniedError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from api.application.auth import Account

logger = logging.getLogger(__name__)

type Purge = Callable[[datetime], Awaitable[int]]

DEFAULT_RETENTION_DAYS = 30
MAX_RETENTION_DAYS = 3650
RetentionDays = Annotated[int, Field(ge=0, le=MAX_RETENTION_DAYS)]


@with_config(ConfigDict(extra="forbid"))
class RetentionChanges(TypedDict, total=False):
    snapshots_days: RetentionDays
    alerts_days: RetentionDays
    deliveries_days: RetentionDays


class RetainedKind(StrEnum):
    SNAPSHOTS = "snapshots"
    ALERTS = "alerts"
    DELIVERIES = "deliveries"


@dataclass(frozen=True, slots=True)
class RetentionPolicy:
    """Days to keep each kind of record; 0 keeps it forever."""

    snapshots_days: int = DEFAULT_RETENTION_DAYS
    alerts_days: int = DEFAULT_RETENTION_DAYS
    deliveries_days: int = DEFAULT_RETENTION_DAYS

    def days(self, kind: RetainedKind) -> int:
        match kind:
            case RetainedKind.SNAPSHOTS:
                return self.snapshots_days
            case RetainedKind.ALERTS:
                return self.alerts_days
            case RetainedKind.DELIVERIES:
                return self.deliveries_days


class RetentionSettings(Protocol):
    async def get(self) -> RetentionPolicy: ...

    async def save(self, changes: RetentionChanges) -> RetentionPolicy: ...


@dataclass(frozen=True, slots=True)
class RetentionRule:
    kind: RetainedKind
    purge: Purge


async def update_retention_policy(
    settings: RetentionSettings,
    actor: Account,
    changes: RetentionChanges,
) -> RetentionPolicy:
    if actor.role != "owner":
        raise PermissionDeniedError("only the owner can change retention")

    if not changes:
        return await settings.get()

    return await settings.save(changes)


async def purge_expired(
    rules: Sequence[RetentionRule],
    policy: RetentionPolicy,
    *,
    now: datetime | None = None,
) -> dict[RetainedKind, int]:
    """Run every rule the policy enables once and return how many records each removed."""
    moment = now or datetime.now(UTC)
    removed: dict[RetainedKind, int] = {}

    for rule in rules:
        days = policy.days(rule.kind)
        if days <= 0:
            continue

        count = await rule.purge(moment - timedelta(days=days))
        removed[rule.kind] = count
        if count:
            logger.info("retention removed %d %s older than %d days", count, rule.kind, days)

    return removed


async def run_retention_loop(
    interval_seconds: float,
    rules: Sequence[RetentionRule],
    settings: RetentionSettings,
) -> None:
    """Re-read the policy every tick so a change in Studio applies without a restart."""
    while True:
        try:
            await purge_expired(rules, await settings.get())
        except Exception:
            logger.exception("retention tick failed")

        await asyncio.sleep(interval_seconds)
