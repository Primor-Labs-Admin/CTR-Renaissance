#!/usr/bin/env python3
# Crash Team Racer Renaissance - preparo das partes HD feitas a partir do disco do próprio jogador:
# cenário das 17 pistas, texturas, ícones e prévias da seleção. Roda uma vez, no computador dele, e nada sai dali.
# Uso: preparar.py [--texto] [--refazer]     saída: 0 = pronto ou "jogar agora"; 1 = fechou; 2 = erro
import concurrent.futures as cf, fcntl, glob, json, os, queue, re, shutil, signal, struct, subprocess, sys, threading, time
AQUI = os.path.dirname(os.path.abspath(__file__)); JOGO = os.path.dirname(AQUI); HD = JOGO + "/assets_hd"
MARCA = HD + "/.preparado"; PISTAS = range(17); NIVEIS = range(25)
CPU = os.cpu_count() or 2


def pasta_trabalho():
    for p in (AQUI + "/trabalho", os.path.expanduser("~/.cache/ctr-renaissance-preparo")):
        try:
            os.makedirs(p, exist_ok=True)
            if not os.path.islink(p + "/teste"): os.symlink("x", p + "/teste")
            os.remove(p + "/teste")
            return p
        except OSError:
            continue
    raise RuntimeError("Não consegui criar a pasta de trabalho. Extraia o jogo numa pasta sua, com permissão de escrita.")


