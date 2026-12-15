import {
  Bot,
  Database,
  MessageSquare,
  Moon,
  Plus,
  Sun,
  Trash2,
  X,
} from "lucide-react";
import type { ChatSession } from "../types";

interface SidebarProps {
  open: boolean;
  dark: boolean;
  sessions: ChatSession[];
  activeId: string;
  fileCount: number;
  onCloseMobile: () => void;
  onNewChat: () => void;
  onSelectSession: (id: string) => void;
  onDeleteSession: (id: string) => void;
  onToggleTheme: () => void;
  onOpenKnowledge: () => void;
}

export function Sidebar({
  open,
  dark,
  sessions,
  activeId,
  fileCount,
  onCloseMobile,
  onNewChat,
  onSelectSession,
  onDeleteSession,
  onToggleTheme,
  onOpenKnowledge,
}: SidebarProps) {
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-slate-200 bg-slate-50 transition-transform duration-200 dark:border-slate-800 dark:bg-slate-950 lg:static lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3.5 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-sm">
              <Bot className="h-4.5 w-4.5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">
                AI Agentic Chatbot
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                LangGraph · Gemini · FAISS
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-200 dark:hover:bg-slate-800 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-3">
          <button
            type="button"
            onClick={() => {
              onNewChat();
              onCloseMobile();
            }}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-3.5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-500"
          >
            <Plus className="h-4 w-4" />
            New Conversation
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-2.5 py-1">
          <div className="mb-1.5 px-2 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
            Conversations
          </div>
          <div className="space-y-1">
            {sessions.map((session) => {
              const active = session.id === activeId;
              return (
                <div
                  key={session.id}
                  className={`group flex items-center justify-between rounded-xl px-2.5 py-2 text-sm transition ${
                    active
                      ? "bg-indigo-500/12 font-medium text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300"
                      : "text-slate-700 hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800/70"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => {
                      onSelectSession(session.id);
                      onCloseMobile();
                    }}
                    className="flex min-w-0 flex-1 items-center gap-2 text-left"
                  >
                    <MessageSquare className="h-4 w-4 shrink-0 opacity-70" />
                    <span className="truncate">{session.title}</span>
                  </button>
                  {sessions.length > 1 && (
                    <button
                      type="button"
                      title="Delete chat"
                      onClick={() => onDeleteSession(session.id)}
                      className="ml-1 rounded p-1 text-slate-400 opacity-0 transition hover:bg-rose-500/15 hover:text-rose-600 group-hover:opacity-100"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        <div className="space-y-2 border-t border-slate-200 p-3 dark:border-slate-800">
          <button
            type="button"
            onClick={() => {
              onOpenKnowledge();
              onCloseMobile();
            }}
            className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition hover:border-indigo-400 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
          >
            <span className="inline-flex items-center gap-2">
              <Database className="h-4 w-4 text-indigo-500" />
              Knowledge Base & Files
            </span>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              {fileCount}
            </span>
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-xs font-medium text-slate-600 transition hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <span className="inline-flex items-center gap-2">
              {dark ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
              {dark ? "Light Mode" : "Dark Mode"}
            </span>
            <span className="text-[11px] text-slate-400">{dark ? "Dark" : "Light"}</span>
          </button>
        </div>
      </aside>
    </>
  );
}
