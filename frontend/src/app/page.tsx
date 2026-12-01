"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { CalendarDays, CheckSquare2, FileText, Plus, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { CalendarEvent, Note, Task } from "@/types/workspace";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, formatDate, getErrorMessage, LoadingState, Notice, PageHeader } from "@/components/workspace-ui";

type Result<T> = { data: T[]; error: string | null };
export default function Dashboard() {
  const [tasks, setTasks] = useState<Result<Task>>({ data: [], error: null });
  const [notes, setNotes] = useState<Result<Note>>({ data: [], error: null });
  const [events, setEvents] = useState<Result<CalendarEvent>>({ data: [], error: null });
  const [loading, setLoading] = useState(true);
  const [now, setNow] = useState(0);
  useEffect(() => {
    let active = true;
    void Promise.allSettled([apiFetch<Task[]>("/api/tasks"), apiFetch<Note[]>("/api/notes"), apiFetch<CalendarEvent[]>("/api/events")]).then(([t, n, e]) => {
      if (!active) return;
      setTasks(t.status === "fulfilled" ? { data: t.value, error: null } : { data: [], error: getErrorMessage(t.reason) });
      setNotes(n.status === "fulfilled" ? { data: n.value, error: null } : { data: [], error: getErrorMessage(n.reason) });
      setEvents(e.status === "fulfilled" ? { data: e.value, error: null } : { data: [], error: getErrorMessage(e.reason) });
      setNow(Date.now());
      setLoading(false);
    });
    return () => { active = false; };
  }, []);
  const upcoming = events.data.filter((event) => new Date(event.starts_at).getTime() >= now).sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime()).slice(0, 3);
  const recent = [...notes.data].sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()).slice(0, 3);
  const summaries = [
    { label: "Open Tasks", value: tasks.data.filter((task) => task.status !== "done").length, href: "/tasks", icon: CheckSquare2, error: tasks.error },
    { label: "Upcoming Events", value: events.data.filter((event) => new Date(event.starts_at).getTime() >= now).length, href: "/events", icon: CalendarDays, error: events.error },
    { label: "Recent Notes", value: notes.data.length, href: "/notes", icon: FileText, error: notes.error },
  ];
  return <div className="space-y-7">
    <PageHeader title="Welcome to Expert Assistant" description="Today’s overview of your personal workspace." />
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{summaries.map(({ label, value, href, icon: Icon, error }) => <Card key={label} className="border border-slate-200 shadow-none"><CardHeader className="flex flex-row items-center justify-between"><CardTitle className="text-sm text-slate-600">{label}</CardTitle><Icon className="size-4 text-blue-600" /></CardHeader><CardContent><p className="text-3xl font-semibold">{loading ? "…" : error ? "—" : value}</p>{!loading && error && <p className="mt-2 text-xs text-red-700">{error}</p>}<Link href={href} className="mt-3 inline-block text-sm text-blue-700 hover:underline">View {label.toLowerCase()}</Link></CardContent></Card>)}</div>
    <div className="flex flex-wrap gap-3"><Link href="/tasks" className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"><Plus className="size-4" />New Task</Link><Link href="/chat" className="inline-flex items-center gap-2 rounded-lg border border-blue-200 bg-white px-4 py-2 text-sm font-medium text-blue-700 hover:bg-blue-50"><Sparkles className="size-4" />Ask AI</Link></div>
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="space-y-3"><div className="flex items-center justify-between"><h2 className="text-lg font-semibold">Recent Notes</h2><Link href="/notes" className="text-sm text-blue-700 hover:underline">All notes</Link></div>{loading ? <LoadingState label="Loading notes..." /> : notes.error ? <Notice message={notes.error} /> : recent.length === 0 ? <EmptyState title="No notes yet" description="Create a note to see it here." /> : recent.map((note) => <Card key={note.id} className="border border-slate-200 shadow-none"><CardContent><p className="font-medium">{note.title}</p><p className="mt-1 line-clamp-2 text-sm text-slate-500">{note.content}</p><p className="mt-2 text-xs text-slate-400">{formatDate(note.updated_at)}</p></CardContent></Card>)}</section>
      <section className="space-y-3"><div className="flex items-center justify-between"><h2 className="text-lg font-semibold">Upcoming Events</h2><Link href="/events" className="text-sm text-blue-700 hover:underline">All events</Link></div>{loading ? <LoadingState label="Loading events..." /> : events.error ? <Notice message={events.error} /> : upcoming.length === 0 ? <EmptyState title="Nothing coming up" description="Upcoming events will appear here." /> : upcoming.map((event) => <Card key={event.id} className="border border-slate-200 shadow-none"><CardContent><p className="font-medium">{event.title}</p><p className="mt-1 text-sm text-slate-500">{formatDate(event.starts_at)}</p>{event.location && <p className="mt-1 text-xs text-slate-400">{event.location}</p>}</CardContent></Card>)}</section>
    </div>
  </div>;
}
