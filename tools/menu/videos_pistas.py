#!/usr/bin/env python3
# Grava em alta definição as prévias da seleção de pistas (assets_hd/videos/lvlNN.rmj), com o próprio jogo.
# Uso: videos_pistas.py <pasta de trabalho> <nível> [nível...]     (0-17 corridas, 18-24 arenas)
import os, re, struct, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); W, H, FPS = 800, 450, 30
def grava(lev, tmp):
    os.makedirs(tmp, exist_ok=True); rot, mp4 = f'{tmp}/r{lev:02d}.txt', f'{tmp}/v{lev:02d}.mp4'; arena = lev >= 18
    L = ['dump off', 'until menu 0 200000', 'until ingame 0 20000', 'until go 0 5000'] + (['autopilot on', 'wait 60'] if arena else ['wait 20'])
    if arena: L += ['dump on', 'trace on', 'wait 3600', 'dump off', 'trace off', 'wait 10']
    else:
      for k in range(5): L += ['dump on', 'wait 160', 'dump off', 'wait 640']
    open(rot, 'w').write('\n'.join(L + ['exit']) + '\n')
    e = dict(os.environ, REN_RECORD_LEVEL=str(lev), SDL_AUDIODRIVER='dummy'); d = f'{R}/source/build' if os.path.isdir(f'{R}/source/build') else f'{R}/source/build-ubuntu'
    r = subprocess.run(['nice', './ctr_native', '--ren-headless', '--ren-turbo', '--ren-mode', 'hd', '--ren-size', '1280x720', '--ren-script', rot, '--ren-dump', mp4, '--ren-trace', f'{tmp}/t{lev:02d}.txt'], cwd=d, env=e, timeout=280,
                       stdout=open(f'{tmp}/l{lev:02d}.log', 'w'), stderr=subprocess.STDOUT).returncode
    corte = ''
    if arena:                                           # fica com os cinco trechos em que o kart anda livre
        v = [abs(int(m.group(1))) for m in re.finditer(r'\| D0 .*? s=(-?\d+)', open(f'{tmp}/t{lev:02d}.txt').read())]; n, usado = 84, []
        nq = int(subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', mp4], capture_output=True, text=True).stdout); v = v[-nq:]   # o registro começa antes do vídeo
        for q in sorted(range(0, len(v) - n, 6), key=lambda i: -(sum(v[i:i + n]) / n + 2 * min(v[i:i + n]))):
            if all(abs(q - u) >= n + 40 for u in usado): usado.append(q)
            if len(usado) == 5: break
        corte = "select='" + '+'.join(f'between(n,{q},{q + n - 1})' for q in sorted(usado)) + "',setpts=N/30/TB,"; print('nível', lev, 'trechos', sorted(usado), 'de', len(v))
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', corte + f'scale={W}:{H}:flags=lanczos', '-c:v', 'mjpeg', '-q:v', '5', '-pix_fmt', 'yuvj420p', '-f', 'image2pipe', '-'], capture_output=True).stdout
    F = [b'\xff\xd8' + x for x in raw.split(b'\xff\xd8\xff')[1:]]; F = [f[:2] + b'\xff' + f[2:] for f in F]
    assert r == 0 and 100 < len(F) < 4096, (lev, r, len(F))
    out = f'{R}/assets_hd/videos'; os.makedirs(out, exist_ok=True); open(f'{tmp}/a{lev:02d}.jpg', 'wb').write(F[len(F) // 2]); pos = 20 + 4 * (len(F) + 1); off = [pos]
    for f in F: pos += len(f); off.append(pos)
    with open(f'{out}/lvl{lev:02d}.rmj', 'wb') as f: f.write(struct.pack('<5I', 0x314A4D52, W, H, FPS, len(F)) + struct.pack(f'<{len(off)}I', *off) + b''.join(F))
    print('nível', lev, len(F), 'quadros', round(pos / 1e6, 1), 'MB', flush=True)
for n in sys.argv[2:]: grava(int(n), sys.argv[1])
