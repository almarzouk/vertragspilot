"""Synthetic demo data in one command (`vpctl seed`). Deterministic (fixed random seed), dates relative to today,
so the nightly reset keeps deadlines in the coming weeks. Two companies to show tenant isolation."""

import logging
import random
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from faker import Faker
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.ai.provider import StubProvider
from app.core import storage
from app.core.config import get_settings
from app.core.pdf import render_pdf
from app.core.security import hash_password
from app.domain.holidays import public_holidays
from app.models import (
    ApprovalAction,
    ApprovalRequest,
    ApprovalStep,
    ApprovalWorkflow,
    AuditLog,
    Clause,
    ClauseVersion,
    Comment,
    Contract,
    ContractFile,
    ContractParty,
    ContractType,
    ContractVersion,
    Counterparty,
    CounterpartyContact,
    Delegation,
    Department,
    ExtractedField,
    ExtractionJob,
    FieldConfirmation,
    HolidayCalendar,
    Obligation,
    ObligationTask,
    RiskRule,
    Role,
    Template,
    TemplateVariable,
    Tenant,
    TenantSettings,
    User,
)
from app.modules.approvals.router import choose_workflow
from app.modules.deadlines.service import berlin_today, recompute, run_daily
from app.modules.extraction.pipeline import index_pages, run_risks, store_suggestions
from app.modules.risks.router import ensure_tasks

from .contract_texts import SUPPLIERS, Spec, make_spec, pages_for, truth

log = logging.getLogger("vertragspilot.seed")

ROLES = [
    ("legal", "Rechtsabteilung", "Legal department"),
    ("owner", "Vertragsverantwortliche/r", "Contract owner"),
    ("approver", "Freigeber/in", "Approver"),
    ("management", "Geschäftsführung", "Management"),
    ("admin", "Administration", "Administrator"),
]
TYPES = [
    ("software", "Software & IT", "Software & IT", True, 6),
    ("service", "Dienstleistung & Wartung", "Services & maintenance", True, 6),
    ("supply", "Liefervertrag", "Supply agreement", False, 10),
    ("lease", "Miete & Leasing", "Lease", False, 10),
    ("nda", "Geheimhaltung (NDA)", "Non-disclosure (NDA)", False, 6),
    ("customer", "Kundenvertrag", "Customer contract", True, 10),
]
DEPTS_A = [
    ("Geschäftsführung", "1000"),
    ("Rechtsabteilung", "1100"),
    ("Einkauf", "2100"),
    ("IT", "2200"),
    ("Vertrieb", "3100"),
    ("Personal", "1200"),
    ("Produktion", "4100"),
    ("Logistik", "4200"),
    ("Facility Management", "2300"),
    ("Finanzen", "1300"),
]
DEPTS_B = [("Geschäftsführung", "100"), ("Disposition", "200"), ("Verwaltung", "300")]
TYPE_DEPT = {
    "software": "IT",
    "lease": "Facility Management",
    "service": "Facility Management",
    "supply": "Einkauf",
    "nda": "Produktion",
    "customer": "Vertrieb",
}

DEMO_A = [
    ("demo-recht", "legal", "Rechtsabteilung", "Demo Rechtsabteilung"),
    ("demo-verantwortlich", "owner", "Einkauf", "Demo Vertragsverantwortliche"),
    ("demo-freigabe", "approver", "Finanzen", "Demo Freigeber"),
    ("demo-gf", "management", "Geschäftsführung", "Demo Geschäftsführung"),
    ("demo-admin", "admin", "IT", "Demo Administration"),
]
PRIVATE_A = [
    ("admin", "admin", "IT", "Jumaa Almarzouk (Admin)"),
    ("recht", "legal", "Rechtsabteilung", "Dr. Katrin Vogt"),
    ("einkauf", "owner", "Einkauf", "Markus Weber"),
    ("it", "owner", "IT", "Selin Aydın"),
    ("freigabe", "approver", "Finanzen", "Thomas Brenner"),
    ("gf", "management", "Geschäftsführung", "Dr. Andrea Albrecht"),
]


@dataclass
class Ctx:
    db: Session
    rng: random.Random
    today: date
    tenant: Tenant
    depts: dict[str, Department]
    types: dict[str, ContractType]
    users: list[User]
    cps: dict[str, Counterparty]
    actor: User


