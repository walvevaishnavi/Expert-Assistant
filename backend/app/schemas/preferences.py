"""Preferences response contains exactly the fields used by the frontend."""

from typing import Literal

from pydantic import BaseModel
from app.schemas.input import StrictInput

from app.schemas.task import TaskPriority


class PreferencesOut(BaseModel):
    theme: Literal["light", "dark", "system"] = "system"
    compact_mode: bool = False
    default_task_priority: TaskPriority = "medium"
    daily_digest_enabled: bool = False


class PreferencesUpdate(StrictInput):
    theme: Literal["light", "dark", "system"] | None = None
    compact_mode: bool | None = None
    default_task_priority: TaskPriority | None = None
    daily_digest_enabled: bool | None = None
