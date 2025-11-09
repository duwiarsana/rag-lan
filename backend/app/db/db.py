from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from app.config import settings
import pathlib

_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(settings.PG_DSN, pool_pre_ping=True)
    return _engine


def migrate_if_needed():
    engine = get_engine()
    sql_path = pathlib.Path(__file__).parent / "models.sql"
    with engine.begin() as conn:
        conn.execute(text(sql_path.read_text()))


def get_document_by_uri(uri: str):
    engine = get_engine()
    with engine.begin() as conn:
        res = conn.execute(text("SELECT doc_id, checksum FROM documents WHERE uri = :uri LIMIT 1"), {"uri": uri})
        row = res.mappings().first()
        return dict(row) if row else None


def count_documents() -> int:
    engine = get_engine()
    with engine.begin() as conn:
        res = conn.execute(text("SELECT COUNT(*) AS c FROM documents"))
        return int(res.scalar() or 0)


def get_gdrive_state() -> dict | None:
    engine = get_engine()
    with engine.begin() as conn:
        res = conn.execute(text("SELECT extra FROM documents WHERE doc_id = :doc_id LIMIT 1"), {"doc_id": "gdrive_state"})
        row = res.mappings().first()
        return row["extra"] if row and row["extra"] is not None else None


def set_gdrive_state(state: dict):
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text(
            """
            INSERT INTO documents (doc_id, source, uri, mime, checksum, updated_at, extra)
            VALUES (:doc_id, :source, :uri, :mime, :checksum, NOW(), :extra)
            ON CONFLICT (doc_id)
            DO UPDATE SET extra=EXCLUDED.extra, updated_at=NOW()
            """
        ), {
            "doc_id": "gdrive_state",
            "source": "system",
            "uri": "gdrive_state",
            "mime": "application/json",
            "checksum": "-",
            "extra": state,
        })


def get_gcal_state() -> dict | None:
    engine = get_engine()
    with engine.begin() as conn:
        res = conn.execute(text("SELECT extra FROM documents WHERE doc_id = :doc_id LIMIT 1"), {"doc_id": "gcal_state"})
        row = res.mappings().first()
        return row["extra"] if row and row["extra"] is not None else None


def set_gcal_state(state: dict):
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text(
            """
            INSERT INTO documents (doc_id, source, uri, mime, checksum, updated_at, extra)
            VALUES (:doc_id, :source, :uri, :mime, :checksum, NOW(), :extra)
            ON CONFLICT (doc_id)
            DO UPDATE SET extra=EXCLUDED.extra, updated_at=NOW()
            """
        ), {
            "doc_id": "gcal_state",
            "source": "system",
            "uri": "gcal_state",
            "mime": "application/json",
            "checksum": "-",
            "extra": state,
        })
