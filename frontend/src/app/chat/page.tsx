"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { FileText, Paperclip, Plus, Send, Sparkles, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { Conversation, ConversationMessage, ConversationSummary, UploadedDocument } from "@/types/workspace";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { getErrorMessage, LoadingState, Notice, PageHeader } from "@/components/workspace-ui";

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

function MessageBubble({ message }: { message: ConversationMessage }) {
  return <div className={"flex " + (message.role === "user" ? "justify-end" : "justify-start")}><div className={"max-w-[85%] rounded-2xl px-4 py-3 text-sm sm:max-w-[75%] " + (message.role === "user" ? "bg-blue-600 text-white" : "border border-slate-200 bg-white text-slate-800")}><p className="whitespace-pre-wrap break-words">{message.content}</p>{message.attachment_filename && <p className="mt-2 flex items-center gap-1 text-xs opacity-80"><Paperclip className="size-3" />{message.attachment_filename}</p>}</div></div>;
}

function summarize(thread: Conversation): ConversationSummary {
  return { id: thread.id, title: thread.title, owner_id: thread.owner_id,
    created_at: thread.created_at, updated_at: thread.updated_at,
    message_count: thread.message_count };
}

export default function ChatPage() {
  const [threads, setThreads] = useState<ConversationSummary[]>([]);
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [composer, setComposer] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [documentError, setDocumentError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const knowledgeInput = useRef<HTMLInputElement>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    void apiFetch<ConversationSummary[]>("/api/conversations").then(async (items) => {
      if (!active) return;
      setThreads(items);
      if (items[0]) {
        const loaded = await apiFetch<Conversation>(`/api/conversations/${encodeURIComponent(items[0].id)}`);
        if (active) setConversation(loaded);
      }
    }).catch((cause: unknown) => { if (active) setError(getErrorMessage(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [conversation]);
  useEffect(() => {
    let active = true;
    void apiFetch<UploadedDocument[]>("/api/documents")
      .then((items) => { if (active) setDocuments(items); })
      .catch((cause: unknown) => { if (active) setDocumentError(getErrorMessage(cause)); })
      .finally(() => { if (active) setDocumentsLoading(false); });
    return () => { active = false; };
  }, []);

  function chooseChatFile(selected: File | undefined) {
    if (selected && selected.size > MAX_UPLOAD_BYTES) {
      setError("Files must be 10 MB or smaller.");
      setFile(null);
      if (fileInput.current) fileInput.current.value = "";
      return;
    }
    setError("");
    setFile(selected || null);
  }

  async function uploadKnowledgeFile(selected: File | undefined) {
    if (!selected) return;
    if (selected.size > MAX_UPLOAD_BYTES) {
      setDocumentError("Files must be 10 MB or smaller.");
      if (knowledgeInput.current) knowledgeInput.current.value = "";
      return;
    }
    setUploading(true); setDocumentError("");
    try {
      const form = new FormData();
      form.append("file", selected);
      const uploaded = await apiFetch<UploadedDocument>("/api/documents/upload", { method: "POST", body: form });
      setDocuments((current) => [uploaded, ...current]);
    } catch (cause) { setDocumentError(getErrorMessage(cause)); }
    finally { setUploading(false); if (knowledgeInput.current) knowledgeInput.current.value = ""; }
  }

  async function selectThread(id: string) {
    setError(""); setBusy(true);
    try { setConversation(await apiFetch<Conversation>(`/api/conversations/${encodeURIComponent(id)}`)); }
    catch (cause) { setError(getErrorMessage(cause)); }
    finally { setBusy(false); }
  }

  async function newThread() {
    setError(""); setBusy(true);
    try {
      const created = await apiFetch<Conversation>("/api/conversations", { method: "POST", body: JSON.stringify({}) });
      setConversation(created);
      setThreads((current) => [summarize(created), ...current]);
    } catch (cause) { setError(getErrorMessage(cause)); }
    finally { setBusy(false); }
  }

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = composer.trim();
    if (!content && !file) { setError("Write a message or choose a file."); return; }
    if (file && file.size > MAX_UPLOAD_BYTES) { setError("Files must be 10 MB or smaller."); return; }
    setBusy(true); setError("");
    try {
      let thread = conversation;
      if (!thread) {
        const created = await apiFetch<Conversation>("/api/conversations", { method: "POST", body: JSON.stringify({ title: content.slice(0, 80) || file?.name || "New conversation" }) });
        thread = created;
        setConversation(created);
        setThreads((current) => [summarize(created), ...current]);
      }
      let documentId: string | undefined;
      if (file) {
        const form = new FormData();
        form.append("file", file);
        const uploaded = await apiFetch<UploadedDocument>("/api/documents/upload", { method: "POST", body: form });
        documentId = uploaded.id;
        setDocuments((current) => [uploaded, ...current]);
      }
      const updated = await apiFetch<Conversation>(`/api/conversations/${encodeURIComponent(thread.id)}/messages`, {
        method: "POST", body: JSON.stringify({ content, ...(documentId ? { document_id: documentId } : {}) }),
      });
      setConversation(updated);
      setThreads((current) => [summarize(updated), ...current.filter((item) => item.id !== updated.id)]);
      setComposer(""); setFile(null);
      if (fileInput.current) fileInput.current.value = "";
    } catch (cause) { setError(getErrorMessage(cause)); }
    finally { setBusy(false); }
  }

  return <div className="flex min-h-[calc(100vh-9rem)] flex-col">
    <PageHeader title="AI Assistant" description="Your conversation workspace." action={<Button type="button" variant="outline" disabled={busy} onClick={() => void newThread()}><Plus className="size-4" />New thread</Button>} />
    <Notice tone="info" message="Messages and attachments are saved. AI replies arrive after Day 2 integration." />
    {error && <div className="mt-3"><Notice message={error} /></div>}
    <div className="mt-4 flex flex-wrap gap-2" aria-label="Conversation threads">{threads.map((thread) => <Button key={thread.id} type="button" variant={thread.id === conversation?.id ? "default" : "outline"} disabled={busy} onClick={() => void selectThread(thread.id)}>{thread.title}</Button>)}</div>
    <div className="mt-4 flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div aria-label="Conversation history" role="log" aria-live="polite" className="min-h-64 flex-1 space-y-4 overflow-y-auto bg-slate-50 p-4 sm:p-6">
        {loading ? <LoadingState label="Loading conversations..." /> : !conversation?.messages.length ? <div className="flex h-full min-h-64 flex-col items-center justify-center text-center"><div className="rounded-2xl bg-blue-50 p-3"><Sparkles className="size-7 text-blue-600" /></div><h2 className="mt-4 text-lg font-semibold">Start a conversation</h2><p className="mt-1 max-w-sm text-sm text-slate-500">Your messages will be saved to this workspace.</p></div> : conversation.messages.map((message) => <MessageBubble key={message.id} message={message} />)}
        <div ref={end} />
      </div>
      <form onSubmit={(event) => void send(event)} className="border-t border-slate-200 p-3 sm:p-4"><label htmlFor="chat-message" className="sr-only">Message</label><Textarea id="chat-message" value={composer} onChange={(e) => setComposer(e.target.value)} placeholder="Type your message..." rows={3} />
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2"><div className="flex min-w-0 items-center gap-2"><input ref={fileInput} type="file" accept=".pdf,.txt,.md,.docx" className="sr-only" aria-label="Choose attachment" onChange={(e) => chooseChatFile(e.target.files?.[0])} /><Button type="button" variant="outline" onClick={() => fileInput.current?.click()} disabled={busy} aria-label="Attach file"><Paperclip className="size-4" />Attach</Button>{file && <span className="flex min-w-0 items-center gap-1 text-xs text-slate-600"><span className="max-w-40 truncate">{file.name}</span><button type="button" aria-label="Remove attachment" onClick={() => { setFile(null); if (fileInput.current) fileInput.current.value = ""; }}><X className="size-4" /></button></span>}</div><Button type="submit" disabled={busy || loading} className="bg-blue-600 hover:bg-blue-700"><Send className="size-4" />{busy ? "Saving..." : "Send"}</Button></div>
      </form>
    </div>
    <Card className="mt-4 border border-slate-200 shadow-none"><CardHeader><CardTitle>Knowledge Files</CardTitle></CardHeader><CardContent className="space-y-3">
      <p className="text-sm text-slate-500">Upload PDF, TXT, MD or DOCX files up to 10 MB. Files stay uploaded until Day 2 indexing.</p>
      <input ref={knowledgeInput} type="file" accept=".pdf,.txt,.md,.docx" className="sr-only" aria-label="Choose knowledge file" onChange={(event) => void uploadKnowledgeFile(event.target.files?.[0])} />
      <Button type="button" variant="outline" disabled={uploading || documentsLoading} onClick={() => knowledgeInput.current?.click()}><Plus className="size-4" />{uploading ? "Uploading..." : "Upload file"}</Button>
      {documentError && <Notice message={documentError} />}
      {documentsLoading ? <LoadingState label="Loading knowledge files..." /> : documents.length === 0 ? <p className="text-sm text-slate-500">No knowledge files uploaded yet.</p> : <ul className="space-y-2">{documents.map((document) => <li key={document.id} className="flex items-center gap-2 text-sm"><FileText className="size-4 shrink-0 text-blue-600" /><span className="min-w-0 flex-1 truncate">{document.filename}</span><span className="text-xs text-slate-500">{document.status}</span></li>)}</ul>}
    </CardContent></Card>
  </div>;
}
