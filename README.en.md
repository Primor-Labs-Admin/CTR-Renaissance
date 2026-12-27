# Crash Team Racer Renaissance

[Português](README.md) | **English** | [☕ Support](#support-capivara-elétrica)

A fan project that rebuilds the look of *Crash Team Racing* (PlayStation, 1999) in HD on PC, leaving the track layout, physics and pace untouched. One key switches between the original and the HD look mid-race.

**[Download version 0.0.2 (alpha, Linux)](https://github.com/Primor-Labs-Admin/CTR-Renaissance/releases/tag/v0.0.2)**. You need an image of your own game disc.

![Same race: original on the left, HD on the right](docs/imagens/corrida.jpg)

## What 0.0.2 includes

- HD intro, title screen and menus.
- 8 HD drivers and 8 HD karts: Crash, Cortex, Tiny, Coco, N. Gin, Dingodile, Polar and Pura.
- Crash Cove rebuilt in 3D, with its own materials, lighting and sky.
- HD scenery for the other 16 Arcade tracks, plus upscaled textures, icons, weapons and HD track previews. *
- Turbo Track, the arenas, Adventure, bosses and secret drivers keep their original models and scenery, with upscaled textures.

\* These parts are built **on your computer, from your own disc**, the first time the game opens. They come from the game's original images, which we cannot distribute. Click "Preparar" and wait.

## How it works

The project is built on **[CTR Native](https://github.com/CTR-tools/ctr-native)** (0.1.0-beta.7.1), a native PC port of the game that grew out of the [CTR-ModSDK](https://github.com/CTR-tools/CTR-ModSDK) decompilation. It runs without an emulator and reads the game data from the player's disc image.

Renaissance adds a drawing layer on top. It reads the state of the game and draws a different picture, so the simulation stays the original one. Five test scenarios run with the same inputs in both modes and match frame by frame. The one exception: in Crash Cove, in HD mode, new solid objects within the kart's reach have their own collision.

## The disc image (ROM)

The game is **not** included. You need an image of your own disc:

- *Crash Team Racing*, North American version (NTSC-U), **SCUS-94426**
- Raw single-track `.bin`, 2352-byte sectors (MODE2/2352). A 2048-byte `.iso` will not work.
- Tested image: 605,698,800 bytes, SHA-1 `1bb785082def3fe25f6b46be06d4eaf33c5bc772`
- Save it as `assets/ctr-u.bin`

We do not provide the image or say where to download it.

## Install (Linux)

Requires 64-bit Linux with glibc 2.38 or newer (such as Ubuntu 24.04), OpenGL 3.3 and about 2 GB of video memory. The game is 32-bit, so it needs 32-bit graphics libraries. The [Portuguese page](README.md#como-instalar-linux) has the package commands for Ubuntu and Arch. Tested on Ubuntu only.

```bash
tar xf CTR-Renaissance-0.0.2-linux.tar.gz
cd CTR-Renaissance-0.0.2-linux
# copy your disc image to assets/ctr-u.bin
./Jogar-CTR-Renaissance.sh
```

On first launch, click "Preparar" to build the HD scenery. It took about 30 minutes in our test (Intel Arc B570), needs 3 GB of free space and works best with a Vulkan driver. If you close it midway, it resumes later.

`Tab` switches the look, `Esc` opens the video options and `F11` toggles full screen. There is no Windows version yet.

## Support Capivara Elétrica

If you enjoy my work, you can buy me a coffee. Support is optional: it goes to the creator and the channel, not to the
game or its trademarks, and it unlocks nothing. The project stays free for everyone.

- ☕ Ko-fi: <https://ko-fi.com/capivaraeletrica>
- 🇧🇷 Pix (Brazil): `d15385fa-50a0-49a7-b07d-3de0e30ea5e9`

## Credits and licence

Produced and directed by Capivara Elétrica, developed with AI assistance, on top of the work of the CTR-tools team and contributors. The original game is by Naughty Dog.

The code is under the [GPLv3](LICENSE). The HD models and images in the package are not covered by the GPL, and no licence to reuse them is granted for now. This is a free fan project with no ties to the trademark owners.
