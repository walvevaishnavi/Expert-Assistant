"""Live Section 7 contract check. Creates and removes only its own Atlas records."""

import asyncio
from pathlib import Path
from uuid import uuid4

from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo import AsyncMongoClient

from app.core.config import settings
from app.main import app
from app.routers.documents import upload_directory


CANONICAL = {
    ("post", "/api/auth/register"), ("post", "/api/auth/login"),
    ("post", "/api/auth/logout"), ("get", "/api/auth/me"),
    ("get", "/api/tasks"), ("post", "/api/tasks"),
    ("get", "/api/tasks/{task_id}"), ("patch", "/api/tasks/{task_id}"),
    ("delete", "/api/tasks/{task_id}"),
    ("get", "/api/notes"), ("post", "/api/notes"),
    ("patch", "/api/notes/{note_id}"), ("delete", "/api/notes/{note_id}"),
    ("get", "/api/events"), ("post", "/api/events"),
    ("patch", "/api/events/{event_id}"), ("delete", "/api/events/{event_id}"),
    ("get", "/api/categories"), ("post", "/api/categories"),
    ("patch", "/api/categories/{category_id}"),
    ("delete", "/api/categories/{category_id}"),
    ("get", "/api/preferences"), ("patch", "/api/preferences"),
    ("post", "/api/documents/upload"), ("get", "/api/documents"),
}


class Session:
    """Use one TestClient event loop with explicit per-user cookie headers."""

    def __init__(self, client: TestClient, token: str | None):
        self.client = client
        self.token = token

    def request(self, method: str, path: str, **kwargs):
        headers = dict(kwargs.pop("headers", {}))
        headers["cookie"] = f"access_token={self.token}" if self.token else ""
        return self.client.request(method, path, headers=headers, **kwargs)

    def get(self, path: str, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs):
        return self.request("POST", path, **kwargs)

    def patch(self, path: str, **kwargs):
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs):
        return self.request("DELETE", path, **kwargs)


async def cleanup(user_ids: set[str], storage_keys: set[str]) -> None:
    client = AsyncMongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=10000)
    try:
        db = client["expert_assistant"]
        for name in ("tasks", "notes", "events", "categories", "preferences",
                     "conversations", "documents"):
            await db[name].delete_many({"owner_id": {"$in": list(user_ids)}})
        if user_ids:
            await db.users.delete_many({"_id": {"$in": [ObjectId(value) for value in user_ids]}})
    finally:
        await client.close()
    directory = upload_directory()
    for key in storage_keys:
        if Path(key).name == key:
            (directory / key).unlink(missing_ok=True)


