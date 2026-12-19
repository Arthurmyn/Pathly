# Export: python3 diagrams/record-status.py (writes docs/img/record-status.png and docs/img/record-status.svg)
# State diagram of a requirement record (Figure 6 of the PA2 report).
# Transitions are exactly ALLOWED_TRANSITIONS in src/backend/app/domain/verification.py
# (the same transitions as diagrams/record-status.mmd; diagrams/check_state_diagram.py checks the .mmd
# against the code automatically; this drawing was compared with it by hand on 16 Dec 2026).
import matplotlib; matplotlib.rcParams['svg.hashsalt'] = 'pathly'
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle
plt.rcParams['font.family'] = 'DejaVu Sans'
fig, ax = plt.subplots(figsize=(13, 7.6)); ax.set_xlim(-1.6, 13.0); ax.set_ylim(-2.3, 5.8); ax.axis('off')
W, H = 2.1, 0.8
P = {'Missing': (0.9, 2.6), 'Unverified': (4.4, 2.6), 'Verified': (7.9, 2.6), 'Stale': (11.4, 2.6), 'Conflict': (6.15, -0.9)}
FILL = {'Verified': '#dff2e6', 'Stale': '#fdf0d9', 'Missing': '#eeeeee', 'Unverified': '#ffffff', 'Conflict': '#fbe1e1'}
for n, (x, y) in P.items():
    ax.add_patch(FancyBboxPatch((x - W/2, y - H/2), W, H, boxstyle='round,pad=0.02,rounding_size=0.25', fc=FILL[n], ec='#222', lw=1.5, zorder=3))
    ax.text(x, y, n, ha='center', va='center', fontsize=13.5, weight='bold', zorder=4)
def pt(n, side, d=0.0):
    x, y = P[n]
    return {'r': (x + W/2, y + d), 'l': (x - W/2, y + d), 't': (x + d, y + H/2), 'b': (x + d, y - H/2)}[side]
def arrow(a, b, rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, connectionstyle='arc3,rad=%s' % rad, arrowstyle='-|>', mutation_scale=16, lw=1.25, color='#333', zorder=3.5))
def label(x, y, t, fs=10, ha='center'):
    ax.text(x, y, t, ha=ha, va='center', fontsize=fs, zorder=5, bbox=dict(fc='white', ec='none', pad=1.0))
# initial pseudo-state between Missing and Unverified, below the row
ax.add_patch(Circle((2.65, 0.55), 0.17, color='black', zorder=3))
arrow((2.52, 0.67), pt('Missing', 'b', 0.55)); arrow((2.78, 0.67), pt('Unverified', 'b', -0.75))
label(1.35, 1.3, 'record expected,\nno value', fs=9.2); label(3.95, 0.95, 'value entered\nfrom a source', fs=9.2)
# main row: forward above the centre line, backward below it
for a, b, f, back, lx in [('Missing', 'Unverified', 'value entered', 'value withdrawn', 2.65),
                          ('Unverified', 'Verified', 'checked on a Tier 1 source', 'value or source edited', 6.15),
                          ('Verified', 'Stale', 'validity passed (daily job)', 're-checked on a Tier 1 source', 9.65)]:
    arrow(pt(a, 'r', 0.17), pt(b, 'l', 0.17)); arrow(pt(b, 'l', -0.17), pt(a, 'r', -0.17))
    label(lx, 3.27, f, fs=9.5); label(lx, 1.93, back, fs=9.5)
# re-verification loop on Verified
ax.add_patch(FancyArrowPatch(pt('Verified', 't', -0.45), pt('Verified', 't', 0.45), connectionstyle='arc3,rad=-1.4', arrowstyle='-|>', mutation_scale=14, lw=1.25, color='#333', zorder=3.5))
label(7.9, 3.98, 're-verified (dates move on)', fs=8.8)
# long returns from Stale, nested arcs above the row
arrow(pt('Stale', 't', -0.55), pt('Unverified', 't', 0.15), rad=0.5); label(7.9, 4.55, 'new value from a source', fs=9.5)
arrow(pt('Stale', 't', 0.55), pt('Missing', 't', 0.0), rad=0.44); label(6.4, 5.4, 'no longer published', fs=9.5)
# Conflict
arrow(pt('Unverified', 'b', 0.05), pt('Conflict', 't', -0.8)); arrow(pt('Conflict', 't', -0.45), pt('Unverified', 'b', 0.45))
arrow(pt('Verified', 'b', -0.45), pt('Conflict', 't', 0.45)); arrow(pt('Conflict', 't', 0.8), pt('Verified', 'b', -0.05))
arrow(pt('Stale', 'b', 0.0), pt('Conflict', 'r', 0.0), rad=-0.3)
arrow(pt('Conflict', 'l', 0.0), pt('Missing', 'l', 0.0), rad=-0.5)
label(3.95, 0.1, 'sources disagree', fs=9.2)
label(5.85, 1.55, 'resolved,\nnot Tier 1', fs=9.2)
label(8.35, 0.75, 'resolved\non Tier 1', fs=9.2)
label(6.35, 0.35, 'sources\ndisagree', fs=9.2)
label(10.75, -0.35, 'sources disagree', fs=9.2)
label(0.6, -0.75, 'value withdrawn', fs=9.5)
ax.text(6.15, -2.0, 'Only a Tier 1 source can make a record Verified; a Conflict needs a note; every change is written to verification_log with the administrator and the time.\n'
        'A changed source does not change the status: it only sets source_changed_at. Until T16, a flagged Verified record stays Verified, can still give Met and is not listed in the queue.',
        ha='center', va='center', fontsize=9.2, bbox=dict(boxstyle='round', fc='#f7f7f7', ec='#999'))
import os
_out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'img', 'record-status')
plt.savefig(_out + '.png', dpi=220, bbox_inches='tight')
plt.savefig(_out + '.svg', bbox_inches='tight', metadata={'Date': None})

