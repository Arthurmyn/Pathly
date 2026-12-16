#!/usr/bin/env sh
# Regenerate every diagram export in docs/img/ from the editable sources in diagrams/.
# Run from the repository root:  sh diagrams/export.sh
# Needs: Python 3 with matplotlib, Graphviz (dot) and the Mermaid CLI (npm install -g @mermaid-js/mermaid-cli).
set -e
cd "$(dirname "$0")/.."
OUT=docs/img

# Python (matplotlib) sources: each script writes its own PNG and SVG into docs/img/
for f in use-cases deployment record-status activity gantt gantt-dm; do
  python3 "diagrams/$f.py"
done

# Graphviz sources
dot -Tpng -Gdpi=250 diagrams/components.dot -o "$OUT/components.png"
dot -Tsvg diagrams/components.dot -o "$OUT/components.svg"
dot -Tpng -Gdpi=200 diagrams/erd-key.dot -o "$OUT/erd-key.png"
dot -Tsvg diagrams/erd-key.dot -o "$OUT/erd-key.svg"

# Mermaid sources (record-status.mmd is exported under its own name; Figure 6 uses record-status.py)
for f in system-context erd sequence; do
  mmdc -i "diagrams/$f.mmd" -o "$OUT/$f.svg" -b white
  mmdc -i "diagrams/$f.mmd" -o "$OUT/$f.png" -b white -s 3
done
mmdc -i diagrams/record-status.mmd -o "$OUT/record-status-mermaid.svg" -b white
echo "Exports written to $OUT"
