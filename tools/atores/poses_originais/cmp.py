import struct,sys,numpy as np
def le(p):
    b=open(p,'rb').read(); assert b[:4]==b'RPS1'; nk,nc=struct.unpack_from('<2I',b,4); o=24; K=[]
    for _ in range(nk): K.append(b[o:o+24].split(b'\0')[0].decode()); o+=36
    C={}
    for _ in range(nc):
        n=b[o:o+40].split(b'\0')[0].decode(); q,e=struct.unpack_from('<If',b,o+40); o+=48+4*q; C[n]=np.frombuffer(b,'<f4',q*nk*8,o).reshape(q,nk,8); o+=32*q*nk
    return K,C
import os; RAIZ=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','')
for d in ('coco','crash','cortex','ngin','pinstripe','tropy','capivara'):
    K,A=le(RAIZ+f'assets_hd/{d}/runtime/{d}.pose'); K2,B=le(f'saida/{d}/runtime/{d}.pose'); assert K==K2 and list(A)==list(B),(d,list(A),list(B)); arm=[i for i,k in enumerate(K) if 'arm' in k or 'hand' in k]; rest=[i for i in range(len(K)) if i not in arm]
    print(d,'corrida igual' if all(np.abs(A[c]-B[c]).max()<1e-4 for c in A if c.startswith('race')) else 'CORRIDA MUDOU','| resto do corpo dif max',round(max(float(np.abs(A[c][:,rest]-B[c][:,rest]).max()) for c in A if not c.startswith('race')),4))
