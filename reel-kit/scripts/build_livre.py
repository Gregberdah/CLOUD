#!/usr/bin/env python3
"""Carrousels "Ils nous observent" (4 x 10 slides, 4:5) -> HTML autonome + MP4 + PNG final par slide.

Usage: build_livre.py <out_dir> [--v2] [--imgs dir] [--cover couv.jpg] [--no-video] [--only 1-3,2-10] [--check t1,t2]
  --only : liste carrousel-slide à (re)rendre. --check : PNG de contrôle aux instants donnés, sans vidéo.
Sortie : carrousels.html, c<N>/slide-<NN>.mp4 + .png (1080x1350, 30 fps, H.264).
"""
import argparse, base64, os, shutil, subprocess
from concurrent.futures import ProcessPoolExecutor

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(KIT, "templates", "carousel_livre.html")
FONTS = {"__FONT_GARAMOND__": "EBGaramond-VF.ttf", "__FONT_GARAMOND_IT__": "EBGaramond-Italic-VF.ttf", "__FONT_INTER__": "Inter-SemiBold.ttf"}
FPS, NC, NS = 30, 4, 10

def cover_data(path):
    import io
    from PIL import Image
    im = Image.open(path).convert("RGB"); im.thumbnail((500, 720)); buf = io.BytesIO(); im.save(buf, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

def logos_data(d):
    import json, mimetypes
    out = {}
    for f in sorted(os.listdir(d)):
        n, ext = os.path.splitext(f); mt = "image/svg+xml" if ext == ".svg" else mimetypes.guess_type(f)[0]
        if mt and mt.startswith("image/"): out[n.lower()] = f"data:{mt};base64," + base64.b64encode(open(os.path.join(d, f), "rb").read()).decode()
    return json.dumps(out)

def imgs_data(d):
    import json
    out = {}
    for f in sorted(os.listdir(d)):
        n, ext = os.path.splitext(f)
        if ext.lower() in (".jpg", ".jpeg", ".png"): out[n.replace("portrait-", "")] = ("data:image/png;base64," if ext.lower() == ".png" else "data:image/jpeg;base64,") + base64.b64encode(open(os.path.join(d, f), "rb").read()).decode()
    return json.dumps(out)

def build_html(out, v2=False, cover=None, logos=None, imgs=None):
    html = open(SRC, encoding="utf-8").read()
    if imgs: html = html.replace("const IMG = {}; /*IMG*/", "const IMG = " + imgs_data(imgs) + ";", 1)
    if logos: html = html.replace("const LOGOS = {}; /*LOGOS*/", "const LOGOS = " + logos_data(logos) + ";", 1)
    if cover: html = html.replace("image: '' /*", "image: '" + cover_data(cover) + "' /*", 1)
    if v2: html = html.replace("const V2 = false;", "const V2 = true;", 1)
    for k, f in FONTS.items():
        b = base64.b64encode(open(os.path.join(KIT, "assets", "fonts", f), "rb").read()).decode()
        html = html.replace(k, f"'data:font/ttf;base64,{b}'")
    page = os.path.join(out, "carrousels-v2.html" if v2 else "carrousels.html"); open(page, "w", encoding="utf-8").write(html); return page

def browser(p):
    exe = "/opt/pw-browsers/chromium"
    return p.chromium.launch(args=["--no-sandbox"], **({"executable_path": exe} if os.path.exists(exe) else {}))

def open_slide(pg, page, c, s):
    pg.goto("file://" + os.path.abspath(page) + f"?c={c}&s={s}")
    pg.wait_for_function("window.READY === true", timeout=30000)
    return pg.evaluate("window.DURATION")

def render(job):
    page, out, slides = job
    from playwright.sync_api import sync_playwright
    done = []
    with sync_playwright() as p:
        b = browser(p); pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for c, s in slides:
            dur = open_slide(pg, page, c, s); n = int(round(dur * FPS))
            d = os.path.join(out, f"c{c}"); os.makedirs(d, exist_ok=True)
            tmp = os.path.join(d, f".frames-{s}"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
            for f in range(n):
                pg.evaluate(f"window.setTime({f / FPS:.5f})"); pg.screenshot(path=os.path.join(tmp, f"{f:05d}.png"))
            shutil.copy(os.path.join(tmp, f"{n - 1:05d}.png"), os.path.join(d, f"slide-{s:02d}.png"))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%05d.png"),
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium", "-movflags", "+faststart",
                            os.path.join(d, f"slide-{s:02d}.mp4")], check=True)
            shutil.rmtree(tmp); done.append(f"c{c}/slide-{s:02d} ({dur:.1f}s)")
        b.close()
    return done

def check(page, out, times):
    from playwright.sync_api import sync_playwright
    os.makedirs(out, exist_ok=True); errs = []
    with sync_playwright() as p:
        b = browser(p); pg = b.new_page(viewport={"width": 1080, "height": 1350})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        for c in range(1, NC + 1):
            for s in range(1, NS + 1):
                dur = open_slide(pg, page, c, s)
                for t in times:
                    pg.evaluate(f"window.setTime({min(t, dur):.3f})"); pg.screenshot(path=os.path.join(out, f"c{c}s{s:02d}_{t}.png"))
        b.close()
    print("erreurs JS :", errs or "aucune")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--no-video", action="store_true"); ap.add_argument("--only"); ap.add_argument("--check"); ap.add_argument("--v2", action="store_true"); ap.add_argument("--cover", help="couverture (jpg/png) pour la slide programme"); ap.add_argument("--imgs", help="dossier des portraits (studio, nb, rue) pour la slide 1 en V2"); ap.add_argument("--logos", help="dossier : fnac, cultura, leclerc, amazon, lamartine (svg/png)")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    page = build_html(a.out, a.v2, a.cover, a.logos, a.imgs); print("HTML ->", page)
    if a.check: return check(page, os.path.join(a.out, ".check"), [float(x) for x in a.check.split(",")])
    if a.no_video: return
    todo = [tuple(map(int, x.split("-"))) for x in a.only.split(",")] if a.only else [(c, s) for c in range(1, NC + 1) for s in range(1, NS + 1)]
    jobs = [(page, a.out, [x for i, x in enumerate(todo) if i % 4 == k]) for k in range(4)]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(render, [j for j in jobs if j[2]]): print("\n".join(r))

if __name__ == "__main__":
    main()
