"""Check the Markdown documentation of the repository.

1. Relative links: the target file or folder exists; a #anchor exists in the target Markdown file.
2. Tables: every table has a header row and a separator row, and every row has as many cells as
   the header.
3. Paths in backticks that point into the repository (src/, docs/, tests/, diagrams/, evaluation/)
   exist. Paths of artefacts that are planned and named as such in the text are listed in PLANNED.

Run from the repository root: python3 docs/check_docs.py   (exit code 1 on any problem)
"""

import glob
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = ("node_modules", ".git/", "archive-pa1")
# Created by later tasks; the documents say so where they name them.
PLANNED = {"evaluation/results", "evaluation/results/", "evaluation/at13_labels.csv",
           "docs/ru/"}  # docs/ru/: "Russian translations, if any"
problems = []


def slug(heading):
    text = re.sub(r"[`*_]", "", heading.strip().lower())
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(path):
    return {slug(h) for h in re.findall(r"^#+ (.*)$", path.read_text(encoding="utf-8"), re.M)}


def cells(row):
    return len(re.split(r"(?<!\\)\|", row.strip())) - 2


files = [Path(f) for f in glob.glob(str(ROOT / "**" / "*.md"), recursive=True)
         if not any(s in f for s in SKIP)]
links = tables = paths = 0
for path in files:
    rel = path.relative_to(ROOT)
    text = path.read_text(encoding="utf-8")
    prose = re.sub(r"```.*?```", "", text, flags=re.S)

    for link in re.findall(r"\]\(([^)\s]+)\)", prose):
        if link.startswith(("http://", "https://", "mailto:")):
            continue
        links += 1
        target, _, anchor = link.partition("#")
        dest = (path.parent / urllib.parse.unquote(target)).resolve() if target else path
        if not dest.exists():
            problems.append("%s: broken link %s" % (rel, link))
        elif anchor and dest.suffix == ".md" and anchor not in anchors(dest):
            problems.append("%s: missing anchor %s" % (rel, link))

    lines = prose.split("\n")
    i = 0
    while i < len(lines):
        if lines[i].startswith("|"):
            start = i
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            tables += 1
            if len(block) < 2 or not re.match(r"^\|(\s*:?-+:?\s*\|)+\s*$", block[1]):
                problems.append("%s:%d: table without header separator" % (rel, start + 1))
                continue
            width = cells(block[0])
            for k, row in enumerate(block):
                if cells(row) != width:
                    problems.append("%s:%d: %d cells, header has %d"
                                    % (rel, start + k + 1, cells(row), width))
            continue
        i += 1

    for ref in re.findall(r"`((?:src|docs|tests|diagrams|evaluation)/[^`\s]*)`", text):
        if ref in PLANNED or "<" in ref:
            continue
        paths += 1
        if "*" in ref or "…" in ref:
            if not glob.glob(str(ROOT / ref.replace("…", "*"))):
                problems.append("%s: no file matches `%s`" % (rel, ref))
        elif not (ROOT / ref).exists():
            problems.append("%s: missing path `%s`" % (rel, ref))

print("Markdown files: %d; relative links: %d; tables: %d; repository paths: %d"
      % (len(files), links, tables, paths))
if problems:
    print("\n".join("PROBLEM: " + p for p in problems))
    sys.exit(1)
print("Documentation check passed.")
