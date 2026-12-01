"use client";
import { useEffect, useState, type FormEvent } from "react";
import { Save } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { TaskPriority, WorkspacePreferences } from "@/types/workspace";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { getErrorMessage, LoadingState, Notice, PageHeader } from "@/components/workspace-ui";

export default function SettingsPage() {
  const [preferences, setPreferences] = useState<WorkspacePreferences | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    let active = true;
    void apiFetch<WorkspacePreferences>("/api/preferences").then((data) => { if (active) setPreferences(data); }).catch((cause: unknown) => { if (active) setError(getErrorMessage(cause)); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  function change(patch: Partial<WorkspacePreferences>) { setPreferences((current) => current ? { ...current, ...patch } : current); setSaved(false); }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!preferences) return;
    setSaving(true); setError(""); setSaved(false);
    try {
      const confirmed = await apiFetch<WorkspacePreferences | undefined>("/api/preferences", { method: "PATCH", body: JSON.stringify(preferences) });
      if (confirmed) setPreferences(confirmed);
      setSaved(true);
    } catch (cause) { setError(getErrorMessage(cause)); } finally { setSaving(false); }
  }
  return <div><PageHeader title="Settings" description="Set your workspace defaults." />
    <Card className="max-w-2xl border border-slate-200 shadow-none"><CardHeader><CardTitle>Workspace preferences</CardTitle></CardHeader><CardContent>
      {loading ? <LoadingState label="Loading preferences..." /> : !preferences ? <Notice message={error || "Preferences are unavailable."} /> : <form onSubmit={save} className="space-y-6">
        <div><label htmlFor="theme" className="mb-1 block text-sm font-medium">Theme</label><select id="theme" value={preferences.theme} onChange={(e) => change({ theme: e.target.value as WorkspacePreferences["theme"] })} className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm"><option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option></select></div>
        <div><label htmlFor="default-priority" className="mb-1 block text-sm font-medium">Default task priority</label><select id="default-priority" value={preferences.default_task_priority} onChange={(e) => change({ default_task_priority: e.target.value as TaskPriority })} className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></div>
        <label className="flex items-center gap-3 text-sm font-medium"><Checkbox checked={preferences.compact_mode} onCheckedChange={(checked) => change({ compact_mode: checked })} />Compact mode</label>
        <label className="flex items-center gap-3 text-sm font-medium"><Checkbox checked={preferences.daily_digest_enabled} onCheckedChange={(checked) => change({ daily_digest_enabled: checked })} />Daily digest enabled</label>
        {error && <Notice message={error} />}{saved && <Notice tone="success" message="Preferences saved by the backend." />}
        <Button type="submit" disabled={saving} className="bg-blue-600 hover:bg-blue-700"><Save className="size-4" />{saving ? "Saving..." : "Save changes"}</Button>
      </form>}
    </CardContent></Card>
  </div>;
}
