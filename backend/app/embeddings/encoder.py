from typing import List
from sentence_transformers import SentenceTransformer
import torch

from app.config import settings


class Encoder:
    def __init__(self, model_name: str | None = None, device: str | None = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self.device = device or settings.EMBEDDING_DEVICE
        self.model = SentenceTransformer(self.model_name, device=self.device)

    @property
    def dim(self) -> int:
        try:
            return self.model.get_sentence_embedding_dimension()
        except Exception:
            # Fallback common dims for known small models
            if "e5-small" in self.model_name:
                return 384
            if "bge-small" in self.model_name:
                return 384
            return 384

    def encode(self, texts: List[str]) -> List[List[float]]:
        with torch.inference_mode():
            emb = self.model.encode(texts, batch_size=32, convert_to_numpy=True, normalize_embeddings=True)
            return emb.tolist()


encoder_singleton: Encoder | None = None


def get_encoder() -> Encoder:
    global encoder_singleton
    if encoder_singleton is None:
        encoder_singleton = Encoder()
    return encoder_singleton
