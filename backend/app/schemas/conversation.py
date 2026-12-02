from datetime import datetime

from pydantic import BaseModel, Field
from app.schemas.input import StrictInput
from typing import Literal


class ConversationCreate(StrictInput):
    title: str = Field(default="New conversation", min_length=1, max_length=160)


class ConversationUpdate(StrictInput):
    title: str = Field(min_length=1, max_length=160)


class MessageCreate(StrictInput):
    content: str = Field(default="", max_length=20000)
    document_id: str | None = None


class MessageOut(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    document_id: str | None = None
    attachment_filename: str | None = None
    created_at: datetime


class ConversationSummaryOut(BaseModel):
    id: str
    title: str
    owner_id: str
    created_at: datetime
    updated_at: datetime
    message_count: int


class ConversationOut(ConversationSummaryOut):
    messages: list[MessageOut]
