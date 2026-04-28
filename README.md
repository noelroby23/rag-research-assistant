# RAG Research Assistant

Simple full-stack RAG app with a FastAPI backend and a React frontend.

Default setup:
- local embeddings with `sentence-transformers/all-MiniLM-L6-v2`
- Gemini API for final answer generation
- Qdrant for vector storage
- SQLite for app metadata

## Quick Start

### 1. Start Qdrant

Qdrant must be running before document indexing and querying will work.

```bash
docker run -p 6333:6333 qdrant/qdrant
```

### 2. Set up the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set at least:

```env
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

LLM_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-1.5-flash

QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION_NAME=document_chunks
```

Start the backend:

```bash
python -m uvicorn app.main:app --reload
```

Backend URL: `http://127.0.0.1:8000`

### 3. Set up the frontend

In a new terminal:

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend URL: `http://127.0.0.1:5173`

The Vite dev server proxies `/api` to `http://127.0.0.1:8000` by default.

## Required Environment Variables

Backend:
- `GEMINI_API_KEY`: required for answer generation when `LLM_PROVIDER=gemini`
- `EMBEDDING_PROVIDER`: `local` or `openai`
- `EMBEDDING_MODEL`: embedding model name
- `LLM_PROVIDER`: `gemini` or `openai`
- `GEMINI_MODEL`: Gemini model name
- `QDRANT_URL`: Qdrant server URL

Frontend:
- `VITE_API_BASE_URL`: optional, only needed if the backend is not running at the default local URL/proxy target

## Provider Setup

### Local Embeddings

The default embedding provider is local:

```env
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

First-run note:
- the first embedding request downloads the model weights
- first startup/indexing can be slower
- later runs reuse the cached model locally

### Gemini Generation

The default answer provider is Gemini:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-1.5-flash
```

Gemini is used only for final grounded answer generation. Document indexing and query embeddings use the configured embedding provider.

## Demo Flow

1. Start Qdrant.
2. Start the backend.
3. Start the frontend.
4. Open `http://127.0.0.1:5173`.
5. Upload a PDF, DOCX, TXT, or Markdown file.
6. Wait until the document status becomes `Ready`.
7. Create a chat session.
8. Ask a question.
9. Review the answer, citations, and supporting chunks.

## Architecture Summary

- `backend/`: FastAPI app, ingestion pipeline, retrieval pipeline, provider abstractions
- `frontend/`: React app with a small API layer and modular UI components
- SQLite: document metadata, chunk metadata, sessions, and messages
- Qdrant: vector storage for chunk embeddings and retrieval metadata
- Embeddings: configurable provider, default local sentence-transformers
- LLM: configurable provider, default Gemini

Backend structure highlights:
- `app/api/`: routes and dependency wiring
- `app/services/`: ingestion, retrieval, prompt building, citations, chat orchestration
- `app/embeddings/`: embedding provider implementations
- `app/llm/`: answer generation provider implementations
- `app/vector_stores/`: vector store abstraction and Qdrant implementation

Frontend structure highlights:
- `src/api/`: API calls for documents, sessions, and chat
- `src/components/`: upload, sessions, chat, citations, supporting chunks
- `src/App.tsx`: page-level orchestration

## Common Commands

Backend tests:

```bash
cd backend
source .venv/bin/activate
python -m pytest
```

Frontend build:

```bash
cd frontend
npm run build
```

## Troubleshooting

### Qdrant connection errors

- make sure Qdrant is running on `http://localhost:6333`
- confirm `QDRANT_URL` matches the running server

### Gemini errors

- confirm `GEMINI_API_KEY` is set in `backend/.env`
- confirm your Gemini model name is valid

### Local embedding model loads slowly on first run

- this is expected
- `sentence-transformers` downloads the model once, then caches it

### Frontend cannot reach the backend

- make sure the backend is running on `http://127.0.0.1:8000`
- if using a different backend URL, set `frontend/.env` with `VITE_API_BASE_URL`

### Upload succeeds but queries do not work yet

- wait until the document status becomes `Ready`
- `Processing` means parsing, chunking, embedding, or indexing is still in progress

## API Endpoints

- `GET /api/health`
- `POST /api/documents/upload`
- `GET /api/documents`
- `POST /api/sessions`
- `GET /api/sessions`
- `GET /api/sessions/{session_id}/messages`
- `POST /api/chat/query`
