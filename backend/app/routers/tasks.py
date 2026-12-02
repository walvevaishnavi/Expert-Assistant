from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo import ReturnDocument

from app.db.mongo import get_db
from app.dependencies import get_current_user
from app.schemas.task import TaskCreate, TaskOut, TaskPriority, TaskStatus, TaskUpdate
from app.routers.categories import validate_category_reference


router = APIRouter(prefix="/api/tasks", tags=["Tasks"])


def serialize_task(doc: dict) -> TaskOut:
    return TaskOut(
        id=str(doc["_id"]),
        title=doc["title"],
        description=doc.get("description"),
        status=doc["status"],
        priority=doc["priority"],
        due_date=doc.get("due_date"),
        category_id=doc.get("category_id"),
        owner_id=doc["owner_id"],
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def parse_object_id(raw_id: str) -> ObjectId:
    if not ObjectId.is_valid(raw_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid resource ID format."
        )

    return ObjectId(raw_id)


@router.get("", response_model=list[TaskOut])
async def list_tasks(
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()
    query = {"owner_id": current_user["id"]}
    if status is not None:
        query["status"] = status
    if priority is not None:
        query["priority"] = priority
    cursor = db.tasks.find(query).sort("created_at", -1)

    docs = await cursor.to_list(length=200)

    return [serialize_task(d) for d in docs]


@router.post(
    "",
    response_model=TaskOut,
    status_code=status.HTTP_201_CREATED
)
async def create_task(
    payload: TaskCreate,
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

    result = await db.tasks.insert_one(doc)
    doc["_id"] = result.inserted_id

    return serialize_task(doc)


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()
    oid = parse_object_id(task_id)

    doc = await db.tasks.find_one({
        "_id": oid,
        "owner_id": current_user["id"]
    })

    if not doc:
        raise HTTPException(
            status_code=404,
            detail="Task not found."
        )

    return serialize_task(doc)


@router.patch("/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: str,
    payload: TaskUpdate,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()
    oid = parse_object_id(task_id)

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update."
        )

    for field in ("title", "status", "priority"):
        if field in updates and updates[field] is None:
            raise HTTPException(
                status_code=400,
                detail=f"{field} cannot be null."
            )

    if "category_id" in updates:
        await validate_category_reference(db, updates["category_id"], current_user["id"])

    updates["updated_at"] = datetime.now(timezone.utc)

    doc = await db.tasks.find_one_and_update(
        {
            "_id": oid,
            "owner_id": current_user["id"]
        },
        {"$set": updates},
        return_document=ReturnDocument.AFTER,
    )

    if not doc:
        raise HTTPException(
            status_code=404,
            detail="Task not found."
        )

    return serialize_task(doc)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
async def delete_task(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    db = get_db()
    oid = parse_object_id(task_id)

    result = await db.tasks.delete_one({
        "_id": oid,
        "owner_id": current_user["id"]
    })

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Task not found."
        )
