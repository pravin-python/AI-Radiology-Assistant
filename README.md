# AI Radiology Assistant 🩻

A **production-grade, RAG-based radiology chatbot** powered by LangChain Agents, FastAPI, Qdrant, and Next.js. Ask radiology and medical imaging questions —
receive **accurate, evidence-based answers with verified scientific citations**.

---

## ✨ Features

| Feature | Description |
|---|---|
| 🤖 **LangChain Agent** | Intelligent tool selection across PubMed, Semantic Scholar, Tavily, and Exa.ai |
| 🔍 **RAG Pipeline** | Vector search via Qdrant + real-time source enrichment |
| 📚 **Verified Citations** | LLM-first, verify-second — every reference is checked against PubMed / S2 |
| ⚡ **Streaming Responses** | Real-time SSE streaming in the chat UI |
| 🌙 **Dark Mode** | Beautiful dark / light theme toggle |
| 🐳 **Docker Ready** | One-command deployment with Docker Compose |
| 🔄 **Multi-LLM** | Claude · Gemini · Groq — switch with a single env var |

---

## 🏗 Architecture

```
User Query → LangChain Agent → Tool Selection → Retrieval (Qdrant + APIs)
     → Context Assembly → LLM Generation → Citation Verification → Response
```

---

## 📁 Project Structure

```
ai-radiology-assistant/
├── backend/
│   └── app/
│       ├── main.py              # FastAPI entry point
│       ├── config/settings.py   # Pydantic settings
│       ├── api/routes.py        # REST endpoints
│       ├── agents/              # LangChain agent
│       ├── rag/                 # Embeddings, vector store, retriever, pipeline
│       ├── tools/               # PubMed, Semantic Scholar, Tavily, Exa
│       ├── services/            # Citation validator
│       ├── models/schemas.py    # Pydantic models
│       └── utils/logger.py      # Structured logging
├── frontend/                    # Next.js + React + TailwindCSS
├── docker/                      # Dockerfiles + Compose
├── scripts/ingest_data.py       # Document ingestion CLI
├── requirements.txt
└── .env.example
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose (for containerised deployment)

### 1. Clone & Configure

```bash
git clone https://github.com/pravin-python/AI-Radiology-Assistant.git
cd AI-Radiology-Assistant
#Windows
copy .env.example .env
#Linux
cp .env.example .env
# Edit .env and add your API keys
```

### 2. Run with Docker (Recommended)

```bash
docker compose -f docker/docker-compose.yml up --build
```

This starts:
- **Qdrant** on `localhost:6333`
- **Backend** on `localhost:8000` (docs at `/docs`)
- **Frontend** on `localhost:3000`

### 3. Run Locally (Development)

**Backend:**

```bash
cd backend
pip install -r ../requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend:**

```bash
cd frontend
npm install
npm run dev
```

**Qdrant** (via Docker):

```bash
docker run -p 6333:6333 qdrant/qdrant
```

---

## 📄 Ingest Documents

Add your own radiology documents to the knowledge base:

```bash
# Single file
python scripts/ingest_data.py --file path/to/paper.pdf --source "Radiology Journal"

# Directory of documents
python scripts/ingest_data.py --dir path/to/docs/

# Inline text
python scripts/ingest_data.py --text "CT imaging shows..." --source "Manual Entry"
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/chat` | Send query, receive AI response (SSE stream or JSON) |
| `POST` | `/api/ingest` | Upload documents for embedding |
| `GET`  | `/api/health` | Service health check |
| `GET`  | `/api/sources` | Collection metadata |

---

## ⚙️ Configuration

All configuration is via environment variables (see `.env.example`):

| Variable | Description | Default |
|----------|-------------|---------|
| `DEFAULT_LLM_PROVIDER` | LLM backend: `anthropic`, `google`, `groq` | `groq` |
| `EMBEDDING_PROVIDER` | Embedding model: `cohere`, `openai` | `cohere` |
| `QDRANT_HOST` | Qdrant server host | `localhost` |
| `TAVILY_API_KEY` | Tavily search API key | — |
| `EXA_API_KEY` | Exa.ai search API key | — |

---

## 📊 Performance Targets

- **Citation verification**: < 15 seconds
- **Retrieval latency**: < 2 seconds
- **Async API calls** for all external services
- **Batch requests** for embedding and verification

---

## 🛠 Tech Stack

**Backend:** Python · FastAPI · LangChain · Pydantic · AsyncIO · Qdrant  
**Frontend:** Next.js · React · TypeScript · TailwindCSS  
**AI/LLM:** Claude · Gemini · Groq  
**Search:** PubMed · Semantic Scholar · Tavily · Exa.ai  
**Infra:** Docker · Docker Compose

---

## 📝 License

MIT
