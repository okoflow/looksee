"""Retention policy transport contract; 0 days keeps records forever."""

from pydantic import BaseModel, ConfigDict

from api.application.retention import RetentionDays


class RetentionSettingsBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    snapshots_days: RetentionDays
    alerts_days: RetentionDays
    deliveries_days: RetentionDays
