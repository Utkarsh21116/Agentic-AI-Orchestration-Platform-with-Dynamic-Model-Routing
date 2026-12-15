# AI Agentic Chatbot

A full-stack, multi-step **AI Agentic Chatbot** built with **LangGraph**, **LangChain**, **Google Gemini API**, **FAISS RAG**, **FastAPI**, and a **React + TypeScript + Tailwind CSS** web interface.

The assistant analyzes each incoming prompt, routes it to the best-fit Gemini model (general, coding, reasoning, or vision) with automatic transient-error fallback, executes local tools (document creation, dataset analysis, RAG indexing/retrieval, image analysis, calculations), verifies its own response before replying, and exposes live agent telemetry in the UI.

---

## Key Capabilities

- **React + TypeScript + Tailwind Web UI**:
  - Multi-conversation sidebar (`localStorage` + backend SQLite `thread_id`), Dark/Light theme, and 1-click demo prompt cards.
  - **Agentic Pipeline Inspector**: Collapsible per-message telemetry showing verification status (`PASS`/`UNVERIFIED`), routed model role & model ID, query analysis flags, and tools executed.
  - **Interactive Document Download Cards**: Direct download badges for agent-generated `.pdf`, `.docx`, `.xlsx`, and `.pptx` files.
  - **Knowledge Base & File Manager**: Drag-and-drop uploads, FAISS vector indexing, and sample/uploaded file attachment.
  - **Rich Markdown & Code Blocks**: GFM tables/lists and syntax-styled code blocks with 1-click Copy.
- **FastAPI REST API & Public Guardrails**:
  - Async-safe LangGraph execution (`anyio.to_thread.run_sync`), per-IP sliding-window rate limiting (`RATE_LIMIT_REQUESTS`), upload size/extension validation, and path-traversal protection.
- **LangGraph Orchestration & Self-Verification**:
  - `analyze` → `route` → `vision` / `generate` → `verify` → `regenerate` (up to 2 attempts).
  - Automatic fallback between `gemini-3.5-flash-lite` and `gemini-3.8-flash` on transient `503`/rate-limit/connection errors.
  - Persistent SQLite conversation checkpointing (`AI-Backend/data/checkpoints.db`).

---

## Architecture

```text
React + TypeScript UI (frontend/)
        │  REST /api/*
        ▼
FastAPI Server (AI-Backend/api/)
        │
        ▼
LangGraph StateGraph (AI-Backend/orchestration/orchestrator.py)
  [analyze] ──► [route] ──┬──(image)──► [vision]   ──► [verify]
                          └──(text)───► [generate] ──► [verify] ──► [END]
                                                          ▲            │
                                                          └[regenerate]┘
```

---

## API Endpoints

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Serves the built React SPA (`AI-Backend/frontend_dist/`) |
| `/api/health` | `GET` | Server health and Gemini API configuration status |
| `/api/chat` | `POST` | Runs an agentic workflow turn and returns response + telemetry |
| `/api/upload` | `POST` | Uploads a file (`?index=true` also indexes documents into FAISS) |
| `/api/index` | `POST` | Indexes an existing uploaded/sample document into FAISS |
| `/api/files` | `GET` | Lists generated outputs, uploads, and sample files |
| `/api/download/{filename}` | `GET` | Securely downloads a generated document from `AI-Backend/outputs/` |

---

## Local Setup

### 1. Prerequisites
- **Python 3.10+**
- **Node.js 20+** (for building or developing the React UI)
- A **Google Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)

### 2. Backend & Environment Configuration
```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r AI-Backend\requirements.txt
copy .env.example .env
```
Edit `.env` in the project root and set `GOOGLE_API_KEY`:
```env
GOOGLE_API_KEY=your_actual_gemini_api_key
```

### 3. Build the Frontend & Run the Web App
```powershell
npm --prefix frontend install
npm --prefix frontend run build

cd AI-Backend
..\venv\Scripts\python.exe -m uvicorn api.app:app --reload
```
Open **`http://127.0.0.1:8000`** (interactive API docs at `http://127.0.0.1:8000/docs`).

- **Frontend hot-reload (optional during development)**: Run `npm --prefix frontend run dev` (`http://localhost:5173`, proxied to `:8000`).
- **CLI mode**: Run `.\venv\Scripts\python.exe AI-Backend\main.py`.

---

## Automated Tests

```powershell
.\venv\Scripts\python.exe -m unittest discover -s "AI-Backend\tests" -p "test_*.py" -v
npm --prefix frontend run build
```

---

## Deployment

The repository includes a multi-stage [Dockerfile](Dockerfile) (Node 22 frontend build + Python 3.12 FastAPI runtime) and [render.yaml](render.yaml).

### Option A: Render (GitHub Auto-Deploy)
1. Push this repository to GitHub.
2. In [Render](https://dashboard.render.com), click **New + → Blueprint** (or **Web Service** → select your repo with **Docker** runtime).
3. Add environment variable `GOOGLE_API_KEY` (secret) in the Render dashboard.
4. Deploy—Render builds the `Dockerfile`, checks `/api/health`, and gives you a live `https://*.onrender.com` URL.

### Option B: Hugging Face Spaces (Docker Space)
1. Create a new **Docker** Space at [huggingface.co/new-space](https://huggingface.co/new-space).
2. Add `GOOGLE_API_KEY` under **Settings → Variables and secrets** and set `PORT=8000` (or set `app_port: 8000` in the Space `README.md` metadata).
3. Push your repository to the Space remote.
