from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db.mongo import (
    close_mongo_connection,
    connect_to_mongo,
    mongo,
)
from app.routers import auth, tasks, notes, events, categories, preferences, documents, conversations


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await connect_to_mongo()
        yield
    finally:
        await close_mongo_connection()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.get("/api/health", tags=["Health"])
async def health_check():
    if mongo.client is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not initialized"
        )

    try:
        await mongo.client.admin.command("ping")
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable"
        )

    return {
        "status": "ok",
        "database": "connected"
    }


# Authentication router
app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(notes.router)
app.include_router(events.router)
app.include_router(categories.router)
app.include_router(preferences.router)
app.include_router(documents.router)
app.include_router(conversations.router)
