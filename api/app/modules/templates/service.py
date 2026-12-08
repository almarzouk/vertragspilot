import re
import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Clause, ClauseVersion, Template, TemplateVariable

VAR = re.compile(r"\{\{\s*([a-z_][a-z0-9_]*)\s*\}\}")
CLAUSE = re.compile(r"\[\[clause:([a-z0-9_\-]+)\]\]")


def fmt_money(cents: int) -> str:
    euros, c = divmod(abs(int(cents)), 100)
    return f"{euros:,}".replace(",", ".") + f",{c:02d} EUR"


def format_value(var: TemplateVariable, raw: Any) -> str:
    if raw is None or raw == "":
        if var.required:
            raise AppError(422, "variable_missing", f"Bitte „{var.label}“ ausfüllen.", [{"location": var.name, "message": "Pflichtfeld"}])
        return ""
    s = str(raw).strip()
    try:
        if var.var_type == "date":
            return date.fromisoformat(s).strftime("%d.%m.%Y")
        if var.var_type == "money":
            return fmt_money(int(s))
        if var.var_type == "number":
            return str(int(s))
    except ValueError as e:
        raise AppError(
            422, "variable_invalid", f"Ungültiger Wert für „{var.label}“.", [{"location": var.name, "message": "ungültig"}]
        ) from e
    if len(s) > 2000:
        raise AppError(422, "variable_invalid", f"„{var.label}“ ist zu lang.")
    return s


def clause_text(db: Session, tenant_id: uuid.UUID, key: str) -> str:
    cl = db.scalar(select(Clause).where(Clause.tenant_id == tenant_id, Clause.key == key))
    if cl is None:
        return f"[Klausel {key} fehlt]"
    v = db.scalar(select(ClauseVersion).where(ClauseVersion.clause_id == cl.id, ClauseVersion.version == cl.current_version))
    return v.body if v else f"[Klausel {key} fehlt]"


def render(db: Session, t: Template, values: dict[str, Any]) -> str:
    variables = {v.name: v for v in db.scalars(select(TemplateVariable).where(TemplateVariable.template_id == t.id))}
    formatted = {name: format_value(var, values.get(name)) for name, var in variables.items()}
    body = CLAUSE.sub(lambda m: clause_text(db, t.tenant_id, m.group(1)), t.body)
    # Values are inserted once, after clauses, so a value can never inject a placeholder or clause.
    return VAR.sub(lambda m: formatted.get(m.group(1), m.group(0)), body)