def _ts(d: date, hour: int = 10) -> datetime:
    return datetime.combine(d, time(hour, 0), tzinfo=UTC)


def purge(db: Session) -> None:
    db.execute(text("SET LOCAL vp.allow_purge = 'on'"))
    for t in db.scalars(select(Tenant)):
        storage.delete_tenant(t.id)
    db.execute(delete(AuditLog))
    db.execute(delete(Tenant))
    db.flush()


def base_data(db: Session, today: date) -> None:
    for key, de, en in ROLES:
        if db.get(Role, key) is None:
            db.add(Role(key=key, label_de=de, label_en=en))
    db.execute(delete(HolidayCalendar))
    for state in ("BW", "HH"):
        for year in range(today.year - 1, today.year + 4):
            for d, name in public_holidays(year, state).items():
                db.add(HolidayCalendar(state_code=state, day=d, name=name))
    # one company holiday (Brückentag) to show the extra calendar
    db.add(HolidayCalendar(state_code="BW-X", day=date(today.year + 1, 12, 24), name="Betriebsruhe Heiligabend"))
    db.flush()


def make_tenant(db: Session, name: str, slug: str, city: str, state: str) -> Tenant:
    t = Tenant(name=name, slug=slug, city=city, state_code=state)
    db.add(t)
    db.flush()
    db.add(TenantSettings(tenant_id=t.id, ai_enabled=True, ai_monthly_budget_cents=2000, reminder_days=[90, 30, 14, 7], escalation_days=7))
    return t


def make_users(
    db: Session,
    rng: random.Random,
    fake: Faker,
    t: Tenant,
    depts: dict[str, Department],
    domain: str,
    n: int,
    demo: list[tuple[str, str, str, str]],
    private: list[tuple[str, str, str, str]],
    demo_pw: str,
    private_pw: str,
) -> list[User]:
    users: list[User] = []
    demo_hash, private_hash = hash_password(demo_pw), hash_password(private_pw)
    for local, role, dept, name in private:
        users.append(
            User(tenant_id=t.id, email=f"{local}@{domain}", name=name, role=role, department_id=depts[dept].id, password_hash=private_hash)
        )
    for local, role, dept, name in demo:
        users.append(
            User(
                tenant_id=t.id,
                email=f"{local}@{domain}",
                name=name,
                role=role,
                department_id=depts[dept].id,
                password_hash=demo_hash,
                is_demo=True,
            )
        )
    weights = [("owner", 0.72), ("approver", 0.13), ("legal", 0.06), ("management", 0.05), ("admin", 0.04)]
    seen = {u.email for u in users}
    dept_names = list(depts)
    while len(users) < n + len(private) + len(demo):
        first, last = fake.first_name(), fake.last_name()
        email = (
            f"{first}.{last}@{domain}".lower().replace(" ", "").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
        )
        if email in seen:
            continue
        seen.add(email)
        role = rng.choices([w[0] for w in weights], [w[1] for w in weights])[0]
        dept = (
            "Rechtsabteilung"
            if role == "legal" and "Rechtsabteilung" in depts
            else ("Geschäftsführung" if role == "management" else rng.choice(dept_names))
        )
        # synthetic colleagues cannot log in (no password); they make lists, owners and reports realistic
        users.append(
            User(
                tenant_id=t.id,
                email=email,
                name=f"{first} {last}",
                role=role,
                department_id=depts[dept].id,
                password_hash=None,
                last_login_at=_ts(berlin_today() - timedelta(days=rng.randint(0, 40))),
            )
        )
    db.add_all(users)
    db.flush()
    return users


