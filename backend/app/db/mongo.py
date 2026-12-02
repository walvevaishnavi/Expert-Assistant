from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from app.core.config import settings


class MongoManager:
    client: AsyncMongoClient | None = None
    db: AsyncDatabase | None = None


mongo = MongoManager()


async def connect_to_mongo() -> None:
    mongo.client = AsyncMongoClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=10000
    )

    mongo.db = mongo.client[settings.MONGODB_DB_NAME]

    await mongo.client.admin.command("ping")

    # Prevent duplicate email registrations
    await mongo.db.users.create_index("email", unique=True)
    # Add the workshop field to legacy accounts without changing credentials or IDs.
    await mongo.db.users.update_many(
        {"full_name": {"$exists": False}, "name": {"$type": "string"}},
        [{"$set": {"full_name": "$name"}}],
    )
    await mongo.db.preferences.create_index("owner_id", unique=True)
    await mongo.db.tasks.create_index([("owner_id", 1), ("created_at", -1)])
    await mongo.db.notes.create_index([("owner_id", 1), ("updated_at", -1)])
    await mongo.db.events.create_index([("owner_id", 1), ("starts_at", 1)])
    await mongo.db.categories.create_index([("owner_id", 1), ("name", 1)])
    await mongo.db.conversations.create_index([("owner_id", 1), ("updated_at", -1)])
    await mongo.db.documents.create_index([("owner_id", 1), ("created_at", -1)])

    print("MongoDB Atlas connected successfully")
    print("Unique email index created successfully")


async def close_mongo_connection() -> None:
    if mongo.client is not None:
        await mongo.client.close()
        mongo.client = None
        mongo.db = None
        print("MongoDB connection closed")


def get_db() -> AsyncDatabase:
    if mongo.db is None:
        raise RuntimeError("Database connection is not initialized.")

    return mongo.db
