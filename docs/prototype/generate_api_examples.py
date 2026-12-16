"""Generate docs/prototype/api-examples.md from real calls to the Pathly API.

Every example in the generated file is a request sent to the FastAPI application at the current
commit and the response it actually returned. Nothing is written by hand. The script:

1. creates a throw-away schema in the PostgreSQL database named by TEST_DATABASE_URL (or
   DATABASE_URL) and applies all migrations in src/backend/db/migrations;
2. drives the API with FastAPI's TestClient: register and sign in, administrator catalogue entry,
   verification, public catalogue, applicant profile and eligibility;
3. calls the two planned endpoints to record that they do not exist yet;
4. drops the schema and writes the Markdown file.

Two steps cannot be done through the API at this commit and are done in SQL, as the backend tests
do: giving an account the administrator role (roles are never taken from a request) and storing a
snapshot of the source page (normally written by the daily freshness job, which fetches the page
from the network). Creating an application is also done in SQL because there is no endpoint for it
yet (planned in DIP-41).

Run from the repository root:

    pip install -e "src/backend[dev]"
    export TEST_DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME
    python docs/prototype/generate_api_examples.py
"""

import json
import os
import secrets
import subprocess
import sys
import uuid
from datetime import date
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "backend"))
sys.path.insert(0, str(ROOT / "tests" / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings, get_settings  # noqa: E402
from app.db import get_conn  # noqa: E402
from app.dependencies import get_today  # noqa: E402
from app.main import app  # noqa: E402
from helpers import add_snapshot, migrate_up  # noqa: E402

TODAY = date(2026, 12, 10)  # fixed evaluation day, as in the backend tests
OUT = Path(__file__).with_name("api-examples.md")
PASSWORD = "example-password-123"  # synthetic account in a throw-away schema


def redact(value):
    """Hide tokens so the file holds no credential, even a short-lived test one."""
    if isinstance(value, dict):
        return {
            k: ("<JWT, redacted>" if k == "access_token" else redact(v)) for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


class Recorder:
    def __init__(self, client):
        self.client = client
        self.sections = []

    def section(self, title, text):
        self.sections.append(("section", title, text))

    def call(self, method, path, note, token=None, body=None, limit_items=None):
        headers = {"Authorization": "Bearer " + token} if token else {}
        response = self.client.request(method, path, json=body, headers=headers)
        try:
            payload = response.json()
        except ValueError:
            payload = None
        shown = payload
        if limit_items and isinstance(shown, dict) and isinstance(shown.get("items"), list):
            shown = dict(shown, items=shown["items"][:limit_items])
        self.sections.append(("call", method, path, note, token is not None, body,
                              response.status_code, redact(shown)))
        return response.status_code, payload


def run(url):
    schema = "api_examples_" + uuid.uuid4().hex[:8]
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        with psycopg.connect(url, options="-c search_path=%s" % schema,
                             row_factory=dict_row) as conn:
            migrate_up(conn)
            conn.commit()
            settings = Settings(database_url=url, jwt_secret=secrets.token_urlsafe(48))
            app.dependency_overrides[get_conn] = lambda: conn
            app.dependency_overrides[get_settings] = lambda: settings
            app.dependency_overrides[get_today] = lambda: TODAY
            try:
                return scenario(Recorder(TestClient(app)), conn)
            finally:
                app.dependency_overrides.clear()
    finally:
        with psycopg.connect(url, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema)))


def scenario(r, conn):
    # --- authentication (FR-01, NFR-01) ---------------------------------------------------------
    r.section("1. Authentication and roles (FR-01, NFR-01) — implemented",
              "Accounts are created as applicants; the role is never taken from the request.")
    _, reg = r.call("POST", "/auth/register", "Create an applicant account",
                    body={"email": "applicant@example.com", "password": PASSWORD})
    applicant = reg["access_token"]
    r.call("POST", "/auth/login", "Sign in",
           body={"email": "applicant@example.com", "password": PASSWORD})
    r.call("GET", "/auth/me", "The signed-in account", token=applicant)

    _, reg = r.call("POST", "/auth/register", "Create a second account (becomes administrator)",
                    body={"email": "admin@example.com", "password": PASSWORD})
    conn.execute("UPDATE users SET role = 'administrator' WHERE email = 'admin@example.com'")
    conn.commit()
    _, login = r.call("POST", "/auth/login",
                      "Sign in after the role was set in SQL (no endpoint grants roles)",
                      body={"email": "admin@example.com", "password": PASSWORD})
    admin = login["access_token"]
    r.call("GET", "/admin/users", "An applicant calls an administrator route: refused",
           token=applicant)
    r.call("GET", "/admin/users", "Without a token: refused")

    # --- administrator catalogue and verification (FR-05, FR-06) -------------------------------
    r.section("2. Catalogue entry and verification (FR-05, FR-06) — implemented",
              "Synthetic data (example.edu). A new requirement is Unverified (Missing without a "
              "value); only a Tier 1 source can make it Verified, and every change is logged.")
    _, uni = r.call("POST", "/admin/universities", "Add an institution", token=admin,
                    body={"name": "Example University", "country": "United Kingdom",
                          "website_url": "https://example.edu"})
    _, src = r.call("POST", "/admin/sources", "Add a Tier 1 source (official page)", token=admin,
                    body={"url": "https://example.edu/msc-data-science/admissions",
                          "title": "MSc Data Science: entry requirements", "tier": 1})
    _, prog = r.call("POST", "/admin/programmes", "Add a Master's programme", token=admin,
                     body={"university_id": uni["id"], "slug": "example-msc-data-science",
                           "name": "MSc Data Science", "level": "master", "field": "Data science",
                           "language": "English", "format": "on_campus",
                           "official_url": "https://example.edu/msc-data-science"})
    pid = prog["id"]
    reqs = [
        {"source_id": src["id"], "kind": "gpa_min", "label": "Minimum GPA", "operator": "gte",
         "value": 3.0, "unit": "GPA on the 4.0 scale", "pathway": "standard"},
        {"source_id": src["id"], "kind": "language_min", "label": "IELTS Academic",
         "operator": "gte", "value": 6.5, "test": "ielts", "section_min": 6.0,
         "pathway": "standard"},
        {"source_id": src["id"], "kind": "exam_required", "label": "GRE General Test",
         "operator": "eq", "value": "GRE", "pathway": "standard"},
        {"source_id": src["id"], "kind": "work_experience_min", "label": "Work experience",
         "operator": "gte", "pathway": "standard"},
    ]
    ids = []
    for i, body in enumerate(reqs):
        note = "Add a requirement" if i == 0 else "Add a requirement (response not shown again)"
        if i == 3:
            note = "Add a requirement without a value: it is Missing"
        _, out = r.call("POST", "/admin/programmes/%d/requirements" % pid, note, token=admin,
                        body=body)
        ids.append(out["id"])
    r.call("PATCH", "/admin/requirements/%d/status" % ids[0],
           "Verify before a snapshot of the source exists: refused", token=admin,
           body={"status": "verified"})
    add_snapshot(conn, src["id"])  # normally written by the daily freshness job
    conn.commit()
    for i in range(3):
        r.call("PATCH", "/admin/requirements/%d/status" % ids[i],
               "Verify from the Tier 1 source (valid for 180 days by default)" if i == 0
               else "Verify the next requirement", token=admin, body={"status": "verified"})
    r.call("PATCH", "/admin/requirements/%d/status" % ids[3],
           "Missing → Verified is not an allowed transition: refused", token=admin,
           body={"status": "verified"})
    r.call("GET", "/admin/requirements/%d/log" % ids[0], "Verification log of one requirement",
           token=admin)
    r.call("GET", "/admin/queue", "Administrator queue (records that cannot be used as facts)",
           token=admin)

    # --- public catalogue (FR-04, FR-05) --------------------------------------------------------
    r.section("3. Programme catalogue (FR-04, FR-05) — endpoints implemented; FR-04 Partial (direction tag T10, pilot data T7)",
              "Public endpoints. Every requirement carries its status, source and dates.")
    r.call("GET", "/programs?level=master&country=United%20Kingdom",
           "List programmes with filters")
    r.call("GET", "/programs/%d" % pid, "One programme with its requirements")

    # --- profile and eligibility (FR-03, FR-08) -------------------------------------------------
    r.section("4. Profile and eligibility (FR-03, FR-08, NFR-04) — endpoints implemented; FR-08 Partial (Section 4a)",
              "The application row is inserted in SQL because the endpoint that creates "
              "applications is planned (DIP-41). Evaluation day fixed to %s." % TODAY.isoformat())
    r.call("PUT", "/profile", "Save the applicant profile", token=applicant, body={
        "current_degree": "bachelor", "target_level": "master", "field": "Software engineering",
        "target_countries": ["United Kingdom"], "gpa": {"value": 4.5, "scale": 5},
        "language_tests": [{"test": "ielts", "score": 6.5,
                            "sections": {"listening": 7.0, "reading": 6.5, "writing": 5.5,
                                         "speaking": 6.5}}],
        "exams": [{"name": "GRE", "state": "planned"}], "intake": "Fall 2027"})
    user_id = conn.execute("SELECT id FROM users WHERE email = 'applicant@example.com'"
                           ).fetchone()["id"]
    app_id = conn.execute("INSERT INTO applications (user_id, programme_id) VALUES (%s, %s) "
                          "RETURNING id", (user_id, pid)).fetchone()["id"]
    conn.commit()
    r.call("GET", "/applications/%d/eligibility" % app_id,
           "Outcome, rule, applicant value, source and verification date per requirement",
           token=applicant)
    r.call("GET", "/applications/%d/eligibility" % app_id,
           "Another user's application is not visible", token=admin)

    # --- known limitation of tag pa2: changed-source flag (FR-08, T16) -------------------------
    r.section("4a. Known limitation at this commit: a changed source does not stop Met (FR-08, T16)",
              "The daily freshness job sets `source_changed_at` when the archived source page "
              "changes; here the flag is set in SQL, as the job would. The record keeps the status "
              "Verified. At this commit the matching engine does not read the flag, so the GPA "
              "requirement is still Met, and the administrator queue lists only records whose "
              "effective status is not Verified, so the flagged record is not in the queue. T16 "
              "(Week 5 of the plan) makes flagged records Unknown. See docs/requirements/srs.md, FR-08.")
    conn.execute("UPDATE requirements SET source_changed_at = now() WHERE id = %s", (ids[0],))
    conn.commit()
    status, payload = r.call("GET", "/applications/%d/eligibility" % app_id,
                             "Eligibility after the source of requirement %d changed" % ids[0],
                             token=applicant)
    r.sections[-1] = r.sections[-1][:7] + ({
        "requirement_id": ids[0],
        "outcome": next(x["outcome"] for x in payload["results"] if x["requirement_id"] == ids[0]),
        "verification": next(x["verification"] for x in payload["results"]
                             if x["requirement_id"] == ids[0]),
        "note": "only the flagged requirement is shown; the rest is unchanged"},)
    status, queue = r.call("GET", "/admin/queue", "Administrator queue after the flag",
                           token=admin, limit_items=0)
    r.sections[-1] = r.sections[-1][:7] + ({
        "counts": queue["counts"], "total": queue["total"],
        "flagged requirement listed": any(i["requirement_id"] == ids[0]
                                          for i in queue["items"])},)

    # --- planned endpoints ----------------------------------------------------------------------
    r.section("5. Planned endpoints (not implemented at this commit)",
              "Called to record their current state. The designed responses are in Section 6 of "
              "this file and in the PA2 report, Section 6.")
    r.call("GET", "/recommendations/directions",
           "FR-13 academic-direction recommendations (later stage, after the MVP)", token=applicant)
    r.call("POST", "/advisor/ask", "FR-10 grounded advisor (planned, T4)", token=applicant,
           body={"question": "What IELTS score does MSc Data Science require?"})
    return r.sections


PLANNED = """## 6. Designed responses of planned endpoints (design examples, not real output)

These payloads are **designs**, taken from the PA2 report (Section 6) and the W5 mockup
([fr13-directions.html](fr13-directions.html)). They are not produced by the code at this commit.

`GET /recommendations/directions` — FR-13, Should; planned for a later stage after the MVP, not in the plan of Weeks 2–10. Score = sum of the weights of
the matched criteria / sum of all weights of the direction; computed by rules, not by the LLM.

```json
{"profile_fields_used": ["education", "skills", "interests", "career_goals"],
 "profile": {"education": "BSc Software Engineering", "gpa": 3.4, "gpa_scale": 4.0},
 "directions": [{"rank": 1, "direction": "Data Science", "score": 0.78,
   "rationale": "Matches interests, skills and career goal; GPA criterion met",
   "matched": {"skills": ["Python", "SQL", "statistics"],
               "interests": ["data analysis", "machine learning"],
               "career_goals": ["data scientist"]},
   "programmes": [{"id": 12, "name": "MSc Data Science", "data_status": "verified",
     "source_url": "https://example.edu/msc-data-science", "verified_at": "2026-11-10"}]},
  {"rank": 2, "direction": "Computer Science", "score": 0.55}],
 "note": "Suggestion based on the profile; not verified admission data."}
```

`POST /advisor/ask` — FR-10, Must, planned in DIP-47–DIP-50 (Weeks 3–5). Answers only from Verified records,
cites each record, refuses otherwise ([ADR-0003](../decisions/ADR-0003-grounded-advisor.md)).
The response shape is fixed in T4; the report defines the behaviour (cited answer or refusal), not
a payload, so no example payload is given here.
"""


def render(sections, commit):
    lines = [
        "# API examples",
        "",
        "Generated by [generate_api_examples.py](generate_api_examples.py) at commit `%s` on a "
        "throw-away database schema with synthetic data. Each block is a real request to the "
        "FastAPI application and the response it returned; tokens are redacted. Lists may be "
        "shortened (marked). Regenerate after any API change." % commit,
        "",
        "Status labels: **implemented** = endpoint exists and is covered by the backend tests; "
        "**planned** = no endpoint at this commit (the call below returns 404).",
        "",
    ]
    for item in sections:
        if item[0] == "section":
            lines += ["## " + item[1], "", item[2], ""]
            continue
        _, method, path, note, auth, body, status, payload = item
        lines.append("**%s** — `%s %s`%s → **%d**" % (
            note, method, path, " (Bearer token)" if auth else "", status))
        lines.append("")
        if body is not None:
            shown = dict(body)
            if "password" in shown:
                shown["password"] = "<synthetic password>"
            lines += ["Request:", "```json", json.dumps(shown, ensure_ascii=False, indent=1),
                      "```"]
        if payload is not None and not note.endswith("(response not shown again)"):
            lines += ["Response:", "```json",
                      json.dumps(payload, ensure_ascii=False, indent=1, default=str), "```"]
        lines.append("")
    lines.append(PLANNED)
    return "\n".join(lines)


if __name__ == "__main__":
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("Set TEST_DATABASE_URL or DATABASE_URL to a PostgreSQL 16 database")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip() or "unknown"
    OUT.write_text(render(run(url), commit), encoding="utf-8")
    print("Wrote", OUT)
