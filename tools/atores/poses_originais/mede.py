"""mede.py antes depois: distância das juntas HD do jogo ao modelo clássico, no mesmo quadro da animação (unidades clássicas; também em % da altura do piloto)"""
import glob,json
from marcos import marcos as mcor
from pe import *
SET='crash cortex tiny coco ngin dingo polar pura pinstripe papu roo joe ntropy pen fake capivara'.split()
CL={}
def corrida(n):
    if n not in CL:
        F,T,C,P,cab=mcor(n); o=0; D={}
        for i,a in enumerate(modelo(n)['anim']): k=len(a[2]); D[f'race.{i}']=[np.concatenate([P[x][o:o+k] for x in 'SEM'],1)]; o+=k
        CL[n]=(D,np.ptp(F[10][:,1]))
    return CL[n]
PEC={}
def pe(clip):
    m,h,i=clip.rsplit('.',2)
    base_=next((b for b in P0 if b.split(':')[0]==m and (b.split(':')+['0'])[1]==h),None) or next((b for b in P0 if ':' not in b and h=='0' and m in malha(b)),None)
    if base_ is None: return None
    if base_ not in PEC:
        G,F,l,O=marcas(base_); D={}; o=0
        for g in G:
            q,_,hh=g.partition(':')
            for j,a in enumerate(modelo(g)['anim']):
                k=slice(o,o+len(a[2])); o+=len(a[2]); D[f'{q}.{hh or 0}.{j}']=[np.concatenate([O['S'][k],O['E'][k],(O['W'][k]+O['F'][k])/2,O['J'][k][:,None]],1)] if 'E' in O else [np.concatenate([O['S'][k],O['J'][k][:,None]],1)]
        PEC[base_]=(D,np.ptp(F[P0[base_]['q']][:,1]))
    return PEC[base_]
def le(pref):
    R={}
    for f in sorted(glob.glob(f'{pref}[rpg]*.pose.log')):
        for L in open(f):
            w=L.split()
            if len(w)!=26: continue
            s=int(w[1]); clip=w[2]; at=float(w[3]); J=np.array(w[5:],float).reshape(7,3); race=clip.startswith('race')
            c=corrida('ngin' if s==15 else SET[s]) if race else pe(clip)
            if c is None or clip not in c[0]: continue
            q=c[0][clip][0]; x=at*(len(q)-1); i=int(x); j=min(i+1,len(q)-1); v=q[i]+(q[j]-q[i])*(x-i)
            if len(v)==7: d=np.linalg.norm(J[[1,2,3,4,5,6,0]]-v,axis=1)
            elif len(v)==6: d=np.linalg.norm(J[1:]-v,axis=1)
            else: d=np.r_[np.linalg.norm(J[[1,2,0]]-v,axis=1)]
            r=dict(ombro=d[:2].max()); 
            if len(v)>=6: r.update(cotovelo=d[2:4].max(),mao=d[4:6].max())
            if len(v)!=6: r['cabeca']=d[-1]
            R.setdefault((s,clip),[]).append((at,c[1],r,os.path.basename(f)))
    return R
import os
if __name__=='__main__':
    A,B=le(sys.argv[1]),le(sys.argv[2]); T={}
    def res(L): return {k:(np.mean([x[2][k] for x in L]),max(x[2][k] for x in L)) for k in L[0][2]}
    def g(c): return 'corrida' if c[:4]=='race' else 'seleção' if 'select' in c else 'pódio/derrota'
    for grupo in ('corrida','pódio/derrota','seleção'):
        print('==',grupo,'(antes média/máx -> depois média/máx, unidades clássicas; altura = altura do modelo)')
        for s in range(16):
            a=[x for k,v in A.items() if k[0]==s and g(k[1])==grupo for x in v]; b=[x for k,v in B.items() if k[0]==s and g(k[1])==grupo for x in v]
            if not b: continue
            # o quadro só entra uma vez por posição da animação, para não pesar o tempo parado
            f=lambda L:list({(round(x[0],2),x[3]):x for x in L}.values()); b=f(b); a=f(a) if a else []
            rb=res(b); ra=res(a) if a else {}
            print(f'{SET[s]:9s} alt {np.mean([x[1] for x in b]):.0f} '+' | '.join(f"{k} "+(f"{ra[k][0]:.1f}/{ra[k][1]:.0f} -> " if k in ra else '')+f"{rb[k][0]:.1f}/{rb[k][1]:.0f}" for k in rb))
            for q,R in (('a',a),('d',b)):
                for x in R:
                    for k,v in x[2].items(): T.setdefault((grupo,q,k),[]).append(v)
    for grupo in ('corrida','pódio/derrota','seleção'): print('TOTAL',grupo,{k:tuple(round(float(np.mean(T[(grupo,q,k)])),1) for q in 'ad' if (grupo,q,k) in T) for k in ('ombro','cotovelo','mao','cabeca')})
    print('PIORES depois:'); W=sorted(((max(v for v in x[2].values())/x[1],SET[s],c,round(x[0],2),{k:round(float(v),1) for k,v in x[2].items()}) for (s,c),L in B.items() for x in {round(x[0],2):x for x in L}.values()),key=lambda t:-t[0]); vis=set()
    for w in W:
        if (w[1],w[2]) not in vis: vis.add((w[1],w[2])); print(f'{w[0]*100:.0f}%',*w[1:])
        if len(vis)>24: break
