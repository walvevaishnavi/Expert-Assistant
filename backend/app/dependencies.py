from bson import ObjectId
from fastapi import Cookie, HTTPException
from jwt import InvalidTokenError

from app.core.security import decode_access_token
from app.db.mongo import get_db
from app.services.auth_service import serialize_user


async def get_current_user(
    access_token: str | None = Cookie(default=None)
) -> dict:

    if not access_token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    try:
        payload = decode_access_token(access_token)
        user_id = payload.get("sub")

        if not user_id or not ObjectId.is_valid(user_id):
            raise ValueError("Invalid user ID")

    except (InvalidTokenError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session."
        )

    db = get_db()

    user = await db.users.find_one({
        "_id": ObjectId(user_id)
    })

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found."
        )

    return serialize_user(user)
