from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

from cryptography.fernet import Fernet
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from app.config import settings
from app.db.db import get_engine, get_gcal_state, set_gcal_state
from app.embeddings.encoder import get_encoder
from app.vecstore.qdrant_client import get_qdrant
from sqlalchemy import text


SCOPES = [s.strip() for s in (settings.GCAL_SCOPES or "").split(",") if s.strip()]


def _get_fernet() -> Fernet:
    key = (settings.OAUTH_SECRET or "").strip()
    if not key:
        raise RuntimeError("OAUTH_SECRET is required for Google token encryption")
    try:
        return Fernet(key.encode() if not key.startswith("gAAAA") else key)  # allow raw or already encoded
    except Exception:
        # Assume key is already base64 str compatible with Fernet
        return Fernet(key)


def _load_token() -> Credentials | None:
    if not os.path.exists(settings.GCAL_TOKEN_PATH):
        return None
    f = _get_fernet()
    with open(settings.GCAL_TOKEN_PATH, "rb") as fh:
        enc = fh.read()
    data = json.loads(f.decrypt(enc).decode("utf-8"))
    return Credentials.from_authorized_user_info(data, SCOPES)


def _save_token(creds: Credentials):
    f = _get_fernet()
    data = json.dumps(json.loads(creds.to_json())).encode("utf-8")
    enc = f.encrypt(data)
    with open(settings.GCAL_TOKEN_PATH, "wb") as fh:
        fh.write(enc)


def _ensure_credentials() -> Credentials:
    creds = _load_token()
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh_request = None  # let google libs handle it
        try:
            creds.refresh(None)  # type: ignore
            _save_token(creds)
            return creds
        except Exception:
            pass
    flow = InstalledAppFlow.from_client_secrets_file(
        settings.GCAL_CLIENT_SECRETS,
        scopes=SCOPES,
    )
    creds = flow.run_local_server(port=0)
    _save_token(creds)
    return creds


def _build_service():
    creds = _ensure_credentials()
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def _event_to_text(ev: dict) -> Tuple[str, str, str]:
    summary = ev.get("summary", "(no title)")
    location = ev.get("location", "")
    desc = ev.get("description", "") or ""
    html_link = ev.get("htmlLink", "")

    def norm_time(t: dict | None) -> str:
        if not t:
            return ""
        v = t.get("dateTime") or t.get("date")
        try:
            if "T" in v:
                dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
                return dt.strftime("%Y-%m-%d %H:%M")
            else:
                return v
        except Exception:
            return v

    start = norm_time(ev.get("start"))
    end = norm_time(ev.get("end"))

    lines: List[str] = []
    lines.append(f"Judul: {summary}")
    if location:
        lines.append(f"Lokasi: {location}")
    if start or end:
        lines.append(f"Waktu: {start} - {end}")
    if desc:
        lines.append(f"Deskripsi: {desc}")
    text = "\n".join(lines)
    return text, html_link, summary


def scan_calendar(calendar_id: str = "primary") -> Dict[str, int | str]:
    """Poll events and upsert to vector store. Returns stats and updated sync token."""
    svc = _build_service()
    encoder = get_encoder()
    qdr = get_qdrant()

    state = get_gcal_state() or {}
    sync_token = state.get("syncToken") if isinstance(state, dict) else None

    processed = 0
    next_token = None

    def index_event(ev: dict):
        nonlocal processed
        # Skip cancelled
        if ev.get("status") == "cancelled":
            return
        doc_id = f"gcal_{ev.get('id')}"
        text, uri, title = _event_to_text(ev)
        vectors = encoder.encode([text])
        qdr.upsert_chunks(doc_id, [text], vectors, {
            "source": "gcal",
            "uri": uri or f"https://calendar.google.com/calendar/u/0/r/eventedit/{ev.get('id')}",
            "checksum": ev.get("etag", ""),
        }, start_index=0)
        # record into documents table for visibility
        engine = get_engine()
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
                "source": "gcal",
                "uri": uri,
                "mime": "text/calendar",
                "checksum": ev.get("etag", ""),
                "extra": {"title": title},
            })
        processed += 1

    try:
        if sync_token:
            req = svc.events().list(calendarId=calendar_id, syncToken=sync_token, showDeleted=True)
        else:
            time_min = (datetime.utcnow() - timedelta(days=30)).isoformat() + "Z"
            req = svc.events().list(calendarId=calendar_id, timeMin=time_min, singleEvents=True, orderBy="startTime")
        while req is not None:
            resp = req.execute()
            for ev in resp.get("items", []):
                index_event(ev)
            next_token = resp.get("nextSyncToken", next_token)
            req = svc.events().list_next(req, resp)
        if next_token:
            set_gcal_state({"syncToken": next_token})
        return {"processed": processed, "syncToken": next_token or sync_token or ""}
    except HttpError as e:
        # Invalid sync token -> reset
        if e.resp.status == 410:
            set_gcal_state({})
            return {"processed": processed, "syncToken": ""}
        raise
