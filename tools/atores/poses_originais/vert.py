from rot import *
def comp_mesh(T,m):
    p=np.arange(m)
    def f(x):
        while p[x]!=x: p[x]=p[p[x]]; x=p[x]
        return x
    for t in T: p[f(t[0])]=f(t[1]); p[f(t[1])]=f(t[2])
    return np.array([f(i) for i in range(m)])
def soldado(n):
    l=modelo(n); F=quadros(l); a,inv=soldar(F); return l,F[:,a],inv[l['tri']],a,inv
def corpo(n):
    """triângulos do piloto (sem o chassi): o chassi é a peça ligada com o vértice mais à frente parado"""
    l,F,T,a,inv=soldado(n); mv=np.linalg.norm(F-F[10],axis=2).max(0); 
    return l,F,T,mv
def vs(n,S=640,k=10,esc=None,meio=True,vis=((0,0),(90,0),(0,90))):
    l,F,T,a,inv=soldado(n); g=F[k]; mv=np.linalg.norm(F-g,axis=2).max(0); C=cores(l)
    col=C
    ok=np.array([mv[t].max()>1.0 for t in T])
    if meio: ok&=np.array([g[t][:,0].max()>=-1 and g[t][:,0].mean()>=0 for t in T])
    T,C=T[ok],C[ok]; u=np.unique(T); q=g[u]; im=Image.new('RGB',(S*len(vis),S)); ft=ImageFont.truetype('/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',12)
    h=max(np.ptp(q[:,0]),np.ptp(q[:,1]),np.ptp(q[:,2]))*.53
    for j,(y,p) in enumerate(vis):
        R=rot(y,p); P=g@R.T; pu=P[u]; b=((pu[:,0].max()+pu[:,0].min())/2,(pu[:,1].max()+pu[:,1].min())/2,h)
        im.paste(desenho(g,T,(C*.6+60),R,b,S),(j*S,0)); d=ImageDraw.Draw(im); usados=[]
        for i in u[np.argsort(-P[u][:,2])]:
            x=j*S+S/2+(P[i,0]-b[0])/h*S/2; yy=S/2-(P[i,1]-b[1])/h*S/2
            for dy in (0,11,-11,22,-22,33):
                if all(abs(x-X)>24 or abs(yy+dy-Y)>10 for X,Y in usados): break
            usados.append((x,yy+dy)); d.ellipse((x-2,yy-2,x+2,yy+2),fill='yellow'); d.text((x+3,yy+dy-7),str(i),font=ft,fill='white',stroke_width=1,stroke_fill='black')
    d.text((5,5),n,font=ft,fill='yellow'); return im
if __name__=='__main__':
    I=[vs(n) for n in sys.argv[2:]]; o=Image.new('RGB',(I[0].width,640*len(I)))
    for i,x in enumerate(I): o.paste(x,(0,640*i))
    o.resize((o.width*2//3,o.height*2//3),Image.LANCZOS).save(sys.argv[1]) if 0 else o.save(sys.argv[1])
