import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  Bot,
  Code2,
  Database,
  FileText,
  Loader2,
  Menu,
  Paperclip,
  SendHorizontal,
  Sparkles,
  User,
  X,
} from "lucide-react";
import { ApiError, fetchFiles, fetchHealth, sendChat, uploadFile } from "./api/client";
import { AgentInspector } from "./components/AgentInspector";
import { DocumentCards } from "./components/DocumentCards";
import { KnowledgeModal } from "./components/KnowledgeModal";
import { MarkdownMessage } from "./components/MarkdownMessage";
import { Sidebar } from "./components/Sidebar";
import type {
  ChatMessage,
  ChatSession,
  FilesResponse,
  HealthResponse,
} from "./types";

const SESSIONS_KEY = "agentic_chatbot_sessions_v1";
const THEME_KEY = "agentic_chatbot_theme_v1";

function createNewSession(): ChatSession {
  const id = crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
  const now = new Date().toISOString();
  return {
    id,
    threadId: id,
    title: "New conversation",
    createdAt: now,
    updatedAt: now,
    messages: [],
  };
}

function loadInitialSessions(): ChatSession[] {
  try {
    const raw = localStorage.getItem(SESSIONS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as ChatSession[];
      if (Array.isArray(parsed) && parsed.length > 0) {
        return parsed;
      }
    }
  } catch {
    // Ignore invalid localStorage payload
  }
  return [createNewSession()];
}

const DEMO_CARDS = [
  {
    title: "Generate a Document",
    subtitle: "Create a structured PDF, Word, Excel, or PowerPoint file",
    prompt:
      "Create a concise PDF summary titled 'AI Agentic Architecture' covering query routing, tool calling, FAISS RAG, and self-verification.",
    Icon: FileText,
    color: "text-rose-500 bg-rose-500/10",
  },
  {
    title: "Code & Reasoning",
    subtitle: "Routes automatically to coding / reasoning Gemini model",
    prompt:
      "Write a clean Python sliding-window rate limiter class with type hints and explain its time and space complexity.",
    Icon: Code2,
    color: "text-indigo-500 bg-indigo-500/10",
  },
  {
    title: "RAG Knowledge Search",
    subtitle: "Retrieve answers grounded in indexed local documents",
    prompt:
      "Search the knowledge base and summarize the key technical specifications and policies stored there.",
    Icon: Database,
    color: "text-cyan-500 bg-cyan-500/10",
  },
  {
    title: "Math & Calculation",
    subtitle: "Tool-assisted calculation with verification check",
    prompt:
      "Calculate (18450 * 0.18) + 4250 - 975 and present a clear line-by-line breakdown.",
    Icon: Sparkles,
    color: "text-amber-500 bg-amber-500/10",
  },
];

