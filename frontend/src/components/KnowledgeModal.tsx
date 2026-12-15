import { useRef, useState } from "react";
import {
  Database,
  Download,
  FilePlus2,
  FolderOpen,
  Loader2,
  Paperclip,
  X,
} from "lucide-react";
import { ApiError, indexFile, uploadFile } from "../api/client";
import type { FilesResponse } from "../types";

interface KnowledgeModalProps {
  open: boolean;
  files: FilesResponse | null;
  loading: boolean;
  onClose: () => void;
  onRefresh: () => Promise<void>;
  onAttachFile: (filename: string) => void;
}

const INDEXABLE = new Set(["txt", "pdf", "docx", "pptx", "xlsx"]);

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function KnowledgeModal({
  open,
  files,
  loading,
  onClose,
  onRefresh,
  onAttachFile,
}: KnowledgeModalProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  if (!open) return null;

  const handleUploadAndIndex = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setBusyKey("upload-index");
    setStatusMsg(null);
    try {
      const res = await uploadFile(file, true);
      setStatusMsg({
        type: "ok",
        text: `Indexed "${res.filename}" (${res.chunks_added} chunks added to FAISS).`,
      });
      await onRefresh();
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Upload & index failed.";
      setStatusMsg({ type: "err", text: msg });
    } finally {
      setBusyKey(null);
    }
  };

  const handleIndexExisting = async (filename: string) => {
    setBusyKey(`idx:${filename}`);
    setStatusMsg(null);
    try {
      const res = await indexFile(filename);
      setStatusMsg({
        type: "ok",
        text: `Indexed "${res.filename}" (${res.chunks_added} chunks added).`,
      });
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Indexing failed.";
      setStatusMsg({ type: "err", text: msg });
    } finally {
      setBusyKey(null);
    }
  };

  const docsAndSamples = [...(files?.uploads || []), ...(files?.samples || [])];
  const outputs = files?.outputs || [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
      <div className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
              <Database className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                Knowledge Base & Workspace Files
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Index documents into FAISS RAG or attach files to your next prompt
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-indigo-300 bg-indigo-50/60 p-4 dark:border-indigo-500/40 dark:bg-indigo-950/20">
            <div>
              <div className="text-sm font-medium text-slate-900 dark:text-white">
                Upload & Index into FAISS Vector Store
              </div>
              <div className="text-xs text-slate-500 dark:text-slate-400">
                Supports .txt, .pdf, .docx, .pptx, .xlsx (max 10 MB)
              </div>
            </div>
            <input
              ref={inputRef}
              type="file"
              accept=".txt,.pdf,.docx,.pptx,.xlsx"
              onChange={handleUploadAndIndex}
              className="hidden"
            />
            <button
              type="button"
              disabled={busyKey === "upload-index"}
              onClick={() => inputRef.current?.click()}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-500 disabled:opacity-60"
            >
              {busyKey === "upload-index" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <FilePlus2 className="h-4 w-4" />
              )}
              Upload & Index
            </button>
          </div>

          {statusMsg && (
            <div
              className={`rounded-xl px-3.5 py-2.5 text-xs font-medium ${
                statusMsg.type === "ok"
                  ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                  : "bg-rose-500/15 text-rose-700 dark:text-rose-300"
              }`}
            >
              {statusMsg.text}
            </div>
          )}

          {loading ? (
            <div className="flex items-center justify-center py-8 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading workspace files...
            </div>
          ) : (
            <>
              <section>
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase dark:text-slate-400">
                  <FolderOpen className="h-3.5 w-3.5" />
                  Uploads & Sample Files ({docsAndSamples.length})
                </div>
                {docsAndSamples.length === 0 ? (
                  <p className="text-xs text-slate-500">No uploaded or sample files yet.</p>
                ) : (
                  <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
                    {docsAndSamples.map((item) => {
                      const ext = item.name.split(".").pop()?.toLowerCase() || "";
                      const canIndex = INDEXABLE.has(ext);
                      return (
                        <div
                          key={`${item.category}:${item.name}`}
                          className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5"
                        >
                          <div className="min-w-0">
                            <div className="truncate text-sm font-medium text-slate-800 dark:text-slate-100">
                              {item.name}
                            </div>
                            <div className="text-[11px] text-slate-500 dark:text-slate-400">
                              {item.category} · {formatBytes(item.size_bytes)}
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                onAttachFile(item.name);
                                onClose();
                              }}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                            >
                              <Paperclip className="h-3.5 w-3.5" />
                              Attach
                            </button>
                            {canIndex && (
                              <button
                                type="button"
                                disabled={busyKey === `idx:${item.name}`}
                                onClick={() => handleIndexExisting(item.name)}
                                className="inline-flex items-center gap-1 rounded-lg bg-indigo-500/15 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-500/25 disabled:opacity-60 dark:text-indigo-300"
                              >
                                {busyKey === `idx:${item.name}` ? (
                                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                                ) : (
                                  <Database className="h-3.5 w-3.5" />
                                )}
                                Index
                              </button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </section>

              <section>
                <div className="mb-2 text-xs font-semibold tracking-wide text-slate-500 uppercase dark:text-slate-400">
                  Generated Documents ({outputs.length})
                </div>
                {outputs.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No generated documents yet. Ask the agent to create a PDF, Word, Excel, or PowerPoint file.
                  </p>
                ) : (
                  <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
                    {outputs.map((item) => (
                      <div
                        key={item.name}
                        className="flex items-center justify-between gap-2 px-3.5 py-2.5"
                      >
                        <div className="min-w-0">
                          <div className="truncate text-sm font-medium text-slate-800 dark:text-slate-100">
                            {item.name}
                          </div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400">
                            {formatBytes(item.size_bytes)}
                          </div>
                        </div>
                        {item.download_url && (
                          <a
                            href={item.download_url}
                            download={item.name}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Download
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
