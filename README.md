# Crash Team Racer Renaissance

**Português** | [English](README.en.md) | [☕ Apoie](#apoie-a-capivara-elétrica)

Projeto de fã que refaz em alta definição o visual de *Crash Team Racing* (PlayStation, 1999), no PC, sem mexer no traçado, na física nem no ritmo da corrida. Uma tecla troca entre o visual original e o HD no meio da corrida.

**[Baixar a versão 0.0.2 (alpha, Linux)](https://github.com/Primor-Labs-Admin/CTR-Renaissance/releases/tag/v0.0.2)**. É preciso ter a imagem do seu próprio disco do jogo.

![Mesma corrida: original à esquerda, HD à direita](docs/imagens/corrida.jpg)
![Seleção de personagens: original e HD](docs/imagens/pilotos.jpg)

## O que há na 0.0.2

| Parte | Estado |
|---|---|
| Abertura, tela de título e menus | Refeitos em HD |
| Pilotos e karts | 8 pilotos em HD (Crash, Cortex, Tiny, Coco, N. Gin, Dingodile, Polar e Pura), cada um com seu kart |
| Crash Cove | Reconstruída em 3D, com materiais, luz e céu próprios |
| As outras 16 pistas do Arcade | Cenário HD: relevo, materiais, grama 3D e texturas ampliadas * |
| Texturas, ícones e armas | Redesenhados e ampliados * |
| Prévias da seleção de pistas e arenas | Vídeos em HD * |
| Turbo Track, arenas, Aventura, chefes e pilotos secretos | Cenário e modelos originais, com texturas ampliadas |

\* Estas partes são feitas **no seu computador, a partir do seu disco**, na primeira vez que o jogo abre. Elas nascem das imagens originais do jogo, que não podemos distribuir. É só clicar em "Preparar" e esperar.

É uma versão alpha. Os defeitos que já conhecemos estão em [docs/PROBLEMAS_CONHECIDOS.md](docs/PROBLEMAS_CONHECIDOS.md).

## Como funciona

O projeto é construído sobre o **[CTR Native](https://github.com/CTR-tools/ctr-native)** (versão 0.1.0-beta.7.1), um port nativo de *Crash Team Racing* para PC. O CTR Native nasceu da descompilação feita pela comunidade no [CTR-ModSDK](https://github.com/CTR-tools/CTR-ModSDK). Ele roda o jogo sem emulador e lê os dados da imagem do disco do jogador.

O Renaissance acrescenta uma camada de desenho por cima:

- **A simulação continua a original.** O modo HD lê a posição de karts, câmera e objetos e desenha outra imagem. Traçado, velocidade, IA e tempos não mudam.
- **Isso é testado.** A mesma sequência de comandos roda nos dois modos e o registro de cada quadro é comparado. Nos cinco cenários de teste, o resultado é idêntico.
- **Uma exceção:** em Crash Cove, no modo HD, objetos sólidos novos ao alcance do kart (cercas, placas, pedras) têm colisão própria.
- **Se faltar um arquivo HD,** aquele item volta sozinho ao visual clássico.

Mais detalhes em [docs/ARQUITETURA_GRAFICA.md](docs/ARQUITETURA_GRAFICA.md) e [docs/DECISOES_TECNICAS.md](docs/DECISOES_TECNICAS.md).

## A imagem do disco (ROM)

O jogo **não vem** neste repositório nem no download. Você precisa da imagem do seu próprio disco.

| | |
|---|---|
| Jogo | *Crash Team Racing*, PlayStation |
| Região | Americana (NTSC-U) |
| Código do disco | **SCUS-94426** |
| Formato | `.bin` bruto, uma faixa, setores de 2352 bytes (MODE2/2352) |
| Tamanho da imagem testada | 605.698.800 bytes |
| SHA-1 da imagem testada | `1bb785082def3fe25f6b46be06d4eaf33c5bc772` |
| MD5 da imagem testada | `ab95bfca8a4bb3d90daa6519acf6e944` |
| Nome e lugar | `assets/ctr-u.bin` |

- As versões europeia e japonesa não servem.
- Um arquivo `.iso` de setores de 2048 bytes não serve: perde o som e os vídeos.
- Para conferir a sua: `sha1sum assets/ctr-u.bin`
- Não pedimos, não fornecemos e não indicamos onde baixar a imagem. Pedidos assim serão fechados.

## Como instalar (Linux)

**1. Requisitos**

- Linux de 64 bits com glibc 2.38 ou mais nova, como Ubuntu 24.04. Testado no Ubuntu; nas outras distribuições, a lista abaixo é a esperada, mas não foi testada.
- Placa de vídeo com OpenGL 3.3 e cerca de 2 GB de memória de vídeo.
- 3 GB livres em disco durante o preparo (a pasta do jogo fica com cerca de 2,4 GB depois), mais a imagem do jogo.
- Para o preparo ficar rápido e com a melhor qualidade, driver Vulkan. Sem ele, o jogo usa um filtro mais simples.

O jogo é de 32 bits e precisa das bibliotecas de vídeo correspondentes.

Ubuntu 24.04 ou mais novo:

```bash
sudo dpkg --add-architecture i386 && sudo apt update
sudo apt install libgl1:i386 libgl1-mesa-dri:i386 libx11-6:i386 libxext6:i386 \
  libxcursor1:i386 libxi6:i386 libxrandr2:i386 libxfixes3:i386 libasound2t64:i386 libpulse0:i386
```

Arch, CachyOS e derivados (com `multilib` ligado):

```bash
sudo pacman -S lib32-glibc lib32-mesa lib32-libx11 lib32-libxext lib32-libxcursor \
  lib32-libxi lib32-libxrandr lib32-libxfixes lib32-alsa-lib lib32-libpulse
```

Placas NVIDIA com driver proprietário precisam também da versão de 32 bits do driver.

**2. Baixe e extraia**

Pegue `CTR-Renaissance-0.0.2-linux.tar.gz` na [página da versão](https://github.com/Primor-Labs-Admin/CTR-Renaissance/releases/tag/v0.0.2):

```bash
tar xf CTR-Renaissance-0.0.2-linux.tar.gz
cd CTR-Renaissance-0.0.2-linux
```

**3. Coloque a imagem do disco** em `assets/ctr-u.bin`.

**4. Abra** com dois cliques em `Jogar-CTR-Renaissance.sh` ou pelo terminal:

```bash
./Jogar-CTR-Renaissance.sh
```

**5. Clique em "Preparar"** na primeira vez. O jogo monta o cenário HD das pistas, as texturas, os ícones e as prévias. Levou cerca de 30 minutos no nosso teste (Intel Arc B570) e pode passar de uma hora em computadores modestos. Se você fechar no meio, ele continua de onde parou. Também dá para jogar antes e preparar depois.

Para refazer: `./preparo/preparar.sh --refazer`. Sem janela: `./preparo/preparar.sh --texto`.

Não há versão para Windows. A base CTR Native funciona nele, mas a camada HD ainda não foi compilada nem testada lá.

## Controles

| Tecla | Ação |
|---|---|
| `Tab` | Troca entre o visual original e o HD |
| `A` / `B` do controle | Confirma / volta nos menus |
| `Esc` ou botão Guide | Opções de vídeo: gráficos, proporção, resolução, tela cheia |
| `F11` | Tela cheia |

Se o computador for modesto, abra `renaissance.ini` (criado na primeira execução) e use `texturas_2k = 1` e `ssaa = 1`.

## Compilar

No Ubuntu, o programa compila com `gcc-multilib`, CMake e as bibliotecas de desenvolvimento de 32 bits de X11, OpenGL e ALSA:

```bash
cd source
./build.sh                    # gera source/build/ctr_native
```

O código traz só o programa. Os arquivos HD estão no pacote da versão: copie as pastas `assets_hd` e `preparo` para o lado do executável. O executável do pacote sai de `tools/compilar_publico.sh`, e o pacote, de `tools/empacotar_publico.sh`.

## O que há no repositório

| Pasta | Conteúdo |
|---|---|
| `source/` | CTR Native com as alterações do projeto |
| `source/renaissance/` | A camada HD: modelos, cenário, menus, luz e colisores |
| `tools/` | Geradores de cenário, menus, ícones e personagens das cenas; empacotadores |
| `blender/scripts/` | Preparação de pilotos e karts: esqueleto, pesos, animação e níveis de detalhe |
| `tests/` | Roteiros das corridas de teste |
| `docs/`, `reports/` | Arquitetura, decisões, testes, problemas e relatório de cada modelo |

As ferramentas que ampliam texturas do jogo trabalham sobre a imagem do seu disco, no seu computador. `tools/preparo/` as reúne no botão "Preparar". O resultado não é distribuído aqui.

## Próximos passos

- As outras pistas reconstruídas em 3D no nível de Crash Cove.
- Chefes e pilotos secretos.
- Arenas de batalha e o mundo da Aventura.
- Versão para Windows.

Achou um defeito? Abra uma [issue](https://github.com/Primor-Labs-Admin/CTR-Renaissance/issues) dizendo sua distribuição, placa de vídeo, pista e o que aconteceu. Não anexe a imagem do disco.

## Apoie a Capivara Elétrica

Se você gosta do meu trabalho, pode me pagar um café. O apoio é voluntário: vai para o criador e o canal, não para o
jogo nem para as marcas dele, e não libera nada em troca. O projeto continua gratuito para todos.

- 🇧🇷 Pix (chave aleatória): `d15385fa-50a0-49a7-b07d-3de0e30ea5e9`
- ☕ Ko-fi: <https://ko-fi.com/capivaraeletrica>

## Créditos

- **Produção e direção criativa:** Capivara Elétrica. Desenvolvido com auxílio de IA.
- **[CTR Native](https://github.com/CTR-tools/ctr-native)** e **[CTR-ModSDK](https://github.com/CTR-tools/CTR-ModSDK)**: equipe CTR-tools e colaboradores. Sem o trabalho deles, este projeto não existiria.
- **[PsyCross](https://github.com/OpenDriver2/PsyCross)** e **[SDL3](https://github.com/libsdl-org/SDL)**: bases da plataforma.
- **[Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)**: ampliação das texturas no preparo.
- **Fontes:** Lilita One e Bangers, sob a SIL Open Font License.
- **Jogo original:** Naughty Dog, 1999.

Lista completa em [source/THIRD_PARTY_NOTICES.md](source/THIRD_PARTY_NOTICES.md).

## Licença e marcas

- O **código** segue a [GPLv3](LICENSE), a mesma licença do CTR Native.
- Os **modelos e imagens HD** do pacote não estão sob a GPL. Por enquanto, não há licença para reutilizá-los em outros projetos.
- Projeto de fã, gratuito e **sem vínculo** com os donos da marca. *Crash Bandicoot* e *Crash Team Racing* pertencem aos seus respectivos donos.
