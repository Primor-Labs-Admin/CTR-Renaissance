import json,struct,numpy as np
import os; RAIZ=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','')
A=(RAIZ+'assets_hd')
CONJ={'crash':('crash','kart01'),'cortex':('cortex','kart_cortex'),'tiny':('tiny','kart_tiny'),'coco':('coco','kart_coco'),'ngin':('ngin','kart_ngin'),'dingo':('dingo','kart_dingo'),'polar':('polar','kart_polar'),'pura':('pura','kart_pura'),'pinstripe':('pinstripe','kart_pinstripe'),'papu':('papu','kart_papu'),'roo':('roo','kart_roo'),'joe':('joe','kart_joe'),'ntropy':('tropy','kart_tropy'),'pen':('penta','kart_penta'),'fake':('fake','kart_fake'),'capivara':('capivara','kart_capivara')}
def quat_m(q):
    q=np.asarray(q,float); q=q/np.linalg.norm(q,axis=-1,keepdims=True); x,y,z,w=np.moveaxis(q,-1,0)
    return np.stack([np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],-1),np.stack([2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],-1),np.stack([2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1)],-2)
class Glb:
    def __init__(s,p):
        b=open(p,'rb').read(); n,=struct.unpack_from('<I',b,12); s.j=json.loads(b[20:20+n]); s.b=b[28+n:]
        s.nos=s.j['nodes']; s.nomes=[x.get('name','') for x in s.nos]; s.pai=[-1]*len(s.nos)
        for i,x in enumerate(s.nos):
            for c in x.get('children',[]): s.pai[c]=i
        s.t=np.array([x.get('translation',[0,0,0]) for x in s.nos],float); s.r=np.array([x.get('rotation',[0,0,0,1]) for x in s.nos],float); s.s=np.array([x.get('scale',[1,1,1]) for x in s.nos],float)
    def ac(s,i):
        a=s.j['accessors'][i]; v=s.j['bufferViews'][a['bufferView']]; T={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride',0); sz=np.dtype(T).itemsize*k
        if st and st!=sz: r=np.stack([np.frombuffer(s.b,T,k,o+st*i) for i in range(a['count'])])
        else: r=np.frombuffer(s.b,T,k*a['count'],o).reshape(-1,k)
        return r/{'i1':127,'u1':255,'<i2':32767,'<u2':65535}[T] if a.get('normalized') else r
class HD:
    def __init__(s,n,lod=2):
        s.d,s.k=CONJ[n]; s.esq=Glb(f'{A}/{s.d}/runtime/{s.d}_anims.glb'); m=Glb(f'{A}/{s.d}/runtime/{s.d}_lod{lod}.glb'); s.m=m
        sk=m.j['skins'][0]; s.ib=m.ac(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1).astype(float); s.jn=[s.esq.nomes.index(m.nomes[i]) for i in sk['joints']]
        V,T,J,W,U,o=[],[],[],[],[],0
        for me in m.j['meshes']:
            for p in me['primitives']:
                at=p['attributes']
                if 'JOINTS_0' not in at: continue
                v=m.ac(at['POSITION']); V.append(v); J.append(m.ac(at['JOINTS_0'])); W.append(m.ac(at['WEIGHTS_0'])); U.append(m.ac(at['TEXCOORD_0'])); T.append(m.ac(p['indices']).reshape(-1,3).astype(int)+o); o+=len(v)
        s.V=np.concatenate(V).astype(float); s.T=np.concatenate(T); s.J=np.concatenate(J).astype(int); s.W=np.concatenate(W).astype(float); s.W/=s.W.sum(1,keepdims=True); s.UV=np.concatenate(U)
        s.dono=np.array(s.jn)[s.J[np.arange(len(s.J)),s.W.argmax(1)]]
        s.rig=json.load(open(f'{A}/{s.d}/runtime/{s.d}_rig.json')); s.krig=json.load(open(f'{A}/{s.k}/runtime/{s.k}_rig.json'))
        w=s.krig['wheels']; wb=w['fl']['center'][2]-w['rl']['center'][2]; s.esc=73.75/wb*1.085*(.86 if n=='capivara' else 1); s.z=12.875
        s.i={n:i for i,n in enumerate(s.esq.nomes)}; s.clip={}
        for a in s.esq.j['animations']:
            c={}
            for ch in a['channels']:
                sm=a['samplers'][ch['sampler']]; c[(ch['target']['node'],ch['target']['path'])]=(s.esq.ac(sm['input']).ravel(),s.esq.ac(sm['output']).astype(float))
            s.clip[a['name']]=c
        s.ordem=[]; f=set()
        while len(s.ordem)<len(s.esq.pai):
            for i,p in enumerate(s.esq.pai):
                if i not in f and (p<0 or p in f): s.ordem.append(i); f.add(i)
        c2k=s.rig.get('crash_to_kart'); s.c2k=np.array(c2k,float).reshape(4,4).T if c2k else np.eye(4)
    def pose(s,clip,t=0.):
        T,R=s.esq.t.copy(),s.esq.r.copy()
        for (n,p),(k,v) in s.clip[clip].items():
            i=min(max(np.searchsorted(k,t)-1,0),len(k)-1); j=min(i+1,len(k)-1); f=0 if j==i else min(max((t-k[i])/(k[j]-k[i]),0),1)
            a,b=v[i],v[j]
            if p=='rotation' and a@b<0: b=-b
            x=a+(b-a)*f
            if p=='translation': T[n]=x
            elif p=='rotation': R[n]=x/np.linalg.norm(x)
        return T,quat_m(R)
    def globais(s,T,R):
        G=np.zeros((len(T),4,4))
        for i in s.ordem:
            L=np.eye(4); L[:3,:3]=R[i]*s.esq.s[i]; L[:3,3]=T[i]; p=s.esq.pai[i]; G[i]=L if p<0 else G[p]@L
        return G
    def pele(s,G):
        M=G[s.jn]@s.ib; H=np.c_[s.V,np.ones(len(s.V))]; P=np.einsum('vjab,vb->vja',M[s.J],H)
        return np.einsum('vj,vja->va',s.W,P)[:,:3]
    def cl(s,P):
        """espaço do piloto HD -> unidades do modelo clássico"""
        return (P@s.c2k[:3,:3].T+s.c2k[:3,3])*s.esc+[0,0,s.z]
