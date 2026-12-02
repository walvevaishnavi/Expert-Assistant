"""Document upload contract: multipart field `file`; max size 10 MiB."""

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from app.core.config import settings
from app.db.mongo import get_db
from app.dependencies import get_current_user
from app.schemas.document import DocumentOut


router = APIRouter(prefix="/api/documents", tags=["Documents"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_UPLOAD_TYPES = {
    ".pdf": {"application/pdf"},
    ".txt": {"text/plain"},
    ".md": {"text/markdown", "text/x-markdown", "text/plain"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
}
BACKEND_DIR = Path(__file__).resolve().parents[2]


def upload_directory() -> Path:
    configured = Path(settings.UPLOAD_DIR)
    return (configured if configured.is_absolute() else BACKEND_DIR / configured).resolve()


def serialize_document(doc: dict) -> DocumentOut:
    return DocumentOut(id=str(doc["_id"]), filename=doc["filename"],
                       content_type=doc["content_type"], size_bytes=doc["size_bytes"],
                       storage_provider=doc.get("storage_provider", "local"),
                       storage_key=doc.get("storage_key", doc.get("stored_name", "")),
                       status=doc["status"], owner_id=doc["owner_id"],
                       created_at=doc["created_at"])


@router.post("/upload", response_model=DocumentOut, status_code=201)
async def upload_document(file: UploadFile = File(...),
                          current_user: dict = Depends(get_current_user)):
    """Upload multipart/form-data with a `file` field (maximum 10 MiB)."""
    original_name = Path((file.filename or "").replace("\\", "/")).name
    if not original_name or original_name in (".", ".."):
        raise HTTPException(400, "A valid filename is required.")
    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if content_type not in ALLOWED_UPLOAD_TYPES.get(Path(original_name).suffix.lower(), set()):
        raise HTTPException(400, "Unsupported document type. Use PDF, TXT, MD, or DOCX.")

    directory = upload_directory()
    await run_in_threadpool(directory.mkdir, parents=True, exist_ok=True)
    stored_name = uuid4().hex
    destination = directory / stored_name
    size = 0
    try:
        with destination.open("xb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "File exceeds the 10 MiB upload limit.")
                await run_in_threadpool(output.write, chunk)
        doc = {"filename": original_name,
               "content_type": content_type,
               "size_bytes": size, "status": "uploaded", "owner_id": current_user["id"],
               "created_at": datetime.now(timezone.utc),
               "storage_provider": "local", "storage_key": stored_name}
        result = await get_db().documents.insert_one(doc)
    except Exception:
        await run_in_threadpool(destination.unlink, missing_ok=True)
        raise
    finally:
        await file.close()
    doc["_id"] = result.inserted_id
    return serialize_document(doc)


@router.get("", response_model=list[DocumentOut])
async def list_documents(current_user: dict = Depends(get_current_user)):
    """List the authenticated user's uploaded document metadata."""
    cursor = get_db().documents.find({"owner_id": current_user["id"]}).sort("created_at", -1)
    return [serialize_document(doc) for doc in await cursor.to_list(length=200)]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: str, current_user: dict = Depends(get_current_user)):
    """Remove one owned document and its stored file."""
    if not ObjectId.is_valid(document_id):
        raise HTTPException(400, "Invalid document ID.")
    db = get_db()
    query = {"_id": ObjectId(document_id), "owner_id": current_user["id"]}
    doc = await db.documents.find_one(query)
    if doc is None:
        raise HTTPException(404, "Document not found.")
    stored_name = doc.get("storage_key") or doc.get("stored_name", "")
    if not stored_name or Path(stored_name).name != stored_name:
        raise HTTPException(500, "Invalid stored document path.")
    destination = (upload_directory() / stored_name).resolve()
    if destination.parent != upload_directory():
        raise HTTPException(500, "Invalid stored document path.")
    await run_in_threadpool(destination.unlink, missing_ok=True)
    await db.documents.delete_one(query)
