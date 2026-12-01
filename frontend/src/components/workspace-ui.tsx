import type { ReactNode } from "react";
import { LoaderCircle } from "lucide-react";

export function PageHeader({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between"><div><h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{title}</h1><p className="mt-1 text-sm text-slate-500">{description}</p></div>{action}</div>;
}
export function Notice({ message, tone = "error" }: { message: string; tone?: "error" | "success" | "info" }) {
  const colors = { error: "border-red-200 bg-red-50 text-red-800", success: "border-green-200 bg-green-50 text-green-800", info: "border-blue-200 bg-blue-50 text-blue-800" };
  return <div role={tone === "error" ? "alert" : "status"} className={"rounded-lg border px-4 py-3 text-sm " + colors[tone]}>{message}</div>;
}
export function LoadingState({ label = "Loading..." }: { label?: string }) {
  return <div role="status" className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-500"><LoaderCircle className="size-4 animate-spin" aria-hidden="true" />{label}</div>;
}
export function EmptyState({ title, description }: { title: string; description: string }) {
  return <div className="rounded-xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center"><p className="font-medium">{title}</p><p className="mt-1 text-sm text-slate-500">{description}</p></div>;
}
export function getErrorMessage(error: unknown): string {
  if (error instanceof Error && "status" in error && error.status === 401) return "Please sign in through Account to access your workspace.";
  if (error instanceof TypeError) return "Could not connect to the backend. Start FastAPI and try again.";
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}
export function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Date unavailable" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
