export type TaskStatus = "todo" | "in_progress" | "done";
export type TaskPriority = "low" | "medium" | "high";

export interface User {
    id: string;
    full_name: string;
    email: string;
    created_at: string;
}

export interface Task {
    id: string;
    title: string;
    description?: string | null;
    status: TaskStatus;
    priority: TaskPriority;
    due_date?: string | null;
    category_id?: string | null;
    owner_id: string;
    created_at: string;
    updated_at: string;
}

export interface Note {
    id: string;
    title: string;
    content: string;
    tags: string[];
    category_id?: string | null;
    owner_id: string;
    created_at: string;
    updated_at: string;
}

export interface CalendarEvent {
    id: string;
    title: string;
    description?: string | null;
    starts_at: string;
    ends_at?: string | null;
    location?: string | null;
    owner_id: string;
    created_at: string;
}

export interface Category {
    id: string;
    name: string;
    color?: string | null;
    owner_id: string;
    created_at: string;
    updated_at: string;
}

export interface WorkspacePreferences {
    theme: "light" | "dark" | "system";
    compact_mode: boolean;
    default_task_priority: TaskPriority;
    daily_digest_enabled: boolean;
}

export interface UploadedDocument {
    id: string;
    filename: string;
    content_type: string;
    size_bytes: number;
    storage_provider: "local";
    storage_key: string;
    status: "uploaded" | "indexed";
    owner_id: string;
    created_at: string;
}

export interface ConversationMessage {
    id: string;
    role: "user" | "assistant";
    content: string;
    document_id: string | null;
    attachment_filename: string | null;
    created_at: string;
}

export interface ConversationSummary {
    id: string;
    title: string;
    owner_id: string;
    created_at: string;
    updated_at: string;
    message_count: number;
}

export interface Conversation extends ConversationSummary {
    messages: ConversationMessage[];
}
