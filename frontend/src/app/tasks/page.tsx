"use client";
import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, Circle, Clock3, Plus, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { Task, TaskPriority, TaskStatus } from "@/types/workspace";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { EmptyState, formatDate, getErrorMessage, LoadingState, Notice, PageHeader } from "@/components/workspace-ui";

const nextStatus: Record<TaskStatus, TaskStatus> = { todo: "in_progress", in_progress: "done", done: "todo" };
const statusLabel: Record<TaskStatus, string> = { todo: "To do", in_progress: "In progress", done: "Done" };
const statusIcon = { todo: Circle, in_progress: Clock3, done: CheckCircle2 };
export default function TasksPage() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [dueDate, setDueDate] = useState("");
  const [filter, setFilter] = useState<TaskPriority | "all">("all");
  const [busy, setBusy] = useState("");
  useEffect(() => {
    let active = true;
    void apiFetch<Task[]>("/api/tasks").then((data) => { if (active) setTasks(data); }).catch((cause: unknown) => { if (active) setError(getErrorMessage(cause)); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  async function createTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) { setError("Task title is required."); return; }
    setBusy("create"); setError("");
    try {
      const created = await apiFetch<Task>("/api/tasks", { method: "POST", body: JSON.stringify({ title: title.trim(), priority, ...(dueDate ? { due_date: dueDate } : {}) }) });
      setTasks((current) => [created, ...current]); setTitle(""); setDueDate("");
    } catch (cause) { setError(getErrorMessage(cause)); } finally { setBusy(""); }
  }
  async function cycleStatus(task: Task) {
    setBusy(task.id); setError("");
    try {
      const updated = await apiFetch<Task>("/api/tasks/" + encodeURIComponent(task.id), { method: "PATCH", body: JSON.stringify({ status: nextStatus[task.status] }) });
      setTasks((current) => current.map((item) => item.id === task.id ? updated : item));
    } catch (cause) { setError(getErrorMessage(cause)); } finally { setBusy(""); }
  }
  async function deleteTask(task: Task) {
    setBusy(task.id); setError("");
    try {
      await apiFetch<void>("/api/tasks/" + encodeURIComponent(task.id), { method: "DELETE" });
      setTasks((current) => current.filter((item) => item.id !== task.id));
    } catch (cause) { setError(getErrorMessage(cause)); } finally { setBusy(""); }
  }
  const shown = tasks.filter((task) => filter === "all" || task.priority === filter);
  return <div>
    <PageHeader title="Tasks" description="Plan your next steps and keep work moving." />
    <div className="grid gap-6 lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
      <Card className="h-fit border border-slate-200 shadow-none"><CardHeader><CardTitle>New task</CardTitle></CardHeader><CardContent><form onSubmit={createTask} className="space-y-4">
        <div><label htmlFor="task-title" className="mb-1 block text-sm font-medium">Title</label><Input id="task-title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required placeholder="What needs to get done?" /></div>
        <div><label htmlFor="task-priority" className="mb-1 block text-sm font-medium">Priority</label><select id="task-priority" value={priority} onChange={(e) => setPriority(e.target.value as TaskPriority)} className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></div>
        <div><label htmlFor="task-date" className="mb-1 block text-sm font-medium">Due date</label><Input id="task-date" type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} /></div>
        <Button type="submit" disabled={busy === "create"} className="w-full bg-blue-600 hover:bg-blue-700"><Plus className="size-4" />{busy === "create" ? "Creating..." : "Create task"}</Button>
      </form></CardContent></Card>
      <section className="min-w-0 space-y-4"><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-semibold">Your tasks</h2><label className="flex items-center gap-2 text-sm">Priority <select value={filter} onChange={(e) => setFilter(e.target.value as TaskPriority | "all")} className="h-9 rounded-lg border border-slate-200 bg-white px-3"><option value="all">All</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label></div>
      {error && <Notice message={error} />}{loading ? <LoadingState label="Loading tasks..." /> : shown.length === 0 ? <EmptyState title="No tasks to show" description="Create a task or change the priority filter." /> : shown.map((task) => { const Icon = statusIcon[task.status]; return <Card key={task.id} className="border border-slate-200 shadow-none"><CardContent className="flex min-w-0 items-start gap-3"><Button variant="ghost" size="icon" disabled={!!busy} onClick={() => void cycleStatus(task)} aria-label={"Change status from " + statusLabel[task.status]} title={"Status: " + statusLabel[task.status]}><Icon className="size-5" /></Button><div className="min-w-0 flex-1"><p className={"break-words font-medium " + (task.status === "done" ? "text-slate-400 line-through" : "")}>{task.title}</p><div className="mt-2 flex flex-wrap items-center gap-2"><Badge variant="secondary">{task.priority}</Badge><span className="text-xs text-slate-500">{statusLabel[task.status]}</span>{task.due_date && <span className="text-xs text-slate-500">Due {formatDate(task.due_date)}</span>}</div></div><Button variant="ghost" size="icon" disabled={!!busy} onClick={() => void deleteTask(task)} aria-label={"Delete " + task.title}><Trash2 className="size-4 text-red-600" /></Button></CardContent></Card>; })}</section>
    </div>
  </div>;
}
