import os
from typing import List
from fastapi import FastAPI
from fastapi import Body, Depends, HTTPException, status, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis import Redis
from rq import Queue

from app.config import settings
from app.schemas import HealthResponse, IngestScanResponse, IngestFileRequest, IngestFileResponse, QueryRequest, QueryResponse, Hit, SourceStatus
from app.db.db import migrate_if_needed, get_document_by_uri, count_documents, get_engine
from app.embeddings.encoder import get_encoder
from app.vecstore.qdrant_client import get_qdrant
from worker import process_pdf
from app.llm.ollama_client import get_ollama, query_ollama
from app.llm.openai_client import query_openai
from app.connectors.gcal import scan_calendar

app = FastAPI(title="rag-lan API")
allowed = [o.strip() for o in (settings.ALLOW_ORIGINS or "").split(",") if o.strip()]
if not allowed:
    allowed = ["http://localhost:3000", "http://127.0.0.1:3000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


def require_api_key(authorization: str | None = Header(default=None)):
    key = settings.API_KEY.strip() if isinstance(settings.API_KEY, str) else ""
    enforce = (settings.INDEX_MODE.lower() == "leader") or bool(key)
    if not enforce:
        return
    # Expect header like: Authorization: Bearer <KEY>
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="unauthorized")
    provided = authorization.split(" ", 1)[1].strip()
    if not key or provided != key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="unauthorized")


@app.exception_handler(HTTPException)
async def http_exc_handler(_req, exc: HTTPException):
    if exc.status_code == status.HTTP_401_UNAUTHORIZED:
        return JSONResponse(status_code=exc.status_code, content={"error": "unauthorized"})
    # default
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.on_event("startup")
def on_startup():
    migrate_if_needed()
    # Warm encoder and collection
    get_encoder()
    get_qdrant()


@app.get("/health", response_model=HealthResponse)
async def health():
    db_ok = False
    vec_ok = False
    queue_ok = False
    # DB
    try:
        eng = get_engine()
        with eng.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        db_ok = True
    except Exception:
        db_ok = False
    # Qdrant
    try:
        qdr = get_qdrant()
        # simple call
        _ = qdr.client.get_collections()
        vec_ok = True
    except Exception:
        vec_ok = False
    # Redis
    try:
        r = Redis.from_url(settings.REDIS_URL)
        queue_ok = bool(r.ping())
    except Exception:
        queue_ok = False
    return HealthResponse(db=db_ok, vec=vec_ok, queue=queue_ok)


@app.post("/ingest/local/scan", response_model=IngestScanResponse)
async def ingest_local_scan(auth: None = Depends(require_api_key)):
    watch_dir = settings.WATCH_DIR
    redis = Redis.from_url(settings.REDIS_URL)
    q = Queue(settings.RQ_QUEUE, connection=redis)

    enqueued = 0
    files: List[str] = []
    for root, _, fnames in os.walk(watch_dir):
        for fn in fnames:
            if fn.lower().endswith(".pdf"):
                path = os.path.join(root, fn)
                q.enqueue(process_pdf, path, job_timeout=600)
                files.append(path)
                enqueued += 1
    return IngestScanResponse(enqueued=enqueued, files=files)


@app.post("/ingest/local/file", response_model=IngestFileResponse)
async def ingest_local_file(req: IngestFileRequest, auth: None = Depends(require_api_key)):
    path = req.path
    if not os.path.isfile(path):
        return IngestFileResponse(status="not_found", path=path, reason="file not found")
    # Check existing
    existing = get_document_by_uri(path)
    if existing and existing.get("checksum") == req.checksum:
        return IngestFileResponse(status="skipped", path=path, reason="checksum unchanged")

    redis = Redis.from_url(settings.REDIS_URL)
    q = Queue(settings.RQ_QUEUE, connection=redis)
    q.enqueue(process_pdf, path, job_timeout=600)
    return IngestFileResponse(status="enqueued", path=path)


@app.post("/query", response_model=QueryResponse)
async def query(req: QueryRequest = Body(...), auth: None = Depends(require_api_key)):
    encoder = get_encoder()
    qdr = get_qdrant()

    qvec = encoder.encode([req.query])[0]
    hits_raw = qdr.query(qvec, top_k=req.top_k)
    # apply minimal score if configured
    try:
        min_score = float(getattr(settings, 'MIN_CONTEXT_SCORE', 0.0) or 0.0)
    except Exception:
        min_score = 0.0
    filtered = [h for h in hits_raw if h.get('score', 0.0) >= min_score]
    hits: List[Hit] = [Hit(**h) for h in filtered]

    # If no relevant context and allowed, answer generally using LLM
    if not hits and getattr(settings, 'ALLOW_GENERAL_ANSWERS', True):
        prompt = f"Jawab pertanyaan berikut secara ringkas dan jelas.\n\nPertanyaan: {req.query}\nJawaban:"
        try:
            answer = query_ollama(prompt)
        except Exception:
            if settings.USE_OPENAI_API:
                try:
                    answer = query_openai(prompt)
                except Exception:
                    return JSONResponse(content={"error": "ollama_unavailable"}, status_code=502)
            else:
                return JSONResponse(content={"error": "ollama_unavailable"}, status_code=502)
        return QueryResponse(answer=answer.strip(), sources=[])

    context_text = "\n\n".join([h.snippet for h in hits if h.snippet])
    prompt = (
        "Anda adalah asisten yang membantu menjawab berdasarkan konteks berikut. "
        "Gunakan hanya informasi dari konteks. Jika tidak yakin, katakan tidak tahu.\n\n"
        f"Konteks:\n{context_text}\n\n"
        f"Pertanyaan: {req.query}\n"
        "Jawaban:"
    ).strip().format(context_text=context_text, user_query=req.query)

    try:
        answer = query_ollama(prompt)
    except Exception:
        if settings.USE_OPENAI_API:
            try:
                answer = query_openai(prompt)
            except Exception:
                return JSONResponse(content={"error": "ollama_unavailable"}, status_code=502)
        else:
            return JSONResponse(content={"error": "ollama_unavailable"}, status_code=502)

    return QueryResponse(answer=answer.strip(), sources=hits)


@app.post("/ingest/gcal/scan")
async def ingest_gcal_scan(auth: None = Depends(require_api_key)):
    res = scan_calendar("primary")
    return res


@app.get("/sources/status", response_model=SourceStatus)
async def sources_status():
    qdr = get_qdrant()
    info = qdr.client.get_collection(qdr.collection)
    points_count = qdr.client.count(collection_name=qdr.collection, exact=True).count or 0
    docs_count = count_documents()
    vector_size = info.config.params.vectors.size if hasattr(info.config.params.vectors, 'size') else info.config.params.vectors['size']
    distance = str(info.config.params.vectors.distance) if hasattr(info.config.params.vectors, 'distance') else 'cosine'
    return SourceStatus(
        collection=qdr.collection,
        vector_size=int(vector_size),
        distance=str(distance).lower(),
        points_count=int(points_count),
        documents_count=int(docs_count),
    )


@app.get("/stats")
async def stats():
    qdr = get_qdrant()
    points_count = qdr.client.count(collection_name=qdr.collection, exact=True).count or 0
    docs_count = count_documents()
    return {"documents": int(docs_count), "chunks": int(points_count)}

@app.get("/llm/health")
async def llm_health():
    ollama = get_ollama()
    try:
        models = ollama.list_models()
        return {"ok": True, "models": models}
    except Exception as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=503)
