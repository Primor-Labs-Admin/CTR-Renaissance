"""Pontos do corpo nos modelos clássicos de corrida (lado +X; o outro lado é o espelho no quadro neutro)."""
from vert import *
RACE={
'crash':dict(S=[72,107,116,91],E=[126,127,110],M=[98,96,92,85,86,62],K=[128,102,109],A=[115,106,112,111],T=[136,140],cab=1),
'cortex':dict(S=[84,81,115,94,116],E=[106,109,93,79,71,83,89],M=[101,111,107,128],K=[99,78,91],A=[103,105,86],T=[119,125,114],cab=1),
'tiny':dict(S=[120,135,121,102,133],E=[132,126,128],M=[93,87,94],K=[92,99,89],A=[85,90,100],T=[125,117,124,127],cab=1),
'coco':dict(S=[103,98],E=[88,73,89],M=[86,76,87,62,72],K=[101,116,125],A=[99,123,97],T=[113,138,137,111],cab=1),
'ngin':dict(S=[79,113,122,97,110],E=[120,114,101],M=[82,68,78,64,63,48],K=[67,66],A=[85,96],T=[119,117,124],cab=1),
'dingo':dict(S=[88,92,96,95],E=[121,131,104],M=[94,84,93,122,80,71],K=[136,127,108,83],A=[116,81,90,76],T=[91,123,97,119],cab=1),
'polar':dict(S=[92,81],E=[102,72,63],M=[108,80,85,54,71],K=[94,115,93],A=[60,89],T=[],cab=1),
'pura':dict(S=[87,91,71],E=[85,68,64],M=[102,101,72,57,80,73,103],K=[109,59],A=[99,83,70],T=[111,110,90,84],cab=1),
'pinstripe':dict(S=[122,103,76,81],E=[105,94,88],M=[87,86,80,71,68,56],K=[101,104,78],A=[108,85,102,114],T=[134],cab=1),
'papu':dict(S=[118,119,115,102],E=[114,111,104,109],M=[91,82,77,66,65,56],K=[88,79],A=[73,94,70],T=[122,123,125],cab=1),
'roo':dict(S=[84,107,85],E=[78,76,88,62],M=[77,92,56,61,59],K=[72],A=[],T=[],cab=1),
'joe':dict(S=[72,74,56],E=[98,83,79],M=[78,84,85,53,66,67],K=[107,65,81],A=[77,76,73,87],T=[119,123,93],cab=1),
'ntropy':dict(S=[123,135,121,109,114],E=[122,112,105,84,110],M=[101,104,59,76],K=[126,116],A=[102,99],T=[134,137,136],cab=2),
'pen':dict(S=[94,85],E=[92,91],M=[80,81,79,55],K=[],A=[101,103,102],T=[],cab=1),
'fake':dict(S=[80,113,119,94],E=[136,137,116],M=[98,97,96,85,84,63],K=[127,102,108],A=[118,107,115,114],T=[99,125,76],cab=1),
}
def marcos(n):
    l,F,T,a,inv=soldado(n); g=F[10]; d=RACE[n]; r,_,_,_=compor(n,1.2); cab=np.unique(inv[r==d['cab']])
    P={}
    for k in 'SEMKAT':
        L=d[k]
        if not L: continue
        R=[int(np.argmin(np.linalg.norm(g-g[i]*[-1,1,1],axis=1))) for i in L]; er=max(np.linalg.norm(g[j]-g[i]*[-1,1,1]) for i,j in zip(L,R))
        if er>4: print(n,k,'espelho',round(er,1))
        P[k]=np.stack([F[:,L].mean(1),F[:,R].mean(1)],1)      # quadros, lado, xyz
    return F,T,cores(l),P,cab
if __name__=='__main__':
    S=300; I=[]
    for n in RACE:
        F,T,C,P,cab=marcos(n); mv=np.linalg.norm(F-F[10],axis=2).max(0); ok=np.array([mv[t].max()>1 for t in T]); lin=[]
        for k,y in ((10,0),(10,90),(0,0),(0,90),(24,30),(36,30)):
            q=F[k]; u=np.unique(T[ok]); h=np.ptp(F[10][u],axis=0).max()*.56; R=rot(y,8); m=(q[u]@R.T); b=((m[:,0].max()+m[:,0].min())/2,(m[:,1].max()+m[:,1].min())/2,h)
            pt=[(P[x][k,s],c) for x,c in zip('SEMKAT',('red','yellow','lime','cyan','white','magenta')) if x in P for s in (0,1)]
            lin.append(desenho(q,T[ok],C[ok]*.5+80,R,b,S,pontos=pt))
        o=Image.new('RGB',(S*6,S)); [o.paste(x,(i*S,0)) for i,x in enumerate(lin)]; I.append(o)
        p=P; print(n,'ombro-cotovelo',np.linalg.norm(p['S']-p['E'],axis=2).mean().round(1),'±',np.linalg.norm(p['S']-p['E'],axis=2).std().round(1),'cotovelo-mão',np.linalg.norm(p['M']-p['E'],axis=2).mean().round(1),'±',np.linalg.norm(p['M']-p['E'],axis=2).std().round(1),'cab',len(cab))
    for j in range(2):
        q=I[j*8:j*8+8]; o=Image.new('RGB',(S*6,S*len(q))); [o.paste(x,(0,i*S)) for i,x in enumerate(q)]; o.save(f'm{j}.png')
