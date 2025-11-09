import os
from typing import List, Tuple
import fitz  # PyMuPDF
import tiktoken


def extract_text_from_pdf(path: str) -> str:
    doc = fitz.open(path)
    try:
        texts = []
        for page in doc:
            texts.append(page.get_text())
        return "\n".join(texts)
    finally:
        doc.close()


def chunk_text_chars(text: str, chunk_size: int = 2000, overlap: int = 300) -> List[str]:
    # Simple char-based chunking with overlap
    chunks: List[str] = []
    start = 0
    n = len(text)
    if chunk_size <= 0:
        return [text]
    while start < n:
        end = min(start + chunk_size, n)
        chunks.append(text[start:end])
        if end == n:
            break
        start = max(0, end - overlap)
    return chunks


def chunk_text_tokens(text: str, tokens_per_chunk: int = 300, overlap: int = 60, encoding_name: str = "cl100k_base") -> List[str]:
    # Token-based chunking using tiktoken
    enc = tiktoken.get_encoding(encoding_name)
    token_ids = enc.encode(text)
    chunks: List[str] = []
    if tokens_per_chunk <= 0:
        return [text]
    start = 0
    n = len(token_ids)
    while start < n:
        end = min(start + tokens_per_chunk, n)
        piece_ids = token_ids[start:end]
        chunks.append(enc.decode(piece_ids))
        if end == n:
            break
        start = max(0, end - overlap)
    return chunks


def extract_and_chunk_pdf(path: str,
                          tokens_per_chunk: int = 300,
                          overlap_tokens: int = 60,
                          fallback_char_chunk: int = 2000,
                          fallback_char_overlap: int = 300) -> List[str]:
    text = extract_text_from_pdf(path)
    try:
        return chunk_text_tokens(text, tokens_per_chunk, overlap_tokens)
    except Exception:
        # Fallback to char-based chunking
        return chunk_text_chars(text, chunk_size=fallback_char_chunk, overlap=fallback_char_overlap)
