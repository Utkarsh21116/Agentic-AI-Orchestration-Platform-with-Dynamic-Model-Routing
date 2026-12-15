import type {
  ChatResponse,
  FilesResponse,
  HealthResponse,
  IndexResponse,
  UploadResponse,
} from "../types";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    if (data?.detail) {
      return data.detail;
    }
  } catch {
    // Fallback to status text if body is not JSON
  }
  return response.statusText || `Request failed with status ${response.status}`;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(response.status, message);
  }
  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health");
}

export function sendChat(payload: {
  query: string;
  thread_id: string;
  file_path?: string;
}): Promise<ChatResponse> {
  return requestJson<ChatResponse>("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: payload.query,
      thread_id: payload.thread_id,
      file_path: payload.file_path ?? "",
    }),
  });
}

export async function uploadFile(file: File, index = false): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const query = index ? "?index=true" : "";
  return requestJson<UploadResponse>(`/api/upload${query}`, {
    method: "POST",
    body: formData,
  });
}

export function indexFile(filename: string): Promise<IndexResponse> {
  return requestJson<IndexResponse>("/api/index", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename }),
  });
}

export function fetchFiles(): Promise<FilesResponse> {
  return requestJson<FilesResponse>("/api/files");
}