def rules_and_workflows(db: Session, t: Tenant, types: dict[str, ContractType], admin: User) -> None:
    rules = [
        (
            "Automatische Verlängerung über 12 Monate",
            "auto_renewal_max",
            {"max_months": 12},
            "medium",
            "Der Vertrag verlängert sich automatisch um mehr als 12 Monate. Kündigungsfrist im Kalender prüfen und ggf. kürzere Verlängerung verhandeln.",
        ),
        (
            "Unbegrenzte Haftung",
            "pattern",
            {"pattern": r"haftet unbeschränkt|unbegrenzt(e|er)? Haftung|liable without limitation", "mode": "present"},
            "high",
            "Die Haftung unseres Unternehmens ist nicht begrenzt. Haftungsbegrenzung auf die Jahresvergütung verlangen.",
        ),
        (
            "Recht oder Gerichtsstand außerhalb Deutschlands",
            "foreign_law",
            {},
            "medium",
            "Es gilt nicht deutsches Recht. Durchsetzung und Kosten im Streitfall prüfen.",
        ),
        (
            "Fehlende Auftragsverarbeitung (Art. 28 DSGVO)",
            "missing_dpa",
            {},
            "high",
            "Der Vertragspartner verarbeitet voraussichtlich personenbezogene Daten, eine Vereinbarung zur Auftragsverarbeitung fehlt.",
        ),
        (
            "Einseitige Preisanpassung",
            "pattern",
            {"pattern": r"berechtigt, die Vergütung[^.]{0,60}anzupassen|may adjust the fees", "mode": "present"},
            "low",
            "Der Vertragspartner darf die Preise einseitig anpassen. Budgetplanung berücksichtigen.",
        ),
        (
            "Kündigungsfrist von 12 Monaten",
            "pattern",
            {"pattern": r"Kündigungsfrist beträgt zwölf Monaten", "mode": "present"},
            "low",
            "Sehr lange Kündigungsfrist. Entscheidung früh einplanen.",
        ),
    ]
    for name, kind, params, sev, msg in rules:
        db.add(RiskRule(tenant_id=t.id, name=name, kind=kind, params=params, severity=sev, message=msg, created_by=admin.id))
    wfs = [
        ("Standardfreigabe", None, 0, 0, [("Fachliche Freigabe", "approver")]),
        (
            "Software & IT ab 25.000 €",
            types["software"].id,
            2_500_000,
            10,
            [("Fachliche Freigabe", "approver"), ("Rechtsabteilung", "legal")],
        ),
        (
            "Großverträge ab 100.000 €",
            None,
            10_000_000,
            20,
            [("Fachliche Freigabe", "approver"), ("Rechtsabteilung", "legal"), ("Geschäftsführung", "management")],
        ),
    ]
    for name, type_id, min_value, prio, steps in wfs:
        wf = ApprovalWorkflow(tenant_id=t.id, name=name, contract_type_id=type_id, min_value_cents=min_value, priority=prio)
        db.add(wf)
        db.flush()
        for i, (sname, role) in enumerate(steps, start=1):
            db.add(ApprovalStep(workflow_id=wf.id, position=i, name=sname, approver_role=role))


CLAUSES = [
    (
        "haftung",
        "Haftungsbegrenzung",
        "Haftung",
        [
            "Die Haftung beider Parteien ist für leicht fahrlässige Pflichtverletzungen auf den vertragstypischen, vorhersehbaren Schaden begrenzt.",
            "Die Haftung beider Parteien ist für leicht fahrlässige Pflichtverletzungen auf den vertragstypischen, vorhersehbaren Schaden begrenzt, höchstens jedoch auf die jährliche Vergütung. Die Haftung für Vorsatz, grobe Fahrlässigkeit und Personenschäden bleibt unberührt.",
        ],
    ),
    (
        "vertraulichkeit",
        "Vertraulichkeit",
        "Geheimhaltung",
        [
            "Die Parteien verpflichten sich, alle vertraulichen Informationen der anderen Partei geheim zu halten und nur für den Vertragszweck zu verwenden. Die Pflicht gilt drei Jahre über das Vertragsende hinaus.",
        ],
    ),
    (
        "avv",
        "Auftragsverarbeitung",
        "Datenschutz",
        [
            "Soweit der Auftragnehmer personenbezogene Daten im Auftrag verarbeitet, schließen die Parteien eine Vereinbarung zur Auftragsverarbeitung gemäß Art. 28 DSGVO.",
        ],
    ),
    (
        "laufzeit",
        "Laufzeit und Kündigung",
        "Laufzeit",
        [
            "Der Vertrag beginnt am {{beginn}} und läuft {{laufzeit_monate}} Monate. Er verlängert sich um jeweils zwölf Monate, wenn er nicht mit einer Frist von drei Monaten zum Ende der Laufzeit gekündigt wird.",
            "Der Vertrag beginnt am {{beginn}} und läuft {{laufzeit_monate}} Monate. Er verlängert sich um jeweils zwölf Monate, wenn er nicht mit einer Frist von drei Monaten zum Ende der Laufzeit in Textform gekündigt wird.",
        ],
    ),
    (
        "gerichtsstand",
        "Rechtswahl und Gerichtsstand",
        "Schlussbestimmungen",
        [
            "Es gilt das Recht der Bundesrepublik Deutschland unter Ausschluss des UN-Kaufrechts. Gerichtsstand ist Stuttgart.",
        ],
    ),
    (
        "preisanpassung",
        "Preisanpassung nach VPI",
        "Vergütung",
        [
            "Eine Anpassung der Vergütung ist frühestens nach zwölf Monaten und höchstens einmal jährlich entsprechend der Veränderung des Verbraucherpreisindex zulässig.",
        ],
    ),
]


