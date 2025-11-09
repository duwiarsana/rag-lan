from pydantic import BaseModel, Field
from typing import List, Optional


class HealthResponse(BaseModel):
    db: bool
    vec: bool
    queue: bool


class IngestScanResponse(BaseModel):
    enqueued: int
    files: List[str] = Field(default_factory=list)


class IngestFileRequest(BaseModel):
    path: str
    checksum: str


class IngestFileResponse(BaseModel):
    status: str  # enqueued | skipped | not_found
    path: str
    reason: Optional[str] = None


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5


class Hit(BaseModel):
    doc_id: str
    uri: str
    score: float
    snippet: str


class QueryResponse(BaseModel):
    answer: str
    sources: List[Hit]


class SourceStatus(BaseModel):
    collection: str
    vector_size: int
    distance: str
    points_count: int
    documents_count: int
