"""Pose dos modelos clássicos em pé no esqueleto HD (unidades do modelo clássico)."""
from pe import *
import os
BRACO_NOVO=os.environ.get('BRACO_NOVO','coco,crash,cortex,ngin,pinstripe,ntropy').split(',')
RMAX=1.9; JUNTO={'cocodance':(1,)}                                 # lados que ficam junto do corpo
APOIA={'cocodance':(0,)}                                             # malha: lados (0 esquerdo, 1 direito) que apoiam a mão na cintura
class Pe:
    def __init__(s,malha_,hd=None):
        s.m=malha_; s.d=d=P0[malha_]; s.h=h=HD(hd or d['p']); s.G,s.F,s.l,s.O=marcas(malha_); O=s.O
        s.T0,s.R0=h.pose('stand_idle'); s.G0=G=h.globais(s.T0,s.R0); s.bind=np.linalg.inv(h.ib); s.B={h.jn[i]:s.bind[i] for i in range(len(h.jn))}
        i=h.i; j=lambda k:G[i[k]][:3,3]; D=lambda a,b:np.linalg.norm(j(a)-j(b)); c=lambda a,b:np.linalg.norm(O[a]-O[b],axis=2).mean()
        q=d['q']; V=h.pele(G); s.chao=V[:,1].min()
        s.quad=d['p'] in('polar','pura')
        Sm=O['S'].mean(1); Hm=O['H'].mean(1); tr=np.linalg.norm(Sm-Hm,axis=1).mean()/np.linalg.norm((j('upperarm_l')+j('upperarm_r')-j('thigh_l')-j('thigh_r'))/2)
        la=np.linalg.norm(O['S'][:,0]-O['S'][:,1],axis=1).mean()/D('upperarm_l','upperarm_r'); pe=(c('H','K')+c('K','A'))/(D('thigh_l','shin_l')+D('shin_l','foot_l')); R=[tr,la,pe]
        if 'E' in O: R.append((c('S','E')+c('E','W'))/(D('upperarm_l','forearm_l')+D('forearm_l','hand_l')))
        # tamanho total na vertical (pose de referência em pé)
        F=s.F; alt=np.sort(np.ptp(F[:,:,1],axis=1))[-1]; R.append(np.ptp(F[q][:,1])/np.ptp(V[:,1]))
        s.raz=R; s.e=float(np.exp(np.mean(np.log(R)))) 
        s.e=float(np.clip(s.e,.0,R[-1]*1.12)) if not s.quad and malha_ not in('crashlose','cocolose','roodance') else s.e
        s.novo='E' in O and (d['p'] in BRACO_NOVO)
        if s.novo: s.corpo(); s.bracos()
    def tronco(s,f):
        O=s.O; g=lambda k:s.G0[s.h.i[k]]; S,H=O['S'][f],O['H'][f]; Sm,Hm=S.mean(0),H.mean(0)
        hs=(g('upperarm_l')[:3,3]+g('upperarm_r')[:3,3])/2; hh=(g('thigh_l')[:3,3]+g('thigh_r')[:3,3])/2
        up0=hs-hh; bt0=base(g('upperarm_l')[:3,3]-g('upperarm_r')[:3,3],up0); bp0=base(g('thigh_l')[:3,3]-g('thigh_r')[:3,3],up0); up=(Sm+O['N'][f])/2-Hm
        return base(S[0]-S[1],up)@bt0.T,base(H[0]-H[1],up)@bp0.T,Hm,hh
    def corpo(s):
        """meia largura e meia profundidade do tronco HD por altura (a mão encosta por fora, não entra)"""
        h=s.h; i=h.i; V=h.pele(s.G0); hh=(s.G0[i['thigh_l']][:3,3]+s.G0[i['thigh_r']][:3,3])/2; m=np.isin(h.dono,[i[k] for k in ('pelvis','spine','chest','thigh_l','thigh_r') if k in i]); P=V[m]-hh; s.fx=[]
        y=np.linspace(P[:,1].min(),P[:,1].max(),14); d=y[1]-y[0]; y=np.array([a for a in y if (abs(P[:,1]-a)<d).any()]); s.cy=y; s.cx=np.array([np.percentile(abs(P[abs(P[:,1]-a)<d,0]),96) for a in y]); z=[P[abs(P[:,1]-a)<d,2] for a in y]; s.z0=np.array([np.percentile(q,3) for q in z]); s.z1=np.array([np.percentile(q,97) for q in z])
    def fora(s,p,Rp,Hm,folga):
        """empurra o ponto para fora da elipse do tronco"""
        q=Rp.T@(p-Hm)/s.e; y=q[1]
        if y<s.cy[0] or y>s.cy[-1]: return p
        a=np.interp(y,s.cy,s.cx)+folga; z0,z1=np.interp(y,s.cy,s.z0),np.interp(y,s.cy,s.z1); c=(z0+z1)/2; b=(z1-z0)/2+folga; r=np.hypot(q[0]/a,(q[2]-c)/b)
        if r>=1: return p
        u=np.array([q[0]/a,(q[2]-c)/b])+[np.sign(q[0])*.25,0]; u/=np.hypot(*u); return Hm+Rp@np.array([u[0]*a,y,c+u[1]*b])*s.e
    def quadril(s,W,Rp,Hm,si,lg):
        """mão apoiada na cintura: quando o punho clássico encosta no tronco, apoia no lado do quadril HD (não na barriga). Devolve peso, punho e direção da mão"""
        q=Rp.T@(W-Hm)/s.e; y=np.clip(q[1],s.cy[0],s.cy[-1]); a=np.interp(y,s.cy,s.cx); z0,z1=np.interp(y,s.cy,s.z0),np.interp(y,s.cy,s.z1); c=(z0+z1)/2; b=(z1-z0)/2; sg=1. if si==0 else -1.
        r=np.hypot(q[0]/a,(q[2]-c)/b); t=np.clip((RMAX-r)/.7,0,1); s.rq.append(round(float(r),2)); k=t*t*(3-2*t)
        return k,Hm+Rp@np.array([sg*(a+.62*lg),y+.42*lg,c-.10*b])*s.e,nz(Rp@np.array([-sg*.70,-.40,.60]))
    def bracos(s):
        """braços do modelo clássico no esqueleto HD: o plano do cotovelo dá a torção; a direção da mão é filtrada no tempo"""
        h=s.h; O=s.O; e=s.e; nf=len(s.F); g=lambda k:s.G0[h.i[k]]; s.arm=[[None,None] for _ in range(nf)]; Tr=[s.tronco(f) for f in range(nf)]
        s.rq=[]
        def liso(A,sg=1.6):
            k=np.arange(-5,6); w=np.exp(-.5*(k/sg)**2); w/=w.sum(); B=np.concatenate([np.repeat(A[:1],5,0),A,np.repeat(A[-1:],5,0)]); return np.stack([np.convolve(B[:,c],w,'valid') for c in range(3)],1)
        for si,l in enumerate('lr'):
            pu,pf,ph=(g(k+l)[:3,3] for k in ('upperarm_','forearm_','hand_')); pg=g('grip_'+l)[:3,3] if 'grip_'+l in h.i else ph+(ph-pf)*.3; d1,d2=nz(pf-pu),nz(ph-pf); n0=np.cross(d1,d2); assert np.linalg.norm(n0)>.05,(s.m,n0)
            n0=nz(n0); l1=np.linalg.norm(pf-pu)*e; l2=np.linalg.norm(ph-pf)*e; lg=np.linalg.norm(pg-ph); A=[]; N=[]; M=[]
            for f in range(nf):
                S,E,W,Fi=(O[k][f][si] for k in 'SEWF'); Rc,Rp,Hm,_=Tr[f]; Rp=meio(Rp,Rc,.85) if s.m in APOIA else Rp; W2=s.fora(W,Rp,Hm,.35*lg); kq=0.
                if s.m in APOIA and si in APOIA[s.m]: kq,Wq,Dq=s.quadril(W,Rp,Hm,si,lg); W2=W2*(1-kq)+Wq*kq
                if si in JUNTO.get(s.m,()):                                    # braço caído: não abre mais que o do original pede
                    q=Rp.T@(W2-Hm)/e; sg=1. if si==0 else -1.; lim=np.interp(np.clip(q[1],s.cy[0],s.cy[-1]),s.cy,s.cx)+.42*lg
                    if q[1]<s.cy[-1]*.75 and q[0]*sg>lim: q[0]=sg*(lim+(q[0]*sg-lim)*.25); W2=Hm+Rp@q*e
                L1=np.clip(np.linalg.norm(E-S),.7*l1,1.45*l1); L2=np.clip(np.linalg.norm(W2-E),.7*l2,1.45*l2); el,wr=dois(S,W2,L1,L2,E-S,(1,1.15)); A.append((S,el,wr))
                a,b=nz(el-S),nz(wr-el); n=np.cross(a,b)+.25*(swing(Rc@d1,a)@Rc@n0); N.append(Rc.T@n); M.append(base(b,n).T@nz(nz(Fi-W)*(1-kq)+(Dq*kq if kq else 0)))
            N,M=liso(np.array(N)),liso(np.array(M),2.2)
            for f in range(nf):
                S,el,wr=A[f]; Rc,Rp,Hm,_=Tr[f]; Rp=meio(Rp,Rc,.85) if s.m in APOIA else Rp; n=Rc@N[f]; b=wr-el; Bu=base(el-S,n); n1=nz(Bu[:,1]); Ru=base(el-S,n1)@base(d1,n0).T; Rf=base(b,n1)@base(d2,n0).T; hd=nz(Rf@(pg-ph)); w=nz(base(b,n1)@M[f]); w=nz(s.fora(wr+w*lg*e*1.6,Rp,Hm,.35*lg)-wr)
                a=np.arccos(np.clip(hd@w,-1,1)); lim=np.radians(50); SW=swing(hd,w); SW=SW if a<lim else meio(np.eye(3),SW,lim/a)
                s.arm[f][si]=(S,el,wr,Ru@g('upperarm_'+l)[:3,:3],Rf@g('forearm_'+l)[:3,:3],SW@Rf@g('hand_'+l)[:3,:3],np.linalg.norm(el-S)/l1,np.linalg.norm(wr-el)/l2)
    def pose(s,f):
        h=s.h; i=h.i; G0=s.G0; g=lambda k:G0[i[k]]; e=s.e; O=s.O; P={};R={};X={}
        S,H=O['S'][f],O['H'][f]; Sm,Hm=S.mean(0),H.mean(0); N=O['N'][f]
        hs=(g('upperarm_l')[:3,3]+g('upperarm_r')[:3,3])/2; hh=(g('thigh_l')[:3,3]+g('thigh_r')[:3,3])/2; pv=g('pelvis')[:3,3]; ch=g('chest')[:3,3]
        up0=hs-hh; bt0=base(g('upperarm_l')[:3,3]-g('upperarm_r')[:3,3],up0); bp0=base(g('thigh_l')[:3,3]-g('thigh_r')[:3,3],up0)
        up=(Sm+N)/2-Hm; Rc=base(S[0]-S[1],up)@bt0.T; Rp=base(H[0]-H[1],up)@bp0.T
        P['pelvis']=Hm+Rp@(pv-hh)*e; R['pelvis']=Rp@g('pelvis')[:3,:3]; P['chest']=Sm-Rc@(hs-ch)*e; R['chest']=Rc@g('chest')[:3,:3]
        t=np.linalg.norm(g('spine')[:3,3]-pv)/np.linalg.norm(ch-pv); P['spine']=P['pelvis']*(1-t)+P['chest']*t; R['spine']=meio(Rp,Rc,t)@g('spine')[:3,:3]
        # cabeça: giro do grupo clássico; lugar pela base do crânio, com o pescoço HD
        y,p=np.radians(s.d['f']); Rf=Ro.from_euler('YX',[y,p]).as_matrix(); Rh=O['cab'][f][0]@Rf; hj=g('head')[:3,3]; nk=g('neck')[:3,3]
        Rb=O['cab'][f][0]@O['cab'][s.d['q']][0].T
        L=np.linalg.norm(hj-hs)*e; J=O['J'][f]; u=J-Sm; dd=np.clip(np.linalg.norm(u),L*.85,L*(1.45 if s.d['p'] not in('roo','joe') else 2.2)); P['head']=Sm+nz(u)*dd
        R['head']=Rh@g('head')[:3,:3]; t=np.linalg.norm(nk-hs)/max(np.linalg.norm(hj-hs),1e-6); n0=Sm+Rc@(nk-hs)*e; P['neck']=n0+(P['head']-(Sm+Rc@(hj-hs)*e))*min(t,1)*.6; R['neck']=meio(Rc,Rh,.5)@g('neck')[:3,:3]
        B=s.B; bi=lambda k:B[i[k]]; Bc=bi('chest')[:3,:3]
        for si,l in enumerate('lr'):
            cl=f'clavicle_{l}'; ua,fa,ha=f'upperarm_{l}',f'forearm_{l}',f'hand_{l}'; P[cl]=P['chest']+Rc@(g(cl)[:3,3]-ch)*e; R[cl]=swing(Rc@(g(ua)[:3,3]-g(cl)[:3,3]),S[si]-P[cl])@Rc@g(cl)[:3,:3]
            if 'E' not in O:
                Q=R[cl]@g(cl)[:3,:3].T
                for k in (ua,fa,ha): P[k]=S[si]+Q@(g(k)[:3,3]-g(ua)[:3,3])*e; R[k]=Q@g(k)[:3,:3]
            elif s.novo: P[ua],P[fa],P[ha],R[ua],R[fa],R[ha],X[ua],X[fa]=s.arm[f][si]
            else:
                E,W,Fi=O['E'][f][si],O['W'][f][si],O['F'][f][si]; l1=np.linalg.norm(bi(fa)[:3,3]-bi(ua)[:3,3])*e; l2=np.linalg.norm(bi(ha)[:3,3]-bi(fa)[:3,3])*e
                L1=np.clip(np.linalg.norm(E-S[si]),.7*l1,1.45*l1); L2=np.clip(np.linalg.norm(W-E),.7*l2,1.45*l2); el,wr=dois(S[si],W,L1,L2,E-S[si],(1,1.15))
                X[ua]=np.linalg.norm(el-S[si])/l1; X[fa]=np.linalg.norm(wr-el)/l2; P[ua],P[fa],P[ha]=S[si],el,wr
                D=Rc@g('chest')[:3,:3]@Bc.T; Ru=swing(D@(bi(fa)[:3,3]-bi(ua)[:3,3]),el-S[si])@D; Q=swing(Ru@(bi(ha)[:3,3]-bi(fa)[:3,3]),wr-el)@Ru
                hd=Q@(bi(f'grip_{l}')[:3,3]-bi(ha)[:3,3]) if i.get(f'grip_{l}') in B else Q@(bi(ha)[:3,3]-bi(fa)[:3,3]); w=nz(Fi-W); a=np.arccos(np.clip(nz(hd)@w,-1,1)); lim=np.radians(80); SW=swing(hd,w); SW=SW if a<lim else meio(np.eye(3),SW,lim/a)
                R[ua]=Ru@bi(ua)[:3,:3]; R[fa]=Q@bi(fa)[:3,:3]; R[ha]=SW@Q@bi(ha)[:3,:3]
            th,sh,ft=f'thigh_{l}',f'shin_{l}',f'foot_{l}'; K,A,T=(O[k][f][si] for k in 'KAT'); q=s.d['q']
            hip=P['pelvis']+Rp@(g(th)[:3,3]-pv)*e; l1=np.linalg.norm(g(sh)[:3,3]-g(th)[:3,3])*e; l2=np.linalg.norm(g(ft)[:3,3]-g(sh)[:3,3])*e
            # altura do tornozelo HD sobre a sola
            at=T-A; at0=g(f'toe_{l}')[:3,3]-g(ft)[:3,3]; at0=at0*[1,.2,1]; sola=min(O['T'][:,:,1].min(),O['A'][:,:,1].min()) ; Fr=base(np.cross(K-A,at),K-A)@base(np.cross(g(sh)[:3,3]-g(ft)[:3,3],at0),g(sh)[:3,3]-g(ft)[:3,3]).T
            Fr=swing(Fr@at0,at*[1,1,1])@Fr
            tA=(g(ft)[1,3]-s.chao)*e; cA=s.hA if hasattr(s,'hA') else 0; n=Fr@[0,1,0]; an=A+n*(tA-cA)
            kn,an=dois(hip,an,np.clip(np.linalg.norm(K-hip),.8*l1,1.35*l1),np.clip(np.linalg.norm(an-K),.8*l2,1.35*l2),K-hip,(1,1.2)); X[th]=np.linalg.norm(kn-hip)/l1; X[sh]=np.linalg.norm(an-kn)/l2
            P[th],P[sh],P[ft]=hip,kn,an; Q=swing(Rp@(g(sh)[:3,3]-g(th)[:3,3]),kn-hip)@Rp; R[th]=Q@g(th)[:3,:3]; Q=swing(Q@(g(ft)[:3,3]-g(sh)[:3,3]),an-kn)@Q; R[sh]=Q@g(sh)[:3,:3]; R[ft]=Fr@g(ft)[:3,:3]
        s.X=X; return P,R
    def ajusta(s):
        """altura do tornozelo clássico sobre a sola, no quadro em que o pé está mais baixo"""
        O=s.O; T=s.F[:,:,1]; f=np.argmin(O['A'][:,:,1].min(1)); s.hA=0 if s.m=='crashlose' else max(O['A'][f,:,1].min()-T[f].min(),0)
        s.hA=min(s.hA,.25*s.e)
    def globais(s,P,R):
        h=s.h; G=np.zeros((len(s.T0),4,4)); e=s.e; pais={'upperarm':'forearm','forearm':'hand','thigh':'shin','shin':'foot'}
        for i in h.ordem:
            n=h.esq.nomes[i]; p=h.esq.pai[i]
            if n in P: G[i]=np.eye(4); G[i][:3,:3]=R[n]*e; G[i][:3,3]=P[n]
            elif p<0: G[i]=np.diag([e,e,e,1.])
            else: L=np.eye(4); L[:3,:3]=s.R0[i]; L[:3,3]=s.T0[i]; G[i]=G[p]@L
        s.eixo={}
        for n,x in s.X.items():
            i=h.i[n]; c=h.i[pais[n[:-2]]+n[-2:]]; b=s.B[i]; a=nz(b[:3,:3].T@(s.B[c][:3,3]-b[:3,3])); s.eixo[n]=a; G[i][:3,:3]=G[i][:3,:3]@(np.eye(3)+(x-1)*np.outer(a,a))
        return G