def library(db: Session, t: Tenant, types: dict[str, ContractType], author: User) -> None:
    for key, title, cat, versions in CLAUSES:
        cl = Clause(tenant_id=t.id, key=key, title=title, category=cat, current_version=len(versions))
        db.add(cl)
        db.flush()
        for i, body in enumerate(versions, start=1):
            db.add(
                ClauseVersion(
                    clause_id=cl.id,
                    version=i,
                    body=body,
                    status="approved" if i == len(versions) else "retired",
                    note="Erstfassung" if i == 1 else "Überarbeitung Rechtsabteilung",
                    created_by=author.id,
                )
            )
    letter = Template(
        tenant_id=t.id,
        key="kuendigung",
        name="Kündigungsschreiben",
        kind="letter",
        description="Fristgerechte Kündigung zum Ende der Vertragslaufzeit.",
        body=(
            "{{absender}}\n\n{{empfaenger}}\n{{empfaenger_adresse}}\n\n{{datum}}\n\n"
            "Kündigung des Vertrages {{vertrag}}\n\nSehr geehrte Damen und Herren,\n\n"
            "hiermit kündigen wir den oben genannten Vertrag fristgerecht zum {{vertragsende}}. "
            "Bitte bestätigen Sie uns den Eingang dieser Kündigung und das Vertragsende in Textform.\n\n"
            "Mit freundlichen Grüßen\n\n{{unterzeichner}}\n{{absender}}"
        ),
    )
    nda = Template(
        tenant_id=t.id,
        key="nda",
        name="Geheimhaltungsvereinbarung (gegenseitig)",
        kind="contract",
        contract_type_id=types["nda"].id,
        description="Gegenseitige NDA mit Standardklauseln aus der Klauselbibliothek.",
        body=(
            "Geheimhaltungsvereinbarung\n\nzwischen\n{{eigene_firma}} – nachfolgend „Auftraggeber“ –\nund\n{{partner}}, {{partner_adresse}} – nachfolgend „Auftragnehmer“ –\n\n"
            "§ 1 Zweck\nDie Parteien tauschen Informationen im Zusammenhang mit {{zweck}} aus.\n\n§ 2 Vertraulichkeit\n[[clause:vertraulichkeit]]\n\n"
            "§ 3 Laufzeit\n[[clause:laufzeit]]\n\n§ 4 Haftung\n[[clause:haftung]]\n\n§ 5 Schlussbestimmungen\n[[clause:gerichtsstand]]"
        ),
    )
    service = Template(
        tenant_id=t.id,
        key="dienstleistung",
        name="Dienstleistungsvertrag (Standard)",
        kind="contract",
        contract_type_id=types["service"].id,
        description="Dienstleistungs- und Wartungsvertrag mit Vergütung, AVV und VPI-Klausel.",
        body=(
            "Dienstleistungsvertrag\n\nzwischen\n{{eigene_firma}} – nachfolgend „Auftraggeber“ –\nund\n{{partner}}, {{partner_adresse}} – nachfolgend „Auftragnehmer“ –\n\n"
            "§ 1 Leistungen\nDer Auftragnehmer erbringt {{leistung}}.\n\n§ 2 Laufzeit\n[[clause:laufzeit]]\n\n§ 3 Vergütung\n"
            "Die Pauschale beträgt jährlich {{verguetung}} zuzüglich Umsatzsteuer. [[clause:preisanpassung]]\n\n§ 4 Haftung\n[[clause:haftung]]\n\n"
            "§ 5 Datenschutz\n[[clause:avv]]\n\n§ 6 Schlussbestimmungen\n[[clause:gerichtsstand]]"
        ),
    )
    db.add_all([letter, nda, service])
    db.flush()
    variables = {
        letter.id: [
            ("absender", "Absender", "text"),
            ("empfaenger", "Empfänger", "text"),
            ("empfaenger_adresse", "Adresse des Empfängers", "text"),
            ("vertrag", "Vertrag", "text"),
            ("vertragsende", "Vertragsende", "date"),
            ("datum", "Datum", "date"),
            ("unterzeichner", "Unterzeichner", "text"),
        ],
        nda.id: [
            ("eigene_firma", "Eigene Firma", "text"),
            ("partner", "Vertragspartner", "text"),
            ("partner_adresse", "Adresse", "text"),
            ("zweck", "Zweck", "text"),
            ("beginn", "Beginn", "date"),
            ("laufzeit_monate", "Laufzeit (Monate)", "number"),
        ],
        service.id: [
            ("eigene_firma", "Eigene Firma", "text"),
            ("partner", "Vertragspartner", "text"),
            ("partner_adresse", "Adresse", "text"),
            ("leistung", "Leistungsbeschreibung", "text"),
            ("beginn", "Beginn", "date"),
            ("laufzeit_monate", "Laufzeit (Monate)", "number"),
            ("verguetung", "Jährliche Vergütung (Cent)", "money"),
        ],
    }
    for tid, vs in variables.items():
        for i, (name, label, vt) in enumerate(vs):
            db.add(
                TemplateVariable(template_id=tid, name=name, label=label, var_type=vt, required=name != "empfaenger_adresse", position=i)
            )


