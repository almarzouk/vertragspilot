"""Writes TypeScript interfaces for every API schema (from the FastAPI OpenAPI document).

`npm run types:api` in frontend/ calls this, so the client types always match the backend models; CI checks they are current."""

import json
import re
import sys
from pathlib import Path
from typing import Any


def _name(ref: str) -> str:
    n = ref.split("/")[-1]
    n = re.sub(r"^app__modules__(\w+?)__router__", lambda m: m.group(1).title(), n)
    return re.sub(r"[^A-Za-z0-9_]", "_", n)


def ts(s: dict[str, Any]) -> str:
    if "$ref" in s:
        return _name(s["$ref"])
    if "anyOf" in s:
        return " | ".join(dict.fromkeys(ts(x) for x in s["anyOf"]))
    if "enum" in s:
        return " | ".join(json.dumps(v) for v in s["enum"])
    if "const" in s:
        return json.dumps(s["const"])
    t = s.get("type")
    if t == "array":
        inner = ts(s.get("items", {}))
        return f"({inner})[]" if "|" in inner else f"{inner}[]"
    if t in ("integer", "number"):
        return "number"
    if t == "string":
        return "string"
    if t == "boolean":
        return "boolean"
    if t == "null":
        return "null"
    if t == "object":
        if "properties" in s:
            return "{ " + "; ".join(f"{k}{'' if k in s.get('required', []) else '?'}: {ts(v)}" for k, v in s["properties"].items()) + " }"
        ap = s.get("additionalProperties")
        return f"Record<string, {ts(ap) if isinstance(ap, dict) else 'unknown'}>"
    return "unknown"


def generate() -> str:
    from app.main import create_app

    spec = create_app().openapi()
    out = ["// Generated from the API's OpenAPI schema by api/app/gen_types.py. Do not edit by hand.", ""]
    for name, schema in sorted(spec["components"]["schemas"].items()):
        n = _name("#/" + name)
        if schema.get("type") == "object" or "properties" in schema:
            out.append(f"export interface {n} {{")
            req = set(schema.get("required", []))
            for k, v in schema.get("properties", {}).items():
                out.append(f"  {k}{'' if k in req else '?'}: {ts(v)};")
            out.append("}")
        else:
            out.append(f"export type {n} = {ts(schema)};")
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("../frontend/src/lib/api-types.ts")
    target.write_text(generate(), encoding="utf-8")
    print(f"wrote {target}")
