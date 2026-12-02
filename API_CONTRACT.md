# Expert Assistant REST API contract

Base URL: `http://localhost:8000`. All paths below omit a trailing slash. FastAPI may redirect a trailing slash; clients should use the paths shown. JSON requests use `Content-Type: application/json`. The browser client is `frontend/src/lib/api.ts` and sends `credentials: "include"`.

Authentication uses the HttpOnly `access_token` cookie. All endpoints below require a valid session except registration, login, logout, and health. The server derives `owner_id` from that session; JSON payloads cannot set it. Resource IDs are MongoDB ObjectId strings.

## Response objects

- `User`: `id`, `full_name`, `email`, `created_at`. Registration accepts legacy `name` as an input alias; responses use `full_name`.
- `Task`: `id`, `title`, `description?`, `status`, `priority`, `due_date?`, `category_id?`, `owner_id`, `created_at`, `updated_at`. Status: `todo | in_progress | done`; priority: `low | medium | high`.
- `Note`: `id`, `title`, `content`, `tags`, `category_id?`, `owner_id`, `created_at`, `updated_at`.
- `CalendarEvent`: `id`, `title`, `description?`, `starts_at`, `ends_at?`, `location?`, `owner_id`, `created_at`. Input timestamps require an offset; output timestamps are ISO-8601 UTC. MongoDB stores BSON UTC dates.
- `Category`: `id`, `name`, `color?`, `owner_id`, `created_at`, `updated_at`.
- `WorkspacePreferences`: `theme`, `compact_mode`, `default_task_priority`, `daily_digest_enabled`. Defaults: `system`, `false`, `medium`, `false`.
- `UploadedDocument`: `id`, `filename`, `content_type`, `size_bytes`, `storage_provider`, `storage_key`, `status`, `owner_id`, `created_at`. Current storage provider is `local`; uploads remain `uploaded` until indexing exists.
- `ConversationSummary`: `id`, `title`, `owner_id`, `created_at`, `updated_at`, `message_count`. `Conversation` adds `messages[]`; each message has `id`, `role`, `content`, `document_id?`, `attachment_filename?`, `created_at`.

`?` means an optional nullable field. Timestamps in API responses are ISO-8601 strings.

## Canonical Day 1 endpoints

| Method | Path | Request | Success |
|---|---|---|---|
| POST | `/api/auth/register` | `{full_name, email, password}` | `201 User`; sets cookie |
| POST | `/api/auth/login` | `{email, password}` | `200 User`; sets cookie |
| POST | `/api/auth/logout` | none | `200 {message}`; clears cookie |
| GET | `/api/auth/me` | none | `200 User` |
| GET | `/api/tasks` | optional `?status=todo|in_progress|done&priority=low|medium|high` | `200 Task[]`, newest first |
| POST | `/api/tasks` | `{title, description?, status?, priority?, due_date?, category_id?}` | `201 Task` |
| GET | `/api/tasks/{id}` | none | `200 Task` |
| PATCH | `/api/tasks/{id}` | partial Task input | `200 Task` |
| DELETE | `/api/tasks/{id}` | none | `204`, empty body |
| GET | `/api/notes` | optional `?q=literal text` (max 100 characters) | `200 Note[]`, newest update first |
| POST | `/api/notes` | `{title, content, tags?, category_id?}` | `201 Note` |
| PATCH | `/api/notes/{id}` | partial Note input | `200 Note` |
| DELETE | `/api/notes/{id}` | none | `204`, empty body |
| GET | `/api/events` | none | `200 CalendarEvent[]`, chronological |
| POST | `/api/events` | `{title, description?, starts_at, ends_at?, location?}` | `201 CalendarEvent` |
| PATCH | `/api/events/{id}` | partial Event input | `200 CalendarEvent` |
| DELETE | `/api/events/{id}` | none | `204`, empty body |
| GET | `/api/categories` | none | `200 Category[]`, name order |
| POST | `/api/categories` | `{name, color?}` | `201 Category` |
| PATCH | `/api/categories/{id}` | `{name?, color?}` | `200 Category` |
| DELETE | `/api/categories/{id}` | none | `204`, empty body; `409` if referenced |
| GET | `/api/preferences` | none | `200 WorkspacePreferences`; persists defaults on first request |
| PATCH | `/api/preferences` | any nonempty subset of preference fields | `200 WorkspacePreferences` |
| POST | `/api/documents/upload` | `multipart/form-data`, field `file` | `201 UploadedDocument` |
| GET | `/api/documents` | none | `200 UploadedDocument[]`, newest first |

Notes search treats `q` as literal case-insensitive text across title, content, and tags. It escapes regex metacharacters and limits query length. Uploaded documents allow `.pdf` (`application/pdf`), `.txt` (`text/plain`), `.md` (Markdown or plain text), and `.docx` (Office MIME type). Maximum file size is 10 MiB. Unsupported extensions or MIME types return `400`; oversized files return `413`. The original basename is retained in metadata, while `storage_key` is a generated internal filename.

## Additional working endpoints

| Method | Path | Request | Success |
|---|---|---|---|
| GET | `/api/notes/{id}` | none | `200 Note` |
| GET | `/api/events/{id}` | none | `200 CalendarEvent` |
| GET | `/api/categories/{id}` | none | `200 Category` |
| DELETE | `/api/documents/{id}` | none | `204`, empty body |
| GET | `/api/conversations` | none | `200 ConversationSummary[]` |
| POST | `/api/conversations` | `{title?}` | `201 Conversation` |
| GET | `/api/conversations/{id}` | none | `200 Conversation` |
| PATCH | `/api/conversations/{id}` | `{title}` | `200 Conversation` |
| POST | `/api/conversations/{id}/messages` | `{content?, document_id?}`; at least one required | `201 Conversation`; appends a user message |
| DELETE | `/api/conversations/{id}` | none | `204`, empty body |
| GET | `/api/health` | none; public | `200 {status, database}` |

Conversation endpoints persist user messages and references to that user's uploaded documents. They do not generate AI replies.

## Errors and ownership

- `400`: malformed resource ID, invalid category or document reference, empty update, invalid chronological event range, unsupported upload, or invalid nullable update.
- `401`: protected route without a valid session.
- `404`: missing resource or a resource owned by another user.
- `409`: duplicate registration email or deletion of a category still used by a task or note.
- `413`: upload exceeds 25 MiB.
- `422`: request schema validation, including invalid status, priority, timestamp, or browser supplied ownership fields.

Every user-owned query filters by authenticated `owner_id`. The `/api/documents` upload uses a browser `FormData` body and leaves its multipart boundary to `fetch`.
