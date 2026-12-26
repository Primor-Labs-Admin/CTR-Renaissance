import sys
from retpe import *
out,n=sys.argv[1:3]; ks=[int(k) for k in sys.argv[3].split(',')]; ys=[float(y) for y in sys.argv[4].split(',')]; S=330
s=Pe(n); s.ajusta(); h=s.h; cor=corhd(h); im=Image.new('RGB',(S*len(ks)*1,S*2*len(ys)))
for r,y in enumerate(ys):
    Q=rot(y,8)
    for c,k in enumerate(ks):
        g=s.F[k]; m=g@Q.T; q=(s.O['H'][k].mean(0)+s.O['S'][k].mean(0))/2@Q.T; b=(q[0],q[1],float(sys.argv[5]) if len(sys.argv)>5 else np.ptp(g[:,1])*.36)
        im.paste(desenho(g,s.l['tri'],cores(s.l),Q,b,S),(c*S,2*r*S)); im.paste(desenho(h.pele(s.globais(*s.pose(k))),h.T,cor,Q,b,S),(c*S,(2*r+1)*S))
im.save(out)
