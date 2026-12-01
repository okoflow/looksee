"""Model catalog and library HTTP entrypoints."""

from fastapi import APIRouter, Depends, status

from api.domain.models import ModelDescriptor
from api.entrypoints.http.dependencies import (
    CurrentUserDep,
    EntitlementsDep,
    ModelCatalogDep,
    ModelLibraryDep,
    ModelUsageDep,
    get_current_user,
)
from api.entrypoints.http.schemas.models import LibraryModelRead

router = APIRouter(
    prefix="/models",
    tags=["models"],
    dependencies=[Depends(get_current_user)],
)


@router.get("")
def list_models(catalog: ModelCatalogDep) -> list[ModelDescriptor]:
    """Return the currently deployable model assets in deterministic order."""

    return list(catalog.list())


@router.get("/library")
async def list_library(library: ModelLibraryDep, entitlements: EntitlementsDep) -> list[LibraryModelRead]:
    """Models Looksee can download, with install state and download progress."""

    return [LibraryModelRead.from_listing(listing) for listing in await library.list(entitlements)]


@router.post("/library/{model_id}/install", status_code=status.HTTP_202_ACCEPTED)
async def install_model(
    model_id: str, library: ModelLibraryDep, user: CurrentUserDep, entitlements: EntitlementsDep
) -> LibraryModelRead:
    return LibraryModelRead.from_listing(await library.start_install(model_id, user, entitlements))


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_model(model_id: str, library: ModelLibraryDep, usage: ModelUsageDep, user: CurrentUserDep) -> None:
    await library.remove(model_id, user, usage)