export default function App() {
  const [dark, setDark] = useState<boolean>(() => {
    const saved = localStorage.getItem(THEME_KEY);
    return saved ? saved === "dark" : true;
  });
  const [sessions, setSessions] = useState<ChatSession[]>(loadInitialSessions);
  const [activeId, setActiveId] = useState<string>(() => loadInitialSessions()[0].id);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [knowledgeOpen, setKnowledgeOpen] = useState(false);

  const [input, setInput] = useState("");
  const [attachedFile, setAttachedFile] = useState<string>("");
  const [uploading, setUploading] = useState(false);
  const [sending, setSending] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [files, setFiles] = useState<FilesResponse | null>(null);
  const [filesLoading, setFilesLoading] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeId) ?? sessions[0],
    [sessions, activeId]
  );

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem(THEME_KEY, dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => {
    try {
      localStorage.setItem(SESSIONS_KEY, JSON.stringify(sessions));
    } catch {
      // Ignore quota errors
    }
  }, [sessions]);

  const refreshFiles = useCallback(async () => {
    setFilesLoading(true);
    try {
      const data = await fetchFiles();
      setFiles(data);
    } catch {
      // Ignore silent file-list errors
    } finally {
      setFilesLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchHealth()
      .then((data) => {
        setHealth(data);
        setHealthError(false);
      })
      .catch(() => setHealthError(true));
    void refreshFiles();
  }, [refreshFiles]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeSession?.messages.length, sending]);

  const handleNewChat = () => {
    const next = createNewSession();
    setSessions((prev) => [next, ...prev]);
    setActiveId(next.id);
    setAttachedFile("");
    setErrorBanner(null);
  };

  const handleDeleteSession = (id: string) => {
    setSessions((prev) => {
      const remaining = prev.filter((s) => s.id !== id);
      const nextList = remaining.length > 0 ? remaining : [createNewSession()];
      if (id === activeId) {
        setActiveId(nextList[0].id);
      }
      return nextList;
    });
  };

  const handleUploadSelectedFile = async (file: File) => {
    setUploading(true);
    setErrorBanner(null);
    try {
      const res = await uploadFile(file, false);
      setAttachedFile(res.filename);
      await refreshFiles();
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to upload file.";
      setErrorBanner(msg);
    } finally {
      setUploading(false);
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (file) {
      void handleUploadSelectedFile(file);
    }
  };

  const handleSend = async (overrideQuery?: string) => {
    const text = (overrideQuery ?? input).trim();
    if (!text || sending || uploading) return;

    setErrorBanner(null);
    const currentFile = attachedFile;

    const userMsg: ChatMessage = {
      id: `${Date.now()}-user`,
      role: "user",
      content: text,
      timestamp: new Date().toISOString(),
      attachedFile: currentFile || undefined,
    };

    const targetSessionId = activeSession.id;
    const targetThreadId = activeSession.threadId;

    setSessions((prev) =>
      prev.map((s) =>
        s.id === targetSessionId
          ? {
              ...s,
              title: s.messages.length === 0 ? text.slice(0, 44) : s.title,
              updatedAt: new Date().toISOString(),
              messages: [...s.messages, userMsg],
            }
          : s
      )
    );

    if (!overrideQuery) setInput("");
    setAttachedFile("");
    setSending(true);

    try {
      const res = await sendChat({
        query: text,
        thread_id: targetThreadId,
        file_path: currentFile,
      });

      const assistantMsg: ChatMessage = {
        id: `${Date.now()}-assistant`,
        role: "assistant",
        content: res.response,
        timestamp: new Date().toISOString(),
        meta: {
          analysis: res.analysis,
          model_role: res.model_role,
          model_name: res.model_name,
          verified: res.verified,
          verification_reason: res.verification_reason,
          verification_attempts: res.verification_attempts,
          tools_used: res.tools_used,
          created_files: res.created_files,
        },
      };

      setSessions((prev) =>
        prev.map((s) =>
          s.id === targetSessionId
            ? {
                ...s,
                threadId: res.thread_id || s.threadId,
                updatedAt: new Date().toISOString(),
                messages: [...s.messages, assistantMsg],
              }
            : s
        )
      );

      if (res.created_files.length > 0) {
        void refreshFiles();
      }
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Unable to reach the AI backend. Make sure FastAPI is running.";
      setErrorBanner(msg);
    } finally {
      setSending(false);
    }
  };

  const totalFiles =
    (files?.outputs.length ?? 0) +
    (files?.uploads.length ?? 0) +
    (files?.samples.length ?? 0);

  return (
    <div
      className="flex h-screen overflow-hidden bg-white text-slate-900 dark:bg-slate-900 dark:text-slate-100"
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target) setDragging(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        const dropped = e.dataTransfer.files?.[0];
        if (dropped) void handleUploadSelectedFile(dropped);
      }}
    >
      <Sidebar
        open={sidebarOpen}
        dark={dark}
        sessions={sessions}
        activeId={activeSession.id}
        fileCount={totalFiles}
        onCloseMobile={() => setSidebarOpen(false)}
        onNewChat={handleNewChat}
        onSelectSession={(id) => {
          setActiveId(id);
          setErrorBanner(null);
        }}
        onDeleteSession={handleDeleteSession}
        onToggleTheme={() => setDark((d) => !d)}
        onOpenKnowledge={() => {
          void refreshFiles();
          setKnowledgeOpen(true);
        }}
      />

      <div className="relative flex min-w-0 flex-1 flex-col">
        {dragging && (
          <div className="pointer-events-none absolute inset-0 z-30 flex items-center justify-center border-2 border-dashed border-indigo-500 bg-indigo-500/10 backdrop-blur-xs">
            <div className="rounded-2xl bg-white px-6 py-4 text-sm font-semibold text-indigo-600 shadow-lg dark:bg-slate-900 dark:text-indigo-300">
              Drop file to attach (.pdf, .docx, .xlsx, .csv, .txt, .pptx, .png, .jpg)
            </div>
          </div>
        )}

        {/* Top bar */}
        <header className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                {activeSession.title}
              </h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Multi-step agentic router with tool execution & self-verification
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                healthError
                  ? "bg-rose-500/15 text-rose-700 dark:text-rose-300"
                  : health && !health.api_key_configured
                    ? "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                    : "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  healthError
                    ? "bg-rose-500"
                    : health && !health.api_key_configured
                      ? "bg-amber-500"
                      : "bg-emerald-500"
                }`}
              />
              {healthError
                ? "Backend Offline"
                : health && !health.api_key_configured
                  ? "API Key Missing"
                  : "Gemini Connected"}
            </span>
          </div>
        </header>

        {/* Chat area */}
        <main className="flex-1 overflow-y-auto px-4 py-6">
          <div className="mx-auto max-w-3xl space-y-6">
            {activeSession.messages.length === 0 ? (
              <div className="py-8">
                <div className="mb-8 text-center">
                  <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-500/20">
                    <Sparkles className="h-7 w-7" />
                  </div>
                  <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                    AI Agentic Chatbot
                  </h2>
                  <p className="mx-auto mt-2 max-w-lg text-sm text-slate-500 dark:text-slate-400">
                    Ask a question, upload a dataset or image, search your FAISS knowledge base, or generate Word, Excel, PowerPoint, and PDF deliverables.
                  </p>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  {DEMO_CARDS.map((card) => (
                    <button
                      key={card.title}
                      type="button"
                      onClick={() => void handleSend(card.prompt)}
                      className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4 text-left transition hover:border-indigo-400 hover:bg-white hover:shadow-sm dark:border-slate-800 dark:bg-slate-950/60 dark:hover:border-indigo-500 dark:hover:bg-slate-900"
                    >
                      <div
                        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${card.color}`}
                      >
                        <card.Icon className="h-4.5 w-4.5" />
                      </div>
                      <div className="min-w-0">
                        <div className="text-sm font-semibold text-slate-900 dark:text-white">
                          {card.title}
                        </div>
                        <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                          {card.subtitle}
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              activeSession.messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex gap-3.5 ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  {msg.role === "assistant" && (
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-xs">
                      <Bot className="h-4.5 w-4.5" />
                    </div>
                  )}

                  <div
                    className={`min-w-0 ${
                      msg.role === "user"
                        ? "max-w-[82%] rounded-2xl rounded-tr-sm bg-indigo-600 px-4 py-3 text-white shadow-xs"
                        : "flex-1 rounded-2xl border border-slate-200 bg-white px-4 py-3.5 shadow-2xs dark:border-slate-800 dark:bg-slate-950/70"
                    }`}
                  >
                    {msg.role === "user" ? (
                      <div>
                        {msg.attachedFile && (
                          <div className="mb-1.5 inline-flex items-center gap-1.5 rounded-lg bg-white/15 px-2 py-0.5 text-xs font-medium text-indigo-100">
                            <Paperclip className="h-3 w-3" />
                            <span>{msg.attachedFile}</span>
                          </div>
                        )}
                        <p className="whitespace-pre-wrap text-[15px] leading-relaxed">
                          {msg.content}
                        </p>
                      </div>
                    ) : (
                      <div>
                        <MarkdownMessage content={msg.content} />
                        {msg.meta?.created_files && (
                          <DocumentCards files={msg.meta.created_files} />
                        )}
                        {msg.meta && <AgentInspector meta={msg.meta} />}
                      </div>
                    )}
                  </div>

                  {msg.role === "user" && (
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                      <User className="h-4.5 w-4.5" />
                    </div>
                  )}
                </div>
              ))
            )}

            {sending && (
              <div className="flex gap-3.5">
                <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white">
                  <Bot className="h-4.5 w-4.5" />
                </div>
                <div className="flex items-center gap-2.5 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600 dark:border-slate-800 dark:bg-slate-950/70 dark:text-slate-300">
                  <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
                  <span>Analyzing task, routing model, executing tools & verifying...</span>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        </main>

        {/* Composer */}
        <footer className="border-t border-slate-200 bg-white/80 px-4 py-3 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/90">
          <div className="mx-auto max-w-3xl">
            {errorBanner && (
              <div className="mb-2.5 flex items-center justify-between gap-2 rounded-xl border border-rose-300 bg-rose-50 px-3.5 py-2 text-xs font-medium text-rose-700 dark:border-rose-500/30 dark:bg-rose-950/40 dark:text-rose-300">
                <span className="inline-flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{errorBanner}</span>
                </span>
                <button
                  type="button"
                  onClick={() => setErrorBanner(null)}
                  className="rounded p-0.5 hover:bg-rose-500/15"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}

            {attachedFile && (
              <div className="mb-2 flex items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 dark:border-indigo-500/30 dark:bg-indigo-950/50 dark:text-indigo-300">
                  <Paperclip className="h-3.5 w-3.5" />
                  <span>{attachedFile}</span>
                  <button
                    type="button"
                    onClick={() => setAttachedFile("")}
                    className="ml-1 rounded hover:bg-indigo-500/20"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </span>
              </div>
            )}

            <div className="flex items-end gap-2 rounded-2xl border border-slate-300 bg-slate-50 p-2 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950">
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.xlsx,.xls,.csv,.txt,.pptx,.png,.jpg,.jpeg,.webp"
                onChange={handleFileInputChange}
                className="hidden"
              />
              <button
                type="button"
                title="Attach file"
                disabled={uploading || sending}
                onClick={() => fileInputRef.current?.click()}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-slate-500 transition hover:bg-slate-200/80 hover:text-slate-800 disabled:opacity-50 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
              >
                {uploading ? (
                  <Loader2 className="h-4.5 w-4.5 animate-spin text-indigo-500" />
                ) : (
                  <Paperclip className="h-4.5 w-4.5" />
                )}
              </button>

              <textarea
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void handleSend();
                  }
                }}
                placeholder="Ask anything, attach a file, or generate a document..."
                className="max-h-36 flex-1 resize-none bg-transparent py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none dark:text-slate-100"
              />

              <button
                type="button"
                disabled={!input.trim() || sending || uploading}
                onClick={() => void handleSend()}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-xs transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {sending ? (
                  <Loader2 className="h-4.5 w-4.5 animate-spin" />
                ) : (
                  <SendHorizontal className="h-4.5 w-4.5" />
                )}
              </button>
            </div>
          </div>
        </footer>
      </div>

      <KnowledgeModal
        open={knowledgeOpen}
        files={files}
        loading={filesLoading}
        onClose={() => setKnowledgeOpen(false)}
        onRefresh={refreshFiles}
        onAttachFile={(name) => setAttachedFile(name)}
      />
    </div>
  );
}
