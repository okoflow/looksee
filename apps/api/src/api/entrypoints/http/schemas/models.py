"""Model library transport contracts; download URLs and checksums stay server-side."""

from pydantic import BaseModel

from api.application.model_library import InstallState, ModelListing


class LibraryModelRead(BaseModel):
    id: str
    name: str
    description: str
    class_count: int
    size_bytes: int
    license: str
    requires_license: bool
    locked: bool
    state: InstallState
    downloaded_bytes: int
    error: str | None

    @classmethod
    def from_listing(cls, listing: ModelListing) -> "LibraryModelRead":
        model = listing.model

        return cls(
            id=model.id,
            name=model.name,
            description=model.description,
            class_count=model.class_count,
            size_bytes=model.size_bytes,
            license=model.license,
            requires_license=model.feature is not None,
            locked=listing.locked,
            state=listing.state,
            downloaded_bytes=listing.downloaded_bytes,
            error=listing.error,
        )
