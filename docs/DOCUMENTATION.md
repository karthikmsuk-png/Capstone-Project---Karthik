# GenAI Document Assistant — Technical Documentation

## 1. System Architecture

The application follows a layered architecture with clear separation of concerns:

```mermaid
flowchart TB
    subgraph Client Layer
        UI[Gradio UI]
        API_Client[API Clients / curl]
    end

    subgraph Application Layer
        FastAPI[FastAPI Server]
        Agents[LangGraph Agent Workflow]
    end

    subgraph Service Layer
        Ingestion[Document Ingestion]
        Chunking[Chunking Service]
        VectorStore[ChromaDB Vector Store]
        RAG[RAG Pipeline]
        Guardrails[Safety & Validation]
        Monitoring[LangSmith + Local Metrics]
    end

    subgraph External Services
        OpenAI[OpenAI LLM + Embeddings]
        LangSmith[LangSmith Dashboard]
    end

    subgraph Storage
        Uploads[(Upload Directory)]
        Chroma[(ChromaDB Persisted Index)]
    end

    UI --> FastAPI
    API_Client --> FastAPI
    FastAPI --> Ingestion
    FastAPI --> Agents
    Ingestion --> Uploads
    Ingestion --> Chunking
    Chunking --> VectorStore
    VectorStore --> Chroma
    Agents --> RAG
    RAG --> VectorStore
    RAG --> OpenAI
    Agents --> Guardrails
    Agents --> Monitoring
    Monitoring --> LangSmith
```

### Component Responsibilities

| Component | Responsibility |
|-----------|----------------|
| **FastAPI** | REST endpoints, request validation, error handling |
| **Gradio UI** | User-friendly upload and Q&A interface |
| **Ingestion Service** | Extract, validate, and clean documents |
| **Chunking Service** | Split text into 200-token chunks with overlap |
| **Vector Store** | Embed chunks and perform cosine similarity search |
| **RAG Service** | Combine retrieval results with LLM generation |
| **LangGraph Agents** | Multi-step planning, retrieval, reasoning, response |
| **Guardrails** | Input validation and output verification |
| **Monitoring** | LangSmith tracing and local metrics dashboard |

---

## 2. Agent Workflow

The LangGraph workflow orchestrates five specialized agent roles:

```mermaid
flowchart LR
    START((Start)) --> Planner
    Planner --> Retriever
    Retriever -->|Match Found| Reasoning
    Retriever -->|No Match| END((End))
    Reasoning --> Response
    Response --> Verification
    Verification --> END
```

### Agent Roles

| Agent | Role | Description |
|-------|------|-------------|
| **Planner** | Task planning | Creates a step-by-step plan to answer the user question |
| **Retriever** | Knowledge fetch | Embeds the query and retrieves top-k chunks from ChromaDB |
| **Reasoning** | Analysis | Analyzes retrieved context and identifies key facts |
| **Response** | Generation | Produces a well-formatted, grounded answer |
| **Verification** | Output validation | Validates grounding and formats sources |

### No-Match Behavior

If semantic search does not find chunks above the similarity threshold (`SIMILARITY_THRESHOLD`, default `0.35`), the system returns:

```
No Match found. Please retry
```

### Match Found Behavior

When a match is found, the response includes:

1. A well-formatted **Answer** section
2. A **Sources** list with filename, chunk ID, and relevance score

![alt text](<Agent Workflow.png>)
---

## 3. Data Ingestion Pipeline

```mermaid
flowchart TD
    Upload[File Upload] --> Validate[Validate Type & Size]
    Validate --> Extract[Extract Raw Text]
    Extract --> Clean[Clean & Normalize]
    Clean --> Chunk[Chunk Text]
    Chunk --> Embed[Generate Embeddings]
    Embed --> Index[Store in ChromaDB]
```

### Supported Formats

| Format | Library |
|--------|---------|
| PDF | PyPDF2 |
| TXT | Built-in file read |
| CSV | pandas `read_csv()` |
| Excel | pandas `read_excel()` / openpyxl |
| JSON | json |
| YAML | PyYAML |

### Data Cleaning

- Removes null bytes and control characters
- Normalizes whitespace
- Validates minimum content length

---

## 4. Chunking Strategy

The chunking service implements three strategies:

1. **Fixed size**: 200 tokens per chunk (configurable via `CHUNK_SIZE`)
2. **Overlap**: 40-token overlap between consecutive chunks (`CHUNK_OVERLAP`)
3. **Semantic boundaries**: Splits on paragraphs and sentences before token chunking

---

## 5. RAG Flow

```mermaid
sequenceDiagram
    participant User
    participant Agent
    participant VectorDB as ChromaDB
    participant LLM as OpenAI GPT

    User->>Agent: Question
    Agent->>VectorDB: Embed query + cosine search
    VectorDB-->>Agent: Top-k relevant chunks
    Agent->>LLM: Context + Question prompt
    LLM-->>Agent: Grounded answer
    Agent-->>User: Formatted answer + sources
```

