# Export: python3 diagrams/gantt.py (writes docs/img/gantt.png and docs/img/gantt.svg)
"""10-week plan of the team (Week 1 completed, Weeks 2-10 planned). Edit TASKS and run: python3 diagrams/gantt.py"""
import matplotlib; matplotlib.rcParams['svg.hashsalt'] = 'pathly'
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# (label, first week, last week, done). Week 1 = all work up to tag pa2; plan of Weeks 2-10 from
# docs/project-management/sprint-plan.md (YouTrack cards; DM = Dinara Medeubek, AJ = Arthur Jaxygaliyev).
TASKS = [
    ("Research, SRS, design, PoC\n(PA1, PA2, tag pa2)", 1, 1, True),
    ("DM: roadmap API, pilot data, retrieval\n(DIP-41, 51, 53, 54, 47)", 2, 3, False),
    ("AJ: LLM client, extraction, CI, deletion\n(DIP-44, 45, 46, 69, 52)", 2, 3, False),
    ("DM: advisor citations and refusal,\nT16, labels B (DIP-48, 49, 89)", 4, 5, False),
    ("AJ: dataset check, API client, advisor\nendpoint, pages (DIP-55, 57, 58, 50, 59)", 4, 5, False),
    ("DM: catalogue, eligibility, roadmap\npages; README (DIP-60, 61, 62, 81)", 5, 6, False),
    ("AJ: advisor chat, admin panel\n(DIP-63, 64)", 6, 6, False),
    ("Testing: integration, security (DM);\nE2E, usability (AJ) (DIP-70, 72, 71, 75)", 7, 7, False),
    ("Evaluation B, C, D, E\n(DIP-89-93)", 8, 8, False),
    ("Deploy, analysis, thesis, fixes\n(DIP-77, 94, 97, 76)", 9, 9, False),
    ("Release, test report, demos\n(DIP-80, 85, 79, 88, 20, 21)", 10, 10, False),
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
_out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'img', 'gantt')
fig.savefig(_out + '.png', dpi=250)
fig.savefig(_out + '.svg', metadata={'Date': None})

