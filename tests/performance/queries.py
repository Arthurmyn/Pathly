"""Response time and database work of the API on the pilot data (DIP-73, NFR-06).

    PERF_DATABASE_URL=postgresql://... python tests/performance/queries.py [--copies N] [--out FILE]

Calls every endpoint the pages and the advisor use 20 times, inside this process (no network), and
reports for each the 50th and 95th percentile, the number of SQL statements, the time spent in them
and the slowest statement. `--copies N` adds N more copies of the pilot catalogue, to see which
queries grow with the data.

PERF_COMMIT names the measured version in the result file.

The data goes into a schema of its own (`pathly_perf`), dropped and built again at every start; only
a database on this computer is accepted. The language model is replaced by a reply that takes no
time, so the advisor's figure is Pathly's own share of an answer.
"""

import argparse
import copy
import json
import os
import re
import secrets
import statistics
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "pathly_perf"
RUNS = 20
DAY = date(2027, 1, 1)  # fixed, so that records do not expire between two measurements
PROGRAMMES = (
    "p06-new-york-university-courant-ms-computer-science",
    "p12-johns-hopkins-university-mse-computer-science",
    "p18-imperial-college-london-phd-computing-computing-research",
)
PROFILE = {
    "current_degree": "bachelor",
    "target_level": "master",
    "field": "Computer Science",
    "target_countries": ["United States"],
    "gpa": {"value": 3.4, "scale": 4},
    "language_tests": [{"test": "ielts", "score": 6.5, "planned": False, "sections": None}],
    "documents_ready": False,
    "intake": "Fall 2027",
}
# (question, programme or None to let the advisor find it): 20 as in the evaluation plan.
QUESTIONS = [
    (q, p)
    for p in (*PROGRAMMES, None)
    for q in (
        "What IELTS score do I need?",
        "What TOEFL score do I need for the MS Computer Science?",
        "When is the application deadline?",
        "Which degree is required?",
        "What GPA is required?",
    )
]

sys.path.insert(0, str(ROOT / "tests" / "backend"))

# --- what the database does -----------------------------------------------------------------------

statements = []  # (seconds, text) of the request being measured


def _watch(name):
    original = getattr(psycopg.Cursor, name)

    def run(self, query, *args, **kwargs):
        start = time.perf_counter()
        try:
            return original(self, query, *args, **kwargs)
        finally:
            statements.append((time.perf_counter() - start, " ".join(str(query).split())))

    setattr(psycopg.Cursor, name, run)


# --- data -----------------------------------------------------------------------------------------


def copies_of(catalogue, n):
    """The catalogue with `n` more copies of every university, programme and requirement."""
    out = copy.deepcopy(catalogue)
    for i in range(1, n + 1):
        for u in catalogue["universities"]:
            out["universities"].append(
                dict(u, id="%s-%d" % (u["id"], i), name="%s %d" % (u["name"], i))
            )
        for p in catalogue["programs"]:
            out["programs"].append(
                dict(
                    p,
                    slug="%s-%d" % (p["slug"], i),
                    name="%s %d" % (p["name"], i),
                    universityId="%s-%d" % (p["universityId"], i),
                )
            )
        for r in catalogue["requirements"]:
            out["requirements"].append(dict(r, programSlug="%s-%d" % (r["programSlug"], i)))
    return out


def prepare(url, copies):
    from app.jobs import seed
    from app.services import knowledge
    from helpers import migrate_up

    catalogue = json.loads((seed.DEFAULT_DATA / "catalogue.json").read_text(encoding="utf-8"))
    with psycopg.connect(url, row_factory=dict_row) as conn:
        conn.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCHEMA)
        conn.execute("CREATE SCHEMA %s" % SCHEMA)
        migrate_up(conn)
        seed.load(conn, copies_of(catalogue, copies), seed.DEFAULT_SNAPSHOTS)
        knowledge.sync(conn, DAY)
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("ANALYZE")
        return conn.execute("SELECT count(*) FROM programmes").fetchone()[0]


# --- measuring ------------------------------------------------------------------------------------


