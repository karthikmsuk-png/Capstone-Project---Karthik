# GenAI Document Assistant

A Generative AI–powered enterprise document assistant that lets users upload documents and ask natural language questions. The system uses **RAG**, **ChromaDB**, **LangGraph agents**, and **LangSmith observability**.

## Features

- Multi-format document ingestion (PDF, TXT, CSV, Excel, JSON, YAML)
- Semantic chunking with fixed token size, overlap, and boundary awareness
- ChromaDB vector store with cosine similarity search
- LangGraph multi-agent workflow (Planner, Retriever, Reasoning, Response, Verification)
- FastAPI REST endpoints and Gradio UI
- LangSmith tracing and local monitoring dashboard
- Docker deployment support

## Project Structure

```
genai-doc-Assistant/
├── app/
│   ├── api/           # FastAPI routes and app factory
│   ├── agents/        # LangGraph agent workflow
│   ├── core/          # Configuration and logging
│   ├── services/      # Ingestion, chunking, RAG, vector store, guardrails
│   ├── ui/            # Gradio interface
│   └── utils/         # Shared helpers
├── data/
│   ├── uploads/       # Uploaded documents
│   └── chroma_db/     # Persistent vector store
├── docs/
│   └── DOCUMENTATION.md  # Detailed final technical report
├── main.py             # Gradio application portal hub entry point
├── requirements.txt    # Conflict-free, frozen package dependencies
├── Dockerfile         # Isolated production app containerization setup
├── docker-compose.yml
└── .env              #Local runtime credentials
```

## Prerequisites

- Python 3.11+
- OpenAI API key (for LLM and embeddings)
- LangSmith API key (optional, for observability)

## Setup

1. **Clone or navigate to the project**

```bash
cd genai-doc-Assistant
```

2. **Create a virtual environment**

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

3. **Install dependencies**

```bash
pip install -r requirements.txt
```

4. **Configure environment variables**

```bash
copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux
```

Edit `.env` and set:

- `OPENAI_API_KEY`
- `LANGCHAIN_API_KEY` (optional but recommended)

## Run the Application

### Run API + Gradio UI together (default)

```bash
python main.py
```

- API: http://localhost:8000
- Gradio UI: http://localhost:7860
- Swagger docs: http://localhost:8000/docs

### Run API only

```bash
python main.py --mode api
```

### Run Gradio UI only

```bash
python main.py --mode ui
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/Health-check` | GET | Returns status 200 when API is running |
| `/Upload-Document` | POST | Upload and index a document |
| `/ask-quesitons` | POST | Ask a question against indexed documents |
| `/monitoring/summary` | GET | Local monitoring metrics |

### Example: Health Check

```bash
curl http://localhost:8000/Health-check
```

### Example: Upload Document

```bash
curl -X POST "http://localhost:8000/Upload-Document" -F "file=@sample.pdf"
```

### Example: Ask Question

```bash
curl -X POST "http://localhost:8000/ask-quesitons" \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"What is the refund policy?\"}"
```

## Docker Deployment

1. Copy and configure `.env`
2. Build and run:

```bash
docker compose up --build
```

Services will be available at:

- API: http://localhost:8000
- Gradio UI: http://localhost:7860

## LangSmith Monitoring

When `LANGCHAIN_API_KEY` is configured, all LangGraph and LangChain operations are traced to LangSmith. View traces, latency, and token usage in the LangSmith dashboard.

The Gradio **Monitoring Dashboard** tab shows local metrics (uploads, questions, matches, no matches).

## Documentation

See [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md) for:

- System architecture diagram
- Agent workflow
- API/UI usage details
- Limitations and assumptions
- Security considerations

## User Guide

See Capstone Project User Guide.docx under User Guide folder for the full end to end application workflow with screenshots

## License

Capstone / educational project.


