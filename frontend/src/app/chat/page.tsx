"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { LoaderCircle, Paperclip, Send, Sparkles, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Notice, PageHeader } from "@/components/workspace-ui";

type ChatMessage = { id: string; role: "user" | "assistant"; content: string; attachment?: string };
function MessageBubble({ message }: { message: ChatMessage }) {
  return <div className={"flex " + (message.role === "user" ? "justify-end" : "justify-start")}><div className={"max-w-[85%] rounded-2xl px-4 py-3 text-sm sm:max-w-[75%] " + (message.role === "user" ? "bg-blue-600 text-white" : "border border-slate-200 bg-white text-slate-800")}><p className="whitespace-pre-wrap break-words">{message.content}</p>{message.attachment && <p className="mt-2 flex items-center gap-1 text-xs opacity-80"><Paperclip className="size-3" />{message.attachment}</p>}</div></div>;
}
export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [composer, setComposer] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [checkingFile, setCheckingFile] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);
  async function chooseFile(selected: File | undefined) {
    if (!selected) return;
    setCheckingFile(true); setError("");
    try { await selected.arrayBuffer(); setFile(selected); }
    catch { setError("The selected file could not be read."); }
    finally { setCheckingFile(false); }
  }
  function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!composer.trim() && !file) { setError("Write a message or choose a file."); return; }
    setMessages((current) => [...current, { id: crypto.randomUUID(), role: "user", content: composer.trim(), attachment: file?.name }]);
    setComposer(""); setFile(null); setError("");
    if (fileInput.current) fileInput.current.value = "";
  }
  return <div className="flex min-h-[calc(100vh-9rem)] flex-col">
    <PageHeader title="AI Assistant" description="Your conversation workspace." />
    <Notice tone="info" message="Day 2 integration pending: messages and attachments stay in this tab. Gemini, retrieval and tool calling are not connected yet." />
    <div className="mt-4 flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div aria-label="Conversation history" role="log" aria-live="polite" className="min-h-64 flex-1 space-y-4 overflow-y-auto bg-slate-50 p-4 sm:p-6">
        {messages.length === 0 ? <div className="flex h-full min-h-64 flex-col items-center justify-center text-center"><div className="rounded-2xl bg-blue-50 p-3"><Sparkles className="size-7 text-blue-600" /></div><h2 className="mt-4 text-lg font-semibold">Start a conversation</h2><p className="mt-1 max-w-sm text-sm text-slate-500">Compose a message or attach a file to test the chat interface. AI replies arrive after Day 2 integration.</p></div> : messages.map((message) => <MessageBubble key={message.id} message={message} />)}
        <div ref={end} />
      </div>
      <form onSubmit={send} className="border-t border-slate-200 p-3 sm:p-4"><label htmlFor="chat-message" className="sr-only">Message</label><Textarea id="chat-message" value={composer} onChange={(e) => setComposer(e.target.value)} placeholder="Type your message..." rows={3} />
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2"><div className="flex min-w-0 items-center gap-2"><input ref={fileInput} type="file" className="sr-only" aria-label="Choose attachment" onChange={(e) => void chooseFile(e.target.files?.[0])} /><Button type="button" variant="outline" onClick={() => fileInput.current?.click()} disabled={checkingFile} aria-label="Attach file">{checkingFile ? <LoaderCircle className="size-4 animate-spin" /> : <Paperclip className="size-4" />}Attach</Button>{file && <span className="flex min-w-0 items-center gap-1 text-xs text-slate-600"><span className="max-w-40 truncate">{file.name}</span><button type="button" aria-label="Remove attachment" onClick={() => { setFile(null); if (fileInput.current) fileInput.current.value = ""; }}><X className="size-4" /></button></span>}</div><Button type="submit" disabled={checkingFile} className="bg-blue-600 hover:bg-blue-700"><Send className="size-4" />Add to chat</Button></div>
        {error && <div className="mt-3"><Notice message={error} /></div>}
      </form>
    </div>
  </div>;
}
