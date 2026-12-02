from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pymongo import ReturnDocument

from app.db.mongo import get_db
from app.dependencies import get_current_user
from app.schemas.event import EventCreate, EventUpdate, EventOut


router = APIRouter(
    prefix="/api/events",
    tags=["Events"]
)


def utc_datetime(value):
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def serialize_event(doc: dict) -> EventOut:
    return EventOut(
        id=str(doc["_id"]),
        title=doc["title"],
        description=doc.get("description"),
        starts_at=utc_datetime(doc["starts_at"]),
        ends_at=utc_datetime(doc.get("ends_at")),
        location=doc.get("location"),
        owner_id=doc["owner_id"],
        created_at=utc_datetime(doc["created_at"]),
    )


def parse_object_id(raw_id: str) -> ObjectId:
    if not ObjectId.is_valid(raw_id):
        raise HTTPException(400, "Invalid event ID.")

    return ObjectId(raw_id)


@router.get("", response_model=list[EventOut])
async def list_events(
    current_user: dict = Depends(get_current_user)
):
    db = get_db()

    cursor = db.events.find({
        "owner_id": current_user["id"]
    }).sort("starts_at", 1)

    docs = await cursor.to_list(length=200)

    return [serialize_event(doc) for doc in docs]


@router.post("", response_model=EventOut, status_code=201)
async def create_event(
    payload: EventCreate,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()

    if payload.ends_at and payload.ends_at < payload.starts_at:
        raise HTTPException(
            400, "End time cannot be before start time."
        )

    doc = {
        **payload.model_dump(),
        "owner_id": current_user["id"],
        "created_at": datetime.now(timezone.utc),
    }

    result = await db.events.insert_one(doc)
    doc["_id"] = result.inserted_id

    return serialize_event(doc)


@router.get("/{event_id}", response_model=EventOut)
async def get_event(
    event_id: str,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()

    doc = await db.events.find_one({
        "_id": parse_object_id(event_id),
        "owner_id": current_user["id"]
    })

    if not doc:
        raise HTTPException(404, "Event not found.")

    return serialize_event(doc)


@router.patch("/{event_id}", response_model=EventOut)
async def update_event(
    event_id: str,
    payload: EventUpdate,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()

    query = {
        "_id": parse_object_id(event_id),
        "owner_id": current_user["id"]
    }

    existing = await db.events.find_one(query)

    if not existing:
        raise HTTPException(404, "Event not found.")

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(400, "No fields provided.")

    for field in ("title", "starts_at"):
        if field in updates and updates[field] is None:
            raise HTTPException(
                400, f"{field} cannot be null."
            )

    starts_at = utc_datetime(
        updates.get("starts_at", existing["starts_at"])
    )

    ends_at = utc_datetime(
        updates.get("ends_at", existing.get("ends_at"))
    )

    if ends_at and ends_at < starts_at:
        raise HTTPException(
            400, "End time cannot be before start time."
        )

    doc = await db.events.find_one_and_update(
        query,
        {"$set": updates},
        return_document=ReturnDocument.AFTER
    )

    if not doc:
        raise HTTPException(404, "Event not found.")

    return serialize_event(doc)


@router.delete("/{event_id}", status_code=204)
async def delete_event(
    event_id: str,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()

    result = await db.events.delete_one({
        "_id": parse_object_id(event_id),
        "owner_id": current_user["id"]
    })

    if result.deleted_count == 0:
        raise HTTPException(404, "Event not found.")