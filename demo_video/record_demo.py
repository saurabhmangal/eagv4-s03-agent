"""
Records a REAL run of the Chrome extension (Gemini + GitHub API) and builds demo_video/topic_scout_demo.mp4
Needs: pip install playwright (+ playwright install chromium), ffmpeg on PATH.
The Gemini key is read from ../.env and typed into the extension's settings by script (never printed).
"""
import os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "chrome_extension"
OUT = ROOT / "demo_video"
RAW = OUT / "raw"
shutil.rmtree(RAW, ignore_errors=True); RAW.mkdir(parents=True)
env = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().splitlines() if "=" in l)
KEY, MODEL = env["GEMINI_API_KEY"].strip(), env.get("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
try:
    GH = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, shell=True).stdout.strip()
except Exception:
    GH = ""
QUERY_CHIP = 0   # first example chip: the beginner query
marks = {}

with sync_playwright() as p:
    # ---- clip 1: the GitHub repo page (browser without the extension)
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, record_video_dir=str(RAW / "gh"), record_video_size={"width": 1280, "height": 800})
    pg = ctx.new_page()
    pg.goto("https://github.com/langchain-ai/langchain", wait_until="domcontentloaded")
    pg.wait_for_timeout(3000)
    for _ in range(3):
        pg.mouse.wheel(0, 350); pg.wait_for_timeout(1200)
    pg.wait_for_timeout(1500)
    ctx.close(); b.close()

    # ---- clip 2: the extension side panel, real run
    user = tempfile.mkdtemp()
    ctx = p.chromium.launch_persistent_context(
        user, headless=False, viewport={"width": 480, "height": 860},
        record_video_dir=str(RAW / "panel"), record_video_size={"width": 480, "height": 860},
        args=[f"--disable-extensions-except={EXT}", f"--load-extension={EXT}", "--headless=new"])
    sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker", timeout=15000)
    ext_id = re.match(r"chrome-extension://([a-z]+)/", sw.url).group(1)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    t0 = time.time()
    pg.goto(f"chrome-extension://{ext_id}/sidepanel.html")
    pg.evaluate("([k,m,g]) => chrome.storage.local.set({apiKey:k, model:m, ghToken:g})", [KEY, MODEL, GH])
    pg.reload(); pg.evaluate("document.getElementById('settings').open = true"); pg.wait_for_timeout(2500)  # settings visible (key is masked)
    pg.click("#saveSettings"); pg.wait_for_timeout(1500)
    pg.evaluate("document.getElementById('settings').open = false"); pg.wait_for_timeout(1000)
    pg.click(".chip >> nth=%d" % QUERY_CHIP); pg.wait_for_timeout(2500)
    marks["run"] = time.time() - t0
    pg.click("#run")
    pg.wait_for_selector("#answerBox:not([hidden])", timeout=25 * 60 * 1000)
    marks["done"] = time.time() - t0
    pg.wait_for_timeout(3000)
    pg.evaluate("document.getElementById('answerBox').scrollIntoView()")
    pg.wait_for_timeout(5000)
    marks["end"] = time.time() - t0
    stats = pg.evaluate("[document.getElementById('mIter').textContent, document.getElementById('mTools').textContent]")
    ctx.close()
print("marks", marks, "loops/tools", stats)
(OUT / "marks.txt").write_text(f"{marks}\n{stats}\n")
