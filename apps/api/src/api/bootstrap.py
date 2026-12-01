"""Production adapter composition."""

from dataclasses import dataclass
from uuid import UUID

from api.adapters.actions.dispatcher import dispatch_action
from api.adapters.actions.queued import QueuedDeliverySender
from api.adapters.ai.openai_compatible import OpenAiCompatibleVision
from api.adapters.filesystem.model_catalog import model_catalog
from api.adapters.filesystem.snapshots import SnapshotFileRetention
from api.adapters.persistence.accounts import SqlAlchemyAccounts
from api.adapters.persistence.db import session_factory
from api.adapters.persistence.deliveries import PostgresDeliveryQueue
from api.adapters.persistence.frame_contexts import SqlAlchemyFrameContexts
from api.adapters.persistence.retention import SqlAlchemyRetention, SqlAlchemyRetentionSettings
from api.adapters.realtime.broadcaster import broadcaster
from api.adapters.redis.commands import publish_stream_command
from api.adapters.redis.frame_store import get_last_frame
from api.adapters.state.memory import runtime_state
from api.application.ai_checks import AiCheckQueue
from api.application.deliveries import DeliveryWorker, QueueingActions
from api.application.frame_processing import FrameProcessingDependencies
from api.application.retention import RetainedKind, RetentionRule, RetentionSettings
from api.config import Settings


@dataclass(frozen=True, slots=True)
class RuntimeServices:
    frames: FrameProcessingDependencies
    deliveries: DeliveryWorker
    ai_checks: AiCheckQueue
    retention: tuple[RetentionRule, ...]
    retention_settings: RetentionSettings


async def session_user_exists(user_id: UUID) -> bool:
    async with session_factory() as session:
        return await SqlAlchemyAccounts(session).by_id(user_id) is not None


def build_retention_rules(settings: Settings) -> tuple[RetentionRule, ...]:
    stored = SqlAlchemyRetention(session_factory)
    snapshots = SnapshotFileRetention(settings.snapshots_dir)

    return (
        RetentionRule(RetainedKind.SNAPSHOTS, snapshots.purge),
        RetentionRule(RetainedKind.ALERTS, stored.purge_alerts),
        RetentionRule(RetainedKind.DELIVERIES, stored.purge_deliveries),
    )


def build_runtime(settings: Settings) -> RuntimeServices:
    deliveries = PostgresDeliveryQueue(session_factory)
    ai_checks = AiCheckQueue(
        OpenAiCompatibleVision(settings.ai_check_timeout_seconds),
        get_last_frame,
        capacity=settings.ai_check_queue_size,
        concurrency=settings.ai_check_concurrency,
        timeout_seconds=settings.ai_check_timeout_seconds,
    )

    return RuntimeServices(
        frames=FrameProcessingDependencies(
            contexts=SqlAlchemyFrameContexts(session_factory),
            catalog=model_catalog,
            publish_command=publish_stream_command,
            runtime_state=runtime_state,
            event_cooldown_seconds=settings.event_cooldown_seconds,
            event_timezone=settings.event_timezone,
            publish_realtime=broadcaster.publish,
            run_action=QueueingActions(deliveries, dispatch_action),
            schedule_check=ai_checks.submit,
        ),
        deliveries=DeliveryWorker(deliveries, QueuedDeliverySender(settings.snapshots_dir)),
        ai_checks=ai_checks,
        retention=build_retention_rules(settings),
        retention_settings=SqlAlchemyRetentionSettings(session_factory),
    )
