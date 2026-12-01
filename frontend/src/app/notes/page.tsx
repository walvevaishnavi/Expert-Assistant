"use client";
import { useEffect, useState, type FormEvent } from "react";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { Note } from "@/types/workspace";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { EmptyState, formatDate, getErrorMessage, LoadingState, Notice, PageHeader } from "@/components/workspace-ui";

type Draft = { id: string; title: string; content: string; tags: string[]; updated_at: string };
export default function NotesPage() {
  const [notes, setNotes] = useState<Note[]>([]);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [tags, setTags] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    void apiFetch<Note[]>("/api/notes").then((data) => { if (active) setNotes(data); }).catch((cause: unknown) => { if (active) setLoadError(getErrorMessage(cause)); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  function resetForm() { setTitle(""); setContent(""); setTags(""); setEditing(null); }
  function saveDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim() || !content.trim()) { setError("A title and body are required."); return; }
    const draft: Draft = { id: editing ?? crypto.randomUUID(), title: title.trim(), content: content.trim(), tags: [...new Set(tags.split(",").map((tag) => tag.trim()).filter(Boolean))], updated_at: new Date().toISOString() };
    setDrafts((current) => editing ? current.map((item) => item.id === editing ? draft : item) : [draft, ...current]);
    setError(""); resetForm();
  }
  function editDraft(draft: Draft) { setEditing(draft.id); setTitle(draft.title); setContent(draft.content); setTags(draft.tags.join(", ")); window.scrollTo({ top: 0, behavior: "smooth" }); }
  const matches = (note: { title: string; content: string; tags: string[] }) => [note.title, note.content, ...note.tags].some((value) => value.toLowerCase().includes(query.toLowerCase()));
  const visibleDrafts = drafts.filter(matches);
  const visibleNotes = notes.filter(matches).sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime());
  return <div>
    <PageHeader title="Notes" description="Capture ideas and find them quickly." />
    <div className="grid gap-6 lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
      <Card className="h-fit border border-slate-200 shadow-none"><CardHeader><CardTitle>{editing ? "Edit local draft" : "New note"}</CardTitle></CardHeader><CardContent><form onSubmit={saveDraft} className="space-y-4">
        <div><label htmlFor="note-title" className="mb-1 block text-sm font-medium">Title</label><Input id="note-title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required /></div>
        <div><label htmlFor="note-body" className="mb-1 block text-sm font-medium">Body</label><Textarea id="note-body" value={content} onChange={(e) => setContent(e.target.value)} required rows={7} placeholder="Markdown or plain text" /></div>
        <div><label htmlFor="note-tags" className="mb-1 block text-sm font-medium">Tags</label><Input id="note-tags" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="work, ideas" /><p className="mt-1 text-xs text-slate-500">Separate tags with commas.</p></div>
        {error && <Notice message={error} />}<Button type="submit" className="w-full bg-blue-600 hover:bg-blue-700"><Plus className="size-4" />{editing ? "Update local draft" : "Add local draft"}</Button>{editing && <Button type="button" variant="outline" onClick={resetForm} className="w-full">Cancel edit</Button>}
      </form></CardContent></Card>
      <section className="min-w-0 space-y-4"><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-semibold">Your notes</h2><div className="relative w-full sm:w-64"><Search className="absolute left-3 top-2.5 size-4 text-slate-400" /><Input aria-label="Search notes" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search notes" className="pl-9" /></div></div>
      <Notice tone="info" message="New notes and edits are local to this tab until the notes mutation API contract is available." />
      {loadError && <Notice message={loadError} />}
      {loading ? <LoadingState label="Loading notes..." /> : visibleDrafts.length + visibleNotes.length === 0 ? <EmptyState title="No notes found" description="Add a draft or try a different search." /> : <>
        {visibleDrafts.map((note) => <Card key={note.id} className="border border-blue-200 shadow-none"><CardContent><div className="flex items-start justify-between gap-3"><div className="min-w-0"><Badge variant="secondary">Local draft</Badge><h3 className="mt-2 break-words font-medium">{note.title}</h3></div><div className="flex gap-1"><Button variant="ghost" size="icon" aria-label={"Edit " + note.title} onClick={() => editDraft(note)}><Pencil className="size-4" /></Button><Button variant="ghost" size="icon" aria-label={"Delete " + note.title} onClick={() => setDrafts((current) => current.filter((item) => item.id !== note.id))}><Trash2 className="size-4 text-red-600" /></Button></div></div><p className="mt-2 whitespace-pre-wrap break-words text-sm text-slate-600">{note.content}</p><div className="mt-3 flex flex-wrap gap-1">{note.tags.map((tag) => <Badge key={tag} variant="outline">{tag}</Badge>)}</div><p className="mt-2 text-xs text-slate-400">{formatDate(note.updated_at)}</p></CardContent></Card>)}
        {visibleNotes.map((note) => <Card key={note.id} className="border border-slate-200 shadow-none"><CardContent><h3 className="break-words font-medium">{note.title}</h3><p className="mt-2 whitespace-pre-wrap break-words text-sm text-slate-600">{note.content}</p><div className="mt-3 flex flex-wrap gap-1">{note.tags.map((tag) => <Badge key={tag} variant="outline">{tag}</Badge>)}</div><p className="mt-2 text-xs text-slate-400">{formatDate(note.updated_at)}</p></CardContent></Card>)}
      </>}
      </section>
    </div>
  </div>;
}