def add_contract(ctx: Ctx, spec: Spec, owner: User, status: str, reference: str) -> Contract:
    """Create contract + PDF + analysis exactly as an upload would, then simulate the people's decisions."""
    db, rng, today = ctx.db, ctx.rng, ctx.today
    cp = ctx.cps.get(spec.party)
    created_on = min(spec.start - timedelta(days=rng.randint(10, 40)), today - timedelta(days=rng.randint(1, 20)))
    c = Contract(
        tenant_id=ctx.tenant.id,
        reference=reference,
        title=spec.title,
        type_id=ctx.types[spec.type_key].id,
        department_id=owner.department_id,
        owner_id=owner.id,
        counterparty_id=cp.id if cp else None,
        status="draft",
        cost_center="",
        description=f"Synthetischer Demovertrag mit {spec.party}.",
        is_demo_sample=True,
        created_at=_ts(created_on),
    )
    db.add(c)
    db.flush()
    db.add(ContractParty(contract_id=c.id, name=ctx.tenant.name, role="us"))
    db.add(ContractParty(contract_id=c.id, name=spec.party, role="counterparty", counterparty_id=cp.id if cp else None))
    db.add(
        AuditLog(
            tenant_id=ctx.tenant.id,
            actor_id=owner.id,
            action="contract.created",
            entity="contract",
            entity_id=str(c.id),
            data={"title": c.title},
            created_at=_ts(created_on, 9),
        )
    )
    if status == "draft":
        return c
    pages = pages_for(spec)
    pdf = render_pdf(spec.title, "\n\f".join(pages))
    key, digest = storage.save(ctx.tenant.id, pdf, ".pdf")
    f = ContractFile(
        tenant_id=ctx.tenant.id,
        contract_id=c.id,
        kind="main",
        filename=f"{c.reference}.pdf",
        mime="application/pdf",
        size_bytes=len(pdf),
        sha256=digest,
        storage_key=key,
        uploaded_by=owner.id,
        created_at=_ts(created_on),
    )
    db.add(f)
    db.flush()
    v = ContractVersion(
        contract_id=c.id,
        version_no=1,
        file_id=f.id,
        note="Erstfassung",
        page_count=len(pages),
        created_by=owner.id,
        created_at=_ts(created_on),
    )
    db.add(v)
    db.flush()
    index_pages(db, c, v, pages)
    result = StubProvider().extract(pages, (ctx.tenant.name.split(" GmbH")[0],))
    store_suggestions(db, c, v, result)
    db.add(
        ExtractionJob(
            tenant_id=ctx.tenant.id,
            contract_id=c.id,
            version_id=v.id,
            status="done",
            stage="done",
            attempts=1,
            provider="stub",
            created_at=_ts(created_on),
            started_at=_ts(created_on),
            finished_at=_ts(created_on),
        )
    )
    db.flush()
    c.status = "in_review"
    if status == "in_review":
        run_risks(db, c, v, pages)
        return c
    # A person confirmed (or corrected) every field.
    from app.modules.extraction.router import apply_to_contract

    ref = truth(spec)
    for fld in db.scalars(select(ExtractedField).where(ExtractedField.version_id == v.id)):
        want = ref.get(fld.key)
        if fld.key == "contract_value" and spec.value_cents == 0:
            want = None
        if want is None:
            fld.status = "rejected"
            action = "rejected"
        elif fld.suggested_value == want:
            fld.status, fld.confirmed_value, action = "confirmed", want, "confirmed"
        else:
            fld.status, fld.confirmed_value, action = "corrected", want, "corrected"
        db.add(
            FieldConfirmation(
                field_id=fld.id,
                user_id=owner.id,
                action=action,
                suggested_value=fld.suggested_value,
                confirmed_value=fld.confirmed_value,
                created_at=_ts(created_on, 11),
            )
        )
        apply_to_contract(db, c, fld.key, fld.confirmed_value)
    db.flush()
    run_risks(db, c, v, pages)
    if status == "in_approval":
        submit_request(ctx, c, owner, created_on + timedelta(days=1), approve_steps=rng.choice([0, 0, 1]))
        return c
    if status in ("active", "notice_given", "ended"):
        submit_request(ctx, c, owner, created_on + timedelta(days=1), approve_steps=99)
        c.signed_on = spec.start - timedelta(days=rng.randint(3, 20))
        c.status = "active"
        if status == "ended":
            c.status = "ended"
        elif status == "notice_given":
            c.status = "notice_given"
        db.flush()
        recompute(db, c, today)
    return c


