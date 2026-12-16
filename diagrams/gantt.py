# Export: python3 diagrams/gantt.py (writes docs/img/gantt.png and docs/img/gantt.svg)
"""10-week plan of the student's part (PA2). Edit the TASKS list and run: python gantt.py"""
import matplotlib; matplotlib.rcParams['svg.hashsalt'] = 'pathly'
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# (label, first week, last week, done)
TASKS = [
    ("Proposal, interviews, survey,\nliterature (PA1)", 1, 2, True),
    ("SRS, ADRs, auth, admin APIs,\nmatching PoC (PA2)", 3, 4, True),
    ("T7 pilot data; T12 consent\nand deletion; T13 CI", 5, 5, False),
    ("T3 retrieval; T16 flag -> Unknown;\nT18 W5 screen; T8 direction B", 6, 6, False),
    ("T4 advisor with refusal;\nT5 question set; T19 direction A", 7, 7, False),
    ("T10 direction recommender;\nT9 AT-13; T17 reminders", 8, 8, False),
    ("T11 advisor and directions UI;\nT6 direction D", 9, 9, False),
    ("T14 user study (direction E);\nT15 report and demo", 10, 10, False),
]
MILESTONES = [(2, "PA1"), (4, "PA2"), (6, "M1"), (8, "M2"), (10, "M3")]

fig, ax = plt.subplots(figsize=(7.0, 4.4))
for i, (label, a, b, done) in enumerate(TASKS):
    ax.barh(i, b - a + 1, left=a - 0.5, color="#7f7f7f" if done else "#c9c9c9",
            edgecolor="black", linewidth=0.6)
ax.set_yticks(range(len(TASKS)))
ax.set_yticklabels([t[0] for t in TASKS], fontsize=8, family="serif")
ax.invert_yaxis()
ax.set_xticks(range(1, 11))
ax.set_xticklabels(["W%d" % w for w in range(1, 11)], family="serif", fontsize=8)
ax.set_xlim(0.5, 10.5)
for w, name in MILESTONES:
    ax.axvline(w + 0.5, color="black", linestyle="--", linewidth=0.8)
    ax.text(w + 0.5, -0.72, name, ha="center", va="bottom", fontsize=8, family="serif")
ax.grid(axis="x", color="#e0e0e0", linewidth=0.5)
ax.set_axisbelow(True)
ax.set_title("Dark = completed, light = planned; dashed lines = milestones", family="serif", fontsize=9, pad=14)
fig.tight_layout()
import os
_out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'img', 'gantt')
fig.savefig(_out + '.png', dpi=250)
fig.savefig(_out + '.svg', metadata={'Date': None})

