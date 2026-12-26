import numpy as np, pickle
from PIL import Image, ImageDraw
M=pickle.load(open('modelos.pkl','rb')) if __import__('os').path.exists('modelos.pkl') else None
def modelo(n,anims=None):
    """melhor versão (mais vértices e mais quadros)"""
    if ':' in n: n,h=n.split(':'); return max((L[int(h)] for e,i,L in M[n] if len(L)>int(h)),key=lambda l:len(l['anim']))
    b=max((l for e,i,L in M[n] for l in L[:1]),key=lambda l:(l['anim'][0][2].shape[1],sum(len(a[2]) for a in l['anim'])))
    return b
def cores(l):
    c=l['col'][:,:3]; return np.stack([c&255,(c>>8)&255,(c>>16)&255],-1).mean(1)
def rot(yaw,pitch=0):
    y,p=np.radians(yaw),np.radians(pitch); cy,sy,cp,sp=np.cos(y),np.sin(y),np.cos(p),np.sin(p)
    return np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]])@np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])
def desenho(V,T,C,R,box,S=300,luz=True,pontos=None,cor=None):
    """y para cima; box=(cx,cy,meia largura)"""
    P=V@R.T; im=Image.new('RGB',(S*2,S*2),(60,66,78)); dr=ImageDraw.Draw(im)
    X=S+(P[:,0]-box[0])/box[2]*S; Y=S-(P[:,1]-box[1])/box[2]*S
    a,b,c=P[T[:,0]],P[T[:,1]],P[T[:,2]]; n=np.cross(b-a,c-a); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9)
    s=0.55+0.45*np.abs(n[:,2]) if luz else np.ones(len(T))
    for i in np.argsort((a+b+c)[:,2]):
        q=T[i]; f=tuple(int(min(255,x*s[i])) for x in C[i]); dr.polygon([(X[j],Y[j]) for j in q],fill=f,outline=tuple(int(x*.75) for x in f))
    if pontos is not None:
        for p,k in pontos:
            q=R@np.asarray(p); x=S+(q[0]-box[0])/box[2]*S; y=S-(q[1]-box[1])/box[2]*S; dr.ellipse((x-6,y-6,x+6,y+6),fill=k,outline=(0,0,0))
    return im.resize((S,S),Image.LANCZOS)