def percentile(values, share):
    """The nearest-rank percentile: the value that `share` of the runs do not exceed."""
    ordered = sorted(values)
    return ordered[max(0, -(-len(ordered) * share // 100) - 1)]


def measure(calls):
    """`calls` is a list of functions that send one request each and return the response."""
    times, counts, in_sql = [], [], []
    slowest = defaultdict(float)
    codes = set()
    for call in calls:
        statements.clear()
        start = time.perf_counter()
        response = call()
        times.append((time.perf_counter() - start) * 1000)
        codes.add(response.status_code)
        counts.append(len(statements))
        in_sql.append(sum(s for s, _ in statements) * 1000)
        for seconds, text in statements:
            slowest[text] = max(slowest[text], seconds * 1000)
    text, worst = max(slowest.items(), key=lambda item: item[1], default=("", 0.0))
    return {
        "status": sorted(codes),
        "p50_ms": round(statistics.median(times), 1),
        "p95_ms": round(percentile(times, 95), 1),
        "statements_max": max(counts),
        "sql_p95_ms": round(percentile(in_sql, 95), 1),
        "slowest_statement_ms": round(worst, 1),
        "slowest_statement": text[:160],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--copies", type=int, default=0)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    url = os.environ.get("PERF_DATABASE_URL")
    if not url or conninfo_to_dict(url).get("host") not in ("localhost", "127.0.0.1", "::1"):
        raise SystemExit("Set PERF_DATABASE_URL to a PostgreSQL database on localhost")
    url = make_conninfo(url, options="-c search_path=%s" % SCHEMA)
    os.environ.update(
        DATABASE_URL=url,
        JWT_SECRET=secrets.token_urlsafe(48),
        RATE_LIMIT_AUTH_PER_MINUTE="0",
        RATE_LIMIT_ADVISOR_PER_MINUTE="0",
        LOG_LEVEL="WARNING",
    )
    programmes = prepare(url, args.copies)

    from app.dependencies import get_today
    from app.llm import LLMClient
    from app.llm.client import MemoryRecorder, ModelConfig
    from app.llm.fake import FakeProvider
    from app.main import app
    from app.routers import advisor
    from fastapi.testclient import TestClient

    def quote_first(request):
        match = re.search(r"\[C(\d+)\] (.+)", request.messages[0].content)
        parts = re.split(r"(?<=[.!?])\s+", match.group(2).strip())
        return " ".join("%s [C%s]." % (s.rstrip("."), match.group(1)) for s in parts)

    app.dependency_overrides[get_today] = lambda: DAY
    app.dependency_overrides[advisor.llm_client] = lambda: LLMClient(
        FakeProvider([quote_first] * 2, default=None),
        ModelConfig("none", "none", 4000),
        MemoryRecorder(),
    )
    for name in ("execute", "executemany"):
        _watch(name)

    results = {}
    with TestClient(app) as client:

        def account(email):
            body = {"email": email, "password": "perf-password-ok"}
            token = client.post("/auth/register", json=body).json()["access_token"]
            return {"Authorization": "Bearer " + token}

        me, admin = account("perf@example.com"), account("perf-admin@example.com")
        with psycopg.connect(url, autocommit=True) as conn:
            conn.execute("UPDATE users SET role = 'administrator' WHERE email LIKE 'perf-admin%'")
            ids = dict(conn.execute("SELECT slug, id FROM programmes").fetchall())
        client.put("/profile", json=PROFILE, headers=me).raise_for_status()

        def created(slug):
            sent = client.post("/applications", json={"programme_id": ids[slug]}, headers=me)
            return sent.raise_for_status().json()["id"]

        applications = [created(slug) for slug in PROGRAMMES]
        first = applications[0]
        for a in applications:
            client.get("/applications/%d/roadmap" % a, headers=me).raise_for_status()

        def get(path, headers=None):
            return lambda: client.get(path, headers=headers)

        def save(i):  # a different GPA each time, so every roadmap is computed again
            body = dict(PROFILE, gpa={"value": 3.0 + i / 100, "scale": 4})
            return lambda: client.put("/profile", json=body, headers=me)

        def ask(question, slug):
            body = {"question": question, "programme_id": ids[slug] if slug else None}
            return lambda: client.post("/advisor/ask", json=body, headers=me)

        login = {"email": "perf@example.com", "password": "perf-password-ok"}
        calls = {
            "GET /programs?limit=200": [get("/programs?limit=200")] * RUNS,
            "GET /programs/{id}": [get("/programs/%d" % ids[PROGRAMMES[0]])] * RUNS,
            "POST /auth/login": [lambda: client.post("/auth/login", json=login)] * RUNS,
            "GET /profile": [get("/profile", me)] * RUNS,
            "PUT /profile (3 applications)": [save(i) for i in range(RUNS)],
            "GET /applications": [get("/applications", me)] * RUNS,
            "GET /applications/{id}/eligibility": [
                get("/applications/%d/eligibility" % first, me)
            ] * RUNS,
            "GET /applications/{id}/checklist": [
                get("/applications/%d/checklist" % first, me)
            ] * RUNS,
            "GET /applications/{id}/roadmap": [get("/applications/%d/roadmap" % first, me)] * RUNS,
            "GET /onboarding/draft": [get("/onboarding/draft", me)] * RUNS,
            "POST /advisor/ask (20 questions, no model)": [ask(*q) for q in QUESTIONS],
            "GET /admin/queue": [get("/admin/queue", admin)] * RUNS,
            "GET /admin/programmes": [get("/admin/programmes", admin)] * RUNS,
            "GET /admin/users": [get("/admin/users", admin)] * RUNS,
        }
        client.get("/programs").raise_for_status()  # warm up: open the pool, load the code
        for name, requests in calls.items():
            results[name] = measure(requests)

    print("%d programmes, %d runs per endpoint, day %s\n" % (programmes, RUNS, DAY))
    print("| Endpoint | p50, ms | p95, ms | SQL statements | SQL p95, ms | Status |")
    print("|---|---|---|---|---|---|")
    for name, r in results.items():
        print(
            "| `%s` | %s | %s | %d | %s | %s |"
            % (name, r["p50_ms"], r["p95_ms"], r["statements_max"], r["sql_p95_ms"],
               ", ".join(map(str, r["status"])))
        )  # fmt: skip
    if args.out:
        report = {
            "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "commit": os.environ.get("PERF_COMMIT"),
            "model": "none (instant scripted reply)",
            "day": str(DAY),
            "programmes": programmes,
            "runs": RUNS,
            "results": results,
        }
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
