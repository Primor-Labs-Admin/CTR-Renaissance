"""Leva a pose de cada quadro clássico para o esqueleto HD."""
from marcos import *; from hd import *
from scipy.spatial.transform import Rotation as Ro
nz=lambda v:v/max(np.linalg.norm(v),1e-9)
def base(x,y):
    """base ortonormal: x exato, y aproximado"""
    x=nz(x); z=nz(np.cross(x,y)); return np.stack([x,np.cross(z,x),z],1)
def swing(a,b):
    a,b=nz(a),nz(b); v=np.cross(a,b); c=a@b
    if c<-.9999: return Ro.from_rotvec(np.pi*nz(np.cross(a,[1,.1,.2]))).as_matrix()
    K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); return np.eye(3)+K+K@K/(1+c)
def meio(A,B,f):
    r=Ro.from_matrix(A.T@B).as_rotvec(); return A@Ro.from_rotvec(r*f).as_matrix()
def torcao(R,eixo):
    """ângulo de torção de R em volta do eixo"""
    q=Ro.from_matrix(R).as_quat(); a=2*np.arctan2(q[:3]@eixo,q[3]); return (a+np.pi)%(2*np.pi)-np.pi
def rig2(P,Q):
    a,b=P.mean(0),Q.mean(0); U,_,V=np.linalg.svd((P-a).T@(Q-b)); D=np.diag([1,1,np.sign(np.linalg.det(V.T@U.T))]); R=V.T@D@U.T; return R,b-R@a
def dois(a,alvo,L1,L2,polo,folga=(.8,1.3)):
    """junta do meio e fim: comprimentos L1,L2; estica até a folga antes de desistir do alvo"""
    d=np.linalg.norm(alvo-a); u=nz(alvo-a); k=1.
    if d>(L1+L2)*.985: k=min(d/((L1+L2)*.985),folga[1])
    L1,L2=L1*k,L2*k; d=np.clip(d,abs(L1-L2)*1.02+1e-6,(L1+L2)*.999); p=polo-u*(polo@u); p=nz(p); c=np.clip((L1*L1+d*d-L2*L2)/(2*L1*d),-1,1); return a+u*L1*c+p*L1*np.sqrt(1-c*c),a+u*d
