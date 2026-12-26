# Poses originais nos personagens HD

Lê as animações clássicas do disco do usuário e as passa para o esqueleto HD: `assets_hd/<piloto>/runtime/<piloto>.pose`
(formato em `source/renaissance/ren_pose.c`). Rodar numa pasta de trabalho fora do repositório (`modelos.pkl` vem do disco: não distribuir).

    python3 <aqui>/disco.py                         # -> modelos.pkl
    python3 <aqui>/exporta.py <projeto>/assets_hd crash cortex ... capivara
    python3 <aqui>/ret.py folha.png crash           # corrida: clássico x HD
    python3 <aqui>/retpe.py folha.png crashdance    # pódio/garagem: clássico x HD
    python3 <aqui>/gaiola.py                        # atores .rcg contra o clássico, quadro a quadro
    python3 <aqui>/mede.py antes depois             # registros REN_LOG_POSE de duas séries de partidas

Marcos do corpo: `marcos.py` (corrida) e a tabela `P0` de `pe.py` (28 modelos em pé). `esck.json`: ajuste de tamanho por piloto.
