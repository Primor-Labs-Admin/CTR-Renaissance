"""exporta.py [destino] pilotos...: grava <dir>/runtime/<dir>.pose com as animações originais no esqueleto HD"""
import sys,struct,os
from ret import Fit
from retpe import *
KEYS=['pelvis','spine','chest','neck','head']+[f'{k}_{l}' for k in ('clavicle','upperarm','forearm','hand','thigh','shin','foot') for l in 'lr']
MODEL={'crash':['crashdance','crashselect','crashselect:1','crashlose'],'cortex':['cortexdance','cortexselect','cortexlose'],'tiny':['tinydance','tinyselect','tinylose'],'coco':['cocodance','cocoselect','cocolose'],'ngin':['ngindance','nginselect','nginlose'],'dingo':['dingodance','dingoselect'],'polar':['polarselect'],'pura':['puradance','puraselect'],'pinstripe':['pinstripedance'],'papu':['papudance'],'roo':['roodance'],'joe':['joedance'],'ntropy':['ntropydance','ntropylose'],'pen':['penguindance'],'fake':['fakedance']}
MODEL['capivara']=MODEL['ngin']
ERGUE_JOE=Ro.from_euler('y',-55,degrees=True).as_matrix()@swing(np.array([-2.,5,-13]),np.array([-2.,13,-3]))
def quat(R): return Ro.from_matrix(R).as_quat()
def cadeia(L):
    """quaternions contínuos no tempo"""
    for a,b in zip(L,L[1:]):
        for k in b:
            if a[k][1]@b[k][1]<0: b[k]=(b[k][0],-b[k][1],b[k][2])
    return L
def bloco(L): return b''.join(struct.pack('<8f',*q[k][0],*q[k][1],q[k][2]) for q in cadeia(L) for k in q)
CAUDA={'dingo':'tail_1','pura':'tail_1','pinstripe':'tail1','roo':'tail1','joe':'tail1','fake':'tail1'}
def linha(P,R,X,K=KEYS): return {k:(P[k],quat(R[k]),X.get(k,1.)) for k in K}
def exporta(n,dest):
    C=[]; eixo={}; f=Fit(n); j=0; ca=CAUDA.get(n); K=KEYS+([ca] if ca else [])
    def cor(P,R,G,e,i): # a cauda sai do corpo como na pose livre
        if ca and ca not in P: P[ca]=G[i][:3,3]; R[ca]=G[i][:3,:3]/e
    for i,a in enumerate(modelo(f.c)['anim']):
        L=[];st=[]
        for k in range(len(a[2])):
            P,R=f.pose(j); f.globais(P,R)
            if ca: # no kart a cauda fica no banco, como na pose sentada (não atravessa o motor)
                g0=f.G0[f.h.i[ca]]; pv=f.G0[f.h.i['pelvis']][:3,3]; P[ca]=g0[:3,3]+(P['pelvis']-pv)*[1,1,.35]; R[ca]=g0[:3,:3]
                if n=='joe': P[ca]=P[ca]+np.array([0,9,2])/f.h.esc; R[ca]=ERGUE_JOE@R[ca] # cauda longa: enrolada no banco, sem atravessar o piso
            L.append(linha(P,R,f.X,K)); st.append(f.ang); j+=1
        C.append((f'race.{i}',f.esc,st,bloco(L)))
    eixo.update(f.eixo)
    for m in MODEL[n]:
        s=Pe(m,n if n=='capivara' else None); s.ajusta(); j=0
        for g in s.G:
            nome,_,h=g.partition(':')
            for i,a in enumerate(modelo(g)['anim']):
                L=[]
                for k in range(len(a[2])):
                    P,R=s.pose(j); G=s.globais(P,R); cor(P,R,G,s.e,s.h.i.get(ca)); L.append(linha(P,R,s.X,K)); j+=1
                C.append((f'{nome}.{h or 0}.{i}',s.e,[0.]*len(L),bloco(L)))
        assert j==len(s.F),(m,j,len(s.F))
        for k,v in s.eixo.items(): eixo.setdefault(k,v)
        if m=='penguindance': # rodopio (o original troca por um borrão): braços abertos, girando
            q=np.argmax([np.ptp(s.O['F'][f,:,0]) if s.O['A'][f,:,1].min()<8 else 0 for f in range(len(s.F))]); P,R=s.pose(q); L=[]
            for a in np.linspace(0,2*np.pi,25):
                Y=Ro.from_euler('y',a).as_matrix(); c=np.array([P['pelvis'][0],0,P['pelvis'][2]]); L.append(linha({k:Y@(P[k]-c) for k in P},{k:Y@R[k] for k in R},s.X,K))
            C.append(('penguindance.1.0',s.e,[0.]*25,bloco(L)))
    b=b'RPS1'+struct.pack('<2I3f',len(K),len(C),*f.vol)
    for k in K: b+=k.encode().ljust(24,b'\0')+struct.pack('<3f',*eixo.get(k,(0,0,0)))
    for nome,e,st,bl in C: b+=nome.encode().ljust(40,b'\0')+struct.pack('<If',len(st),e)+struct.pack(f'<{len(st)}f',*st)+bl
    d=HD(n).d; p=f'{dest}/{d}/runtime/{d}.pose'; os.makedirs(os.path.dirname(p),exist_ok=True); assert np.isfinite(np.frombuffer(b''.join(c[3] for c in C),'<f4')).all(); open(p,'wb').write(b); print(p,len(C),'clipes',len(b)//1024,'KB',flush=True)
if __name__=='__main__':
    for n in sys.argv[2:]: exporta(n,sys.argv[1])
