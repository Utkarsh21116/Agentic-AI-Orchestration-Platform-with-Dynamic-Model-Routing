export interface CreatedFile {
  filename: string;
  download_url: string;
  size_bytes: number;
}

export interface QueryAnalysisResult {
  task_type?: string;
  needs_rag?: boolean;
  needs_vision?: boolean;
  needs_tools?: boolean;
  output_format?: string;
  complexity?: string;
}

export interface ChatResponse {
  thread_id: string;
  response: string;
  analysis: QueryAnalysisResult;
  model_role: string;
  model_name: string;
  verified: boolean;
  verification_reason: string;
  verification_attempts: number;
  tools_used: string[];
  created_files: CreatedFile[];
}

export interface UploadResponse {
  filename: string;
  file_path: string;
  size_bytes: number;
  indexed: boolean;
  chunks_added: number;
  message: string;
}

export interface IndexResponse {
  filename: string;
  chunks_added: number;
  message: string;
}

export interface FileEntry {
  name: string;
  category: "output" | "upload" | "sample";
  size_bytes: number;
  download_url: string | null;
}

export interface FilesResponse {
  outputs: FileEntry[];
  uploads: FileEntry[];
  samples: FileEntry[];
}

export interface HealthResponse {
  status: string;
  api_key_configured: boolean;
  models: Record<string, string>;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  attachedFile?: string;
  meta?: Omit<ChatResponse, "thread_id" | "response">;
}

export interface ChatSession {
  id: string;
  threadId: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messages: ChatMessage[];
}
