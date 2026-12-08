"""Embeddings. Default: a deterministic feature-hashing embedder (no model download, no network, ~0 RAM),
good enough for German keyword-near semantic search on a small server. OpenAI embeddings can be switched on."""

import hashlib
import math
import re

from app.models import EMBED_DIM

WORD = re.compile(r"[a-zäöüß0-9]{2,}", re.IGNORECASE)
STOP = {
    "der",
    "die",
    "das",
    "und",
    "oder",
    "ein",
    "eine",
    "einer",
    "eines",
    "dem",
    "den",
    "des",
    "ist",
    "sind",
    "wird",
    "werden",
    "mit",
    "von",
    "zu",
    "zum",
    "zur",
    "im",
    "in",
    "an",
    "am",
    "auf",
    "für",
    "bei",
    "nach",
    "aus",
    "als",
    "auch",
    "nicht",
    "the",
    "and",
    "or",
    "of",
    "to",
    "for",
    "is",
    "are",
    "be",
    "by",
    "on",
    "with",
    "this",
    "that",
    "welche",
    "welcher",
}


def stem(word: str) -> str:
    """Very light German/English suffix stripping so 'Kündigungsfristen' and 'Kündigungsfrist' meet."""
    w = word.lower()
    for suf in ("ungen", "ung", "en", "er", "es", "e", "s", "n"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokens(text: str) -> list[str]:
    return [stem(w) for w in WORD.findall(text.lower()) if w.lower() not in STOP]


def _bucket(feature: str) -> tuple[int, float]:
    h = hashlib.blake2b(feature.encode(), digest_size=8).digest()
    n = int.from_bytes(h, "big")
    return n % EMBED_DIM, 1.0 if (n >> 63) & 1 else -1.0


def hashing_embed(text: str) -> list[float]:
    vec = [0.0] * EMBED_DIM
    toks = tokens(text)
    for t in toks:
        i, s = _bucket("w:" + t)
        vec[i] += s
        for k in range(len(t) - 3):  # character 4-grams catch German compounds
            i, s = _bucket("c:" + t[k : k + 4])
            vec[i] += 0.35 * s
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def embed(texts: list[str]) -> tuple[list[list[float]], str]:
    """Returns vectors and the model name. The OpenAI path is used only when configured with a key."""
    from app.core.config import get_settings

    s = get_settings()
    if s.embedder == "openai" and s.openai_api_key:
        from openai import OpenAI

        client = OpenAI(api_key=s.openai_api_key, timeout=30)
        res = client.embeddings.create(model="text-embedding-3-small", input=texts, dimensions=EMBED_DIM)
        return [d.embedding for d in res.data], "openai:text-embedding-3-small"
    return [hashing_embed(t) for t in texts], "hashing-v1"
