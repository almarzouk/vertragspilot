"""End-to-end flows through the HTTP API against a real PostgreSQL test database."""

import random
from datetime import date

from conftest import DEMO_PW

from app.core.pdf import render_pdf
from app.seed.contract_texts import SUPPLIERS, make_spec, pages_for

API = "/api/v1"


def fixture_pdf() -> tuple[bytes, object]:
    rng = random.Random(7)
    spec = make_spec(rng, "Albrecht Maschinenbau GmbH", "Siemensstraße 20, 70469 Stuttgart", date.today(), 1, SUPPLIERS[0])
    spec.renewal_months = 24  # triggers the auto-renewal risk rule (> 12 months)
    spec.notice = "3M"
    return render_pdf(spec.title, "\n\f".join(pages_for(spec))), spec


def _type_id(c, key: str = "software") -> str:  # type: ignore[no-untyped-def]
    types = c.get(f"{API}/contract-types").json()
    return next(t["id"] for t in types if t["key"] == key)


def test_health(client) -> None:  # type: ignore[no-untyped-def]
    r = client().get("/api/health")
    assert r.status_code == 200 and r.json()["database"] == "up"


def test_unauthenticated_is_rejected(client) -> None:  # type: ignore[no-untyped-def]
    c = client()
    assert c.get(f"{API}/contracts").status_code == 401
    assert c.get(f"{API}/reports/dashboard").status_code == 401


def test_wrong_password(client) -> None:  # type: ignore[no-untyped-def]
    r = client().post(f"{API}/auth/login", json={"email": "einkauf@albrecht.example", "password": "falsch-falsch"})
    assert r.status_code == 401


def test_csrf_origin_check(app) -> None:  # type: ignore[no-untyped-def]
    from fastapi.testclient import TestClient

    c = TestClient(app, base_url="http://localhost:8870", headers={"Origin": "https://evil.example"})
    r = c.post(f"{API}/auth/login", json={"email": "einkauf@albrecht.example", "password": "x"})
    assert r.status_code == 403


def test_main_journey(client) -> None:  # type: ignore[no-untyped-def]
    owner = client("einkauf@albrecht.example")
    pdf, spec = fixture_pdf()
    r = owner.post(
        f"{API}/contracts/upload",
        files={"file": ("saas.pdf", pdf, "application/pdf")},
        data={"title": "SaaS-Vertrag Testjourney", "type_id": _type_id(owner)},
    )
    assert r.status_code == 201, r.text
    cid = r.json()["id"]

    ex = owner.get(f"{API}/contracts/{cid}/extraction").json()
    assert ex["job"]["status"] == "done"
    fields = {f["key"]: f for f in ex["fields"]}
    assert fields["end_date"]["suggested_value"] == spec.end.isoformat()
    assert fields["end_date"]["citations"] and fields["end_date"]["citations"][0]["quote"]
    assert fields["auto_renewal"]["suggested_value"] == "24"

    # correct one field, confirm the rest
    r = owner.post(f"{API}/fields/{fields['jurisdiction']['id']}/confirm", json={"value": "Stuttgart-Feuerbach"})
    assert r.status_code == 200 and r.json()["status"] == "corrected"
    r = owner.post(f"{API}/contracts/{cid}/extraction/confirm-all")
    assert r.status_code == 200 and r.json()["pending"] == 0

    risks = owner.get(f"{API}/contracts/{cid}/risks").json()
    assert any("Verlängerung" in x["rule_name"] or "verlängert" in x["message"] for x in risks), risks

    r = owner.post(f"{API}/contracts/{cid}/submit", json={"message": "Bitte freigeben"})
    assert r.status_code == 201, r.text
    req = r.json()

    # owner cannot approve own request (separation of duties)
    assert owner.post(f"{API}/approvals/{req['id']}/approve", json={}).status_code == 403

    approver = client("freigabe@albrecht.example")
    inbox = approver.get(f"{API}/approvals?scope=inbox").json()
    assert any(x["id"] == req["id"] for x in inbox)
    for _ in range(len(req["steps"])):
        cur = approver.get(f"{API}/approvals/{req['id']}").json()
        if cur["status"] != "pending":
            break
        step_role = cur["steps"][cur["current_step"] - 1]["approver_role"]
        actor = {"approver": approver, "legal": client("recht@albrecht.example"), "management": client("gf@albrecht.example")}[step_role]
        r = actor.post(f"{API}/approvals/{req['id']}/approve", json={"comment": "ok"})
        assert r.status_code == 200, r.text
    assert approver.get(f"{API}/approvals/{req['id']}").json()["status"] == "approved"

    detail = owner.get(f"{API}/contracts/{cid}").json()
    assert detail["status"] == "active"
    dls = owner.get(f"{API}/contracts/{cid}/deadlines").json()
    assert dls and dls[0]["status"] == "open" and dls[0]["send_by"] <= dls[0]["due_on"]
    cal = owner.get(f"{API}/deadlines/export.ics")
    assert cal.status_code == 200 and "BEGIN:VCALENDAR" in cal.text


