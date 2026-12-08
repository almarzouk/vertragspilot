import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _test_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        return url
    from dotenv import dotenv_values  # type: ignore[import-not-found]

    base = dotenv_values(ROOT / ".env").get("DATABASE_URL") or ""
    return base.rsplit("/", 1)[0] + "/vertragspilot_test"


os.environ["DATABASE_URL"] = _test_url()
os.environ["JOBS_INLINE"] = "true"
os.environ["LLM_PROVIDER"] = "stub"
os.environ["DEMO_MODE"] = "true"
os.environ["APP_ENV"] = "test"
os.environ["LOGIN_RATE_PER_MINUTE"] = "1000"
os.environ.setdefault("SEED_PRIVATE_PASSWORD", "Test-Privat-Passwort-1")
os.environ["STORAGE_DIR"] = str(ROOT / "var" / "test-storage")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

ORIGIN = "http://localhost:3870"
PRIVATE_PW = os.environ["SEED_PRIVATE_PASSWORD"]
DEMO_PW = "Demo-VertragsPilot-2026"


@pytest.fixture(scope="session", autouse=True)
def seeded() -> None:
    subprocess.check_call([sys.executable, "-m", "alembic", "-c", str(ROOT / "alembic.ini"), "upgrade", "head"], cwd=ROOT)
    from app.core.config import get_settings
    from app.core.db import session_scope
    from app.seed.seeder import reset

    get_settings.cache_clear()
    with session_scope() as db:
        reset(db, contracts=24)


@pytest.fixture(scope="session")
def app():  # type: ignore[no-untyped-def]
    from app.main import create_app

    return create_app()


def make_client(app, email: str | None = None, password: str = PRIVATE_PW) -> TestClient:  # type: ignore[no-untyped-def]
    c = TestClient(app, base_url="http://localhost:8870", headers={"Origin": ORIGIN})
    if email:
        r = c.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
    return c


@pytest.fixture
def client(app):  # type: ignore[no-untyped-def]
    return lambda email=None, password=PRIVATE_PW: make_client(app, email, password)
