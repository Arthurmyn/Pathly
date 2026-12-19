# Export: python3 diagrams/gantt-dm.py (writes docs/img/gantt-dm.png and docs/img/gantt-dm.svg)
"""10-week plan of D. Medeubek (Week 1 completed, Weeks 2-10 planned)."""
import matplotlib; matplotlib.rcParams['svg.hashsalt'] = 'pathly'
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Personal view of D. Medeubek (PA2 report, Figure 14): her YouTrack cards of Weeks 2-10 from
# docs/project-management/sprint-plan.md. The team view is diagrams/gantt.py.
TASKS = [
    ("Research, SRS, design, PoC\n(PA1, PA2, tag pa2)", 1, 1, True),
    ("DIP-41 roadmap API; DIP-53 pilot\nselection; DIP-51 error handling", 2, 2, False),
    ("DIP-54 pilot requirements;\nDIP-47 verified-only retrieval", 3, 3, False),
    ("DIP-48 cited answers;\nDIP-49 validation and refusal", 4, 4, False),
    ("T16 flagged -> Unknown; DIP-56 seed;\nDIP-61 eligibility view; DIP-89 labels B", 5, 5, False),
    ("DIP-60 catalogue, DIP-62 roadmap\npages; DIP-81 README", 6, 6, False),
    ("DIP-70 integration tests;\nDIP-72 security review", 7, 7, False),
    ("DIP-91 direction C; DIP-93 direction E;\nDIP-95 references", 8, 8, False),
    ("DIP-76 defect fixes;\nDIP-97 thesis update", 9, 9, False),
    ("DIP-85 test report; DIP-79 clean clone;\nDIP-87 log; DIP-21 demonstration", 10, 10, False),
]
MILESTONES = [(1, "PA2"), (3, "M1"), (5, "M2"), (7, "M3"), (10, "M4")]

fig, ax = plt.subplots(figsize=(7.4, 5.2))
for i, (label, a, b, done) in enumerate(TASKS):
    ax.barh(i, b - a + 1, left=a - 0.5, color="#7f7f7f" if done else "#c9c9c9",
            edgecolor="black", linewidth=0.6)
ax.set_yticks(range(len(TASKS)))
ax.set_yticklabels([t[0] for t in TASKS], fontsize=7, family="serif")
ax.invert_yaxis()
ax.set_xticks(range(1, 11))
ax.set_xticklabels(["W%d" % w for w in range(1, 11)], family="serif", fontsize=8)
ax.set_xlim(0.5, 10.5)
ax.set_ylim(len(TASKS) - 0.5, -1.3)
for w, name in MILESTONES:
    ax.axvline(w + 0.5, color="black", linestyle="--", linewidth=0.8)
    ax.text(w + 0.5, -0.75, name, ha="center", va="bottom", fontsize=8, family="serif", bbox=dict(fc="white", ec="none", pad=0.5))
ax.grid(axis="x", color="#e0e0e0", linewidth=0.5)
ax.set_axisbelow(True)
ax.set_title("Dark = completed, light = planned; dashed lines = milestones", family="serif", fontsize=9, pad=14)
fig.tight_layout()
import os
_out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'img', 'gantt-dm')
fig.savefig(_out + '.png', dpi=250)
fig.savefig(_out + '.svg', metadata={'Date': None})