def submit_request(ctx: Ctx, c: Contract, owner: User, on: date, approve_steps: int) -> None:
    db, rng = ctx.db, ctx.rng
    wf, steps = choose_workflow(db, c)
    req = ApprovalRequest(
        tenant_id=c.tenant_id,
        contract_id=c.id,
        workflow_id=wf.id if wf else None,
        workflow_name=wf.name if wf else "Standardfreigabe",
        steps=steps,
        requested_by=owner.id,
        message="Bitte um Freigabe.",
        created_at=_ts(on),
    )
    db.add(req)
    db.flush()
    db.add(
        ApprovalAction(request_id=req.id, step=0, actor_id=owner.id, action="submitted", comment="Bitte um Freigabe.", created_at=_ts(on))
    )
    done = min(approve_steps, len(steps))
    for i in range(done):
        role = steps[i]["approver_role"]
        cands = [u for u in ctx.users if u.role == role and u.id != owner.id and not u.is_demo]
        actor = rng.choice(cands) if cands else ctx.actor
        db.add(
            ApprovalAction(
                request_id=req.id,
                step=i + 1,
                actor_id=actor.id,
                action="approved",
                comment=rng.choice(["", "", "Passt.", "Geprüft, keine Einwände."]),
                created_at=_ts(on + timedelta(days=i + 1), 14),
            )
        )
    if done >= len(steps):
        req.status, req.current_step, req.decided_at = "approved", len(steps), _ts(on + timedelta(days=done))
        c.status = "active"
    else:
        req.current_step = done + 1
        c.status = "in_approval"


