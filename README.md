# AI Agentic Chatbot

An intelligent, multi-step **AI Agentic Chatbot** built with **LangGraph**, **LangChain**, **Google Gemini API**, and **FAISS RAG**. The assistant analyzes each user request, dynamically routes it to the appropriate Gemini model (general, coding, reasoning, or vision), executes local tools (document generation, dataset analysis, knowledge-base indexing/retrieval, image understanding, calculations), verifies its own output before responding, and persists conversation state in SQLite.

---

## Key Capabilities

- **Automated Query Analysis**: Classifies incoming requests (`task_type`, `needs_rag`, `needs_vision`, `needs_tools`, `output_format`, and `complexity`) using structured Pydantic parsing (`QueryAnalysis`).
- **Dynamic Model Routing with Automatic Fallback**:
  - Routes general tasks to `gemini-3.5-flash-lite` for fast responses.
  - Routes `coding`, high-`complexity` reasoning, and `vision` tasks to `gemini-3.8-flash`.
  - Automatically falls back between `gemini-3.8-flash` and `gemini-3.5-flash-lite` on transient API errors (`GoogleAPIError`, `ServerError`, timeouts, or connection errors).
- **Tool-Calling Agent**: Executes local file, data, RAG, math, and document-creation tools via LangChain's `create_agent`.
- **Self-Verification & Regeneration Loop**: Evaluates generated responses (`PASS` / `FAIL`) against the user's request and automatically regenerates (up to 2 verification attempts for text/tool workflows) when verification fails.
- **Vision Analysis**: Inspects local images (`.jpg`, `.jpeg`, `.png`, `.webp`) via multimodal Gemini input when vision is required.
- **Persistent Conversation Memory**: Stores LangGraph thread checkpoints in SQLite (`AI-Backend/data/checkpoints.db`).
- **Local FAISS RAG Knowledge Base**: Indexes `.txt`, `.pdf`, `.docx`, `.pptx`, and `.xlsx` documents into a persistent local FAISS vector store (`vector_db/faiss_index`) using Gemini embeddings (`gemini-embedding-001`, 768 dimensions).

---

## Architecture & Workflow

```text
User Query (+ optional file_path)
        │
        ▼
  [1. analyze]   ── QueryAnalysis via general_model + PydanticOutputParser
        │
        ▼
  [2. route]     ── Selects vision_model / coding_model / reasoning_model / general_model
        │
        ├──(needs_vision)──► [3a. vision]   ── analyze_image (multimodal Gemini)
        │
        └──(text / tools)──► [3b. generate] ── Tool-calling LangChain agent + SQLite history
                                   │
                                   ▼
                             [4. verify]    ── Checks accuracy, format, and completeness
                                   │
                    ┌──────────────┴──────────────┐
                    ▼                             ▼
              PASS / max attempts           FAIL (non-vision)
                    │                             │
                    ▼                             ▼
                 [END]                     [5. regenerate] ──► back to [4. verify]
```

---

## Available Agent Tools

| Tool | Module | Description |
| :--- | :--- | :--- |
| `calculator` | `AI-Backend/tools/calculator.py` | Evaluates basic mathematical expressions. |
| `read_text_file` | `AI-Backend/tools/file_tools.py` | Reads and returns contents of local UTF-8 text files. |
| `analyze_dataset` | `AI-Backend/tools/data_tools.py` | Analyzes `.csv`, `.xlsx`, and `.xls` datasets (columns, row count, missing values, summary stats, shape). |
| `index_document` | `AI-Backend/tools/index_tool.py` | Splits (500-char chunks, 50 overlap) and indexes `.txt`, `.pdf`, `.docx`, `.pptx`, and `.xlsx` files into FAISS. |
| `search_knowledge_base` | `AI-Backend/tools/rag_tool.py` | Performs similarity search (`k=4`) against the local FAISS vector store. |
| `create_docx` | `AI-Backend/tools/document_tool.py` | Generates Word (`.docx`) documents in `AI-Backend/output/`. |
| `create_excel` | `AI-Backend/tools/excel_tool.py` | Generates Excel (`.xlsx`) workbooks from `\|`-delimited rows in `AI-Backend/output/`. |
| `create_pptx` | `AI-Backend/tools/pptx_tool.py` | Generates PowerPoint (`.pptx`) slides in `AI-Backend/output/`. |
| `create_pdf` | `AI-Backend/tools/pdf_tool.py` | Generates PDF (`.pdf`) documents via ReportLab in `AI-Backend/output/`. |
| `analyze_image` | `AI-Backend/tools/image_tool.py` | Analyzes local images using `vision_model` (invoked by `vision_node`). |

