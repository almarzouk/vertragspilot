"""Operations CLI: `vpctl migrate | seed | reset | eval | run-daily | worker`."""

import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path

from app.core.db import session_scope


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vpctl")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate", help="alembic upgrade head")
    sub.add_parser("seed", help="replace all data with the synthetic demo data set")
    sub.add_parser("reset", help="alias of seed (used by the nightly demo reset)")
    ev = sub.add_parser("eval", help="extraction evaluation on 40 synthetic contracts")
    ev.add_argument("--stub", action="store_true", help="force the rule-based provider")
    sub.add_parser("run-daily", help="reminders, escalations and renewals for today")
    sub.add_parser("worker", help="extraction queue + scheduled jobs")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("fontTools").setLevel(logging.WARNING)

    if args.cmd == "migrate":
        root = Path(__file__).resolve().parent.parent
        return subprocess.call([sys.executable, "-m", "alembic", "-c", str(root / "alembic.ini"), "upgrade", "head"], cwd=root)  # noqa: S603
    if args.cmd in ("seed", "reset"):
        from app.seed.seeder import reset

        with session_scope() as db:
            out = reset(db)
        pw = out.pop("private_password", None)
        print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
        if pw:
            print("SEED_PRIVATE_PASSWORD was not set; generated private password (shown once):", pw)
        return 0
    if args.cmd == "eval":
        from app.ai.provider import get_provider
        from app.eval.extraction_eval import run

        print(json.dumps(run(get_provider(force_stub=args.stub)), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "run-daily":
        from app.modules.deadlines.service import run_daily

        with session_scope() as db:
            print(json.dumps(run_daily(db)))
        return 0
    if args.cmd == "worker":
        from app.worker import main as worker_main

        worker_main()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
