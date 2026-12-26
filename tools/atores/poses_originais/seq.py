"""seq.py saida modelo giro quadros...: clássico em cima, HD embaixo, em sequência"""
import sys
from retpe import *
S=230; out,n,y=sys.argv[1],sys.argv[2],float(sys.argv[3]); s=Pe(n); s.ajusta(); h=s.h; cor=corhd(h); nf=len(s.F); ks=[int(k) for k in sys.argv[4:]] or list(np.linspace(0,nf-1,16).astype(int))
C=8; im=Image.new('RGB',(S*C,S*2*((len(ks)+C-1)//C))); Q=rot(y,8); d=ImageDraw.Draw(im)
for c,k in enumerate(ks):
    g=s.F[k]; m=g@Q.T; b=((m[:,0].min()+m[:,0].max())/2,(m[:,1].min()+m[:,1].max())/2,max(np.ptp(m[:,0]),np.ptp(m[:,1]))*.6)
    pt=[(s.O[x][k,j],co) for x,co in zip('SEWF',('red','yellow','lime','cyan')) if x in s.O for j in (0,1)]
    V=h.pele(s.globais(*s.pose(k))); x,r=c%C*S,c//C*2*S
    im.paste(desenho(g,s.l['tri'],cores(s.l),Q,b,S,pontos=pt),(x,r)); im.paste(desenho(V,h.T,cor,Q,b,S,pontos=pt),(x,r+S)); d.text((x+4,r+4),f'{n} {k}/{nf}',fill='yellow')
im.save(out)
