from datetime import datetime, timezone

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from pymongo.errors import DuplicateKeyError

from app.db.mongo import get_db
from app.core.security import hash_password, verify_password
from app.schemas.auth import UserRegister, UserLogin


def serialize_user(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "full_name": doc.get("full_name") or doc.get("name", ""),
        "email": doc["email"],
        "created_at": doc["created_at"],
    }


async def register_user(payload: UserRegister) -> dict:
    db = get_db()
    email = str(payload.email).strip().lower()

    existing = await db.users.find_one({"email": email})

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email already registered."
        )

    password_hash = await run_in_threadpool(
        hash_password, payload.password
    )

    doc = {
        "full_name": payload.full_name.strip(),
        "email": email,
        "password_hash": password_hash,
        "created_at": datetime.now(timezone.utc),
    }

    try:
        result = await db.users.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Email already registered."
        )

    doc["_id"] = result.inserted_id

    return serialize_user(doc)


async def authenticate_user(payload: UserLogin) -> dict:
    db = get_db()

    user = await db.users.find_one({
        "email": str(payload.email).strip().lower()
    })

    if not user or not await run_in_threadpool(
        verify_password,
        payload.password,
        user["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    return serialize_user(user)
