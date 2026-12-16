# Export: python3 diagrams/activity.py (writes docs/img/activity.png and docs/img/activity.svg)
# Activity diagram with swimlanes (Figure 7 of the PA2 report): registration to roadmap.
import matplotlib; matplotlib.rcParams['svg.hashsalt'] = 'pathly'
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, Circle, FancyArrowPatch, Rectangle
plt.rcParams['font.family'] = 'DejaVu Sans'
fig, ax = plt.subplots(figsize=(11.2, 12.6)); ax.set_xlim(-0.1, 15.2); ax.set_ylim(-15.6, 0.9); ax.axis('off')
LANES = [('AI system', 0, 4.2), ('Applicant', 4.2, 8.8), ('Pathly backend', 8.8, 14.4)]
for name, x0, x1 in LANES:
    ax.add_patch(Rectangle((x0, -15.5), x1 - x0, 16.3, fill=False, ec='#555', lw=1.2))
    ax.add_patch(Rectangle((x0, 0.25), x1 - x0, 0.55, fc='#e6e6e6', ec='#555', lw=1.2))
    ax.text((x0 + x1) / 2, 0.52, name, ha='center', va='center', fontsize=12, weight='bold')
BW, BH = 3.6, 0.8
def box(x, y, t, w=BW, fc='white', fs=10.4, style='round,pad=0.02,rounding_size=0.18'):
    ax.add_patch(FancyBboxPatch((x - w/2, y - BH/2), w, BH, boxstyle=style, fc=fc, ec='#222', lw=1.3, zorder=3))
    ax.text(x, y, t, ha='center', va='center', fontsize=fs, zorder=4)
def diamond(x, y, t, w=1.9, h=0.95):
    ax.add_patch(Polygon([(x, y + h/2), (x + w/2, y), (x, y - h/2), (x - w/2, y)], closed=True, fc='#fff8e1', ec='#222', lw=1.3, zorder=3))
    ax.text(x, y, t, ha='center', va='center', fontsize=9.6, zorder=4)
def path(pts, lab=None, lx=None, ly=None, ha='center', fs=9.8):
    for a, b in zip(pts[:-2], pts[1:-1]):
        ax.plot([a[0], b[0]], [a[1], b[1]], color='#333', lw=1.25, zorder=2)
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle='-|>', mutation_scale=14, lw=1.25, color='#333', zorder=2, shrinkA=0, shrinkB=0))
    if lab: ax.text(lx, ly, lab, ha=ha, va='center', fontsize=fs, zorder=5, bbox=dict(fc='white', ec='none', pad=0.8))
AI, AP, BE = 2.1, 6.5, 11.6
h = BH / 2
# start
ax.add_patch(Circle((AP, -0.35), 0.18, color='black', zorder=3))
box(AP, -1.3, 'Register and sign in')
box(AP, -2.4, 'Describe goal and\nbackground in the chat')
box(AI, -3.5, 'Extract structured\nprofile fields', w=3.2)
diamond(AI, -4.75, 'Required fields\ncomplete?', w=2.6, h=1.05)
box(AP, -4.75, 'Answer the follow-up\nquestion asked by the AI')
box(AP, -6.1, 'Confirm or edit the profile')
box(AP, -7.2, 'Select programme\nand intake')
box(BE, -5.85, 'Data changed: record re-verified,\nStale or flagged (verification\nservice, daily freshness job)', w=4.2, fc='#eef3fb', fs=9.6, style='round4,pad=0.02')
box(BE, -7.2, 'Load requirements, deadlines,\nstatuses and sources', w=3.9)
diamond(BE, -8.45, 'Verified, Tier 1,\nfresh, not flagged?', w=3.0, h=1.15)
box(10.15, -9.95, 'Unknown: a gap with\nsource and date;\nnever Met or Not met', w=2.65, fc='#f3f3f3', fs=9.0)
box(13.05, -9.95, 'Compare with profile:\nMet, Not met, Pending\n(no value: Unknown)', w=2.65, fs=9.0)
box(BE, -11.3, 'Eligibility summary and gaps', w=3.9)
box(BE, -12.4, 'Roadmap from verified\ndeadlines and dependencies', w=3.9)
box(AP, -12.4, 'Review roadmap and\ncomplete tasks')
diamond(AP, -13.6, 'Profile\nchanged?', w=2.0, h=1.0)
box(AP, -14.65, 'Apply on the official\nwebsite (outside Pathly)')
ax.add_patch(Circle((AP, -15.25), 0.17, fc='white', ec='black', lw=1.6, zorder=3)); ax.add_patch(Circle((AP, -15.25), 0.1, color='black', zorder=4))
# flows
path([(AP, -0.53), (AP, -1.3 + h)])
path([(AP, -1.3 - h), (AP, -2.4 + h)])
path([(AP - BW/2, -2.4), (AI, -2.4), (AI, -3.5 + h)])
path([(AI, -3.5 - h), (AI, -4.75 + 0.525)])
path([(AI + 1.3, -4.75), (AP - BW/2, -4.75)], 'no', 3.75, -4.5)
path([(AP, -4.75 + h), (AP, -3.5), (AI + 1.6, -3.5)], 're-extract fields\nfrom the answer', 5.45, -3.18)
path([(AI, -4.75 - 0.525), (AI, -6.1), (AP - BW/2, -6.1)], 'yes', 2.4, -5.6)
path([(AP, -6.1 - h), (AP, -7.2 + h)])
path([(AP + BW/2, -7.2), (BE - 1.95, -7.2)])
path([(BE, -5.85 - 0.47), (BE, -7.2 + h)], 'reload requirements', 11.45, -6.6, ha='right')
path([(BE, -7.2 - h), (BE, -8.45 + 0.575)])
path([(BE - 1.5, -8.45), (10.15, -8.45), (10.15, -9.95 + 0.45)], 'no', 9.8, -9.0)
path([(BE + 1.5, -8.45), (13.05, -8.45), (13.05, -9.95 + 0.45)], 'yes', 13.45, -9.0)
path([(10.15, -9.95 - 0.45), (10.15, -11.3 + h)])
path([(13.05, -9.95 - 0.45), (13.05, -11.3 + h)])
path([(BE, -11.3 - h), (BE, -12.4 + h)])
path([(BE - 1.95, -12.4), (AP + BW/2, -12.4)])
path([(AP, -12.4 - h), (AP, -13.6 + 0.5)])
path([(AP + 1.0, -13.6), (14.8, -13.6), (14.8, -9.95), (13.05 + 1.35, -9.95)], 'yes: recompute eligibility with\nthe stored requirements', 11.3, -13.95)
path([(AP, -13.6 - 0.5), (AP, -14.65 + h)], 'no', 6.0, -14.2)
path([(AP, -14.65 - h), (AP, -15.07)])
import os
_out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'img', 'activity')
plt.savefig(_out + '.png', dpi=200, bbox_inches='tight')
plt.savefig(_out + '.svg', bbox_inches='tight', metadata={'Date': None})

