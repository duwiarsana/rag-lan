import os
import time
import hashlib
import threading
from pathlib import Path
import requests
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileModifiedEvent

from app.config import settings


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def to_container_path(host_path: str) -> str:
    local_root = Path(settings.LOCAL_WATCH_DIR).resolve()
    p = Path(host_path).resolve()
    try:
        rel = p.relative_to(local_root)
    except ValueError:
        # Not under watch dir; fallback to original
        return str(p)
    return str(Path(settings.WATCH_DIR) / rel)


def post_file(container_path: str, checksum: str) -> None:
    url = settings.API_BASE.rstrip('/') + '/ingest/local/file'
    try:
        resp = requests.post(url, json={"path": container_path, "checksum": checksum}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        print(f"[watch] {container_path} -> {data}")
    except Exception as e:
        print(f"[watch][error] post failed for {container_path}: {e}")


class DebouncedHandler(FileSystemEventHandler):
    def __init__(self, debounce_ms: int = 500):
        self.debounce_ms = debounce_ms
        self.lock = threading.Lock()
        self.pending: dict[str, float] = {}

    def on_created(self, event):
        if isinstance(event, FileCreatedEvent):
            self._schedule(event.src_path)

    def on_modified(self, event):
        if isinstance(event, FileModifiedEvent):
            self._schedule(event.src_path)

    def _schedule(self, path: str):
        if not path.lower().endswith('.pdf'):
            return
        with self.lock:
            self.pending[path] = time.time()

    def flush_loop(self, local_watch_dir: str):
        while True:
            time.sleep(self.debounce_ms / 1000.0)
            now = time.time()
            to_process = []
            with self.lock:
                for p, ts in list(self.pending.items()):
                    if now - ts >= self.debounce_ms / 1000.0:
                        to_process.append(p)
                        del self.pending[p]
            for p in to_process:
                if not os.path.isfile(p):
                    continue
                try:
                    checksum = sha256_file(p)
                    container_path = to_container_path(p)
                    post_file(container_path, checksum)
                except Exception as e:
                    print(f"[watch][error] processing {p}: {e}")


def main():
    local_dir = Path(settings.LOCAL_WATCH_DIR).resolve()
    local_dir.mkdir(parents=True, exist_ok=True)
    event_handler = DebouncedHandler(debounce_ms=800)
    observer = Observer()
    observer.schedule(event_handler, str(local_dir), recursive=True)
    observer.start()
    print(f"[watch] Watching {local_dir} and posting to {settings.API_BASE}")
    try:
        event_handler.flush_loop(str(local_dir))
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


if __name__ == "__main__":
    main()