def seed_tenant(
    db: Session,
    rng: random.Random,
    fake: Faker,
    today: date,
    *,
    name: str,
    slug: str,
    domain: str,
    city: str,
    state: str,
    address: str,
    depts_spec: list[tuple[str, str]],
    n_users: int,
    n_contracts: int,
    demo: list[tuple[str, str, str, str]],
    private: list[tuple[str, str, str, str]],
    demo_pw: str,
    private_pw: str,
) -> dict[str, Any]:
    t = make_tenant(db, name, slug, city, state)
    depts = {}
    for dname, cc in depts_spec:
        d = Department(tenant_id=t.id, name=dname, cost_center=cc)
        db.add(d)
        depts[dname] = d
    types = {}
    for key, de, en, dpa, ret in TYPES:
        ct = ContractType(tenant_id=t.id, key=key, name_de=de, name_en=en, requires_dpa=dpa, retention_years=ret)
        db.add(ct)
        types[key] = ct
    db.flush()
    users = make_users(db, rng, fake, t, depts, domain, n_users, demo, private, demo_pw, private_pw)
    admin = next(u for u in users if u.role == "admin")
    legal = next((u for u in users if u.role == "legal"), admin)
    cps: dict[str, Counterparty] = {}
    for pname, paddr, _ in SUPPLIERS:
        street, _, rest = paddr.partition(", ")
        plz, _, pcity = rest.partition(" ")
        cp = Counterparty(
            tenant_id=t.id,
            name=pname,
            kind="customer" if _ == "customer" else ("landlord" if _ == "lease" else "supplier"),
            street=street,
            postal_code=plz if plz[:1].isdigit() else "",
            city=pcity if plz[:1].isdigit() else rest,
            country="CH" if "Zürich" in paddr else ("GB" if "London" in paddr else ("US" if "New York" in paddr else "DE")),
            vat_id=f"DE{rng.randint(100_000_000, 999_999_999)}"
            if "London" not in paddr and "Zürich" not in paddr and "New York" not in paddr
            else "",
        )
        db.add(cp)
        cps[pname] = cp
    db.flush()
    for cp in cps.values():
        for _ in range(rng.randint(1, 2)):
            fn, ln = fake.first_name(), fake.last_name()
            db.add(
                CounterpartyContact(
                    counterparty_id=cp.id,
                    name=f"{fn} {ln}",
                    role=rng.choice(["Vertrieb", "Key Account", "Geschäftsführung", "Buchhaltung"]),
                    email=f"{fn}.{ln}@example.com".lower().replace(" ", ""),
                    phone=f"+49 {rng.randint(30, 911)} {rng.randint(100000, 9999999)}",
                )
            )
    rules_and_workflows(db, t, types, admin)
    library(db, t, types, legal)
    db.flush()
    ctx = Ctx(db, rng, today, t, depts, types, users, cps, admin)
    owners_by_dept: dict[uuid.UUID, list[User]] = {}
    for u in users:
        if u.role == "owner" and u.department_id:
            owners_by_dept.setdefault(u.department_id, []).append(u)
    contracts = []
    for i in range(n_contracts):
        supplier = SUPPLIERS[i % len(SUPPLIERS)]
        spec = make_spec(rng, name, address, today, i, supplier)
        if i == 7:
            spec.injection = True  # a document with an embedded instruction: treated as data
        dept_name = TYPE_DEPT[spec.type_key] if TYPE_DEPT[spec.type_key] in depts else rng.choice(list(depts))
        pool = owners_by_dept.get(depts[dept_name].id) or [u for u in users if u.role == "owner"] or users
        # private/demo owners first in their department so their lists are full
        named = [u for u in pool if u.password_hash and not u.is_demo]
        owner = named[0] if named and rng.random() < 0.5 else rng.choice(pool)
        if spec.end < today and spec.renewal_months == 0:
            status = "ended"
        else:
            r = rng.random()
            status = (
                "in_review"
                if r < 0.07
                else "in_approval"
                if r < 0.13
                else "notice_given"
                if r < 0.16
                else "draft"
                if r < 0.18
                else "active"
            )
        c = add_contract(ctx, spec, owner, status, f"VP-{spec.start.year}-{i + 1:04d}")
        contracts.append((c, spec))
        if i % 20 == 19:
            db.flush()
    # obligations
    for c, spec in contracts:
        if c.status != "active":
            continue
        if spec.type_key in ("service", "software"):
            o = Obligation(
                tenant_id=t.id,
                contract_id=c.id,
                title="Jahresbericht anfordern und prüfen",
                recurrence="yearly",
                first_due_on=date(spec.start.year + 1, 3, 31),
                responsible_id=c.owner_id,
                source="extracted",
                quote="Der Auftragnehmer legt dem Auftraggeber jährlich bis zum 31. März einen Bericht über die erbrachten Leistungen und die Verfügbarkeit vor.",
                page_no=2,
            )
            db.add(o)
            db.flush()
            ensure_tasks(db, o, today + timedelta(days=365))
        if spec.type_key in ("lease", "service", "supply") and rng.random() < 0.5:
            o = Obligation(
                tenant_id=t.id,
                contract_id=c.id,
                title="Versicherungsnachweis anfordern",
                recurrence="yearly",
                first_due_on=add_one_year(spec.start),
                responsible_id=c.owner_id,
                source="extracted",
                quote="Der Auftragnehmer weist dem Auftraggeber jährlich das Bestehen einer Betriebshaftpflichtversicherung mit einer Deckungssumme von mindestens EUR 5.000.000,00 nach.",
                page_no=2,
            )
            db.add(o)
            db.flush()
            ensure_tasks(db, o, today + timedelta(days=365))
        if spec.price_index and rng.random() < 0.5:
            o = Obligation(
                tenant_id=t.id,
                contract_id=c.id,
                title="Preisanpassung (VPI) prüfen",
                recurrence="yearly",
                first_due_on=add_one_year(spec.start),
                responsible_id=c.owner_id,
                source="manual",
            )
            db.add(o)
            db.flush()
            ensure_tasks(db, o, today + timedelta(days=365))
    db.flush()
    for task in db.scalars(
        select(ObligationTask)
        .join(Obligation, Obligation.id == ObligationTask.obligation_id)
        .where(Obligation.tenant_id == t.id, ObligationTask.due_on < today - timedelta(days=3))
    ):
        if rng.random() < 0.9:
            task.status, task.done_at, task.note = "done", _ts(task.due_on), rng.choice(["", "Liegt vor.", "Nachweis abgelegt."])
    # comments and an absence cover
    for c, _ in contracts[:25]:
        if rng.random() < 0.4:
            db.add(
                Comment(
                    contract_id=c.id,
                    author_id=legal.id,
                    body=rng.choice(
                        [
                            "Bitte Haftungsklausel bei der nächsten Verlängerung nachverhandeln.",
                            "Preisanpassung im Budget 2027 berücksichtigen.",
                            "AVV liegt unterschrieben in Anlage 2 vor.",
                            "Kündigung rechtzeitig mit dem Fachbereich abstimmen.",
                        ]
                    ),
                )
            )
    approvers = [u for u in users if u.role == "approver" and u.password_hash is None]
    named_approver = next((u for u in users if u.role == "approver" and u.password_hash and not u.is_demo), None)
    if approvers and named_approver:
        db.add(
            Delegation(
                tenant_id=t.id,
                user_id=approvers[0].id,
                substitute_id=named_approver.id,
                starts_on=today - timedelta(days=2),
                ends_on=today + timedelta(days=12),
                reason="Urlaub",
            )
        )
    db.flush()
    return {"tenant": t.name, "users": len(users), "contracts": len(contracts)}


