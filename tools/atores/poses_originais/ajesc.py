import ret; from ret import *
K=ret.ESCK
for n in CONJ:
    K[n]=1.
    for it in range(4):
        s=Fit(n); h=s.h; V=h.cl(h.pele(s.globais(*s.pose(10))[0])); alvo=s.F[10][:,1].max()+.5*max(s.D[1]*h.esc,0); t=V[:,1].max()
        if it==3: break
        K[n]=float(np.clip(K[n]*((alvo-18)/(t-18))**.8,.84,1.15))
    print(n,round(K[n],3),'topo',round(t),'alvo',round(alvo),flush=True)
json.dump(K,open('esck.json','w'))
