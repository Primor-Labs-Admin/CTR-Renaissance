"""Lê os modelos clássicos direto do disco local: todos os níveis de detalhe e todos os quadros. -> modelos.pkl"""
import struct, re, pickle, sys, numpy as np
import os; RAIZ=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','')
D=np.memmap((RAIZ+'local_data/ctr-u.bin'),np.uint8,'r').reshape(-1,2352)
def sec(l,n): return D[l:l+(n+2047)//2048,24:24+2048].tobytes()[:n]
pvd=sec(16,2048); rl,rn=struct.unpack_from('<I',pvd,158)[0],struct.unpack_from('<I',pvd,166)[0]
def lista(l,n):
    d=sec(l,n);i=0
    while i<n:
        k=d[i]
        if k==0: i=(i//2048+1)*2048; continue
        yield d[i+33:i+33+d[i+32]].decode('latin1'),struct.unpack_from('<I',d,i+2)[0],struct.unpack_from('<I',d,i+10)[0]; i+=k
big=[x for x in lista(rl,rn) if x[0].startswith('BIGFILE')][0]
_,num=struct.unpack('<2I',sec(big[1],8)); T=struct.unpack(f'<{num*2}I',sec(big[1],8+8*num)[8:])
def nome(b):
    s=b.split(b'\0')[0]
    return s.decode() if re.fullmatch(rb'[A-Za-z0-9_\-\. ]{2,16}',s) else None
def decod(d,h,fr,delta):
    sc=struct.unpack_from('<3h',d,h+24); cmdp,=struct.unpack_from('<I',d,h+32); colp,=struct.unpack_from('<I',d,h+44)
    px,py,pz=struct.unpack_from('<3h',d,fr); px=((px&0x7fff)^0x4000)-0x4000; vo,=struct.unpack_from('<i',d,fr+24); s=[(x&0xffff)/4096 for x in sc]
    p=cmdp+4; bit=0; acc=[0,0,0]; slot={}; out=[]; tri=[]; col=[]; t=[0]*4; c=[0]*4; strip=0
    def bits(n):
        nonlocal bit
        w,b=bit>>5,bit&31; q=struct.unpack_from('<I',d,fr+vo+w*4)[0]<<32
        if b+n>32: q|=struct.unpack_from('<I',d,fr+vo+w*4+4)[0]
        v=(q>>(64-b-n))&((1<<n)-1); bit+=n
        return v-(1<<n) if v>>(n-1) else v
    s8=lambda v:((v+128)&255)-128
    while True:
        k,=struct.unpack_from('<I',d,p); p+=4
        if k==0xffffffff: break
        st=(k>>16)&0xff
        if not k&0x4000000:
            n=len(out)
            if delta:
                e,=struct.unpack_from('<i',d,delta+4*n); u=e&0xffffffff
                b=((u>>6)&7,(u>>3)&7,u&7); base=((e>>25)*2,s8((u>>17)&255),s8((u>>9)&255))
                for i in range(3):
                    v=bits(b[i]+1); acc[i]=s8(v if b[i]==7 else acc[i]+v+base[i])
                v=(acc[0]&255,acc[2]&255,acc[1]&255)
            else: v=tuple(d[fr+vo+3*n:fr+vo+3*n+3])
            out.append(((v[0]+px)*s[0],(v[2]+py)*s[1],(v[1]+pz)*s[2])); slot[st]=n
        t=[t[1],t[2],t[3],slot.get(st,0)]; c=[c[1],c[2],c[3],struct.unpack_from('<I',d,colp+4*((k>>9)&0x7f))[0]&0xffffff]
        if k&0x80000000: strip=0
        if strip>2 and k&0x40000000: t[1]=t[0]; c[1]=c[0]
        if strip>=2: tri.append(t[1:]); col.append(c[1:]+[k&0x1ff])
        strip+=1
    return out,tri,col
R={}
for e in range(num):
    off,sz=T[2*e:2*e+2]
    if sz<64: continue
    raw=sec(big[1]+off,sz); 
    d=raw[4:]
    for m in re.finditer(rb'(?=([a-z][A-Za-z0-9_\-]{1,15}\0*))',d):
        o=m.start()
        if o%4 or o+24>len(d) or len(d[o:o+16].rstrip(b'\0').split(b'\0'))!=1: continue
        idd,nh,hp=struct.unpack_from('<2hI',d,o+16); n=nome(d[o:o+16])
        if not n or not 0<nh<9 or hp%4 or hp+64*nh>len(d): continue
        L=[]
        try:
            for k in range(nh):
                h=hp+64*k; hn=nome(d[h:h+16]); mx,fl=struct.unpack_from('<hH',d,h+20); sc=struct.unpack_from('<3h',d,h+24); cp,fp,tp,colp,dp,na,ap,at=struct.unpack_from('<8I',d,h+32)
                if not hn or cp+8>len(d) or (na==0 and not fp) or na>40: raise ValueError
                A=[]
                if na==0: A.append(('-',False,[fp],dp))
                else:
                    for a in struct.unpack_from(f'<{na}I',d,ap):
                        nf,fs,ad=struct.unpack_from('<HhI',d,a+16); fr=((nf&0x7fff)+1)//2 if nf&0x8000 else nf
                        A.append((nome(d[a:a+16]) or '',bool(nf&0x8000),[a+24+i*fs for i in range(fr)],ad))
                an=[];tri=col=None
                for an_n,half,frs,ad in A:
                    F=[]
                    for f in frs:
                        v,t,c=decod(d,h,f,ad); F.append(v)
                        if tri is None: tri,col=t,c
                    an.append((an_n,half,np.array(F,np.float32)))
                L.append(dict(nome=hn,dist=mx,tri=np.array(tri),col=np.array(col),anim=an))
        except (ValueError,struct.error,IndexError): continue
        R.setdefault(n,[]).append((e,idd,L))
pickle.dump(R,open('modelos.pkl','wb'))
if __name__=='__main__':
    for n,v in sorted(R.items()):
        if len(sys.argv)>1 or any(k in n for k in ('dance','lose','select')) or n in 'crash cortex tiny coco ngin dingo polar pura pinstripe papu roo joe ntropy pen fake oxide'.split():
            ass={}
            for e,i,L in v: ass.setdefault(tuple((l['nome'],l['dist'],l['anim'][0][2].shape[1],tuple(len(a[2]) for a in l['anim'])) for l in L),[]).append(e)
            for k,es in ass.items(): print(n,len(es),es[:3],k)
