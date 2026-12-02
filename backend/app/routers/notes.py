from datetime import datetime, timezone
import re

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo import ReturnDocument

from app.db.mongo import get_db
from app.dependencies import get_current_user
from app.schemas.note import NoteCreate, NoteUpdate, NoteOut
from app.routers.categories import validate_category_reference


router = APIRouter(
    prefix="/api/notes",
    tags=["Notes"]
)


def serialize_note(doc: dict) -> NoteOut:
    return NoteOut(
        id=str(doc["_id"]),
        title=doc["title"],
        content=doc["content"],
        tags=doc.get("tags", []),
        category_id=doc.get("category_id"),
        owner_id=doc["owner_id"],
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def parse_object_id(raw_id: str) -> ObjectId:
    if not ObjectId.is_valid(raw_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid note ID."
        )
    return ObjectId(raw_id)


@router.get("", response_model=list[NoteOut])
async def list_notes(
    q: str | None = Query(default=None, max_length=100),
    current_user: dict = Depends(get_current_user)
):
    db = get_db()
    query: dict = {"owner_id": current_user["id"]}
    if q and q.strip():
        literal = re.escape(q.strip())
        query["$or"] = [
            {field: {"$regex": literal, "$options": "i"}}
            for field in ("title", "content", "tags")
        ]
    cursor = db.notes.find(query).sort("updated_at", -1)

    docs = await cursor.to_list(length=200)

    return [serialize_note(doc) for doc in docs]


@router.post("", response_model=NoteOut, status_code=201)
async def create_note(
    payload: NoteCreate,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()
    now = datetime.now(timezone.utc)
    await validate_category_reference(db, payload.category_id, current_user["id"])

    doc = {
        **payload.model_dump(),
        "owner_id": current_user["id"],
        "created_at": now,
        "updated_at": now,
    }

    result = await db.notes.insert_one(doc)
    doc["_id"] = result.inserted_id

    return serialize_note(doc)


@router.get("/{note_id}", response_model=NoteOut)
async def get_note(
    note_id: str,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()

    doc = await db.notes.find_one({
        "_id": parse_object_id(note_id),
        "owner_id": current_user["id"]
    })

    if not doc:
        raise HTTPException(404, "Note not found.")

    return serialize_note(doc)


@router.patch("/{note_id}", response_model=NoteOut)
async def update_note(
    note_id: str,
    payload: NoteUpdate,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()
    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(400, "No fields provided.")

    for field in ("title", "content", "tags"):
        if field in updates and updates[field] is None:
            raise HTTPException(
                400, f"{field} cannot be null."
            )

    if "category_id" in updates:
        await validate_category_reference(db, updates["category_id"], current_user["id"])

    updates["updated_at"] = datetime.now(timezone.utc)

    doc = await db.notes.find_one_and_update(
        {
            "_id": parse_object_id(note_id),
            "owner_id": current_user["id"]
        },
        {"$set": updates},
        return_document=ReturnDocument.AFTER
    )

    if not doc:
        raise HTTPException(404, "Note not found.")

    return serialize_note(doc)


@router.delete("/{note_id}", status_code=204)
async def delete_note(
    note_id: str,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()

    result = await db.notes.delete_one({
        "_id": parse_object_id(note_id),
        "owner_id": current_user["id"]
    })

    if result.deleted_count == 0:
        raise HTTPException(404, "Note not found.")
