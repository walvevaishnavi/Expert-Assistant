"""Persistent user threads. Assistant replies are reserved for Day 2 integration."""

from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo import ReturnDocument

from app.db.mongo import get_db
from app.dependencies import get_current_user
from app.schemas.conversation import (
    ConversationCreate, ConversationOut, ConversationSummaryOut,
    ConversationUpdate, MessageCreate,
)


router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


def object_id(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(400, "Invalid resource ID.")
    return ObjectId(value)


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def summary(doc: dict) -> ConversationSummaryOut:
    return ConversationSummaryOut(
        id=str(doc["_id"]), title=doc["title"], owner_id=doc["owner_id"],
        created_at=utc(doc["created_at"]), updated_at=utc(doc["updated_at"]),
        message_count=len(doc.get("messages", [])),
    )


def detail(doc: dict) -> ConversationOut:
    return ConversationOut(**summary(doc).model_dump(), messages=[
        {**message, "created_at": utc(message["created_at"])}
        for message in doc.get("messages", [])
    ])


@router.get("", response_model=list[ConversationSummaryOut])
async def list_conversations(current_user: dict = Depends(get_current_user)):
    cursor = get_db().conversations.find({"owner_id": current_user["id"]}).sort("updated_at", -1)
    return [summary(doc) for doc in await cursor.to_list(length=100)]


@router.post("", response_model=ConversationOut, status_code=201)
async def create_conversation(payload: ConversationCreate,
                              current_user: dict = Depends(get_current_user)):
    now = datetime.now(timezone.utc)
    doc = {"title": payload.title.strip(), "owner_id": current_user["id"],
           "created_at": now, "updated_at": now, "messages": []}
    if not doc["title"]:
        raise HTTPException(400, "title cannot be blank.")
    result = await get_db().conversations.insert_one(doc)
    doc["_id"] = result.inserted_id
    return detail(doc)


@router.get("/{conversation_id}", response_model=ConversationOut)
async def get_conversation(conversation_id: str, current_user: dict = Depends(get_current_user)):
    doc = await get_db().conversations.find_one({"_id": object_id(conversation_id),
                                                  "owner_id": current_user["id"]})
    if doc is None:
        raise HTTPException(404, "Conversation not found.")
    return detail(doc)


@router.patch("/{conversation_id}", response_model=ConversationOut)
async def rename_conversation(conversation_id: str, payload: ConversationUpdate,
                              current_user: dict = Depends(get_current_user)):
    title = payload.title.strip()
    if not title:
        raise HTTPException(400, "title cannot be blank.")
    doc = await get_db().conversations.find_one_and_update(
        {"_id": object_id(conversation_id), "owner_id": current_user["id"]},
        {"$set": {"title": title, "updated_at": datetime.now(timezone.utc)}},
        return_document=ReturnDocument.AFTER)
    if doc is None:
        raise HTTPException(404, "Conversation not found.")
    return detail(doc)


@router.post("/{conversation_id}/messages", response_model=ConversationOut, status_code=201)
async def add_message(conversation_id: str, payload: MessageCreate,
                      current_user: dict = Depends(get_current_user)):
    content = payload.content.strip()
    if not content and not payload.document_id:
        raise HTTPException(400, "Message content or document is required.")
    db = get_db()
    filename = None
    if payload.document_id:
        document = await db.documents.find_one({"_id": object_id(payload.document_id),
                                                "owner_id": current_user["id"]})
        if document is None:
            raise HTTPException(400, "Document does not exist for this user.")
        filename = document["filename"]
    now = datetime.now(timezone.utc)
    message = {"id": str(ObjectId()), "role": "user", "content": content,
               "document_id": payload.document_id, "attachment_filename": filename,
               "created_at": now}
    doc = await db.conversations.find_one_and_update(
        {"_id": object_id(conversation_id), "owner_id": current_user["id"]},
        {"$push": {"messages": message}, "$set": {"updated_at": now}},
        return_document=ReturnDocument.AFTER)
    if doc is None:
        raise HTTPException(404, "Conversation not found.")
    return detail(doc)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(conversation_id: str, current_user: dict = Depends(get_current_user)):
    result = await get_db().conversations.delete_one({"_id": object_id(conversation_id),
                                                       "owner_id": current_user["id"]})
    if result.deleted_count == 0:
        raise HTTPException(404, "Conversation not found.")
