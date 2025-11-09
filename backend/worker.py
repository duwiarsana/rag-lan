import hashlib
import mimetypes
import os
from datetime import datetime
from urllib.parse import urljoin

from redis import Redis
from rq import Queue
from sqlalchemy import text

from app.config import settings
from app.db.db import get_engine, migrate_if_needed
from app.embeddings.encoder import get_encoder
from app.ingest.pdf import extract_and_chunk_pdf
from app.vecstore.qdrant_client import get_qdrant


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def process_pdf(path: str, source: str = "local"):
    engine = get_engine()
    encoder = get_encoder()
    qdrant = get_qdrant()

    uri = path
    mime = mimetypes.guess_type(path)[0] or "application/pdf"
    checksum = sha256_file(path)
    doc_id = checksum  # simple stable id

    # Token-based chunking defaults: ~300 tokens with ~60 overlap
    chunks = extract_and_chunk_pdf(path, tokens_per_chunk=300, overlap_tokens=60)
    # Process in batches to reduce memory spikes
    batch_size = 64
    start_index = 0
    for i in range(0, len(chunks), batch_size):
        batch_chunks = chunks[i:i+batch_size]
        vectors = encoder.encode(batch_chunks)
        qdrant.upsert_chunks(doc_id, batch_chunks, vectors, {
            "source": source,
            "uri": uri,
            "checksum": checksum,
        }, start_index=start_index)
        start_index += len(batch_chunks)

    with engine.begin() as conn:
        conn.execute(text(
            """
            INSERT INTO documents (doc_id, source, uri, mime, checksum, updated_at, extra)
            VALUES (:doc_id, :source, :uri, :mime, :checksum, NOW(), :extra)
            ON CONFLICT (doc_id)
            DO UPDATE SET source=EXCLUDED.source, uri=EXCLUDED.uri, mime=EXCLUDED.mime,
                          checksum=EXCLUDED.checksum, updated_at=NOW(), extra=EXCLUDED.extra
            """
        ), {
            "doc_id": doc_id,
            "source": source,
            "uri": uri,
            "mime": mime,
            "checksum": checksum,
            "extra": None,
        })

    return {"doc_id": doc_id, "chunks": len(chunks)}


def worker_loop():
    redis = Redis.from_url(settings.REDIS_URL)
    q = Queue(settings.RQ_QUEUE, connection=redis)
    # Blocking work loop
    while True:
        job = q.dequeue()
        if job is None:
            import time
            time.sleep(1)
            continue
        func, args, kwargs = job
        try:
            func(*args, **kwargs)
        except Exception as e:
            pass


if __name__ == "__main__":
    # Use RQ worker executable normally; but allow simple execution via python worker.py
    from rq import Worker

    redis = Redis.from_url(settings.REDIS_URL)
    q = Queue(settings.RQ_QUEUE, connection=redis)
    # Ensure DB tables are present
    migrate_if_needed()
    w = Worker([q], connection=redis)
    w.work(with_scheduler=True)
