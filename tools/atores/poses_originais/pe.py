"""Pontos do corpo dos modelos clássicos em pé (pódio, garagem), lidos num quadro de referência."""
from grade import *
from ret import rig2,nz,swing,base,meio,dois,torcao,Ro,corhd
from hd import HD
# por malha: piloto, quadro, dx (centro), pontos l (o lado r é o espelho em torno de dx, salvo *_r), N base do pescoço, J base do crânio, C centro da cabeça, giro (yaw,pitch) do rosto
P0={
'crashdance':dict(p='crash',q=97,cx=1,S=(-18,72,-12),E=(-31,51,-9),W=(-25,31,-10),F=(-45,20,-10),H=(-8,40,4),K=(-13,28,0),A=(-13,12,4),T=(-22,4,-18),N=(1,73,-10),J=(1,74,-14),C=(1,76,-28),f=(180,22)),
'crashselect':dict(p='crash',q=34,cx=5,S=(21,88,-24),E=(35,67,-20),E_r=(-21,65,-20),W=(37,49,-13),W_r=(-20,45,-18),F=(45,31,3),F_r=(-17,29,-12),H=(12,42,-20),K=(15,29,-17),A=(17,12,-23),T=(27,4,1),N=(5,90,-22),J=(5,92,-20),C=(5,100,-12),f=(0,0)),
'crashselect:1':dict(p='crash',q=0,cx=0,S=(18,82,-6),E=(30,62,-12),W=(32,45,-12),F=(31,24,-18),H=(7,42,1),K=(11,28,4),A=(13,12,-3),A_r=(-13,12,3),T=(24,3,20),T_r=(-24,3,27),N=(0,88,-6),J=(0,90,-4),C=(0,97,3),f=(0,0)),
'crashlose':dict(p='crash',q=15,cx=0,S=(20,3,-10),E=(45,3,-6),W=(62,1,-6),F=(80,8,-6),H=(8,6,27),K=(14,8,42),A=(20,5,55),T=(36,24,63),N=(0,2,-14),J=(0,3,-17),C=(0,5,-27),f=(0,-90),ar=1),
'cortexdance':dict(p='cortex',q=81,cx=0,S=(12,49,0),E=(20,42,8),W=(17,40,30),F=(12,36,44),H=(5,20,3),K=(7,15,6),A=(7,3,0),T=(13,2,24),N=(0,58,1),J=(0,61,25),C=(0,85,42),f=(0,0)),
'cortexselect':dict(p='cortex',q=45,cx=-4,S=(7,51,12),E=(15,46,4),W=(21,28,13),F=(27,11,20),S_r=(-15,50,12),E_r=(-26,41,6),W_r=(-35,33,15),F_r=(-34,15,25),H=(1,23,13),K=(1,16,16),A=(3,3,8),T=(11,2,33),K_r=(-9,16,15),A_r=(-6,3,7),T_r=(-20,4,28),N=(-5,59,15),J=(-5,60,30),C=(-5,82,50),f=(0,3)),
'cortexlose':dict(p='cortex',q=35,cx=0,S=(14,52,-1),E=(20,37,-1),W=(18,15,0),F=(21,0,-3),H=(5,22,0),K=(5,16,3),A=(5,3,1),T=(9,2,24),N=(0,59,1),J=(0,63,23),C=(0,82,48),f=(0,35)),
'tinydance':dict(p='tiny',q=63,cx=0,S=(60,124,18),E=(76,82,-22),W=(72,68,16),F=(78,46,45),E_r=(-78,78,-22),W_r=(-78,60,12),F_r=(-76,48,38),H=(12,58,2),K=(28,45,24),A=(26,14,10),T=(38,5,52),K_r=(-26,35,0),A_r=(-24,20,-36),T_r=(-36,5,-8),N=(0,125,38),J=(0,125,56),C=(0,112,80),f=(0,8)),
'tinyselect':dict(p='tiny',q=50,cx=0,S=(56,130,10),E=(85,103,4),W=(50,74,60),F=(48,60,86),H=(12,50,-4),K=(30,45,14),A=(29,14,0),T=(37,4,42),N=(0,140,28),J=(0,143,42),C=(0,145,58),f=(0,-40)),
'tinylose':dict(p='tiny',q=11,cx=0,S=(66,118,5),E=(73,60,2),W=(65,22,2),F=(65,3,-28),H=(10,50,3),K=(28,42,14),A=(27,15,3),T=(38,5,46),N=(0,120,45),J=(0,114,62),C=(0,95,82),f=(0,30)),
'cocodance':dict(p='coco',q=29,cx=1,S=(11,64,6),S_r=(-10,64,6),E=(21,57,-2),W=(10,48,6),F=(3,50,12),E_r=(-14,51,3),W_r=(-14,39,4),F_r=(-16,33,5),H=(7,42,6),K=(9,24,8),A=(12,7,0),T=(13,2,17),N=(1,70,4),J=(1,73,5),C=(1,88,9),f=(0,0)),
'cocoselect':dict(p='coco',q=38,cx=2,S=(12,68,-5),E=(14,57,4),W=(17,50,16),F=(18,46,26),S_r=(-8,68,-5),E_r=(-12,58,3),W_r=(-13,52,14),F_r=(-12,47,22),H=(7,52,5),K=(7,34,6),A=(6,15,7),T=(8,3,21),K_r=(-5,38,17),A_r=(-3,20,11),T_r=(0,4,20),N=(2,75,-6),J=(2,77,-10),C=(2,86,-24),f=(0,-55)),
'cocolose':dict(p='coco',q=1,cx=0,S=(9,29,2),E=(11,26,13),W=(9,32,30),F=(9,30,38),H=(5,6,-1),K=(8,12,22),A=(9,6,42),T=(9,7,58),N=(0,34,-2),J=(0,37,-1),C=(0,52,4),f=(0,0),ar=1),
'ngindance':dict(p='ngin',q=64,cx=0,S=(44,76,-8),E=(47,58,5),W=(49,37,19),F=(48,12,19),H=(22,24,-4),K=(23,14,-1),A=(23,3,-8),T=(23,2,20),N=(0,84,-8),J=(0,87,-6),C=(0,90,10),f=(0,0)),
'nginselect':dict(p='ngin',q=38,cx=0,S=(44,66,-9),E=(68,68,-13),W=(80,90,-4),F=(88,114,5),E_r=(-65,66,4),W_r=(-76,76,32),F_r=(-66,108,42),H=(22,20,-3),K=(22,13,2),A=(23,3,-6),T=(22,2,20),N=(-3,78,-9),J=(-3,82,-7),C=(-3,85,9),f=(0,0)),
'nginlose':dict(p='ngin',q=7,cx=0,S=(43,74,-4),E=(52,52,0),W=(50,27,5),F=(46,12,-10),H=(21,22,-4),K=(22,13,0),A=(22,3,-7),T=(22,2,18),N=(0,84,-7),J=(1,88,-5),C=(3,92,11),f=(8,0)),
'dingodance':dict(p='dingo',q=0,cx=0,S=(28,126,10),E=(35,91,33),W=(16,76,65),F=(12,58,82),E_r=(-43,92,38),W_r=(-14,74,46),F_r=(-5,56,48),H=(17,72,5),K=(27,38,22),A=(28,12,10),T=(28,3,40),N=(0,134,6),J=(0,138,14),C=(0,150,36),f=(0,0)),
'dingoselect':dict(p='dingo',q=80,cx=9,S=(36,128,20),E=(48,92,40),W=(28,72,65),F=(23,48,78),S_r=(-18,128,20),E_r=(-23,90,50),W_r=(-4,70,55),F_r=(4,48,50),H=(26,72,10),K=(33,35,38),A=(35,12,20),T=(42,4,52),K_r=(-22,33,38),A_r=(-28,12,20),T_r=(-42,4,54),N=(9,137,8),J=(9,142,17),C=(9,155,40),f=(0,0)),
'polarselect':dict(p='polar',q=23,cx=0,S=(15,30,22),E=(15,16,18),W=(15,5,17),F=(15,1,28),H=(18,19,-14),K=(33,17,8),A=(33,4,-2),T=(33,0,8),N=(0,34,27),J=(0,31,35),C=(0,24,46),f=(0,10)),
'puradance':dict(p='pura',q=52,cx=0,S=(13,40,22),E=(13,22,21),W=(12,9,20),F=(12,2,30),H=(12,38,-28),K=(13,20,-22),A=(12,12,-38),T=(12,2,-26),N=(0,56,18),J=(0,61,27),C=(0,72,38),f=(0,0)),
'puraselect':dict(p='pura',q=43,cx=0,S=(13,40,22),E=(13,22,21),W=(12,9,20),F=(12,2,30),H=(12,38,-28),K=(13,20,-22),A=(12,12,-38),T=(12,2,-26),N=(0,56,18),J=(0,61,27),C=(0,72,38),f=(0,0)),
'pinstripedance':dict(p='pinstripe',q=112,cx=0,S=(20,102,-14),E=(21,74,-14),W=(9,63,1),F=(3,72,15),S_r=(-22,104,-10),E_r=(-24,90,16),W_r=(-6,97,15),F_r=(2,103,30),H=(6,58,6),K=(12,33,8),A=(18,13,1),T=(19,2,25),N=(-2,108,-17),J=(-3,112,-17),C=(-7,121,-11),f=(-30,8)),
'papudance':dict(p='papu',q=89,cx=-8,S=(36,142,12),E=(59,109,8),W=(40,108,48),F=(28,103,70),S_r=(-50,142,12),E_r=(-82,114,10),W_r=(-54,108,45),F_r=(-38,106,60),H=(10,55,3),K=(14,30,15),A=(25,8,8),T=(50,3,28),K_r=(-30,30,15),A_r=(-40,8,8),T_r=(-66,2,26),N=(-8,150,12),J=(-8,153,18),C=(-8,164,38),f=(0,42)),
'roodance':dict(p='roo',q=59,cx=0,S=(14,38,14),H=(12,16,-6),K=(35,16,8),A=(22,5,2),T=(52,2,18),N=(0,46,16),J=(0,56,38),C=(0,53,58),f=(0,5),ar=0),
'joedance':dict(p='joe',q=66,cx=-1,S=(17,104,28),E=(34,82,20),W=(48,62,20),F=(52,30,28),H=(18,35,0),K=(24,20,16),A=(24,5,15),T=(22,3,44),N=(-1,112,27),J=(-1,138,31),C=(-1,145,45),f=(0,0)),
'ntropydance':dict(p='ntropy',q=30,cx=0,S=(42,130,-12),E=(47,99,-10),W=(38,70,-5),F=(28,60,-10),S_r=(-37,128,-30),E_r=(-38,101,-42),W_r=(-42,111,-16),F_r=(-50,116,2),H=(8,62,-18),K=(5,35,-30),A=(8,12,-48),T=(25,4,-25),K_r=(-13,32,-8),A_r=(-17,4,-17),T_r=(-26,4,16),N=(0,142,-20),J=(0,146,-16),C=(0,165,-15),f=(0,0),ar=1),
'ntropylose':dict(p='ntropy',q=33,cx=0,S=(38,112,8),E=(42,87,2),W=(30,60,12),F=(10,46,15),S_r=(-40,112,10),E_r=(-40,108,38),W_r=(-14,113,46),F_r=(8,104,54),H=(8,54,-5),K=(13,30,17),A=(18,4,3),T=(8,4,28),N=(0,122,15),J=(0,120,27),C=(0,118,44),f=(0,75)),
'penguindance':dict(p='pen',q=30,cx=0,S=(17,43,0),E=(23,28,-2),W=(25,14,-5),F=(26,5,-6),H=(9,11,2),K=(12,7,5),A=(14,3,1),T=(18,1,16),N=(0,51,0),J=(0,54,0),C=(0,66,4),f=(0,0)),
'fakedance':dict(p='fake',q=162,cx=0,S=(20,92,-7),E=(31,70,-3),W=(38,54,3),F=(40,37,0),H=(8,42,2),K=(12,28,1),A=(12,12,-2),T=(20,3,24),N=(0,97,-12),J=(0,99,-10),C=(0,105,0),f=(0,-10)),
}
def seguir(F,T,q,p,k=9,pai=None):
    """acompanha o ponto p do quadro q pelos vértices em volta (os que se movem juntos)"""
    d=np.linalg.norm(F[q]-p,axis=1); c=np.argsort(d)[:max(k*2,14) if pai is None else 26]
    # descarta os que mudam de distância em relação ao grupo próximo
    b=c[:4]; m=np.stack([np.linalg.norm(F[:,i,None]-F[:,b],axis=2).std(0).mean() for i in c]); s=d[c]+2*m
    if pai is not None: s=s+4*np.linalg.norm(F[:,c]-pai[:,None],axis=2).std(0)
    c=c[np.argsort(s)[:k]]
    a=F[q,c]; w=np.exp(-(d[c]/max(d[c].mean(),1e-3))**2); w/=w.sum(); O=[]
    if np.linalg.matrix_rank(a-a.mean(0),tol=1.5)<3: return np.einsum('i,fij->fj',w,F[:,c])+p-w@a
    for f in range(len(F)):
        A,B=a,F[f,c]; ma,mb=w@A,w@B; U,_,V=np.linalg.svd((A-ma).T@((B-mb)*w[:,None])); D=np.diag([1,1,np.sign(np.linalg.det(V.T@U.T))]); O.append(V.T@D@U.T@(p-ma)+mb)
    return np.array(O)
