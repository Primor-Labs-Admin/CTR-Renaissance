from ver import *
from scipy.cluster.hierarchy import linkage,fcluster
from scipy.spatial.distance import squareform
import colorsys,sys
def quadros(l): return np.concatenate([a[2] for a in l['anim']]).astype(float)
def soldar(F):
    """vértices repetidos (mesma posição em todos os quadros) -> um"""
    _,a,inv=np.unique(F.transpose(1,0,2).reshape(F.shape[1],-1).round(2),axis=0,return_index=True,return_inverse=True); return a,inv.ravel()
def partes(F,lim,met='average'):
    n=F.shape[1]; S=np.zeros((n,n));S2=S.copy()
    for f in F:
        d=np.linalg.norm(f[:,None]-f[None],axis=2); S+=d;S2+=d*d
    sd=np.sqrt(np.maximum(S2/len(F)-(S/len(F))**2,0)); np.fill_diagonal(sd,0)
    return fcluster(linkage(squareform(sd,checks=False),met),lim,'distance'),sd
def paleta(k): return np.array([[int(255*x) for x in colorsys.hsv_to_rgb((i*0.618)%1,.55+.45*(i%2),1-.35*(i%3)/2)] for i in range(k)])
if __name__=='__main__':
    S=420; L=sys.argv[2:]; im=Image.new('RGB',(4*S,len(L)*S))
    for r,x in enumerate(L):
        n,lim=x.split(':'); l=modelo(n); F=quadros(l); a,inv=soldar(F); c,_=partes(F[:,a],float(lim)); c=c[inv]; k=c.max()
        print(n,F.shape,'soldados',len(a),'partes',k,sorted(np.bincount(c)[1:])[::-1]); pal=paleta(k+1)
        g=F[10] if len(F)==37 else F[0]; b=((g.min(0)+g.max(0))/2)[1]; h=np.ptp(g,axis=0).max()*.52
        T=l['tri']; C=pal[c[T]].mean(1)
        for j,y in enumerate((0,90,180)): im.paste(desenho(g,T,C,rot(y,10),(0,b,h),S),(j*S,r*S))
        im.paste(desenho(g,T,cores(l),rot(0,10),(0,b,h),S),(3*S,r*S))
    im.save(sys.argv[1])
