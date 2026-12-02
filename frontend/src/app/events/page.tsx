"use client";
import { useEffect, useState, type FormEvent } from "react";
import { CalendarDays, MapPin, Plus, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { CalendarEvent } from "@/types/workspace";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { EmptyState, formatDate, getErrorMessage, LoadingState, Notice, PageHeader } from "@/components/workspace-ui";

export default function EventsPage() {
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState("");
  const [startsAt, setStartsAt] = useState("");
  const [location, setLocation] = useState("");
  const [now, setNow] = useState(0);
  useEffect(() => {
    let active = true;
    void apiFetch<CalendarEvent[]>("/api/events").then((data) => { if (active) setEvents(data); }).catch((cause: unknown) => { if (active) setError(getErrorMessage(cause)); }).finally(() => { if (active) { setNow(Date.now()); setLoading(false); } });
    return () => { active = false; };
  }, []);
  async function createEvent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const date = new Date(startsAt);
    if (!title.trim() || !startsAt || Number.isNaN(date.getTime())) { setError("Enter a title and a valid date and time."); return; }
    if (date.getTime() < Date.now()) { setError("Choose a future date and time."); return; }
    setBusy(true); setError("");
    try {
      const created = await apiFetch<CalendarEvent>("/api/events", { method: "POST", body: JSON.stringify({ title: title.trim(), starts_at: date.toISOString(), location: location.trim() || null }) });
      setEvents((current) => [...current, created].sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime()));
      setNow(Date.now()); setTitle(""); setStartsAt(""); setLocation("");
    } catch (cause) { setError(getErrorMessage(cause)); }
    finally { setBusy(false); }
  }
  async function deleteEvent(item: CalendarEvent) {
    setBusy(true); setError("");
    try {
      await apiFetch<void>(`/api/events/${encodeURIComponent(item.id)}`, { method: "DELETE" });
      setEvents((current) => current.filter((event) => event.id !== item.id));
    } catch (cause) { setError(getErrorMessage(cause)); }
    finally { setBusy(false); }
  }
  const upcoming = events.filter((event) => new Date(event.starts_at).getTime() >= now).sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime());
  return <div>
    <PageHeader title="Calendar" description="Keep upcoming moments in view." />
    <div className="grid gap-6 lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
      <Card className="h-fit border border-slate-200 shadow-none"><CardHeader><CardTitle>New event</CardTitle></CardHeader><CardContent><form onSubmit={(event) => void createEvent(event)} className="space-y-4">
        <div><label htmlFor="event-title" className="mb-1 block text-sm font-medium">Title</label><Input id="event-title" value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} /></div>
        <div><label htmlFor="event-start" className="mb-1 block text-sm font-medium">Date and time</label><Input id="event-start" type="datetime-local" value={startsAt} onChange={(e) => setStartsAt(e.target.value)} required /></div>
        <div><label htmlFor="event-location" className="mb-1 block text-sm font-medium">Location</label><Input id="event-location" value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Optional" /></div>
        {error && <Notice message={error} />}<Button type="submit" disabled={busy} className="w-full bg-blue-600 hover:bg-blue-700"><Plus className="size-4" />{busy ? "Saving..." : "Create event"}</Button>
      </form></CardContent></Card>
      <section className="min-w-0 space-y-4"><h2 className="text-lg font-semibold">Upcoming events</h2>
      {loading ? <LoadingState label="Loading events..." /> : upcoming.length === 0 ? <EmptyState title="No upcoming events" description="Create an event to start planning." /> : upcoming.map((event) => <Card key={event.id} className="border border-slate-200 shadow-none"><CardContent className="flex items-start gap-3"><CalendarDays className="mt-1 size-5 shrink-0 text-blue-600" /><div className="min-w-0 flex-1"><h3 className="break-words font-medium">{event.title}</h3><p className="mt-1 text-sm text-slate-600">{formatDate(event.starts_at)}</p>{event.location && <p className="mt-1 flex items-center gap-1 text-sm text-slate-500"><MapPin className="size-3" />{event.location}</p>}</div><Button variant="ghost" size="icon" disabled={busy} aria-label={"Delete " + event.title} onClick={() => void deleteEvent(event)}><Trash2 className="size-4 text-red-600" /></Button></CardContent></Card>)}
      </section>
    </div>
  </div>;
}
