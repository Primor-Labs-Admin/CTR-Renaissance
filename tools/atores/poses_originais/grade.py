from rot import *
from scipy.spatial import cKDTree
def quadro(F):
    b=(1e9,0)
    for k in range(len(F)):
        g=F[k]-F[k].mean(0)*[1,0,0]; d=cKDTree(g).query(g*[-1,1,1])[0].mean(); s=d-.12*np.abs(g[:,0]).mean()
        b=min(b,(s,k))
    return b[1]
def todos(n):
    """quadros da malha, na ordem modelo por modelo"""
    if ':' in n: return [n],quadros(modelo(n))
    G=malha(n); return G,np.concatenate([quadros(modelo(k)) for k in G])
def painel(n,S=640,k=None):
    G,F=todos(n); l=modelo(n); k=quadro(F) if k is None else k; g=F[k]; T=l['tri']; C=cores(l)*.75+50; im=Image.new('RGB',(3*S,S)); ft=ImageFont.truetype('/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',12); d=ImageDraw.Draw(im)
    mi,ma=g.min(0),g.max(0); h=max(np.ptp(g,axis=0))*.52; xm=np.median(g[:,0]); cy=(mi[1]+ma[1])/2
    for j,(y,s) in enumerate(((0,0),(-90,1),(-90,-1))):
        m=np.ones(len(T),bool) if s==0 else (g[T][:,:,0].mean(1)-xm)*s>-1.5
        T2=T[m]; T2=T2[:, ::1]
        if s>0: # visto do lado +X: z para a direita -> espelha
            V=np.stack([g[:,2],g[:,1],g[:,0]],1)
        elif s<0: V=np.stack([g[:,2],g[:,1],-g[:,0]],1)
        else: V=g
        c=((V[:,0].min()+V[:,0].max())/2,cy,h); im.paste(desenho(V,T2,C[m],np.eye(3),c,S),(j*S,0))
        f=lambda u,v:(j*S+S/2+(u-c[0])/h*S/2,S/2-(v-c[1])/h*S/2)
        for u in range(-400,401,10):
            x=f(u,0)[0]; yv=f(0,u)[1]
            if j*S<x<j*S+S: d.line((x,0,x,S),fill=(150,150,150) if u%50==0 else (95,100,112)); d.text((x+1,S-14 if u%20==0 else -40),str(u),font=ft,fill='white',stroke_width=1,stroke_fill='black')
            if 0<yv<S: d.line((j*S,yv,j*S+S,yv),fill=(150,150,150) if u%50==0 else (95,100,112)); d.text((j*S+2,yv-13),str(u) if u%20==0 else '',font=ft,fill='yellow',stroke_width=1,stroke_fill='black')
        d.text((j*S+60,4),f"{n} q{k} "+('frente x,y' if s==0 else 'lado +X: z,y' if s>0 else 'lado -X: z,y'),font=ft,fill='cyan',stroke_width=1,stroke_fill='black')
    return im,k
LISTA='crashdance crashselect crashlose cortexdance cortexselect cortexlose tinydance tinyselect tinylose cocodance cocoselect cocolose ngindance nginselect nginlose dingodance dingoselect polarselect puradance puraselect pinstripedance papudance roodance joedance ntropydance ntropylose penguindance fakedance'.split()
if __name__=='__main__':
    i=int(sys.argv[1]); L=LISTA[i*3:i*3+3]; o=Image.new('RGB',(1920,640*len(L)))
    for r,n in enumerate(L):
        im,k=painel(n); o.paste(im,(0,640*r)); print(n,'quadro',k,flush=True)
    o.save(f'g{i}.png')
