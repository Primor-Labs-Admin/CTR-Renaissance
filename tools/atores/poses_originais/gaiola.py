"""mede os atores de gaiola: distância da superfície clássica à HD, por quadro"""
from grade import *
import glob,os,pickle
from PIL import Image as I2
import os; RAIZ=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','')
AT=(RAIZ+'assets_hd/atores/')
VT=np.dtype([('p','<f4',3),('n','<f4',3),('uv','<f4',2),('j','u1',4),('w','<f4',4)]); BT=np.dtype([('v','<u4'),('w','<f4'),('r','<f4',3)])
def le(p):
    b=open(p,'rb').read(); m=b[:4]; tx=b[4:36].split(b'\0')[0].decode(); h=np.frombuffer(b,'<u4',4,36); o=60; V=np.frombuffer(b,VT,h[0],o); o+=52*h[0]; I=np.frombuffer(b,'<u4',h[1],o).astype(int); o+=4*h[1]; B=[]
    for j in range(h[2]): n=int(np.frombuffer(b,'<u4',1,o)[0]); o+=4; B.append(np.frombuffer(b,BT,n,o)); o+=20*n
    mask=0; hide=None
    if m==b'RCG2': mask,k=np.frombuffer(b,'<u4',2,o); hide=np.frombuffer(b,'u1',k,o+8)
    return dict(V=V,I=I,B=B,mask=int(mask),hide=hide,nv=int(h[3]),tx=tx)
def juntas(a,F):
    M=[]; res=[]
    for B in a['B']:
        if len(B)==0: M.append(np.eye(4)); res.append(0); continue
        w=B['w']/B['w'].sum(); A=B['r'].astype(float); C=F[B['v']]; ma,mb=w@A,w@C; U,_,Vt=np.linalg.svd((A-ma).T@((C-mb)*w[:,None])); D=np.diag([1,1,np.sign(np.linalg.det(Vt.T@U.T))]); R=Vt.T@D@U.T
        e=np.sqrt((w@((C-mb)**2).sum(1))/max(w@((A-ma)**2).sum(1),1e-9)); R=R*(2*e if e<.5 else 1); X=np.eye(4); X[:3,:3]=R; X[:3,3]=mb-R@ma; M.append(X); res.append(np.sqrt(w@(((A-ma)@R.T+mb-C)**2).sum(1)))
    return np.array(M),np.array(res)
def pele(a,M):
    V=a['V']; P=np.c_[V['p'],np.ones(len(V))]; w=V['w']/np.maximum(V['w'].sum(1,keepdims=True),1e-9); return np.einsum('vk,vkab,vb->va',w,M[V['j']],P)[:,:3]
def modelo2(n):
    L=[l for e,i,H in M.get(n,[]) for l in H]
    return L
if __name__=='__main__':
    R={}
    for p in sorted(glob.glob(AT+'*.rcg')):
        n=os.path.basename(p)[:-4]; a=le(p); L=[l for l in modelo2(n) if l['anim'][0][2].shape[1]==a['nv']]
        if not L: print(f'{n:16s} sem malha clássica igual ({a["nv"]}) no índice; tem',[l["anim"][0][2].shape for l in modelo2(n)][:4]); continue
        l=max(L,key=lambda l:sum(len(x[2]) for x in l['anim'])); F=quadros(l); T=l['tri']; us=np.unique(T if a['hide'] is None or len(a['hide'])<len(T) else T[a['hide'][:len(T)]!=0]); d=[];f=[]
        idx=np.unique(a['I'][a['mask']:]); sub=idx[::max(1,len(idx)//12000)]
        for k in range(len(F)):
            Mx,r=juntas(a,F[k]); V=pele(a,Mx)[sub]; q=F[k][us]; t=np.ptp(q,axis=0).max(); d.append([cKDTree(V).query(q)[0].mean()/t*100,cKDTree(q[:, :]).query(V)[0].mean()/t*100]); f.append(r.max()/t*100)
        d=np.array(d); f=np.array(f); k=int(d.sum(1).argmax()); R[n]=(k,int(d.sum(1).argmin())); print(f'{n:16s} quadros {len(F):3d} ossos {len(a["B"]):2d} | clássico->HD % do tamanho: média {d[:,0].mean():.1f} pior {d[:,0].max():.1f} | HD->clássico {d[:,1].mean():.1f}/{d[:,1].max():.1f} | rigidez dos ossos pior {f.max():.1f} | pior q{k} melhor q{R[n][1]}',flush=True)
    pickle.dump(R,open('gaiola.pkl','wb'))
