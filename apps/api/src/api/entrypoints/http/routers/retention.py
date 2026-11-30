"""Retention policy the background cleanup applies on its next tick."""

from typing import Annotated

from fastapi import APIRouter, Depends

from api.application.retention import (
    RetentionChanges,
    RetentionPolicy,
    RetentionSettings,
    update_retention_policy,
)
from api.entrypoints.http.dependencies import (
    CurrentUserDep,
    get_current_user,
    get_retention_settings,
)
from api.entrypoints.http.schemas.retention import RetentionSettingsBody

router = APIRouter(
    prefix="/settings/retention",
    tags=["settings"],
    dependencies=[Depends(get_current_user)],
)
RetentionSettingsDep = Annotated[RetentionSettings, Depends(get_retention_settings)]


@router.get("", response_model=RetentionSettingsBody)
async def read_retention(settings: RetentionSettingsDep) -> RetentionPolicy:
    return await settings.get()


@router.put("", response_model=RetentionSettingsBody)
async def update_retention(
    payload: RetentionSettingsBody,
    settings: RetentionSettingsDep,
    user: CurrentUserDep,
) -> RetentionPolicy:
    return await update_retention_policy(settings, user, RetentionChanges(**payload.model_dump()))


@router.patch("", response_model=RetentionSettingsBody)
async def patch_retention(
    payload: RetentionChanges,
    settings: RetentionSettingsDep,
    user: CurrentUserDep,
) -> RetentionPolicy:
    return await update_retention_policy(settings, user, payload)