import json,os
ESCK=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'esck.json')))
class Fit:
    def __init__(s,nome,vol=None):
        s.n=nome; s.c='ngin' if nome=='capivara' else nome; s.h=h=HD(nome); s.F,s.T,s.C,s.P,s.cab=marcos(s.c)
        s.G0=G=h.globais(*h.pose('sit_idle')); s.bind=np.linalg.inv(h.ib); s.B={h.jn[i]:s.bind[i] for i in range(len(h.jn))}
        s.k=h.esc; j=s.J=lambda k,G=G:G[h.i[k]][:3,3]
        s.inv=lambda p:(np.asarray(p)-[0,0,h.z])/h.esc
        V=h.pele(G); Vc=h.cl(V); s.V0=V
        S=s.inv(s.P['S']); E=s.inv(s.P['E']); M=s.inv(s.P['M']); s.S,s.E,s.M=S,E,M
        hs=(j('upperarm_l')+j('upperarm_r'))/2; b=lambda a,c:np.linalg.norm(j(a)-j(c))
        larg=np.linalg.norm(S[10,0]-S[10,1])/b('upperarm_l','upperarm_r'); br=(np.linalg.norm(S[10]-E[10],axis=1).mean()+np.linalg.norm(E[10]-M[10],axis=1).mean())/(b('upperarm_l','forearm_l')+b('forearm_l','grip_l'))
        alt=(s.F[10][:,1].max()-16)/(Vc[:,1].max()-20)
        s.esc=float(np.clip((alt*alt*larg*br)**.25,.68,1.6)); s.raz=(alt,larg,br); s.eixo={}; s.esc*=ESCK.get(nome,1.)
        ax=nz(np.array(h.rig['steering']['wheel_axis_toward_driver'])); gm=(np.array(h.rig['steering']['grip_rest_l'])+h.rig['steering']['grip_rest_r'])/2
        s.vol=ax*np.clip((M[10].mean(0)-gm)@ax*h.esc,0,8.)/h.esc
        s.D=np.clip(gm+s.vol-M[10].mean(0),[0,-2/h.esc,-3/h.esc],[0,10/h.esc,8/h.esc]); s.S,s.E,s.M=S,E,M=S+s.D,E+s.D,M+s.D
        s.inc_cab=np.radians({'joe':32}.get(nome,0))
        pv=G[h.i['pelvis']][:3,3]; Sn=S[10].mean(0); Lt=np.linalg.norm(hs-pv)*s.esc*.97; dz=np.clip(.7*((Sn-hs)[2]),-9/h.esc,3/h.esc); dd=Sn-pv-[0,0,dz]; dy=dd[1]-np.sqrt(max(Lt**2-dd[2]**2,(.5*Lt)**2)); s.pelve=np.array([0,np.clip(dy,-9/h.esc,12/h.esc),dz])
    def pose(s,f):
        """globais (posição, rotação) de cada junta no quadro f; escala única s.esc"""
        h=s.h; i=h.i; e=s.esc; G0=s.G0; g=lambda k:G0[i[k]]; P={};R={};X={};vol=s.vol; pelve=s.pelve
        S,E,M=s.S,s.E,s.M
        # tronco
        q0=s.inv([0,14,-4])+s.D; Sm=S[f].mean(0); Sn=S[10].mean(0)
        def bt(ff): return base(S[ff,0]-S[ff,1],S[ff].mean(0)-q0)
        Dt=bt(f)@bt(10).T
        hs=(g('upperarm_l')[:3,3]+g('upperarm_r')[:3,3])/2; pv=g('pelvis')[:3,3]; Lt=np.linalg.norm(hs-pv)*e
        pn=pv+pelve; u=nz(hs-pv)
        # inclinação neutra: a linha bacia-ombros do HD passa a ter a direção bacia-ombros nova
        inc=swing(u,Sn-pn); Rc=Dt@inc
        P['pelvis']=pn; R['pelvis']=meio(np.eye(3),Rc,.25)@g('pelvis')[:3,:3]
        ch=g('chest')[:3,3]; P['chest']=Sm-Rc@(hs-ch)*e; R['chest']=Rc@g('chest')[:3,:3]
        t=np.linalg.norm(g('spine')[:3,3]-pv)/np.linalg.norm(ch-pv); P['spine']=P['pelvis']*(1-t)+P['chest']*t; R['spine']=meio(R['pelvis']@g('pelvis')[:3,:3].T,Rc,.6)@g('spine')[:3,:3]
        # cabeça
        Rh,th=rig2(s.F[10][s.cab],s.F[f][s.cab]); hj=g('head')[:3,3]
        N0=Sn+inc@(hj-hs)*e*[1,1,1]+s.dcab if hasattr(s,'dcab') else Sn+inc@(hj-hs)*e
        Nf=s.inv(Rh@((N0-s.D)*h.esc+[0,0,h.z])+th)+s.D
        P['head']=Nf; R['head']=Rh@Ro.from_rotvec([s.inc_cab,0,0]).as_matrix()@g('head')[:3,:3]
        nk=g('neck')[:3,3]; t=np.linalg.norm(nk-hs)/max(np.linalg.norm(hj-hs),1e-6); P['neck']=Sm+Rc@(nk-hs)*e; P['neck']=P['neck']+(Nf-(Sm+Rc@(hj-hs)*e))*min(t,1)*.6; R['neck']=meio(Rc,Rh,.5)@g('neck')[:3,:3]
        # volante e mãos
        st=h.rig['steering']; wc=np.array(st['wheel_center'])+vol; ax=nz(np.array(st['wheel_axis_toward_driver']))
        Ma=M[f,0]-M[f,1]; M0=M[10,0]-M[10,1]; a0=M0-ax*(M0@ax); a1=Ma-ax*(Ma@ax); ang=np.arctan2(np.cross(a0,a1)@ax,a0@a1); W=Ro.from_rotvec(ax*ang).as_matrix(); s.ang=ang
        for si,l in enumerate('lr'):
            B=s.B; bi=lambda k:B[i[f'{k}_{l}']]; cl=f'clavicle_{l}'
            P[cl]=P['chest']+Rc@(g(cl)[:3,3]-ch)*e; 
            d0=g(f'upperarm_{l}')[:3,3]-g(cl)[:3,3]; R[cl]=swing(Rc@d0,S[f,si]-P[cl])@Rc@g(cl)[:3,:3]
            gr=wc+W@(np.array(st[f'grip_rest_{l}'])-st['wheel_center']); hd0=g(f'hand_{l}'); off=(g(f'grip_{l}')[:3,3]-hd0[:3,3])*e
            L1=np.linalg.norm(bi('forearm')[:3,3]-bi('upperarm')[:3,3])*e; L2=np.linalg.norm(bi('hand')[:3,3]-bi('forearm')[:3,3])*e
            Rh_=W; pul=gr-Rh_@off; A=S[f,si]
            # cotovelo do original, corrigido pela diferença entre a mão clássica e a mão no volante HD
            Ea=E[f,si]+.3*(gr-M[f,si]); polo=Ea-A; l1,l2=L1,L2; L1=np.clip(np.linalg.norm(Ea-A),.8*l1,1.45*l1); L2=np.clip(np.linalg.norm(pul-Ea),.8*l2,1.45*l2); u=nz(pul-A)
            # gira a mão um pouco na direção do antebraço
            el,wr=dois(A,pul,L1,L2,polo); fdir=nz(wr-el); h0=nz(W@off); ang_=np.arccos(np.clip(fdir@h0,-1,1)); lim=np.radians(50)
            if ang_>lim: Rh_=meio(np.eye(3),swing(h0,fdir),1-lim/ang_)@W; pul=gr-Rh_@off; el,wr=dois(A,pul,L1,L2,Ea-A)
            P[f'upperarm_{l}'],P[f'forearm_{l}'],P[f'hand_{l}']=A,el,wr; X[f'upperarm_{l}']=np.linalg.norm(el-A)/l1; X[f'forearm_{l}']=np.linalg.norm(wr-el)/l2
            Bc=B[i['chest']][:3,:3]; Ru=Rc@g('chest')[:3,:3]@Bc.T@bi('upperarm')[:3,:3]; du=Rc@g('chest')[:3,:3]@Bc.T@(bi('forearm')[:3,3]-bi('upperarm')[:3,3]); Q=swing(du,el-A); Ru=Q@Ru
            df=Ru@bi('upperarm')[:3,:3].T@(bi('hand')[:3,3]-bi('forearm')[:3,3]); Rf=swing(df,wr-el)@Ru@bi('upperarm')[:3,:3].T@bi('forearm')[:3,:3]
            RH=Rh_@hd0[:3,:3]
            esp=Rf@bi('forearm')[:3,:3].T@bi('hand')[:3,:3]; tw=torcao(RH@esp.T,fdir); s.tw=tw; Rf=Ro.from_rotvec(fdir*tw*.5).as_matrix()@Rf
            R[f'upperarm_{l}'],R[f'forearm_{l}'],R[f'hand_{l}']=Ru,Rf,RH
            # pernas: pé e joelho neutros do kart HD, com o movimento do original
            th,sh,ft=(g(f'{k}_{l}') for k in ('thigh','shin','foot')); hip=P['pelvis']+R['pelvis']@g('pelvis')[:3,:3].T@(th[:3,3]-pv)*e
            dA=(s.P['A'][f,si]-s.P['A'][10,si])/h.esc if 'A' in s.P else np.zeros(3); dK=(s.P['K'][f,si]-s.P['K'][10,si])/h.esc if 'K' in s.P else dA*.5
            L1=np.linalg.norm(sh[:3,3]-th[:3,3])*e; L2=np.linalg.norm(ft[:3,3]-sh[:3,3])*e
            kn,an=dois(hip,ft[:3,3]+dA,L1,L2,sh[:3,3]+dK-hip,(1,1.1)); P[f'thigh_{l}'],P[f'shin_{l}'],P[f'foot_{l}']=hip,kn,an
            Q=swing(sh[:3,3]-th[:3,3],kn-hip); R[f'thigh_{l}']=Q@th[:3,:3]; Q2=swing(Q@(ft[:3,3]-sh[:3,3]),an-kn)@Q; R[f'shin_{l}']=Q2@sh[:3,:3]
            Rp=np.eye(3)
            if 'T' in s.P and 'A' in s.P: Rp=swing(s.P['T'][10,si]-s.P['A'][10,si],s.P['T'][f,si]-s.P['A'][f,si])
            R[f'foot_{l}']=Rp@ft[:3,:3]
        s.X=X; return P,R
    def globais(s,P,R):
        """completa as juntas secundárias com a pose sentada"""
        h=s.h; T0,R0=h.pose('sit_idle'); G=np.zeros((len(T0),4,4)); e=s.esc; Tl,Rl=T0.copy(),R0.copy()
        for i in h.ordem:
            n=h.esq.nomes[i]; p=h.esq.pai[i]; Gp=np.diag([e,e,e,1.]) if p<0 else G[p]
            if n in P:
                M=np.eye(4); M[:3,:3]=R[n]*e; M[:3,3]=P[n]; L=np.linalg.inv(Gp)@M; Tl[i]=L[:3,3]; Rl[i]=L[:3,:3]
            elif p<0: Tl[i]=0; Rl[i]=np.eye(3)
            L=np.eye(4); L[:3,:3]=Rl[i]; L[:3,3]=Tl[i]; G[i]=Gp@L
        for n,x in s.X.items():      # estica o osso só no próprio eixo
            i=h.i[n]; f=h.i[{'upperarm':'forearm','forearm':'hand'}[n[:-2]]+n[-2:]]; b=s.B[i]; a=nz(b[:3,:3].T@(s.B[f][:3,3]-b[:3,3])); s.eixo[n]=a; G[i][:3,:3]=G[i][:3,:3]@(np.eye(3)+(x-1)*np.outer(a,a))
        return G,Tl,Rl
