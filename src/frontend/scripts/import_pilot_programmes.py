"""Build the website catalogue from the pilot programme sheet (DIP-53).

Usage:  python3 scripts/import_pilot_programmes.py ../../docs/data/pilot-programmes.csv

Reads the team's collection sheet and the programme template and writes
  lib/data/pilot-programmes.json   the 20 rows as collected (cells copied, nothing interpreted)
  lib/data/catalogue.json          universities, programmes and one requirement record per item the
                                   template expects for the level

The sheet cells are free text from mixed sources (some aggregators, some conflicting) and the
status of every row is "Partially verified", so no value is turned into a number and no record is
marked Verified here. Every requirement and deadline is stored as Missing, with the collected text
kept in pilot-programmes.json, until the team confirms a value from a Tier 1 source in the admin
queue. Where a cell says Conflict, the requirement is stored as Conflict with that text as the note.
"""
import csv
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "lib" / "data"
LEVELS = {"bachelor": "bachelor", "master": "master", "phd": "phd"}
# Which sheet column describes which template item.
COLUMN = {
    ("language_min", "ielts"): "IELTS",
    ("language_min", "toefl"): "TOEFL",
    ("gpa_min", None): "GPA",
    ("exam_required", None): "GRE / entrance exam",
}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def level_of(degree: str) -> str:
    d = degree.lower()
    return "phd" if ("phd" in d or "doctor" in d) else "master" if "master" in d else "bachelor"


def load_official():
    """Records entered from official pages (official-records.json) and the snapshot manifest."""
    records = json.loads((DATA / "official-records.json").read_text())
    root = Path(__file__).resolve().parents[3]
    manifest = json.loads((root / "docs/snapshots/manifest.json").read_text())
    return records, manifest


def source_of(pid, page, records, manifest, title, name="main"):
    m = manifest[f"{pid}/{name}"]
    return {"url": page["url"], "title": title, "tier": 1, "retrievedAt": records["retrievedAt"], "snapshot": m["file"]}


def main(path: str) -> None:
    records, manifest = load_official()
    template = json.loads((DATA / "programme-template.json").read_text())
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    # University website and programme page per row, from the links sheet next to the main one.
    links = {r["ID"]: r for r in csv.DictReader(open(Path(path).with_name("pilot-links.csv"), encoding="utf-8"))}
    # One university record per row; Oxford admits undergraduates and graduates through separate
    # offices, so its two rows are two records and the institution list shows 20 entries.
    for r in rows:
        if r["University"] == "University of Oxford":
            r["University"] = f"University of Oxford ({'undergraduate' if level_of(r['Degree']) == 'bachelor' else 'graduate'})"
    universities, programs, requirements = {}, [], []
    for r in rows:
        uid = slug(r["University"])
        universities.setdefault(
            uid,
            {"id": uid, "name": r["University"], "country": r["Country"], "city": "", "websiteUrl": links[r["ID"]]["University website"], "listNo": int(re.search(r"\d+", r["Bolashak list no."]).group())},
        )
        level = level_of(r["Degree"])
        pslug = f"{r['ID'].lower()}-{uid}-{slug(r['Programme'])[:40].strip('-')}"
        programs.append(
            {
                "slug": pslug,
                "name": r["Programme"],
                "universityId": uid,
                "level": level,
                "field": r["Field"],
                "language": r["Language"],
                "format": "On campus",
                "officialUrl": links[r["ID"]]["Programme page"] or r["Official source"],
                "summary": f"{r['Duration']}. Credits: {r['Credits']}.",
                "deadline": {"label": template["deadline"]["label"], "date": None, "source": None, "status": "conflict" if r["Application deadline"].startswith("Conflict") else "missing", "verifiedAt": None, "validUntil": None, **({"conflictNote": r["Application deadline"]} if r["Application deadline"].startswith("Conflict") else {})},
            }
        )
        pid = r["ID"]
        off = records["programmes"][pid]
        src = source_of(pid, off["pages"]["main"], records, manifest, f"{r['University']} official programme page")
        archived = src["snapshot"] is not None

        def src_of(name):
            if name == "main":
                return src
            pg = off["pages"][name]
            return source_of(pid, pg, records, manifest, f"{r['University']}: {pg['title']}", name)

        d = programs[-1]["deadline"]
        d["source"] = src
        if off["deadline"]:
            o = off["deadline"]
            d.update(date=o["date"], status=o["status"], note=o["text"], quote=o["quote"], verifiedAt=o.get("verifiedAt"), validUntil=o.get("validUntil"))
            if o.get("review"):
                d["reviewedBy"] = o["review"]["reviewer"]
            d.pop("conflictNote", None)
        else:
            d["note"] = "Not stated on the checked official page." if archived else "The official page could not be archived (blocked by the site); to be entered in a browser."
        facts = {f["key"]: f for f in off["facts"]}
        programs[-1]["facts"] = [{**{k: f[k] for k in ("key", "label", "text", "quote", "status")}, "verifiedAt": f.get("verifiedAt"), "validUntil": f.get("validUntil"), **({"reviewedBy": f["review"]["reviewer"]} if f.get("review") else {}), "source": src_of(f.get("page", "main"))} for f in off["facts"]]
        policy = {"gpa_min": "gpa_policy", "exam_required": "exam_policy", "language_min": "language_policy", "documents_ready": "documents"}
        for n, item in enumerate(template["levels"][level], 1):
            cell = r.get(COLUMN.get((item["kind"], item.get("test")), ""), "")
            conflict = cell.startswith("Conflict")
            rec = {
                "id": f"{pslug}-{n}",
                "programSlug": pslug,
                "kind": item["kind"],
                "label": item["label"],
                "value": None,
                "pathway": item["pathway"],
                "source": None,
                "status": "conflict" if conflict else "missing",
                "verifiedAt": None,
                "validUntil": None,
            }
            for k in ("test", "unit"):
                if k in item:
                    rec[k] = item[k]
            if conflict:
                rec["conflictNote"] = cell
            rec["source"] = src
            o = off["requirements"].get(item["kind"] + (":" + item["test"] if "test" in item else ""))
            if o:
                rec.update(value=o["value"], status=o["status"], note=o["text"], quote=o["quote"], verifiedAt=o.get("verifiedAt"), validUntil=o.get("validUntil"))
                rec["source"] = src_of(o.get("page", "main"))
                if o.get("sectionMin") is not None:
                    rec["sectionMin"] = o["sectionMin"]
                if o.get("unit"):
                    rec["unit"] = o["unit"]
                if o.get("review"):
                    rec["reviewedBy"] = o["review"]["reviewer"]
                rec.pop("conflictNote", None)
            else:
                fact = facts.get(policy.get(item["kind"], ""))
                rec["note"] = fact["text"] if fact else ("Not stated on the checked official page." if archived else "The official page could not be archived (blocked by the site); to be entered in a browser.")
            requirements.append(rec)
    keep = {"id", "name", "country", "city", "websiteUrl"}
    unis = [{k: v for k, v in u.items() if k in keep} for u in universities.values()]
    (DATA / "catalogue.json").write_text(json.dumps({"universities": unis, "programs": programs, "requirements": requirements}, indent=1, ensure_ascii=False) + "\n")
    pilot = [{"id": r["ID"], "universityId": slug(r["University"]), "listNo": universities[slug(r["University"])]["listNo"], "cells": r} for r in rows]
    (DATA / "pilot-programmes.json").write_text(json.dumps(pilot, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(universities)} universities, {len(programs)} programmes, {len(requirements)} requirements")


if __name__ == "__main__":
    main(sys.argv[1])