def main() -> None:
    spec = app.openapi()
    actual = {(method, path) for path, methods in spec["paths"].items()
              for method in methods if method in {"get", "post", "patch", "delete"}}
    assert CANONICAL <= actual, "Canonical route missing"
    assert all(not path.endswith("/") for _, path in CANONICAL)

    user_ids: set[str] = set()
    storage_keys: set[str] = set()
    results: dict[str, int] = {}

    def expect(label: str, response, code: int, fields: set[str] | None = None):
        results[label] = response.status_code
        assert response.status_code == code, f"{label}: HTTP {response.status_code}, expected {code}"
        if code == 204:
            assert response.content == b"", f"{label}: unexpected response body"
        if fields is not None:
            assert fields <= response.json().keys(), f"{label}: response fields missing"
        return response.json() if response.content else None

    token = uuid4().hex
    email_a = f"contract-a-{token}@example.com"
    email_b = f"contract-b-{token}@example.com"
    password = "Temporary-Contract-Password-42!"
    try:
        with TestClient(app) as client:
            user_fields = {"id", "full_name", "email", "created_at"}
            a = expect("POST auth/register", client.post("/api/auth/register", json={
                "full_name": "Contract Test A", "email": email_a, "password": password,
            }), 201, user_fields)
            user_ids.add(a["id"])
            token_a = client.cookies.get("access_token")
            expect("POST auth/register duplicate", client.post("/api/auth/register", json={
                "full_name": "Contract Test A", "email": email_a, "password": password,
            }), 409)
            b = expect("POST auth/register second", client.post("/api/auth/register", json={
                "full_name": "Contract Test B", "email": email_b, "password": password,
            }), 201, user_fields)
            user_ids.add(b["id"])
            token_b = client.cookies.get("access_token")
            alice = Session(client, token_a)
            bob = Session(client, token_b)
            anonymous = Session(client, None)
            expect("GET auth/me", alice.get("/api/auth/me"), 200, user_fields)
            expect("POST auth/logout", alice.post("/api/auth/logout"), 200)
            expect("GET auth/me logged out", anonymous.get("/api/auth/me"), 401)
            expect("POST auth/login", alice.post("/api/auth/login", json={
                "email": email_a, "password": password,
            }), 200, user_fields)
            expect("POST auth/login invalid", anonymous.post("/api/auth/login", json={
                "email": email_a, "password": "wrong",
            }), 401)

            protected = [
                ("GET", "/api/auth/me", {}),
                ("GET", "/api/tasks", {}), ("POST", "/api/tasks", {"json": {"title": "x"}}),
                ("GET", "/api/tasks/507f1f77bcf86cd799439011", {}),
                ("PATCH", "/api/tasks/507f1f77bcf86cd799439011", {"json": {"title": "x"}}),
                ("DELETE", "/api/tasks/507f1f77bcf86cd799439011", {}),
                ("GET", "/api/notes", {}),
                ("POST", "/api/notes", {"json": {"title": "x", "content": "x"}}),
                ("PATCH", "/api/notes/507f1f77bcf86cd799439011", {"json": {"title": "x"}}),
                ("DELETE", "/api/notes/507f1f77bcf86cd799439011", {}),
                ("GET", "/api/events", {}),
                ("POST", "/api/events", {"json": {"title": "x", "starts_at": "2026-12-02T10:00:00Z"}}),
                ("PATCH", "/api/events/507f1f77bcf86cd799439011", {"json": {"title": "x"}}),
                ("DELETE", "/api/events/507f1f77bcf86cd799439011", {}),
                ("GET", "/api/categories", {}),
                ("POST", "/api/categories", {"json": {"name": "x"}}),
                ("PATCH", "/api/categories/507f1f77bcf86cd799439011", {"json": {"name": "x"}}),
                ("DELETE", "/api/categories/507f1f77bcf86cd799439011", {}),
                ("GET", "/api/preferences", {}),
                ("PATCH", "/api/preferences", {"json": {"theme": "dark"}}),
                ("POST", "/api/documents/upload", {"files": {"file": ("x.txt", b"x", "text/plain")}}),
                ("GET", "/api/documents", {}),
            ]
            assert all(anonymous.request(method, path, **kwargs).status_code == 401
                       for method, path, kwargs in protected), "Protected route accepted anonymous request"
            results["protected endpoints without session"] = 401
            expect("GET tasks invalid cookie", Session(client, "invalid").get("/api/tasks"), 401)

            category = expect("POST categories", alice.post("/api/categories", json={
                "name": "Contract", "color": "#123456",
            }), 201, {"id", "name", "color", "owner_id", "created_at", "updated_at"})
            category_id = category["id"]
            expect("GET categories", alice.get("/api/categories"), 200)
            expect("PATCH categories/{id}", alice.patch(f"/api/categories/{category_id}", json={"color": "#abcdef"}), 200)
            expect("GET categories other owner", bob.get(f"/api/categories/{category_id}"), 404)

            task = expect("POST tasks", alice.post("/api/tasks", json={
                "title": "Contract task", "status": "todo", "priority": "high", "category_id": category_id,
            }), 201, {"id", "title", "status", "priority", "owner_id", "created_at", "updated_at"})
            task_id = task["id"]
            expect("GET tasks", alice.get("/api/tasks"), 200)
            assert len(alice.get("/api/tasks?status=todo&priority=high").json()) == 1
            assert alice.get("/api/tasks?status=done").json() == []
            expect("GET tasks/{id}", alice.get(f"/api/tasks/{task_id}"), 200)
            expect("PATCH tasks/{id}", alice.patch(f"/api/tasks/{task_id}", json={"status": "in_progress"}), 200)
            expect("GET tasks other owner", bob.get(f"/api/tasks/{task_id}"), 404)
            expect("POST tasks invalid", alice.post("/api/tasks", json={"title": "x", "priority": "urgent"}), 422)
            expect("GET tasks invalid filter", alice.get("/api/tasks?status=bogus"), 422)

            note = expect("POST notes", alice.post("/api/notes", json={
                "title": "Literal [a]", "content": "Needle", "tags": ["contract"], "category_id": category_id,
            }), 201, {"id", "title", "content", "tags", "owner_id", "created_at", "updated_at"})
            note_id = note["id"]
            expect("GET notes", alice.get("/api/notes"), 200)
            assert [item["id"] for item in alice.get("/api/notes?q=%5Ba%5D").json()] == [note_id]
            assert alice.get("/api/notes?q=.%2A").json() == []
            expect("PATCH notes/{id}", alice.patch(f"/api/notes/{note_id}", json={"content": "Updated"}), 200)
            expect("PATCH notes other owner", bob.patch(f"/api/notes/{note_id}", json={"title": "x"}), 404)
            expect("POST notes invalid", alice.post("/api/notes", json={"title": "x", "content": "x", "tags": "wrong"}), 422)

            late = expect("POST events late", alice.post("/api/events", json={
                "title": "Later", "starts_at": "2026-12-04T10:00:00+05:30",
            }), 201, {"id", "title", "starts_at", "owner_id", "created_at"})
            early = expect("POST events", alice.post("/api/events", json={
                "title": "Earlier", "starts_at": "2026-12-03T10:00:00+05:30",
            }), 201)
            assert late["starts_at"].endswith("Z")
            assert [item["id"] for item in alice.get("/api/events").json()] == [early["id"], late["id"]]
            expect("GET events", alice.get("/api/events"), 200)
            expect("PATCH events/{id}", alice.patch(f"/api/events/{early['id']}", json={"location": "Room"}), 200)
            expect("PATCH events other owner", bob.patch(f"/api/events/{early['id']}", json={"title": "x"}), 404)
            expect("POST events invalid", alice.post("/api/events", json={"title": "x", "starts_at": "2026-12-03T10:00:00"}), 422)

            prefs = expect("GET preferences", alice.get("/api/preferences"), 200,
                           {"theme", "compact_mode", "default_task_priority", "daily_digest_enabled"})
            assert prefs == {"theme": "system", "compact_mode": False,
                             "default_task_priority": "medium", "daily_digest_enabled": False}
            expect("PATCH preferences", alice.patch("/api/preferences", json={"theme": "dark"}), 200)
            expect("PATCH preferences null", alice.patch("/api/preferences", json={"theme": None}), 400)
            assert bob.get("/api/preferences").json()["theme"] == "system"

            expect("POST documents unsupported", alice.post("/api/documents/upload", files={
                "file": ("bad.exe", b"x", "application/octet-stream"),
            }), 400)
            expect("POST documents oversized", alice.post("/api/documents/upload", files={
                "file": ("large.txt", b"x" * (10 * 1024 * 1024 + 1), "text/plain"),
            }), 413)
            document = expect("POST documents/upload", alice.post("/api/documents/upload", files={
                "file": ("contract.txt", b"contract", "text/plain"),
            }), 201, {"id", "filename", "content_type", "size_bytes", "storage_provider",
                     "storage_key", "status", "owner_id", "created_at"})
            storage_keys.add(document["storage_key"])
            assert document["status"] == "uploaded"
            expect("GET documents", alice.get("/api/documents"), 200)
            expect("GET documents other owner", bob.get("/api/documents"), 200)
            assert bob.get("/api/documents").json() == []
            expect("DELETE documents other owner", bob.delete(f"/api/documents/{document['id']}"), 404)

            thread = expect("POST conversations", alice.post("/api/conversations", json={"title": "Test"}), 201)
            expect("POST conversation message", alice.post(f"/api/conversations/{thread['id']}/messages",
                json={"content": "Stored", "document_id": document["id"]}), 201)
            assert alice.get(f"/api/conversations/{thread['id']}").json()["messages"][0]["content"] == "Stored"
            expect("GET conversation other owner", bob.get(f"/api/conversations/{thread['id']}"), 404)

            for resource, path, body in (
                ("tasks", "/api/tasks/bad", None),
                ("notes", "/api/notes/bad", {"title": "x"}),
                ("events", "/api/events/bad", {"title": "x"}),
                ("categories", "/api/categories/bad", {"name": "x"}),
            ):
                response = alice.get(path) if body is None else alice.patch(path, json=body)
                expect(f"malformed {resource} ID", response, 400)
            expect("malformed document ID", alice.delete("/api/documents/bad"), 400)
            missing_id = str(ObjectId())
            for path in (f"/api/tasks/{missing_id}", f"/api/notes/{missing_id}",
                         f"/api/events/{missing_id}", f"/api/categories/{missing_id}"):
                expect(f"missing {path}", alice.get(path), 404)

            expect("DELETE tasks/{id}", alice.delete(f"/api/tasks/{task_id}"), 204)
            expect("DELETE notes/{id}", alice.delete(f"/api/notes/{note_id}"), 204)
            expect("DELETE events/{id}", alice.delete(f"/api/events/{early['id']}"), 204)
            expect("DELETE events late", alice.delete(f"/api/events/{late['id']}"), 204)
            expect("DELETE categories/{id}", alice.delete(f"/api/categories/{category_id}"), 204)
            expect("DELETE documents/{id}", alice.delete(f"/api/documents/{document['id']}"), 204)
            expect("DELETE conversations/{id}", alice.delete(f"/api/conversations/{thread['id']}"), 204)
        print("canonical_routes:", len(CANONICAL), "verified")
        print("live_checks:", len(results), "passed")
        print("anonymous_protected_methods:", len(protected), "returned 401")
        print("test_records_created:", len(user_ids), "temporary accounts")
    finally:
        asyncio.run(cleanup(user_ids, storage_keys))
        print("temporary_records_cleanup: complete")


if __name__ == "__main__":
    main()
