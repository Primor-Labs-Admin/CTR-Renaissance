"""Copa da sombrinha (tawna1-4) no perfil do original. Rodar uma vez, com cópia prévia dos .rcg como .rcg.orig."""
from gaiola import *
for n in ('tawna1','tawna2','tawna3','tawna4'):
    b=bytearray(open(AT+n+'.rcg.orig','rb').read()); a=le(AT+n+'.rcg.orig'); V=np.frombuffer(b,VT,len(a['V']),60).copy(); j=V['j'][np.arange(len(V)),V['w'].argmax(1)]; J=np.nonzero(j==15)[0]; p=V['p'][J].astype(float)
    far=p[np.linalg.norm(p-np.median(p,0),axis=1).argmax()]; u=np.median(p,0)-far; u/=np.linalg.norm(u)
    for _ in range(5): q=p-far; r=np.linalg.norm(q-np.outer(q@u,u),axis=1); c=p[r>40].mean(0); u=c-far; u/=np.linalg.norm(u)
    h=(p-far)@u; r=np.linalg.norm((p-far)-np.outer(h,u),axis=1); d=np.interp(r,[4,14,36,48,60,74,90],[0,3,9,10,9.5,7,4])*(h>140); V['p'][J]=(p+d[:,None]*u).astype('f4'); b[60:60+len(V)*52]=V.tobytes(); open(AT+n+'.rcg','wb').write(b); print(n,'subiu até',d.max())
