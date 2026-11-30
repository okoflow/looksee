from datetime import datetime

from sqlalchemy import CheckConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from api.adapters.persistence.db.base import Base


class RetentionSettingsRow(Base):
    """The single row holding the owner's retention periods in days."""

    __tablename__ = "retention_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="retention_settings_singleton"),
        CheckConstraint(
            "snapshots_days >= 0 AND alerts_days >= 0 AND deliveries_days >= 0",
            name="retention_settings_days",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, default=1, autoincrement=False)
    snapshots_days: Mapped[int]
    alerts_days: Mapped[int]
    deliveries_days: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
