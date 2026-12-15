import { Download, FileSpreadsheet, FileText, Presentation } from "lucide-react";
import type { CreatedFile } from "../types";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function fileBadge(filename: string) {
  const ext = filename.split(".").pop()?.toLowerCase() || "";
  if (ext === "xlsx" || ext === "xls") {
    return {
      label: "EXCEL",
      color: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
      Icon: FileSpreadsheet,
    };
  }
  if (ext === "pptx") {
    return {
      label: "PPTX",
      color: "bg-orange-500/15 text-orange-700 dark:text-orange-300",
      Icon: Presentation,
    };
  }
  if (ext === "pdf") {
    return {
      label: "PDF",
      color: "bg-rose-500/15 text-rose-700 dark:text-rose-300",
      Icon: FileText,
    };
  }
  return {
    label: ext.toUpperCase() || "FILE",
    color: "bg-blue-500/15 text-blue-700 dark:text-blue-300",
    Icon: FileText,
  };
}

export function DocumentCards({ files }: { files: CreatedFile[] }) {
  if (!files.length) return null;

  return (
    <div className="mt-3 flex flex-wrap gap-2.5">
      {files.map((file) => {
        const { label, color, Icon } = fileBadge(file.filename);
        return (
          <a
            key={file.filename}
            href={file.download_url}
            download={file.filename}
            className="group flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 shadow-xs transition hover:border-indigo-400 hover:shadow-sm dark:border-slate-700 dark:bg-slate-800/80 dark:hover:border-indigo-500"
          >
            <div className={`flex h-9 w-9 items-center justify-center rounded-lg ${color}`}>
              <Icon className="h-4.5 w-4.5" />
            </div>
            <div className="min-w-0">
              <div className="max-w-[200px] truncate text-sm font-medium text-slate-900 dark:text-white">
                {file.filename}
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                {label} · {formatBytes(file.size_bytes)}
              </div>
            </div>
            <Download className="ml-1 h-4 w-4 text-slate-400 transition group-hover:text-indigo-500" />
          </a>
        );
      })}
    </div>
  );
}
