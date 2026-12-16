# Export: python3 diagrams/use-cases.py (writes docs/img/use-cases.png and docs/img/use-cases.svg)
import matplotlib; matplotlib.rcParams['svg.hashsalt'] = 'pathly'
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Rectangle
fig,ax=plt.subplots(figsize=(8.4,4.6)); ax.set_xlim(0,115); ax.set_ylim(0,56); ax.axis('off')
plt.rcParams['font.family']='DejaVu Sans'
ax.add_patch(Rectangle((15,2),83,52,fill=False,lw=1.4))
ax.text(57.5,51.5,'Pathly',ha='center',fontsize=10,weight='bold')
def actor(x,y,name):
    ax.add_patch(plt.Circle((x,y+5),1.4,fill=False,lw=1.3))
    ax.plot([x,x],[y+3.6,y-1],c='k',lw=1.3); ax.plot([x-2.5,x+2.5],[y+2,y+2],c='k',lw=1.3)
    ax.plot([x,x-2],[y-1,y-4.5],c='k',lw=1.3); ax.plot([x,x+2],[y-1,y-4.5],c='k',lw=1.3)
    ax.text(x,y-7,name,ha='center',fontsize=9.5)
A=[('UC1 Complete AI onboarding\n(FR-02, FR-03)',),('UC10 Get academic-direction\nsuggestions (FR-13)',),('UC2 Browse programmes\nand requirements (FR-04, FR-05)',),('UC3 View eligibility\nand gaps (FR-08)',),('UC4 Follow roadmap, track\napplications (FR-09, FR-11, FR-12)',),('UC5 Ask the grounded\nadvisor (FR-10)',)]
M=[('UC8 Manage programmes\nand requirements (FR-05)',),('UC11 Verify records in the\nqueue (FR-06, FR-07)',),('UC9 Manage users\nand roles (FR-01)',)]
ys=[46,38.6,31.2,23.8,16.4,9]
ax_=36
for (t,),y in zip(A,ys):
    ax.add_patch(Ellipse((39,y),40,6.6,fill=False,lw=1.1)); ax.text(39,y,t,ha='center',va='center',fontsize=8.0)
    ax.plot([9,19],[28,y],c='k',lw=0.7)
for (t,),y in zip(M,[40,28,16]):
    ax.add_patch(Ellipse((80,y),34,6.6,fill=False,lw=1.1)); ax.text(80,y,t,ha='center',va='center',fontsize=8.0)
    ax.plot([97,104],[y,28],c='k',lw=0.7)
actor(6,28,'Applicant'); actor(107.5,28,'Administrator')
import os
_out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'img', 'use-cases')
plt.savefig(_out + '.png', dpi=260, bbox_inches='tight')
plt.savefig(_out + '.svg', bbox_inches='tight', metadata={'Date': None})