def add_one_year(d: date) -> date:
    try:
        return d.replace(year=d.year + 1)
    except ValueError:
        return d.replace(year=d.year + 1, day=28)


def reset(db: Session, today: date | None = None, contracts: int = 120) -> dict[str, Any]:
    s = get_settings()
    today = today or berlin_today()
    private_pw = s.seed_private_password or secrets.token_urlsafe(14)
    rng = random.Random(20261208)
    Faker.seed(20261208)
    fake = Faker("de_DE")
    purge(db)
    base_data(db, today)
    a = seed_tenant(
        db,
        rng,
        fake,
        today,
        name="Albrecht Maschinenbau GmbH",
        slug="albrecht",
        domain="albrecht.example",
        city="Stuttgart",
        state="BW",
        address="Siemensstraße 20, 70469 Stuttgart",
        depts_spec=DEPTS_A,
        n_users=99,
        n_contracts=contracts,
        demo=DEMO_A,
        private=PRIVATE_A,
        demo_pw=s.demo_password,
        private_pw=private_pw,
    )
    b = seed_tenant(
        db,
        rng,
        fake,
        today,
        name="Kessler Logistik GmbH",
        slug="kessler",
        domain="kessler.example",
        city="Hamburg",
        state="HH",
        address="Am Sandtorkai 40, 20457 Hamburg",
        depts_spec=DEPTS_B,
        n_users=8,
        n_contracts=max(4, contracts // 10),
        demo=[("demo-admin", "admin", "Verwaltung", "Demo Administration")],
        private=[("admin", "admin", "Verwaltung", "Jumaa Almarzouk (Admin)")],
        demo_pw=s.demo_password,
        private_pw=private_pw,
    )
    stats = run_daily(db, today)
    db.flush()
    return {
        "tenants": [a, b],
        "reminders": stats,
        "private_password_generated": not s.seed_private_password,
        "private_password": private_pw if not s.seed_private_password else None,
    }
