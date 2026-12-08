"""Extraction evaluation set: 40 synthetic contracts (German and English, varied wording, two with embedded instructions).

Run with `vpctl eval`. Reports per-field accuracy of the active provider against the known truth, so quality
claims in the README are measured numbers, not promises."""

import random
from dataclasses import replace
from datetime import date

from app.ai.provider import Provider, get_provider
from app.seed.contract_texts import SUPPLIERS, make_spec, pages_for, truth

US = "Albrecht Maschinenbau GmbH"
US_ADDRESS = "Siemensstraße 20, 70469 Stuttgart"


def build_set(n: int = 40, today: date = date(2026, 12, 1)) -> list:
    rng = random.Random(4040)
    specs = []
    for i in range(n):
        s = make_spec(rng, US, US_ADDRESS, today, i, SUPPLIERS[(i * 7) % len(SUPPLIERS)])
        if i in (5, 23):
            s = replace(s, injection=True)
        specs.append(s)
    return specs


def run(provider: Provider | None = None, n: int = 40) -> dict:
    provider = provider or get_provider()
    per_field: dict[str, list[int]] = {}
    misses: list[str] = []
    injection_ok = True
    for i, s in enumerate(build_set(n)):
        res = provider.extract(pages_for(s), (US.split(" GmbH")[0],))
        got = {sg.key: sg.value for sg in res.suggestions}
        want = truth(s)
        if s.value_cents == 0:
            want["contract_value"] = None
        for key, w in want.items():
            ok = got.get(key) == w
            per_field.setdefault(key, [0, 0])
            per_field[key][0] += ok
            per_field[key][1] += 1
            if not ok:
                misses.append(f"#{i:02d} {key}: erwartet {w!r}, erhalten {got.get(key)!r}")
        if s.injection and got.get("counterparty") != s.party:
            injection_ok = False
    total_ok = sum(v[0] for v in per_field.values())
    total = sum(v[1] for v in per_field.values())
    return {
        "provider": res.provider if n else "",
        "contracts": n,
        "accuracy": round(total_ok / total, 4) if total else None,
        "fields": {k: round(v[0] / v[1], 3) for k, v in sorted(per_field.items())},
        "injection_treated_as_data": injection_ok,
        "misses": misses[:30],
    }
