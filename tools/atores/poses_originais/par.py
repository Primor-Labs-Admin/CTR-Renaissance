import sys,retpe
from retpe import *
out,n=sys.argv[1:3]; S=230; ps=[]
retpe.BRACO_NOVO=[]; a=Pe(n); a.ajusta(); retpe.BRACO_NOVO=[P0[n]['p']]; b=Pe(n); b.ajusta(); h=a.h; cor=corhd(h); ks=np.linspace(0,len(a.F)-1,9).astype(int)[:8]; im=Image.new('RGB',(S*8,S*3)); Q=rot(25,8)
for c,k in enumerate(ks):
    g=a.F[k]; m=g@Q.T; B=((m[:,0].min()+m[:,0].max())/2,(m[:,1].min()+m[:,1].max())/2,max(np.ptp(m[:,0]),np.ptp(m[:,1]))*.55)
    im.paste(desenho(g,a.l['tri'],cores(a.l),Q,B,S),(c*S,0))
    for r,s in ((1,a),(2,b)): im.paste(desenho(h.pele(s.globais(*s.pose(k))),h.T,cor,Q,B,S),(c*S,r*S))
ImageDraw.Draw(im).text((4,4),n,fill='yellow'); im.save(out)
