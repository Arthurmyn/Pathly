# Export: python3 diagrams/deployment.py (writes docs/img/deployment.png and docs/img/deployment.svg)
# Deployment view (Figure 4 of the PA2 report). Export: python3 deployment.py
import matplotlib; matplotlib.rcParams['svg.hashsalt'] = 'pathly'
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Ellipse, Rectangle
plt.rcParams['font.family'] = 'DejaVu Sans'
fig, ax = plt.subplots(figsize=(10.4, 4.6)); ax.set_xlim(0, 19.6); ax.set_ylim(-0.4, 7.4); ax.axis('off')
def box(x, y, t, w=2.6, h=0.95, fc='white'):
    ax.add_patch(FancyBboxPatch((x - w/2, y - h/2), w, h, boxstyle='round,pad=0.02,rounding_size=0.2', fc=fc, ec='#222', lw=1.2, zorder=3))
    ax.text(x, y, t, ha='center', va='center', fontsize=9.3, zorder=4)
def group(x0, y0, x1, y1, t):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle='round,pad=0.02,rounding_size=0.25', fill=False, ec='#777', lw=1.1, ls='--', zorder=1))
    ax.text((x0 + x1) / 2, y1 - 0.5, t, ha='center', va='center', fontsize=8.8, zorder=4)
def arrow(a, b, lab=None, lx=None, ly=None):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=13, lw=1.15, color='#333', zorder=2, shrinkA=0, shrinkB=0))
    if lab: ax.text(lx, ly, lab, ha='center', va='center', fontsize=8.3, zorder=5, bbox=dict(fc='white', ec='none', pad=0.8))
group(7.4, -0.2, 14.9, 7.2, 'Application host, Docker Compose\n(hosting in Kazakhstan before real data, NAT-02)')
group(15.5, -0.2, 19.5, 7.2, 'External services')
box(1.2, 1.6, 'Web browser\n(applicant,\nadministrator)', w=2.3, h=1.3)
box(5.0, 1.6, 'Vercel:\nNext.js frontend', w=2.7)
box(9.4, 5.0, 'jobs: daily\nfreshness job', w=2.8)
box(9.4, 3.3, 'migrate\n(dbmate)', w=2.8)
box(9.4, 1.6, 'backend\nFastAPI :8000', w=2.8)
cx, cy, cw, ch = 13.5, 3.3, 2.4, 1.3
ax.add_patch(Rectangle((cx - cw/2, cy - ch/2), cw, ch, fc='#f2f2f2', ec='none', zorder=3))
ax.plot([cx - cw/2, cx - cw/2], [cy - ch/2, cy + ch/2], c='#222', lw=1.2, zorder=4); ax.plot([cx + cw/2, cx + cw/2], [cy - ch/2, cy + ch/2], c='#222', lw=1.2, zorder=4)
ax.add_patch(Ellipse((cx, cy + ch/2), cw, 0.4, fc='#f2f2f2', ec='#222', lw=1.2, zorder=4))
ax.add_patch(Ellipse((cx, cy - ch/2), cw, 0.4, fc='#f2f2f2', ec='#222', lw=1.2, zorder=2.9))
ax.text(cx, cy - 0.05, 'PostgreSQL 16', ha='center', va='center', fontsize=9.3, zorder=5)
box(17.5, 5.0, 'Official websites\n(Tier 1 sources)', w=3.3, fc='#f2f2f2')
box(17.5, 1.95, 'LLM API\n(planned)', w=3.0, fc='#f2f2f2')
box(17.5, 0.55, 'E-mail service\n(planned)', w=3.0, fc='#f2f2f2')
arrow((2.35, 1.6), (3.65, 1.6), 'HTTPS', 3.0, 1.85)
arrow((6.35, 1.6), (8.0, 1.6), 'REST +\nJWT', 7.17, 2.0)
arrow((10.8, 4.85), (cx - 0.5, cy + ch/2 + 0.15), 'SQL', 12.0, 4.55)
arrow((10.8, 3.3), (cx - cw/2, 3.3), 'migrations', 11.5, 3.6)
arrow((10.8, 1.75), (cx - 0.5, cy - ch/2 - 0.17), 'SQL', 12.0, 2.15)
arrow((10.8, 5.2), (15.85, 5.0), 'fetch pages', 13.3, 5.45)
arrow((10.8, 1.45), (16.0, 1.95), 'minimal fields', 13.6, 2.05)
arrow((10.8, 1.3), (16.0, 0.55), 'reminders', 13.6, 0.75)
import os
_out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'img', 'deployment')
plt.savefig(_out + '.png', dpi=260, bbox_inches='tight')
plt.savefig(_out + '.svg', bbox_inches='tight', metadata={'Date': None})