def test_other_department_owner_cannot_open(client) -> None:  # type: ignore[no-untyped-def]
    it = client("it@albrecht.example")
    einkauf = client("einkauf@albrecht.example")
    mine = einkauf.get(f"{API}/contracts?mine=true&size=100").json()["items"]
    target = next(c for c in mine if c["department_name"] == "Einkauf")
    r = it.get(f"{API}/contracts/{target['id']}")
    assert r.status_code == 403 and r.json()["code"] == "contract_forbidden"
    ids = {c["id"] for c in it.get(f"{API}/contracts?size=100").json()["items"]}
    assert target["id"] not in ids


def test_tenant_isolation(client) -> None:  # type: ignore[no-untyped-def]
    a = client("recht@albrecht.example")
    k = client("admin@kessler.example")
    cid = a.get(f"{API}/contracts?size=1").json()["items"][0]["id"]
    assert k.get(f"{API}/contracts/{cid}").status_code == 404
    names = {c["counterparty_name"] for c in k.get(f"{API}/contracts?size=100").json()["items"]}
    assert k.get(f"{API}/users?size=200").json()["total"] < 20
    assert names  # sees own contracts only


def test_demo_accounts_are_read_only(client) -> None:  # type: ignore[no-untyped-def]
    d = client("demo-verantwortlich@albrecht.example", DEMO_PW)
    assert d.get(f"{API}/contracts").status_code == 200
    r = d.post(f"{API}/contracts", json={"title": "Demo darf nicht", "type_id": _type_id(d)})
    assert r.status_code == 403 and r.json()["code"] == "demo_read_only"
    r = d.patch(f"{API}/auth/me/locale", json={"locale": "en"})
    assert r.status_code == 403
    # Q&A is allowed for demo users (stub only, nothing stored)
    r = d.post(f"{API}/qa", json={"question": "Welche Verträge verlängern sich automatisch?"})
    assert r.status_code == 200 and r.json()["session_id"] is None


def test_portfolio_qa_cites_sources(client) -> None:  # type: ignore[no-untyped-def]
    c = client("recht@albrecht.example")
    r = c.post(f"{API}/qa", json={"question": "Welche Kündigungsfrist gilt für die Wartung?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["grounded"] and body["citations"]
    assert all(x["quote"] for x in body["citations"])


def test_owner_cannot_manage_users(client) -> None:  # type: ignore[no-untyped-def]
    owner = client("einkauf@albrecht.example")
    assert owner.get(f"{API}/audit").status_code == 403
    r = owner.post(f"{API}/users", json={"email": "x@albrecht.example", "name": "X", "role": "admin"})
    assert r.status_code == 403


def test_upload_rejects_non_pdf(client) -> None:  # type: ignore[no-untyped-def]
    owner = client("einkauf@albrecht.example")
    r = owner.post(
        f"{API}/contracts/upload",
        files={"file": ("x.pdf", b"MZ\x90\x00not a pdf", "application/pdf")},
        data={"title": "Falsche Datei", "type_id": _type_id(owner)},
    )
    assert r.status_code == 415


def test_refresh_rotation_and_reuse_detection(client) -> None:  # type: ignore[no-untyped-def]
    c = client("einkauf@albrecht.example")
    old = c.cookies.get("vp_refresh")
    assert c.post(f"{API}/auth/refresh").status_code == 204
    assert c.cookies.get("vp_refresh") != old
    thief = client()
    thief.cookies.set("vp_refresh", old, path="/api/v1/auth")
    assert thief.post(f"{API}/auth/refresh").status_code == 401
    # the whole family is revoked after reuse
    assert c.post(f"{API}/auth/refresh").status_code == 401