def marcas(n):
    d=P0[n]; G,F0=todos(n); l=modelo(n); a,inv=soldar(F0); F=F0[:,a]; q=d['q']; O={}
    for k in 'SEWFHKAT':
        if k not in d: continue
        L=np.array(d[k],float); R=np.array(d.get(k+'_r',(2*d['cx']-L[0],L[1],L[2])),float); pp=O.get({'E':'S','W':'E','F':'W','K':'H','A':'K','T':'A'}.get(k)); O[k]=np.stack([seguir(F,None,q,L,pai=None if pp is None else pp[:,0]),seguir(F,None,q,R,pai=None if pp is None else pp[:,1])],1)
    for k in 'NJ': O[k]=seguir(F,None,q,np.array(d[k],float),12)
    c=np.argsort(np.linalg.norm(F[q]-d['C'],axis=1))[:max(30,len(a)//8)]; O['cab']=[rig2(F[q,c],F[f,c]) for f in range(len(F))]
    O['C']=np.array([R@np.array(d['C'],float)+t for R,t in O['cab']])
    return G,F0,l,O
if __name__=='__main__':
    S=320
    for n in sys.argv[2:]: pass
    N=sys.argv[2:]; im=Image.new('RGB',(S*6,S*len(N)))
    for r,n in enumerate(N):
        G,F,l,O=marcas(n); d=P0[n]; print(n,G,len(F),'comprimentos (média±desvio)',' '.join(f'{a}{b} {np.linalg.norm(O[a]-O[b],axis=2).mean():.0f}±{np.linalg.norm(O[a]-O[b],axis=2).std():.1f}' for a,b in ('SE','EW','WF','HK','KA') if a in O and b in O))
        for c,(k,y) in enumerate(((d['q'],0),(d['q'],90),(len(F)//5,0),(len(F)//5,90),(len(F)*3//4,0),(len(F)*3//4,-90))):
            g=F[k]; R=rot(y,8); m=g@R.T; b=((m[:,0].min()+m[:,0].max())/2,(m[:,1].min()+m[:,1].max())/2,max(np.ptp(m[:,0]),np.ptp(m[:,1]))*.53)
            pt=[(O[x][k,s],co) for x,co in zip('SEWFHKAT',('red','yellow','lime','cyan','orange','white','magenta','blue')) if x in O for s in (0,1)]+[(O['N'][k],'black'),(O['J'][k],'gray'),(O['C'][k],'pink')]
            im.paste(desenho(g,l['tri'],cores(l)*.6+70,R,b,S,pontos=pt),(c*S,r*S))
    im.save(sys.argv[1])
