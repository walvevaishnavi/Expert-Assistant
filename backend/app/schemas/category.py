"""A category belongs to one user and may be referenced by tasks and notes."""

from datetime import datetime

from pydantic import BaseModel, Field
from app.schemas.input import StrictInput


class CategoryCreate(StrictInput):
    name: str = Field(min_length=1, max_length=100)
    color: str | None = Field(default=None, max_length=32)


class CategoryUpdate(StrictInput):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    color: str | None = Field(default=None, max_length=32)


class CategoryOut(BaseModel):
    id: str
    name: str
    color: str | None = None
    owner_id: str
    created_at: datetime
    updated_at: datetime
