#!/usr/bin/env python3
"""Carrousel animé 4:5 (8 slides) -> HTML autonome + 1 MP4 par slide + 1 PNG de couverture par slide.

Usage: build_carousel.py <out_dir> [--config config.json] [--no-video] [--slides 1,4]
--config : JSON qui écrase des clés de CONFIG (titre, auteur, phrase, courbe...).
Sortie : carrousel.html (polices en base64, s'ouvre partout), slide-0N.mp4 (1080x1350, 30 fps, H.264), slide-0N.png.
"""
import argparse, base64, json, os, re, shutil, subprocess, sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(KIT, "templates", "carousel_anima.html")
FONTS = {"__FONT_SERIF__": "InstrumentSerif-Italic.ttf", "__FONT_INTER__": "Inter-SemiBold.ttf", "__FONT_MONO__": "DMMono-Medium.ttf"}
DUR, FPS = 6, 30

def build_html(cfg):
    html = open(SRC, encoding="utf-8").read()
    for k, f in FONTS.items():
        b = base64.b64encode(open(os.path.join(KIT, "assets", "fonts", f), "rb").read()).decode()
        html = html.replace(k, f"'data:font/ttf;base64,{b}'")
    if cfg:
        html = html.replace("const DUR = 6;", "Object.assign(CONFIG, " + json.dumps(cfg, ensure_ascii=False) + ");\nconst DUR = 6;", 1)
    return html

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--config"); ap.add_argument("--no-video", action="store_true"); ap.add_argument("--slides", default="1,2,3,4,5,6,7,8")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    cfg = json.load(open(a.config, encoding="utf-8")) if a.config else None
    page = os.path.join(a.out, "carrousel.html")
    open(page, "w", encoding="utf-8").write(build_html(cfg))
    print("HTML ->", page)
    if a.no_video: return
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        exe = "/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None
        b = p.chromium.launch(args=["--no-sandbox"], **({"executable_path": exe} if exe else {}))
        pg = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        for n in map(int, a.slides.split(",")):
            tmp = os.path.join(a.out, f".frames-{n}"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
            pg.goto("file://" + os.path.abspath(page) + f"?slide={n}")
            pg.wait_for_function("window.READY === true", timeout=30000); pg.evaluate("document.fonts.ready")
            for f in range(DUR * FPS):
                pg.evaluate(f"window.setTime({f / FPS:.5f})")
                pg.screenshot(path=os.path.join(tmp, f"{f:05d}.png"))
            shutil.copy(os.path.join(tmp, f"{DUR * FPS - 1:05d}.png"), os.path.join(a.out, f"slide-{n:02d}.png"))
            mp4 = os.path.join(a.out, f"slide-{n:02d}.mp4")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%05d.png"),
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "slow", "-movflags", "+faststart", mp4], check=True)
            shutil.rmtree(tmp); print("MP4 ->", mp4)
        b.close()

if __name__ == "__main__":
    main()
