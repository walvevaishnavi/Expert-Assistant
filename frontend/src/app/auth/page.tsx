"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { apiFetch, ApiError } from "@/lib/api";
import type { User } from "@/types/workspace";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { getErrorMessage, LoadingState, Notice, PageHeader } from "@/components/workspace-ui";

export default function AccountPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void apiFetch<User>("/api/auth/me").then((found) => { if (active) setUser(found); })
      .catch((cause: unknown) => { if (active && !(cause instanceof ApiError && cause.status === 401)) setError(getErrorMessage(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const payload = mode === "register" ? { full_name: fullName.trim(), email: email.trim(), password } : { email: email.trim(), password };
      const signedIn = await apiFetch<User>(`/api/auth/${mode}`, { method: "POST", body: JSON.stringify(payload) });
      setUser(signedIn); setPassword("");
      router.replace("/");
    } catch (cause) { setError(getErrorMessage(cause)); }
    finally { setBusy(false); }
  }

  async function logout() {
    setBusy(true); setError("");
    try { await apiFetch<{ message: string }>("/api/auth/logout", { method: "POST" }); setUser(null); }
    catch (cause) { setError(getErrorMessage(cause)); }
    finally { setBusy(false); }
  }

  return <div><PageHeader title="Account" description="Sign in to your personal workspace." />
    <Card className="max-w-lg border border-slate-200 shadow-none"><CardHeader><CardTitle>{user ? "Your account" : mode === "register" ? "Create an account" : "Sign in"}</CardTitle></CardHeader><CardContent>
      {loading ? <LoadingState label="Checking your session..." /> : user ? <div className="space-y-4"><p className="text-sm">Signed in as <strong>{user.full_name}</strong> ({user.email})</p><Button type="button" variant="outline" disabled={busy} onClick={() => void logout()}>Sign out</Button></div> : <form onSubmit={(event) => void submit(event)} className="space-y-4">
        {mode === "register" && <div><label htmlFor="full-name" className="mb-1 block text-sm font-medium">Full name</label><Input id="full-name" value={fullName} onChange={(event) => setFullName(event.target.value)} minLength={2} maxLength={100} required /></div>}
        <div><label htmlFor="account-email" className="mb-1 block text-sm font-medium">Email</label><Input id="account-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></div>
        <div><label htmlFor="account-password" className="mb-1 block text-sm font-medium">Password</label><Input id="account-password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={mode === "register" ? 8 : 1} required /></div>
        <Button type="submit" disabled={busy} className="w-full bg-blue-600 hover:bg-blue-700">{busy ? "Working..." : mode === "register" ? "Create account" : "Sign in"}</Button>
        <Button type="button" variant="ghost" disabled={busy} onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }} className="w-full">{mode === "login" ? "Need an account? Register" : "Already have an account? Sign in"}</Button>
      </form>}
      {error && <div className="mt-4"><Notice message={error} /></div>}
    </CardContent></Card>
  </div>;
}
