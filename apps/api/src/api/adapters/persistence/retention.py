"""Retention for persisted alerts and finished deliveries, and the stored policy."""

from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING, Any, cast

from sqlalchemy import delete, func
from sqlalchemy.dialects.postgresql import insert

from api.adapters.persistence.models import Alert, Delivery, RetentionSettingsRow
from api.application.retention import RetentionPolicy

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy import CursorResult
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from api.application.retention import RetentionChanges

_FINISHED_DELIVERY_STATUSES = ("sent", "failed")
_SINGLETON_ID = 1


class SqlAlchemyRetention:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def purge_alerts(self, cutoff: datetime) -> int:
        async with self._session_factory() as session:
            statement = delete(Alert).where(Alert.created_at < cutoff)
            result = await session.execute(statement)
            await session.commit()

        return _deleted(result)

    async def purge_deliveries(self, cutoff: datetime) -> int:
        """Remove sent and permanently failed deliveries; pending work is never touched."""
        async with self._session_factory() as session:
            result = await session.execute(
                delete(Delivery).where(
                    Delivery.status.in_(_FINISHED_DELIVERY_STATUSES),
                    Delivery.updated_at < cutoff,
                )
            )
            await session.commit()

        return _deleted(result)


def _deleted(result: object) -> int:
    # A DML statement always returns a CursorResult; the session API types it as Result.
    return cast("CursorResult[Any]", result).rowcount or 0


class SqlAlchemyRetentionSettings:
    """Retention policy in a singleton row; a missing row means the defaults."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def get(self) -> RetentionPolicy:
        async with self._session_factory() as session:
            row = await session.get(RetentionSettingsRow, _SINGLETON_ID)

        if row is None:
            return RetentionPolicy()

        return _policy(row)

    async def save(self, changes: RetentionChanges) -> RetentionPolicy:
        # A first insert needs all three periods. On conflict only the edited fields belong to us.
        initial = RetentionPolicy(**changes)
        statement = (
            insert(RetentionSettingsRow)
            .values(id=_SINGLETON_ID, **asdict(initial))
            .on_conflict_do_update(
                index_elements=[RetentionSettingsRow.id],
                set_={**changes, "updated_at": func.now()},
            )
            .returning(RetentionSettingsRow)
        )

        async with self._session_factory() as session:
            row = (await session.scalars(statement)).one()
            policy = _policy(row)
            await session.commit()

        return policy


def _policy(row: RetentionSettingsRow) -> RetentionPolicy:
    return RetentionPolicy(
        snapshots_days=row.snapshots_days,
        alerts_days=row.alerts_days,
        deliveries_days=row.deliveries_days,
    )
