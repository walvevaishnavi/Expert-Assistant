"""Public document metadata; internal disk paths are never returned."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    storage_provider: Literal["local"]
    storage_key: str
    status: Literal["uploaded", "indexed"]
    owner_id: str
    created_at: datetime
