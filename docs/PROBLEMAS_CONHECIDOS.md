# Problemas conhecidos

## Preparo da primeira vez (0.0.2)
- Turbo Track, arenas de batalha, mundo da Aventura, chefes e pilotos secretos não têm cenário ou modelo HD próprio.
- Sem placa com Vulkan, as texturas são ampliadas por um filtro comum, com menos detalhe.

## Cenário HD, 17 pistas (R05.20)
- **Correção de registro**: o relatório da R05.17 dizia que não havia sobras da pista antiga em Crash Cove e que os riscos
  escuros eram marcas de pneu do jogo. Estava errado: parte dos riscos era a estrada original vazando nos pedaços que o
  jogo recorta perto da câmera. Corrigido na R05.18 e conferido escondendo a pista nova (`REN_SCENE_NOMAT=1`).
- Blocos animados, translúcidos e a água continuam em baixa resolução ao lado da pista HD.
- Arenas de batalha e o mundo da Aventura não têm cenário HD (seguem com o visual R05.10 e texturas ampliadas).
- Texturas ampliadas são interpretação do ampliador: detalhes miúdos (letras de placas) podem sair diferentes.
- As prévias das pistas no menu são gravadas do próprio jogo HD durante o preparo; antes dele, aparecem as originais.
- As silhuetas do Crash e da taça na abertura foram arredondadas, mas os espetos do cabelo e as orelhas continuam em bico.

Atualizado em 2026-12-23. Detalhes por modelo nos relatórios `reports/R0*_<id>_*.md` e `reports/R04_karts_preparacao.md`.

## Comuns a todos os pilotos
- **Rosto fixo:** os modelos vieram com boca fechada e olhos fundidos à malha. Há ossos de sobrancelha, orelha,
  cabelo, cauda e (em Polar e Dingodile) mandíbula, mas não há piscar nem olhar. Ver lote A em `ASSETS_NECESSARIOS.md`.
- **Banco estreito:** quadris e coxas de todos os pilotos atravessam as abas laterais do banco em 3–5 cm.
- **Pés:** botas/tênis entram 1–5 cm no assoalho ou encostam no bico/pedais, conforme o piloto e o clipe.
- **Mãos no volante:** dedos entram alguns milímetros (até ~5 cm em curvas fechadas, derrapagem, impacto e giro)
  no aro. Parte das medições é falso positivo nos raios do volante; não foi separado.
- **Dedos em bloco:** os dedos das luvas dobram juntos.
- **Clipes pouco revisados por imagem:** em vários pilotos só parte das folhas de contato foi aberta depois da
  troca para o kart próprio; o restante foi conferido por teste numérico de colisão e pela volta em jogo.

## Por piloto
| Piloto | Defeitos específicos |
|---|---|
| Crash | Pés não alcançam os pedais; dedos × aro. |
| Cortex | Jaleco mais largo que o banco; punhos não sobem acima da cabeça em `victory`; luvas brilhantes; costuras de textura no LOD3. |
| Tiny | Mãos grandes demais para o volante; biqueira direita atravessa a carroceria (4–5 cm); batente do volante 70°; torção alta do punho. |
| Coco | Rabo de cavalo desviado por ângulo calculado (pode parecer rígido em `victory`); parte da nuca classificada como cabelo; cabeça grande tapa o kart por trás. |
| N. Gin | Olho vermelho sem emissivo; joelheiras e mangueiras do peito dobram; sem pescoço modelado (pele estica). |
| Dingodile | Raiz da cauda atravessa o canto esquerdo do banco (≥5 cm); braços não sobem acima do ombro nas comemorações. |
| Polar | Postura debruçada (braços curtos); joelhos altos e abertos; batente do volante 65°; cinto classificado como jeans. |
| Pura | Base da cauda espremida no banco; textura esticada na axila com braço erguido; bigodes serrilham nos LOD2/3. |

## Karts
- Fenda sem tampa no miolo do cubo de rodas traseiras (Cortex `rr`, Coco `rl`/`rr`, Dingodile `rl`); não aparece nas folhas.
- Uma fatia do flange do eixo traseiro gira com a roda (Cortex, Coco, N. Gin, Dingodile).
- LOD3 com rodas e volante facetados e pintura distorcida no bico (só à distância); normal map do LOD0 reutilizado nos demais.
- Classificação de materiais heurística: bordas serrilhadas nas áreas pretas do kart do N. Gin; flanco de pneu lido como metal em Cortex `fl` e Polar `fr`.

## Motor / integração
- **Seleção de personagem:** o piloto fica sentado com as mãos no volante (o aceno `present` foi desligado porque
  dobrava os braços para o lado errado); não há reação própria ao confirmar.
- **Fumaça do escapamento:** sai das bocas do escapamento do kart HD, mas é sempre pintada inteira na frente ou
  inteira atrás do kart (não há profundidade por pixel entre sprite e modelo). A chama do turbo e as marcas de
  derrapagem continuam nas posições do modelo clássico.
- **Sincronia com o monitor (`vsync = 1`):** conferida por medição com a janela oculta (cada quadro ficou exatamente
  2 atualizações de um monitor de 60 Hz); **não foi vista por mim numa janela visível**. Só funciona em X11/GLX e em
  monitores múltiplos de 60 Hz (60/120/180/240); nos demais casos o jogo volta sozinho ao relógio original e avisa
  no terminal. Com a sincronia o jogo corre 0,3% mais rápido que o PS1 (60,00 contra 59,82 Hz).
- **Sombra projetada:** plana, presa ao plano do kart; some no ar. Em rampas muito irregulares pode flutuar ou entrar no chão.
- **Não substituídos (malha do jogo, arredondada em HD):** modelos da abertura/título (`intro*`, `introcrash`, `ndi_box_*`),
  cenas de introdução dos chefes, vídeos pré-renderizados, chefes e pilotos secretos.
- **Não testado em jogo:** modo batalha, 3 e 4 jogadores, pódio de todos os pilotos (só o do Crash foi visto),
  caminhos de desenho especiais (reflexo em gelo/água, linha de divisão).
- **Efeitos de realimentação de quadro** (calor, etc.) leem a VRAM na resolução do PSX.

## 23/12 (R05.04)
- Chão de terra de perto ainda borrado: a textura original é pequena e a ampliação 4x não basta.
- Faróis dos karts continuam fortes (sprites brancos do jogo + brilho).
- O preparo percorre todas as pistas, mas texturas que só aparecem em situações raras podem continuar em baixa resolução.

## Cena 36 (INTRO_SPACE) aberta direto pelo roteiro de teste (24/12)
`level 36` nos roteiros termina com falta de memória do console simulado (`MEMPACK_AllocMem`). Acontece igual na versão de 24/12
e no modo clássico; não acontece na compilação antiga `source/build-ubuntu` (causa não investigada). Pela abertura normal
(`level 30` em diante) a cena do espaço carrega e passa sem erro.

## 25/12 — Poses originais: o que não é idêntico
- Na corrida o corpo fica 5 a 12 unidades deslocado: o volante do kart HD é mais alto e mais à frente. Piores: Roo e Penta (cotovelos).
- Objetos de mão dos originais (haltere, lança-chamas, laptop, diapasão, arma, ioiô, bomba) não existem nos modelos HD.
- Tatu enrolado mostra uma fresta na barriga. Cabeça até 19–27 unidades fora em instantes das danças de Roo, Pura e Tiny.
- Não vistos em jogo com esta versão: Oxide, máscaras, Crash dormindo, abertura, 3 e 4 jogadores.