_K={}
def kart(h):
    if h.k in _K: return _K[h.k]
    m=Glb(f'{A}/{h.k}/runtime/{h.k}_lod3.glb'); V,T,o=[],[],0; G=np.zeros((len(m.nos),4,4)); 
    def rec(i,Gp):
        nonlocal o
        L=np.eye(4); L[:3,:3]=quat_m(m.r[i])*m.s[i]; L[:3,3]=m.t[i]; g=Gp@L
        if 'mesh' in m.nos[i]:
            for p in m.j['meshes'][m.nos[i]['mesh']]['primitives']:
                v=m.ac(p['attributes']['POSITION'])@g[:3,:3].T+g[:3,3]; V.append((v,m.nomes[i])); T.append(m.ac(p['indices']).reshape(-1,3).astype(int)+o); o+=len(v)
        for c in m.nos[i].get('children',[]): rec(c,g)
    for i,p in enumerate(m.pai):
        if p<0: rec(i,np.eye(4))
    _K[h.k]=(np.concatenate([v for v,_ in V]),np.concatenate(T),sum([[n]*len(v) for v,n in V],[])); return _K[h.k]
_tex={}
def corhd(h):
    if h.d not in _tex:
        import glob; f=[p for p in glob.glob(f'{A}/{h.d}/textures/*') if 'ase' in p.lower() or 'albedo' in p.lower() or 'color' in p.lower()]
        t=np.asarray(Image.open(sorted(f)[0]).convert('RGB').resize((512,512))); uv=h.UV[h.T].mean(1)%1; _tex[h.d]=t[(uv[:,1]*511).astype(int),(uv[:,0]*511).astype(int)].astype(float)
    return _tex[h.d]
