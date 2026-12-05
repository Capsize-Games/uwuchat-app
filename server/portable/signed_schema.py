"""Signed portable snapshot envelope schema."""

from pydantic import BaseModel, ConfigDict, Field

from projects.uwuchat.server.portable.bundle_schema import PortableBundle


class SignedSnapshot(BaseModel):
    """A full snapshot signed by one instance-held Ed25519 key."""

    model_config = ConfigDict(extra="forbid")
    schema_version: int = Field(ge=1, le=1)
    key_id: str = Field(pattern="^[0-9a-f]{64}$")
    content_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    bundle: PortableBundle
    signature: str = Field(min_length=80, max_length=100)


__all__ = ["SignedSnapshot"]
