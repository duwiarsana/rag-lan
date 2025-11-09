from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    HOST: str = "0.0.0.0"
    PORT: int = 8000
    API_BASE: str = "http://127.0.0.1:8000"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3:8b"
    USE_OPENAI_API: bool = False
    ALLOW_GENERAL_ANSWERS: bool = True
    MIN_CONTEXT_SCORE: float = 0.0

    # Leader/follower & network
    INDEX_MODE: str = "leader"  # leader | follower
    API_BIND_HOST: str = "0.0.0.0"
    ALLOW_ORIGINS: str = "http://127.0.0.1:3000"
    API_KEY: str = ""

    # OAuth/Google
    OAUTH_SECRET: str = ""  # used for encrypting tokens (Fernet)
    GCAL_CLIENT_SECRETS: str = "./gcal_client_secrets.json"
    GCAL_TOKEN_PATH: str = "./gcal_token.enc"
    GCAL_SCOPES: str = "https://www.googleapis.com/auth/calendar.readonly"

    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION: str = "rag_chunks"

    PG_DSN: str = "postgresql+psycopg2://rag:ragpass@localhost:5432/rag"

    REDIS_URL: str = "redis://localhost:6379/0"
    RQ_QUEUE: str = "ingest"

    EMBEDDING_MODEL: str = "intfloat/e5-small-v2"
    EMBEDDING_DEVICE: str = "cpu"

    # Container path for watched dir
    WATCH_DIR: str = "/app/watched"
    # Host path to watch when running watcher locally
    LOCAL_WATCH_DIR: str = "./watched"

    LOG_LEVEL: str = "INFO"


settings = Settings()
