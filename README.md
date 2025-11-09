# rag-lan (RAG starter backend)

## Requirements
- Docker & Docker Compose

## Quickstart
1. Copy env
```bash
cp .env.example .env
```
2. Start services
```bash
docker compose up -d --build
```
3. Add PDFs to watched folder
- Create a folder `watched/` in project root (mounted to /app/watched)
- Put 1-2 PDF files inside

4. Test endpoints
- Health
```bash
curl -s http://127.0.0.1:8000/health | jq
```
- Ingest scan
```bash
curl -s -X POST http://127.0.0.1:8000/ingest/local/scan | jq
```
- Query
```bash
curl -s -X POST http://127.0.0.1:8000/query \
  -H 'Content-Type: application/json' \
  -d '{"query":"apa itu dokumen?","top_k":5}' | jq
```

## Web UI (Next.js)
- URL: http://127.0.0.1:3000/chat and http://127.0.0.1:3000/sources
- Env: `NEXT_PUBLIC_API_BASE` (default http://127.0.0.1:8000)
- Compose already starts `web` service in dev mode.

If you run web alone (optional):
```bash
cd web
npm install
npm run dev
# open http://127.0.0.1:3000
```

## Run with local Ollama (LLM)

Prerequisites:
- Install Ollama: https://ollama.com
- Pull and serve model:
```bash
ollama pull llama3:8b
ollama serve
```

Environment (.env):
```bash
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3:8b
```

Run stack (in project root):
```bash
docker compose up -d
```

Test LLM health:
```bash
curl -s http://localhost:8000/llm/health | jq
```

Test query (requires you have ingested PDFs first):
```bash
curl -s -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query":"Ringkas isi dokumen terbaru saya","top_k":5}' | jq
```

Remote Ollama (different host):
- Set in .env:
```bash
OLLAMA_BASE_URL=http://<IP-LEADER>:11434
```
- Ensure port 11434 is reachable on your LAN.

## Local watcher (optional)
Watches `./watched` and posts changed PDFs to the API endpoint `/ingest/local/file` with checksum, so only modified files are reprocessed.

Environment used by watcher:
- `API_BASE` (default http://127.0.0.1:8000)
- `LOCAL_WATCH_DIR` (default ./watched)
- `WATCH_DIR` (container path, default /app/watched) – used to translate host path to container path

Run options:
1) Inside the API container (no extra install on host):
```bash
docker compose exec api python -m app.watch
```
2) On host (requires Python and deps):
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
python -m app.watch
```

The watcher logs each event like:
```
[watch] /app/watched/sample.pdf -> {"status":"enqueued","path":"/app/watched/sample.pdf"}
```

## Services
- FastAPI on 127.0.0.1:8000
- Qdrant on 127.0.0.1:6333
- Postgres on 127.0.0.1:5432
- Redis on 127.0.0.1:6379

## Notes
- Collection name: `rag_chunks`, cosine distance; dim auto from model.
- Chunking: char-based ~2000 chars with ~300 overlap.
- Query returns an `answer_stub` by concatenating top-3 snippets.
