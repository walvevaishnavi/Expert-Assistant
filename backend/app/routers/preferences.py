from fastapi import APIRouter, Depends, HTTPException
from pymongo import ReturnDocument

from app.db.mongo import get_db
from app.dependencies import get_current_user
from app.schemas.preferences import PreferencesOut, PreferencesUpdate


router = APIRouter(prefix="/api/preferences", tags=["Preferences"])


@router.get("", response_model=PreferencesOut)
async def get_preferences(current_user: dict = Depends(get_current_user)):
    defaults = PreferencesOut().model_dump()
    doc = await get_db().preferences.find_one_and_update(
        {"owner_id": current_user["id"]},
        {"$setOnInsert": {"owner_id": current_user["id"], **defaults}},
        upsert=True, return_document=ReturnDocument.AFTER)
    return PreferencesOut.model_validate(doc)


@router.patch("", response_model=PreferencesOut)
async def update_preferences(payload: PreferencesUpdate,
                             current_user: dict = Depends(get_current_user)):
    updates = payload.model_dump(exclude_unset=True)
    if any(value is None for value in updates.values()):
        raise HTTPException(400, "Preference values cannot be null.")
    if not updates:
        raise HTTPException(400, "No fields provided.")
    await get_preferences(current_user)
    doc = await get_db().preferences.find_one_and_update(
        {"owner_id": current_user["id"]},
        {"$set": updates}, return_document=ReturnDocument.AFTER)
    return PreferencesOut.model_validate(doc)
