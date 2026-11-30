"""Retention policy transport contract; 0 days keeps records forever."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from api.application.retention import MAX_RETENTION_DAYS

RetentionDays = Annotated[int, Field(ge=0, le=MAX_RETENTION_DAYS)]


class RetentionSettingsBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    snapshots_days: RetentionDays
    alerts_days: RetentionDays
    deliveries_days: RetentionDays