if __name__=='__main__':
    S=300; N=sys.argv[2:]; im=Image.new('RGB',(S*8,S*len(N)))
    for r,n in enumerate(N):
        n,_,hd=n.partition('/'); s=Pe(n,hd or None); s.ajusta(); h=s.h; print(n,'escala',round(s.e,1),'tronco,ombros,pernas,(braços),altura',np.round(s.raz,1),'hA',round(s.hA,1)); cor=corhd(h); nf=len(s.F)
        for c,(k,y) in enumerate(((s.d['q'],20),(nf//5,60),(nf//2,-30),(nf*4//5,-80))):
            g=s.F[k]; Q=rot(y,8); m=g@Q.T; b=((m[:,0].min()+m[:,0].max())/2,(m[:,1].min()+m[:,1].max())/2,max(np.ptp(m[:,0]),np.ptp(m[:,1]))*.6)
            pt=[(s.O[x][k,j],co) for x,co in zip('SEWHKA',('red','yellow','lime','orange','white','magenta')) if x in s.O for j in (0,1)]
            V=h.pele(s.globais(*s.pose(k))); im.paste(desenho(g,s.l['tri'],cores(s.l),Q,b,S),(2*c*S,r*S)); im.paste(desenho(V,h.T,cor,Q,b,S,pontos=pt),((2*c+1)*S,r*S))
    im.save(sys.argv[1])
