"""Headless Chrome verification of the running frontend and backend.

Uses only temporary users and deletes only data owned by those users. The script
prints pass/fail labels, never credentials, tokens, or user document values.
"""

import asyncio
from datetime import datetime, timedelta
import json
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
from uuid import uuid4

from bson import ObjectId
import httpx
from pymongo import AsyncMongoClient
from websockets.sync.client import connect

from app.core.config import settings
from app.routers.documents import upload_directory


CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
FRONTEND = "http://localhost:3000"
BACKEND = "http://localhost:8000"


class Browser:
    def __init__(self, port: int):
        pages = httpx.get(f"http://127.0.0.1:{port}/json", timeout=5).json()
        page = next(item for item in pages if item.get("type") == "page")
        self.socket = connect(page["webSocketDebuggerUrl"], origin=FRONTEND, legacy=True)
        self.next_id = 0

    def close(self):
        self.socket.close()

    def call(self, method: str, params: dict | None = None):
        self.next_id += 1
        expected = self.next_id
        self.socket.send(json.dumps({"id": expected, "method": method, "params": params or {}}))
        while True:
            message = json.loads(self.socket.recv(timeout=20))
            if message.get("id") == expected:
                if "error" in message:
                    raise RuntimeError(f"Chrome command failed: {method}")
                return message.get("result", {})

    def eval(self, expression: str):
        result = self.call("Runtime.evaluate", {
            "expression": expression, "awaitPromise": True, "returnByValue": True,
        })
        if "exceptionDetails" in result:
            raise RuntimeError("Chrome page evaluation failed")
        return result.get("result", {}).get("value")

    def wait(self, expression: str, label: str, timeout: float = 15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if self.eval(expression):
                    return
            except RuntimeError:
                pass
            time.sleep(0.15)
        raise AssertionError(f"Browser wait failed: {label}")

    def navigate(self, path: str, ready_selector: str):
        self.call("Page.navigate", {"url": FRONTEND + path})
        self.wait(f"document.readyState === 'complete' && !!document.querySelector({json.dumps(ready_selector)})",
                  f"navigate {path}")

    def reload(self, ready_selector: str):
        self.call("Page.reload", {"ignoreCache": True})
        self.wait(f"document.readyState === 'complete' && !!document.querySelector({json.dumps(ready_selector)})",
                  "reload")

    def fill(self, selector: str, value: str):
        expression = f"""(() => {{
          const el = document.querySelector({json.dumps(selector)});
          if (!el) return false;
          const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
          Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, {json.dumps(value)});
          el.dispatchEvent(new Event('input', {{bubbles: true}}));
          el.dispatchEvent(new Event('change', {{bubbles: true}}));
          return el.value === {json.dumps(value)};
        }})()"""
        assert self.eval(expression), f"Cannot fill {selector}"

    def select(self, selector: str, value: str):
        assert self.eval(f"""(() => {{ const el = document.querySelector({json.dumps(selector)});
          if (!el) return false; el.value = {json.dumps(value)};
          el.dispatchEvent(new Event('change', {{bubbles: true}})); return el.value === {json.dumps(value)}; }})()""")

    def click(self, selector: str):
        assert self.eval(f"""(() => {{ const el = document.querySelector({json.dumps(selector)});
          if (!el) return false; el.click(); return true; }})()"""), f"Cannot click {selector}"

    def click_text(self, text: str):
        assert self.eval(f"""(() => {{ const el = [...document.querySelectorAll('button')]
          .find(item => item.textContent?.includes({json.dumps(text)}));
          if (!el) return false; el.click(); return true; }})()"""), f"Cannot click {text}"

    def api(self, method: str, path: str, payload: dict | None = None):
        options = {"method": method, "credentials": "include"}
        if payload is not None:
            options["headers"] = {"Content-Type": "application/json"}
            options["body"] = json.dumps(payload)
        return self.eval(f"""(async () => {{ const response = await fetch({json.dumps(BACKEND + path)}, {json.dumps(options)});
          return {{status: response.status, data: response.status === 204 ? null : await response.json()}}; }})()""")

    def set_file(self, selector: str, filename: Path):
        root = self.call("DOM.getDocument")["root"]["nodeId"]
        node = self.call("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
        assert node, "File input missing"
        self.call("DOM.setFileInputFiles", {"files": [str(filename)], "nodeId": node})


async def cleanup(emails: set[str]) -> None:
    client = AsyncMongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=10000)
    try:
        db = client[settings.MONGODB_DB_NAME]
        users = await db.users.find({"email": {"$in": list(emails)}}, {"_id": 1}).to_list(length=10)
        owner_ids = [str(user["_id"]) for user in users]
        if not owner_ids:
            return
        documents = await db.documents.find({"owner_id": {"$in": owner_ids}},
                                            {"storage_key": 1, "stored_name": 1}).to_list(length=100)
        for name in ("tasks", "notes", "events", "categories", "preferences", "conversations", "documents"):
            await db[name].delete_many({"owner_id": {"$in": owner_ids}})
        await db.users.delete_many({"_id": {"$in": [ObjectId(value) for value in owner_ids]}})
        directory = upload_directory()
        for document in documents:
            key = document.get("storage_key") or document.get("stored_name")
            if key and Path(key).name == key:
                (directory / key).unlink(missing_ok=True)
    finally:
        await client.close()


def main() -> None:
    assert CHROME.exists(), "Chrome is not installed"
    assert httpx.get(FRONTEND, timeout=5).status_code == 200
    assert httpx.get(BACKEND + "/api/health", timeout=5).json() == {"status": "ok", "database": "connected"}
    token = uuid4().hex
    email_a = f"section08-a-{token}@example.com"
    email_b = f"section08-b-{token}@example.com"
    password = "Aa1!" + secrets.token_urlsafe(18)
    emails = {email_a, email_b}
    results: list[str] = []
    process = None
    browser = None
    try:
        with tempfile.TemporaryDirectory() as profile:
            process = subprocess.Popen([str(CHROME), "--headless=new", "--no-first-run",
                "--no-default-browser-check", "--disable-gpu", "--remote-allow-origins=*",
                "--remote-debugging-port=0", f"--user-data-dir={profile}", FRONTEND + "/auth"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW)
            marker = Path(profile) / "DevToolsActivePort"
            for _ in range(100):
                if marker.exists():
                    break
                time.sleep(0.1)
            assert marker.exists(), "Chrome DevTools did not start"
            browser = Browser(int(marker.read_text().splitlines()[0]))
            try:
                browser.wait("[...document.querySelectorAll('button')].some(b => b.textContent?.includes('Need an account?'))", "auth form")
                browser.click_text("Need an account?")
                browser.wait("!!document.querySelector('#full-name')", "registration form")
                browser.fill("#full-name", "Section08 Test A")
                browser.fill("#account-email", email_a)
                browser.fill("#account-password", password)
                browser.click("button[type=submit]")
                browser.wait("document.body.innerText.includes('Signed in as')", "registration")
                assert browser.api("GET", "/api/auth/me")["status"] == 200
                assert not browser.eval("document.cookie.includes('access_token')")
                cookies = browser.call("Network.getCookies", {"urls": [BACKEND]})["cookies"]
                assert any(cookie["name"] == "access_token" and cookie["httpOnly"]
                           and not cookie["secure"] for cookie in cookies)
                results.append("browser registration and HttpOnly cookie")

                task_title = "section08-task-" + token[:8]
                browser.navigate("/tasks", "#task-title")
                browser.wait("!document.body.innerText.includes('Loading tasks...')", "tasks ready")
                browser.fill("#task-title", task_title)
                browser.select("#task-priority", "high")
                browser.click("button[type=submit]")
                browser.wait(f"document.body.innerText.includes({json.dumps(task_title)})", "task creation")
                tasks = browser.api("GET", "/api/tasks")["data"]
                assert len(tasks) == 1 and tasks[0]["priority"] == "high"
                task_id = tasks[0]["id"]
                browser.reload("#task-title")
                browser.wait(f"document.body.innerText.includes({json.dumps(task_title)})", "task after refresh")
                browser.click('[aria-label="Change status from To do"]')
                browser.wait("document.body.innerText.includes('In progress')", "task update")
                assert browser.api("GET", f"/api/tasks/{task_id}")["data"]["status"] == "in_progress"
                results.append("browser task create, refresh, update")

                note_title = "section08-note-" + token[:8]
                browser.navigate("/notes", "#note-title")
                browser.wait("!document.body.innerText.includes('Loading notes...')", "notes ready")
                browser.fill("#note-title", note_title)
                browser.fill("#note-body", "Initial note")
                browser.click("button[type=submit]")
                browser.wait(f"document.body.innerText.includes({json.dumps(note_title)})", "note creation")
                note_id = browser.api("GET", "/api/notes")["data"][0]["id"]
                browser.click(f'[aria-label="Edit {note_title}"]')
                browser.fill("#note-body", "Edited note")
                browser.click("button[type=submit]")
                browser.wait("document.body.innerText.includes('Edited note')", "note edit")
                browser.reload("#note-title")
                browser.wait("document.body.innerText.includes('Edited note')", "note after refresh")
                assert browser.api("GET", f"/api/notes/{note_id}")["data"]["content"] == "Edited note"
                results.append("browser note create, edit, refresh")

                event_title = "section08-event-" + token[:8]
                browser.navigate("/events", "#event-title")
                browser.wait("!document.body.innerText.includes('Loading events...')", "events ready")
                browser.fill("#event-title", event_title)
                future = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
                browser.fill("#event-start", future)
                browser.click("button[type=submit]")
                try:
                    browser.wait(f"document.body.innerText.includes({json.dumps(event_title)})", "event creation", 30)
                except AssertionError:
                    print("event_ui_alert:", browser.eval("document.querySelector('[role=alert]')?.textContent || null"))
                    print("event_form_valid:", browser.eval("document.querySelector('form')?.checkValidity()"))
                    print("event_title_valid:", browser.eval("document.querySelector('#event-title')?.validity.valid"))
                    print("event_title_present:", browser.eval("Boolean(document.querySelector('#event-title')?.value)"))
                    print("event_start_valid:", browser.eval("document.querySelector('#event-start')?.validity.valid"))
                    print("event_start_value:", browser.eval("document.querySelector('#event-start')?.value"))
                    print("event_api_count:", len(browser.api("GET", "/api/events")["data"]))
                    raise
                event_id = browser.api("GET", "/api/events")["data"][0]["id"]
                assert browser.api("GET", f"/api/events/{event_id}")["status"] == 200
                results.append("browser event create and retrieve")

                browser.navigate("/settings", "#theme")
                browser.select("#theme", "dark")
                browser.click("button[type=submit]")
                browser.wait("document.body.innerText.includes('Preferences saved by the backend')", "preferences update")
                browser.reload("#theme")
                browser.wait("document.querySelector('#theme')?.value === 'dark'", "preferences after refresh")
                results.append("browser preferences persistence")

                browser.navigate("/", '[data-slot="card"]')
                def count(label):
                    return browser.eval(f"""(() => {{ const card = [...document.querySelectorAll('[data-slot="card"]')]
                      .find(item => item.querySelector('[data-slot="card-title"]')?.textContent === {json.dumps(label)});
                      return card?.querySelector('.text-3xl')?.textContent; }})()""")
                browser.wait("[...document.querySelectorAll('[data-slot=card] .text-3xl')].every(item => item.textContent !== '…')", "dashboard loaded")
                assert count("Open Tasks") == "1"
                assert count("Upcoming Events") == "1"
                assert count("Recent Notes") == "1"
                results.append("browser dashboard counts")

                browser.navigate("/chat", "input[type=file]")
                browser.wait("!document.querySelector('button[type=submit]')?.disabled", "chat ready")
                attachment = Path(profile) / "section08.txt"
                attachment.write_text("Section 08 integration test", encoding="utf-8")
                browser.set_file("input[type=file]", attachment)
                browser.wait("document.body.innerText.includes('section08.txt')", "attachment selected")
                browser.fill("#chat-message", "Section08 persistent message")
                browser.click("button[type=submit]")
                try:
                    browser.wait("document.body.innerText.includes('Section08 persistent message')", "conversation message", 40)
                except AssertionError:
                    print("chat_ui_alert:", browser.eval("document.querySelector('[role=alert]')?.textContent || null"))
                    print("chat_upload_count:", len(browser.api("GET", "/api/documents")["data"]))
                    print("chat_thread_count:", len(browser.api("GET", "/api/conversations")["data"]))
                    raise
                docs = browser.api("GET", "/api/documents")["data"]
                assert len(docs) == 1 and docs[0]["status"] == "uploaded"
                browser.reload("input[type=file]")
                browser.wait("document.body.innerText.includes('Section08 persistent message')", "conversation after refresh")
                assert browser.api("GET", "/api/conversations")["data"][0]["message_count"] == 1
                results.append("browser upload and conversation persistence")

                browser.navigate("/auth", "button")
                browser.wait("document.body.innerText.includes('Signed in as')", "account loaded")
                browser.click_text("Sign out")
                browser.wait("document.body.innerText.includes('Sign in')", "logout")
                assert browser.api("GET", "/api/tasks")["status"] == 401
                results.append("browser logout blocks protected API")

                browser.fill("#account-email", email_a)
                browser.fill("#account-password", password)
                browser.click("button[type=submit]")
                browser.wait("document.body.innerText.includes('Signed in as')", "login")
                assert browser.api("GET", "/api/auth/me")["status"] == 200
                results.append("browser login")

                with httpx.Client(base_url=BACKEND, timeout=20) as second:
                    response = second.post("/api/auth/register", json={"full_name": "Section08 Test B",
                        "email": email_b, "password": password})
                    assert response.status_code == 201, "Second test account registration failed"
                browser.click_text("Sign out")
                browser.wait("document.body.innerText.includes('Sign in')", "logout before isolation")
                browser.fill("#account-email", email_b)
                browser.fill("#account-password", password)
                browser.click("button[type=submit]")
                browser.wait("document.body.innerText.includes('Signed in as')", "second login")
                for path in ("/api/tasks", "/api/notes", "/api/events", "/api/documents", "/api/conversations"):
                    assert browser.api("GET", path)["data"] == [], f"Cross-user data visible: {path}"
                browser.navigate("/", '[data-slot="card"]')
                browser.wait("[...document.querySelectorAll('[data-slot=card] .text-3xl')].every(item => item.textContent !== '…')", "second dashboard loaded")
                assert count("Open Tasks") == "0" and count("Upcoming Events") == "0" and count("Recent Notes") == "0"
                results.append("browser user isolation")

                browser.navigate("/auth", "button")
                browser.wait("document.body.innerText.includes('Signed in as')", "second account loaded")
                browser.click_text("Sign out")
                browser.wait("document.body.innerText.includes('Sign in')", "second logout")
                browser.fill("#account-email", email_a)
                browser.fill("#account-password", password)
                browser.click("button[type=submit]")
                browser.wait("document.body.innerText.includes('Signed in as')", "first account restored")
                browser.navigate("/tasks", "#task-title")
                browser.wait(f"!!document.querySelector({json.dumps('[aria-label=\"Delete ' + task_title + '\"]')})", "task delete button")
                browser.click(f'[aria-label="Delete {task_title}"]')
                browser.wait(f"!document.body.innerText.includes({json.dumps(task_title)})", "task deletion")
                assert browser.api("GET", "/api/tasks")["data"] == []
                browser.navigate("/notes", "#note-title")
                browser.wait(f"!!document.querySelector({json.dumps('[aria-label=\"Delete ' + note_title + '\"]')})", "note delete button")
                browser.click(f'[aria-label="Delete {note_title}"]')
                browser.wait(f"!document.body.innerText.includes({json.dumps(note_title)})", "note deletion")
                assert browser.api("GET", "/api/notes")["data"] == []
                browser.navigate("/events", "#event-title")
                browser.wait(f"!!document.querySelector({json.dumps('[aria-label=\"Delete ' + event_title + '\"]')})", "event delete button")
                browser.click(f'[aria-label="Delete {event_title}"]')
                browser.wait(f"!document.body.innerText.includes({json.dumps(event_title)})", "event deletion")
                assert browser.api("GET", "/api/events")["data"] == []
                results.append("browser task, note, event deletion")
            finally:
                browser.close()
                process.terminate()
                process.wait(timeout=5)
                process = None
    finally:
        if process is not None:
            process.terminate()
            process.wait(timeout=5)
        asyncio.run(cleanup(emails))
        print("temporary_test_data_cleanup: complete")
    for result in results:
        print("PASS:", result)
    print("browser_checks:", len(results), "passed")


if __name__ == "__main__":
    main()
