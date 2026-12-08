"""Files on a local volume, addressed by random keys (never by user-supplied names)."""

import hashlib
import uuid
from pathlib import Path

from .config import get_settings


def _root() -> Path:
    p = Path(get_settings().storage_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save(tenant_id: uuid.UUID, data: bytes, suffix: str) -> tuple[str, str]:
    key = f"{tenant_id}/{uuid.uuid4().hex}{suffix}"
    path = _root() / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return key, hashlib.sha256(data).hexdigest()


def load(key: str) -> bytes:
    path = (_root() / key).resolve()
    if not str(path).startswith(str(_root().resolve())):
        raise ValueError("invalid key")
    return path.read_bytes()


def delete_tenant(tenant_id: uuid.UUID) -> None:
    import shutil

    shutil.rmtree(_root() / str(tenant_id), ignore_errors=True)