The LLM is instructed to answer **only** from the provided context. If context is insufficient, it must say so rather than hallucinate.

![alt text](<RAG flow Process Diagram.png>)
---

## 6. API Usage

### Health Check

```
GET /Health-check
```

**Response (200):**

```json
{
  "status": "ok",
  "message": "API is up and running"
}
```

### Upload Document

```
POST /Upload-Document
Content-Type: multipart/form-data
```

**Form field:** `file`

**Response:**

```json
{
  "filename": "policy.pdf",
  "document_id": "abc123",
  "characters_extracted": 5420,
  "chunks_indexed": 28,
  "status": "success"
}
```

### Ask Questions

```
POST /ask-quesitons
Content-Type: application/json
```

**Body:**

```json
{
  "question": "What are the key terms in the contract?"
}
```

**Response (match found):**

```json
{
  "answer": "## Answer\n\n...\n\n## Sources\n\n1. **policy.pdf** ...",
  "sources": [{"filename": "policy.pdf", "chunk_id": "...", "score": 0.82}],
  "matched": true,
  "plan": "...",
  "analysis": "..."
}
```

**Response (no match):**

```json
{
  "answer": "No Match found. Please retry",
  "sources": [],
  "matched": false
}
```

---

## 7. UI Usage

1. Open Gradio at `http://localhost:7860`
2. **Upload Documents** tab: select a file and click **Upload Document**
3. **Ask Questions** tab: enter a question and click **Ask Question**
4. **Monitoring Dashboard** tab: view upload/question/match metrics

---

## 8. Models Used

| Purpose | Model | Rationale |
|---------|-------|-----------|
| LLM | `gpt-4o-mini` | Strong reasoning at lower cost; configurable |
| Embeddings | `text-embedding-3-small` | High-quality semantic search; cost-efficient |

Both models are configurable via `.env`.

---

## 9. Monitoring & Observability

### LangSmith

- Enabled when `LANGCHAIN_API_KEY` is set
- Traces all LangGraph node executions
- Dashboard shows latency, token usage, and error rates

### Local Dashboard

The Gradio monitoring tab and `/monitoring/summary` endpoint track:

- Document uploads
- Questions asked
- Successful matches
- No-match responses

---

## 10. Limitations

1. **PDF quality**: Scanned/image-only PDFs without OCR will produce poor or empty text
2. **Single-node deployment**: No horizontal scaling or load balancing in default setup
3. **Similarity threshold**: May miss relevant content or include noise depending on threshold tuning
4. **Language**: Optimized for English; other languages may have reduced retrieval accuracy
5. **Context window**: Very long documents are chunked; cross-chunk reasoning may be limited
6. **No authentication**: Default deployment has no user auth or access control
7. **Verification heuristic**: Output verification uses token overlap, not full semantic entailment

---

## 11. Assumptions

1. Users have valid OpenAI API credentials
2. Documents contain extractable text (not purely image-based without OCR)
3. Single-tenant usage (one shared knowledge base per deployment)
4. Network access to OpenAI and LangSmith APIs is available
5. File uploads stay within configured size limits (default 25 MB)
6. Questions are in natural language and relate to uploaded documents

---

## 12. Security Considerations

| Area | Control |
|------|---------|
| **API keys** | Stored in `.env`, never committed to source control |
| **File validation** | Extension whitelist and size limits enforced |
| **Input validation** | Question length and prompt-injection pattern checks |
| **Output grounding** | LLM instructed to use only retrieved context; verification agent checks grounding |
| **Error handling** | Exceptions logged without exposing internal stack traces to clients |
| **CORS** | Enabled for development; restrict origins in production |
| **Data at rest** | Uploaded files and vectors stored locally in `data/` |
| **Transport** | Use HTTPS/TLS in production deployments |

### Production Recommendations

- Add authentication (OAuth2, API keys, or SSO)
- Restrict CORS to trusted origins
- Run behind a reverse proxy with TLS termination
- Encrypt data at rest for sensitive documents
- Implement rate limiting and audit logging
- Rotate API keys regularly

---

## 13. Risk Summary

| Risk | Mitigation |
|------|------------|
| Hallucination | Grounded RAG prompts + output verification |
| Prompt injection | Input pattern filtering |
| Data leakage | Context-only answering; no external knowledge by default |
| Large file abuse | Size and type validation |
| Service outage | Health check endpoint; structured error responses |

---

## 14. Configuration Reference

All settings are managed via `.env` (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o-mini` | Chat model |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `LANGCHAIN_API_KEY` | — | LangSmith API key |
| `LANGCHAIN_PROJECT` | `genai-doc-assistant` | LangSmith project name |
| `CHUNK_SIZE` | `200` | Tokens per chunk |
| `CHUNK_OVERLAP` | `40` | Token overlap |
| `TOP_K` | `5` | Retrieved chunks |
| `SIMILARITY_THRESHOLD` | `0.35` | Minimum cosine similarity |
| `MAX_FILE_SIZE_MB` | `25` | Upload size limit |
