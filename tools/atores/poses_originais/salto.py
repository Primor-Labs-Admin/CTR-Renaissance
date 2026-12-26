import sys,os
import retpe
from retpe import *
MM=[m for v in ('coco crash cortex tiny ngin dingo pinstripe papu joe ntropy pen fake').split() for m in P0 if P0[m]['p']==v]
def med(m,novo):
    retpe.BRACO_NOVO=[P0[m]['p']] if novo else []; s=Pe(m); s.ajusta(); r=[]
    n=len(modelo(m.partition(':')[0])['anim'][0][2]) if ':' not in m else len(s.F)
    Q={k:[] for k in ('upperarm_l','upperarm_r','forearm_l','forearm_r','hand_l','hand_r')}
    for f in range(len(s.F)):
        P,R=s.pose(f)
        for k in Q: Q[k].append(R[k])
    o=[]
    for k in ('upperarm','forearm','hand'):
        a=np.concatenate([[np.degrees(np.linalg.norm(Ro.from_matrix(A.T@B).as_rotvec())) for A,B in zip(Q[k+l],Q[k+l][1:])] for l in ('_l','_r')]); o.append(f'{np.percentile(a,95):.0f}/{a.max():.0f}')
    return ' '.join(o)
for m in sys.argv[1:] or MM:
    try: print(f'{m:16s} antes {med(m,0):28s} novo {med(m,1)}',flush=True)
    except AssertionError as e: print(m,'FALHA',e,flush=True)
