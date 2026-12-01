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
    print("MongoDB Atlas connected successfully")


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