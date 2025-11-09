from typing import List, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
from datetime import datetime

from app.config import settings
from app.embeddings.encoder import get_encoder


class RagQdrant:
    def __init__(self):
        self.client = QdrantClient(url=settings.QDRANT_URL)
        self.collection = settings.QDRANT_COLLECTION
        self._ensure_collection()

    def _ensure_collection(self):
        enc = get_encoder()
        dim = enc.dim
        exists = False
        try:
            info = self.client.get_collection(self.collection)
            exists = True and info is not None
        except Exception:
            exists = False
        if not exists:
            self.client.recreate_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )

    def upsert_chunks(self, doc_id: str, chunks: List[str], vectors: List[List[float]], meta: Dict[str, Any], start_index: int = 0):
        points: List[PointStruct] = []
        now = datetime.utcnow().isoformat()
        for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
            payload = {
                "doc_id": doc_id,
                "chunk_id": i + start_index,
                "source": meta.get("source", "local"),
                "uri": meta.get("uri", ""),
                "checksum": meta.get("checksum", ""),
                "updated_at": now,
                "snippet": chunk[:300],
            }
            pt = PointStruct(id=f"{doc_id}_{i + start_index}", vector=vec, payload=payload)
            points.append(pt)
        if points:
            self.client.upsert(collection_name=self.collection, points=points, wait=True)

    def query(self, query_vec: List[float], top_k: int = 5, doc_id: str | None = None):
        flt = None
        if doc_id:
            flt = Filter(must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))])
        res = self.client.search(collection_name=self.collection, query_vector=query_vec, limit=top_k, query_filter=flt)
        hits = []
        for r in res:
            pl = r.payload or {}
            hits.append({
                "doc_id": pl.get("doc_id", ""),
                "uri": pl.get("uri", ""),
                "score": float(r.score),
                "snippet": pl.get("snippet", ""),
            })
        return hits


qdrant_singleton: RagQdrant | None = None


def get_qdrant() -> RagQdrant:
    global qdrant_singleton
    if qdrant_singleton is None:
        qdrant_singleton = RagQdrant()
    return qdrant_singleton
