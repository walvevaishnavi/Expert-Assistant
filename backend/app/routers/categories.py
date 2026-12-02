from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo import ReturnDocument

from app.db.mongo import get_db
from app.dependencies import get_current_user
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate


router = APIRouter(prefix="/api/categories", tags=["Categories"])


def parse_category_id(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(400, "Invalid category ID.")
    return ObjectId(value)


def serialize_category(doc: dict) -> CategoryOut:
    return CategoryOut(id=str(doc["_id"]), name=doc["name"],
                       color=doc.get("color"), owner_id=doc["owner_id"],
                       created_at=doc["created_at"], updated_at=doc["updated_at"])


async def validate_category_reference(db, category_id: str | None, owner_id: str) -> None:
    if category_id is None:
        return
    category = await db.categories.find_one({"_id": parse_category_id(category_id),
                                             "owner_id": owner_id})
    if category is None:
        raise HTTPException(400, "Category does not exist for this user.")


@router.get("", response_model=list[CategoryOut])
async def list_categories(current_user: dict = Depends(get_current_user)):
    cursor = get_db().categories.find({"owner_id": current_user["id"]}).sort("name", 1)
    return [serialize_category(doc) for doc in await cursor.to_list(length=200)]


@router.post("", response_model=CategoryOut, status_code=201)
async def create_category(payload: CategoryCreate, current_user: dict = Depends(get_current_user)):
    now = datetime.now(timezone.utc)
    doc = {**payload.model_dump(), "owner_id": current_user["id"],
           "created_at": now, "updated_at": now}
    result = await get_db().categories.insert_one(doc)
    doc["_id"] = result.inserted_id
    return serialize_category(doc)


@router.get("/{category_id}", response_model=CategoryOut)
async def get_category(category_id: str, current_user: dict = Depends(get_current_user)):
    doc = await get_db().categories.find_one({"_id": parse_category_id(category_id),
                                               "owner_id": current_user["id"]})
    if doc is None:
        raise HTTPException(404, "Category not found.")
    return serialize_category(doc)


@router.patch("/{category_id}", response_model=CategoryOut)
async def update_category(category_id: str, payload: CategoryUpdate,
                          current_user: dict = Depends(get_current_user)):
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(400, "No fields provided.")
    if "name" in updates and updates["name"] is None:
        raise HTTPException(400, "name cannot be null.")
    updates["updated_at"] = datetime.now(timezone.utc)
    doc = await get_db().categories.find_one_and_update(
        {"_id": parse_category_id(category_id), "owner_id": current_user["id"]},
        {"$set": updates}, return_document=ReturnDocument.AFTER)
    if doc is None:
        raise HTTPException(404, "Category not found.")
    return serialize_category(doc)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: str, current_user: dict = Depends(get_current_user)):
    db = get_db()
    query = {"_id": parse_category_id(category_id), "owner_id": current_user["id"]}
    if await db.categories.find_one(query) is None:
        raise HTTPException(404, "Category not found.")
    reference = {"owner_id": current_user["id"], "category_id": category_id}
    if await db.tasks.find_one(reference) or await db.notes.find_one(reference):
        raise HTTPException(409, "Category is in use by a task or note.")
    await db.categories.delete_one(query)