class Preparo:
    def __init__(self, aviso):
        self.aviso, self.parar, self.vivos, self.trava = aviso, threading.Event(), set(), threading.Lock()

    def roda(self, cmd, log, **k):
        if self.parar.is_set(): raise InterruptedError
        lim = k.pop("limite", 1800)
        with open(log, "w") as f:
            p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, **k)
            with self.trava: self.vivos.add(p)
            try: r = p.wait(lim)
            except subprocess.TimeoutExpired: self.mata(p); r = -1
            except BaseException: self.mata(p); raise
            finally:
                with self.trava: self.vivos.discard(p)
        if self.parar.is_set(): raise InterruptedError
        return r

    @staticmethod
    def mata(p):
        try: os.killpg(p.pid, 15); p.wait(5)
        except Exception:
            try: os.killpg(p.pid, 9)
            except Exception: pass

    def cancela(self):
        self.parar.set()
        with self.trava: v = list(self.vivos)
        for p in v: self.mata(p)

    def etapa(self, texto, ini, fim, itens, faz, juntos):
        """Roda faz(item) em paralelo; o que falhar é tentado de novo, um por vez."""
        feitos, falhas = 0, []
        self.aviso(ini, texto)
        with cf.ThreadPoolExecutor(max(1, juntos)) as ex:
            fut = {ex.submit(faz, i): i for i in itens}
            try:
                for f in cf.as_completed(fut):
                    try: f.result()
                    except InterruptedError: raise
                    except Exception as e: falhas.append((fut[f], e))
                    feitos += 1
                    self.aviso(ini + (fim - ini) * feitos / max(1, len(fut)), f"{texto} ({feitos} de {len(fut)})")
            except BaseException:   # interrompido: encerra o que está rodando antes de sair
                self.cancela(); ex.shutdown(wait=False, cancel_futures=True); raise
        for i, _ in falhas: faz(i)

    def tudo(self):
        T = self.T = pasta_trabalho(); S = T + "/saida"
        self.unico = open(T + "/em_uso", "w")
        try: fcntl.flock(self.unico, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError("O preparo já está aberto em outra janela.")
        livre = shutil.disk_usage(T).free
        if livre < 3 << 30: raise RuntimeError(f"Faltam {(3 << 30) - livre >> 20} MB livres em disco. O preparo usa 3 GB e devolve 2 GB no fim.")
        for d in ("tex", "ico", "lev", "logs", "tmp", "ok", "caixa/assets_hd/cenarios", "bin"): os.makedirs(f"{T}/{d}", exist_ok=True)
        for f in glob.glob(T + "/tmp/*"): shutil.rmtree(f, ignore_errors=True)
        env = self.env = dict(os.environ, TMPDIR=T + "/tmp", CTR_PYTHON=sys.executable, CTR_PREPARO=AQUI, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2",
                              SDL_AUDIODRIVER="dummy", PATH=T + "/bin:" + os.environ.get("PATH", "/usr/bin:/bin"))
        lib = env.get("LD_LIBRARY_PATH", ""); env["LD_LIBRARY_PATH"] = (lib + ":" if lib else "") + AQUI + "/lib64"
        # copia a cadeia de ferramentas para a pasta de trabalho: elas gravam em <raiz>/assets_hd
        F = self.F = T + "/caixa"
        shutil.rmtree(F + "/local_data/realesrgan", ignore_errors=True); shutil.copytree(AQUI + "/ferramentas", F, dirs_exist_ok=True)
        if not os.path.islink(F + "/local_data/levels"): os.symlink(T + "/lev", F + "/local_data/levels")
        E = F + "/local_data/realesrgan"; shutil.copy(AQUI + "/ampliador.py", E + "/ampliador.py")
        with open(E + "/realesrgan-ncnn-vulkan", "w") as f: f.write('#!/bin/sh\nexec "$CTR_PYTHON" "$(dirname "$0")/ampliador.py" "$@"\n')
        shutil.copy(AQUI + "/ffmpeg", T + "/bin/ffmpeg")
        for x in (E + "/realesrgan-ncnn-vulkan", E + "/realesrgan-ncnn-vulkan.bin", T + "/bin/ffmpeg"): os.chmod(x, 0o755)
        ok = lambda n: os.path.exists(f"{T}/ok/{n}"); pronto = lambda n: open(f"{T}/ok/{n}", "w").close()

        self.aviso(0, "Verificando a placa de vídeo")
        t = T + "/tmp/prova"; os.makedirs(t + "/i"); os.makedirs(t + "/o")
        shutil.copy(AQUI + "/prova.png", t + "/i/a.png")
        vk = self.roda([E + "/realesrgan-ncnn-vulkan", "-i", t + "/i", "-o", t + "/o", "-n", "realesrgan-x4plus", "-s", "4", "-f", "png"], T + "/logs/vulkan.log", env=env, limite=60) == 0 and os.path.exists(t + "/o/a.png")
        if not vk: env["CTR_SEM_VULKAN"] = "1"
        jogos = min(3, max(1, CPU // 3)); py = [sys.executable]

        def extrai(n):
            if ok(f"ext{n}"): return
            R = self.pasta_jogo(f"x{n}", HD); os.makedirs(R + "/ico", exist_ok=True)
            e = dict(REN_TEXDUMP=T + "/tex", REN_ICONDUMP=R + "/ico")
            if n >= 100:   # corrida escolhida pelo menu: traz os menus, os itens e os adversários
                L = ["until menu 0 200000", "wait 300", "tap START 8 150", "tap START 8 150", "tap DOWN 8 40", "tap DOWN 8 40"] + ["tap CROSS 8 100"] * 3 + ["tap CROSS 8 120"] * 2 + ["wait 60"]
                L += ["tap DOWN 8 40"] * (n - 100) + ["wait 30", "tap CROSS 8 120", "tap CROSS 8 120", "until ingame 0 6000", "until go 0 3000", "autopilot on", "wait 3000"]
            else:
                L = ["until menu 0 200000", "until ingame 0 20000", "until go 0 5000", "autopilot on", f"wait {3300 if n < 18 else 2400}"]
                e.update(REN_RECORD_LEVEL=str(n), REN_LEVEL_EXPORT=T + "/lev")
            open(R + "/r.txt", "w").write("\n".join(L + ["exit"]) + "\n")
            r = self.jogo(R, f"ext{n}", ["--ren-size", "640x360"], **e)
            if r != 0 or (n < 100 and not os.path.exists(f"{T}/lev/lvl{n:02d}_tiles.bin")): raise RuntimeError(self.erro_jogo(f"ext{n}"))
            pronto(f"ext{n}")
        self.etapa("Lendo as pistas do seu disco", 1, 30, list(NIVEIS) + list(range(100, 118)), extrai, jogos)
        with open(T + "/ico/tabela.txt", "w") as f:
            for n in list(NIVEIS) + list(range(100, 118)):
                for a in glob.glob(f"{T}/x{n}/ico/*.rgba"): shutil.copy(a, T + "/ico/")
                f.write(open(f"{T}/x{n}/ico/tabela.txt").read())

        # texturas em lotes: dá para medir o avanço e retomar
        nomes = sorted(os.path.basename(x) for x in glob.glob(T + "/tex/*.ppm")); lotes = [nomes[i::16] for i in range(16)]

        def amplia(k):
            if ok(f"tex{k}"): return
            d = f"{T}/tmp/lote{k}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
            for x in lotes[k]: os.link(f"{T}/tex/{x}", f"{d}/{x}")
            if self.roda(py + [F + "/tools/texpack/ampliar.py", d, f"{S}/texturas_{k}"], f"{T}/logs/tex{k}.log", env=env) != 0: raise RuntimeError(f"Falha ao ampliar as texturas (veja {T}/logs/tex{k}.log)")
            shutil.rmtree(d); pronto(f"tex{k}")
        self.etapa("Ampliando as texturas", 30, 50, range(16), amplia, 2)

        def icones(_):
            if ok("ico"): return
            os.makedirs(T + "/sem_retratos", exist_ok=True)
            if self.roda(py + [F + "/tools/texpack/icones.py", T + "/ico", T + "/sem_retratos", S + "/icones"], T + "/logs/icones.log", env=env) != 0: raise RuntimeError(f"Falha nos ícones (veja {T}/logs/icones.log)")
            pronto("ico")
        self.etapa("Redesenhando os ícones", 50, 52, [0], icones, 1)

        def cenario(n):
            if ok(f"cen{n}"): return
            # Crash Cove tem cenário próprio no pacote: dela só faltam os ladrilhos
            if self.roda(py + [F + "/tools/cenario/ladrilhos.py", str(n)], f"{T}/logs/cen{n}.log", env=env) != 0: raise RuntimeError(f"Falha no cenário {n} (veja {T}/logs/cen{n}.log)")
            pronto(f"cen{n}")
        self.etapa("Reconstruindo o cenário das pistas", 52, 80, PISTAS, cenario, min(3, max(1, CPU // 2)))
        self.instala(S)

        def previa(n):
            if ok(f"vid{n}") or n == 3: return
            R = self.pasta_jogo(f"v{n}", HD); arena = n >= 18
            L = ["dump off", "until menu 0 200000", "until ingame 0 20000", "until go 0 5000"]
            if arena: L += ["autopilot on", "wait 60", "dump on", "trace on", "wait 3600", "dump off", "trace off", "wait 10"]
            else: L += ["wait 20"] + ["dump on", "wait 160", "dump off", "wait 640"] * 5
            open(R + "/r.txt", "w").write("\n".join(L + ["exit"]) + "\n")
            if self.jogo(R, f"vid{n}", ["--ren-size", "1280x720", "--ren-dump", R + "/q.bin", "--ren-trace", R + "/t.txt"], REN_RECORD_LEVEL=str(n)) != 0: raise RuntimeError(self.erro_jogo(f"vid{n}"))
            self.monta_previa(n, R, arena); shutil.rmtree(R); pronto(f"vid{n}")
        self.etapa("Gravando as prévias das pistas", 82, 99, NIVEIS, previa, jogos)
        with open(MARCA, "w") as f: json.dump({"versao": 1, "vulkan": bool(vk)}, f)
        self.aviso(99.5, "Limpando os arquivos temporários"); shutil.rmtree(T, ignore_errors=True)
        return vk

    def pasta_jogo(self, nome, hd):
        R = f"{self.T}/{nome}"; shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
        os.symlink(hd, R + "/assets_hd"); os.symlink(JOGO + "/assets", R + "/assets")
        try: os.link(JOGO + "/ctr_native", R + "/ctr_native")
        except OSError: shutil.copy(JOGO + "/ctr_native", R + "/ctr_native")
        return R

    def jogo(self, R, log, mais, **e):
        return self.roda(["nice", "./ctr_native", "--ren-headless", "--ren-turbo", "--ren-mode", "hd", "--ren-script", "r.txt"] + mais, f"{self.T}/logs/{log}.log", cwd=R, env=dict(self.env, **e), limite=900)

    def erro_jogo(self, n):
        try: fim = open(f"{self.T}/logs/{n}.log", errors="replace").read()[-600:]
        except OSError: fim = ""
        return "O jogo não conseguiu ler a pista. Confira se assets/ctr-u.bin é a versão americana (SCUS-94426) e se as bibliotecas de 32 bits estão instaladas.\n\n" + fim

    def instala(self, S):
        """Põe tudo no lugar de uma vez; o que já veio no pacote não é trocado."""
        self.aviso(80, "Colocando tudo no lugar")
        os.makedirs(HD + "/texturas", exist_ok=True); linhas = []
        for d in glob.glob(S + "/texturas_*"):
            linhas += open(d + "/indice.txt").read().split("\n")
            for x in glob.glob(d + "/*.png"): shutil.move(x, HD + "/texturas/" + os.path.basename(x))
        for x in glob.glob(S + "/icones/*.png"):
            if not os.path.exists(HD + "/icones/" + os.path.basename(x)): shutil.move(x, HD + "/icones/")
        C = self.F + "/assets_hd/cenarios"
        for n in PISTAS:
            d = f"{HD}/cenarios/lvl{n:02d}"; os.makedirs(d + "/tiles", exist_ok=True)
            for x in glob.glob(f"{C}/lvl{n:02d}/tiles/*"):
                if not os.path.exists(d + "/tiles/" + os.path.basename(x)): shutil.move(x, d + "/tiles/")
            if n != 3 and os.path.exists(f"{C}/lvl{n:02d}/cena.bin"): shutil.move(f"{C}/lvl{n:02d}/cena.bin", d + "/cena.bin")
        linhas = sorted(x for x in set(linhas) if x)
        if linhas:
            with open(HD + "/texturas/indice.novo", "w") as f: f.write("\n".join(linhas) + "\n")
            os.replace(HD + "/texturas/indice.novo", HD + "/texturas/indice.txt")

    @staticmethod
    def monta_previa(n, R, arena):
        b, F, o = open(R + "/q.bin", "rb").read(), [], 0
        while o + 4 <= len(b): t, = struct.unpack_from("<I", b, o); F.append(b[o + 4:o + 4 + t]); o += 4 + t
        if arena:   # fica com os cinco trechos em que o kart anda livre
            v = [abs(int(m.group(1))) for m in re.finditer(r"\| D0 .*? s=(-?\d+)", open(R + "/t.txt").read())][-len(F):]; N, usado = 84, []
            for q in sorted(range(0, len(v) - N, 6), key=lambda i: -(sum(v[i:i + N]) / N + 2 * min(v[i:i + N]))):
                if all(abs(q - u) >= N + 40 for u in usado): usado.append(q)
                if len(usado) == 5: break
            F = [f for q in sorted(usado) for f in F[q:q + N]]
        if not 100 < len(F) < 4096: raise RuntimeError(f"A prévia da pista {n} saiu com {len(F)} quadros.")
        pos = 20 + 4 * (len(F) + 1); off = [pos]
        for f in F: pos += len(f); off.append(pos)
        os.makedirs(HD + "/videos", exist_ok=True); p = f"{HD}/videos/lvl{n:02d}.rmj"
        with open(p + ".novo", "wb") as f: f.write(struct.pack("<5I", 0x314A4D52, 800, 450, 30, len(F)) + struct.pack(f"<{len(off)}I", *off) + b"".join(F))
        os.replace(p + ".novo", p)


SEM_VULKAN = "Sua placa não aceitou o Vulkan, então as texturas foram ampliadas com um filtro mais simples.\nSe instalar o Vulkan depois, rode: preparo/preparar.sh --refazer"


def em_texto():
    signal.signal(signal.SIGINT, signal.default_int_handler); signal.signal(signal.SIGTERM, signal.default_int_handler)
    ult = [""]

    def aviso(p, t):
        if t != ult[0]: print(f"[{p:3.0f}%] {t}", flush=True); ult[0] = t
    p = Preparo(aviso)
    try: vk = p.tudo()
    except KeyboardInterrupt: p.cancela(); print("Interrompido. Na próxima vez continua de onde parou."); return 1
    except Exception as e: p.cancela(); print("ERRO:", e); return 2
    print("[100%] Pronto." + ("" if vk else "\n" + SEM_VULKAN)); return 0


def em_janela():
    import tkinter as tk
    from tkinter import ttk
    J = tk.Tk(); J.title("Crash Team Racer Renaissance"); J.configure(bg="#0d1b3d", padx=28, pady=24); J.resizable(False, False)
    r = {"fim": 1}; fila = queue.Queue(); prep = Preparo(lambda p, t: fila.put(("anda", p, t)))
    tk.Label(J, text="Preparar o visual HD", font=("Sans", 18, "bold"), fg="#ffc420", bg="#0d1b3d").pack(anchor="w")
    msg = tk.Label(J, justify="left", wraplength=520, font=("Sans", 11), fg="white", bg="#0d1b3d",
                   text="O cenário HD das pistas, as texturas e os ícones são feitos aqui, a partir do seu disco. É só na primeira vez e usa 3 GB livres.\n\nLeva cerca de 30 minutos numa placa de vídeo intermediária e pode passar de uma hora em computadores modestos. Se fechar no meio, continua de onde parou.")
    msg.pack(anchor="w", pady=(10, 14))
    ttk.Style(J).configure("Horizontal.TProgressbar", thickness=16)
    bar = ttk.Progressbar(J, length=520, maximum=100); est = tk.Label(J, font=("Sans", 10), fg="#9fd0ff", bg="#0d1b3d")
    bt = tk.Frame(J, bg="#0d1b3d"); bt.pack(anchor="e", side="bottom", pady=(16, 0))

    def sai(c): r["fim"] = c; prep.cancela(); J.destroy()

    def trabalha():
        try: fila.put(("fim", prep.tudo()))
        except InterruptedError: pass
        except Exception as e: prep.cancela(); fila.put(("erro", str(e)))

    def comeca():
        b1.destroy(); b2.config(text="Parar e jogar assim"); bar.pack(anchor="w"); est.pack(anchor="w", pady=(6, 0)); J.t0 = time.time()
        threading.Thread(target=trabalha, daemon=True).start(); olha()

    def olha():
        try:
            while True:
                m = fila.get_nowait()
                if m[0] == "anda":
                    s = int(time.time() - J.t0); bar["value"] = m[1]; est.config(text=f"{m[2]}  ·  {s // 60} min {s % 60:02d} s")
                elif m[0] == "fim":
                    bar["value"] = 100; est.config(text="Pronto."); msg.config(text="Tudo pronto. Bom jogo!" + ("" if m[1] else "\n\n" + SEM_VULKAN)); b2.config(text="Jogar"); return
                else:
                    msg.config(text="Não deu para terminar.\n\n" + m[1][:900]); b2.config(text="Jogar sem as pistas HD"); return
        except queue.Empty: pass
        J.after(200, olha)
    st = dict(font=("Sans", 11, "bold"), relief="flat", padx=16, pady=8)
    b2 = tk.Button(bt, text="Jogar agora, sem preparar", command=lambda: sai(0), bg="#24408a", fg="white", **st); b2.pack(side="left", padx=(0, 10))
    b1 = tk.Button(bt, text="Preparar", command=comeca, bg="#ffc420", fg="#0d1b3d", **st); b1.pack(side="left")
    J.protocol("WM_DELETE_WINDOW", lambda: sai(1))
    if "--ja" in sys.argv: J.after(300, comeca)
    J.mainloop(); return r["fim"]


if __name__ == "__main__":
    if "--refazer" in sys.argv and os.path.exists(MARCA):
        os.remove(MARCA)
    if os.path.exists(MARCA): sys.exit(0)
    if "--texto" in sys.argv: sys.exit(em_texto())
    try:
        import tkinter; tkinter.Tk().destroy()
    except Exception: sys.exit(em_texto())
    sys.exit(em_janela())