---

## Project Structure

```text
.
├── .env                          # Local API keys (git-ignored)
├── .env.example                  # Template for environment variables
├── .gitignore
├── README.md
├── venv/                         # Python virtual environment
└── AI-Backend/
    ├── main.py                   # CLI entry point
    ├── requirements.txt          # Python dependencies
    ├── agents/
    │   └── agent.py              # Tool-calling agent builder & system prompt
    ├── data/
    │   └── checkpoints.db        # SQLite conversation state checkpointer
    ├── model_routing/
    │   ├── model_config.py       # Gemini role mappings, fallbacks, embedding model
    │   ├── model_manager.py      # .env loader, API key validation, ChatGoogleGenerativeAI factory
    │   └── model_router.py       # Task-to-model-role routing logic
    ├── orchestration/
    │   └── orchestrator.py       # LangGraph StateGraph & nodes
    ├── prompts/
    │   └── query_analyzer.txt    # Prompt template for query classification
    ├── query_analysis/
    │   └── query_analyzer.py     # Structured query analyzer
    ├── rag/
    │   ├── embeddings.py         # GoogleGenerativeAIEmbeddings (768-dim)
    │   ├── ingestion.py          # Multi-format document loader & splitter
    │   ├── retriever.py          # FAISS index loader & similarity search
    │   └── vector_store.py       # FAISS index creation helper
    ├── tools/
    │   ├── tool_registry.py      # Registered agent tools list
    │   ├── calculator.py
    │   ├── data_tools.py
    │   ├── document_tool.py
    │   ├── excel_tool.py
    │   ├── file_tools.py
    │   ├── image_tool.py
    │   ├── index_tool.py
    │   ├── path_utils.py
    │   ├── pdf_tool.py
    │   ├── pptx_tool.py
    │   └── rag_tool.py
    ├── uploads/                  # Sample / uploaded documents
    ├── vector_db/
    │   └── faiss_index/          # Persisted FAISS vector index
    └── verification/
        └── verifier.py           # Response verification component
```

---

## Getting Started

### 1. Prerequisites
- **Python 3.10+** (project virtual environment configured in `venv/`)
- A **Google Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)

### 2. Install Dependencies (if setting up a fresh environment)
```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r AI-Backend\requirements.txt
.\venv\Scripts\python.exe -m pip install langchain-google-genai
```

### 3. Configure Your API Key
Copy `.env.example` to `.env` in the project root (if `.env` does not already exist) and set your key:
```env
GOOGLE_API_KEY=your_actual_gemini_api_key
```
`model_manager.py` automatically loads `.env` from either the project root or `AI-Backend/` (accepting `GOOGLE_API_KEY` or `GEMINI_API_KEY`).

### 4. Run the Chatbot
Run from inside `AI-Backend/` so the relative `vector_db/faiss_index` path resolves to `AI-Backend/vector_db/faiss_index`:
```powershell
cd AI-Backend
..\venv\Scripts\python.exe main.py
```

At the interactive prompt, enter your task and optionally a local file path (or press `Enter` to skip), and type `exit` or `quit` to stop:
```text
Enter your task: Summarize the sales data and create a PDF report
Enter file path (press Enter if no file): sample_files\students.csv
```

---

## Configuration Notes

- **Model Customization**: Edit `MODEL_CONFIG`, `FALLBACK_MODELS`, and `EMBEDDING_MODEL` in `AI-Backend/model_routing/model_config.py`.
- **Re-indexing Existing Vector DB**: `embeddings.py` uses `gemini-embedding-001` (`output_dimensionality=768`). If `AI-Backend/vector_db/faiss_index` contains vectors indexed previously with another embedding model, re-index your documents via `index_document` so query and document embeddings match.