if __name__=='__main__':
    import os
    S=300; N=sys.argv[2:]; Q=[(10,0),(10,90),(0,0),(0,90),(24,150),(36,30)]; im=Image.new('RGB',(S*6,S*2*len(N)))
    for r,n in enumerate(N):
        s=Fit(n); h=s.h; print(n,'escala',round(s.esc,2),'altura,largura,braço',np.round(s.raz,2)); KV,KT,KN=kart(h); KV=KV+np.array([s.vol if n=='steering_wheel' else np.zeros(3) for n in KN]); KV=h.cl(KV); print('D',np.round(s.D*h.esc,1),'pelve',np.round(s.pelve*h.esc,1),'volante',np.round(s.vol*h.esc,1)); cor=corhd(h)
        al=s.F[10][:,1].max(); b=(0,al/2,max(al*.62,64)); mv=np.linalg.norm(s.F-s.F[10],axis=2).max(0); l=modelo(s.c)
        for c,(f,y) in enumerate(Q):
            P,R=s.pose(f); G,_,_=s.globais(P,R); V=h.cl(h.pele(G)); 
            VV=np.r_[V,KV]; TT=np.r_[h.T,KT+len(V)]; CC=np.r_[cor,np.full((len(KT),3),110.)]
            pt=[(s.P[k][f,q]+s.D*h.esc,co) for k,co in zip('SEM',('red','yellow','lime')) for q in (0,1)]
            ptc=[(s.P[k][f,q],co) for k,co in zip('SEM',('red','yellow','lime')) for q in (0,1)]
            im.paste(desenho(s.F[f],s.T,s.C,rot(y,10),b,S,pontos=ptc),(c*S,2*r*S)); im.paste(desenho(VV,TT,CC,rot(y,10),b,S,pontos=pt),(c*S,(2*r+1)*S))
    im.save(sys.argv[1])
