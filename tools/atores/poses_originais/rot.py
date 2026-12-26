from partes import *
from PIL import ImageFont
import json
def malha(n):
    """modelos com a mesma malha (danças/derrota/seleção) juntos"""
    l=modelo(n); G=[n]
    for k in M:
        if k!=n and k in NOMES:
            q=modelo(k)
            if q['tri'].shape==l['tri'].shape and (q['tri']==l['tri']).all() and q['anim'][0][2].shape[1]==l['anim'][0][2].shape[1]: G.append(k)
    return G
PIL='crash cortex tiny coco ngin dingo polar pura pinstripe papu roo joe ntropy pen fake'.split()
NOMES=PIL+[k for k in M if k.endswith(('dance','lose','select')) and not k.startswith(('oxide','papuhead','roohead','joehead'))]
def compor(n,lim,junto=None):
    """rótulos: partes rígidas, divididas por pedaço ligado da malha; devolve por vértice"""
    G=junto or malha(n); F=np.concatenate([quadros(modelo(k)) for k in G]); l=modelo(n); 
    if len(F)>140: F=F[::len(F)//110]
    a,inv=soldar(F); c,_=partes(F[:,a],lim); T=inv[l['tri']]; m=len(a)
    # componentes ligados dentro de cada parte
    p=np.arange(m)
    def f(x):
        while p[x]!=x: p[x]=p[p[x]]; x=p[x]
        return x
    for t in T:
        for i,j in ((0,1),(1,2),(2,0)):
            if c[t[i]]==c[t[j]]: p[f(t[i])]=f(t[j])
    r=np.array([f(i) for i in range(m)]); _,r=np.unique(r,return_inverse=True)
    o=np.argsort(-np.bincount(r)); q=np.empty_like(o); q[o]=np.arange(len(o)); return q[r][inv],F,l,G
def folha(n,lim,S=640,k=0,vis=(0,90,180),some=()):
    r,F,l,G=compor(n,lim); g=F[k]; T=l['tri']; T2=np.array([not all(r[i] in some for i in t) for t in T]); T=T[T2]; pal=paleta(r.max()+1); C=pal[r[T]].mean(1); C=np.array([pal[np.bincount(r[t]).argmax()] for t in T])
    q=g[np.unique(T)]; b=(0 if len(F)==37 else (q[:,0].max()+q[:,0].min())/2,(q[:,1].max()+q[:,1].min())/2,np.ptp(q,axis=0).max()*.53)
    im=Image.new('RGB',(len(vis)*S,S)); ft=ImageFont.truetype('/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',15)
    for j,y in enumerate(vis):
        R=rot(y,8); cc=(0,b[1],b[2]) if y%180==0 else (0,b[1],b[2]); x0=(q@R.T); cc=((x0[:,0].max()+x0[:,0].min())/2,(x0[:,1].max()+x0[:,1].min())/2,b[2])
        im.paste(desenho(g,T,C,R,cc,S),(j*S,0)); d=ImageDraw.Draw(im); P=g@R.T
        for c in range(r.max()+1):
            if c in some: continue
            v=P[r==c]
            if not len(v): continue
            # rótulo no vértice mais próximo da câmera perto do centro
            m=v.mean(0); x=j*S+S/2+(m[0]-cc[0])/cc[2]*S/2; yy=S/2-(m[1]-cc[1])/cc[2]*S/2; d.text((x-6,yy-8),str(c),font=ft,fill='white',stroke_width=2,stroke_fill='black')
    d.text((5,5),n+' '+','.join(G),font=ft,fill='yellow'); return im,r
if __name__=='__main__':
    lim=float(sys.argv[2]); I=[]
    for n in sys.argv[3:]:
        k=10 if n in PIL else 0
        if ':' in n: n,k=n.split(':'); k=int(k)
        im,r=folha(n,lim,k=k,some=(0,) if n in PIL and '+' not in sys.argv[1] else ()); I.append(im); print(n,malha(n),np.bincount(r))
    o=Image.new('RGB',(I[0].width,sum(i.height for i in I))); y=0
    for i in I: o.paste(i,(0,y)); y+=i.height
    o.save(sys.argv[1])
