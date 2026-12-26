"""
REAL screen recording of the Chrome extension: launches a visible Chromium window with the extension loaded
(GitHub repo page on the left, the extension panel in its own window on the right), drives it, and captures the
actual desktop with ffmpeg (gdigrab). Key/token are loaded from ../.env and `gh auth token`, never printed.
"""
import os, re, subprocess, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "chrome_extension"
OUT = Path(__file__).resolve().parent
env = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().splitlines() if "=" in l)
KEY, MODEL = env["GEMINI_API_KEY"].strip(), env.get("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
GH = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, shell=True).stdout.strip()

GH_W, PANEL_W, H = 1150, 520, 1030           # window sizes on a 1920x1080 screen
REC = {"w": GH_W + PANEL_W, "h": H}
marks = {}
video = OUT / "screen_run.mp4"

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        tempfile.mkdtemp(), headless=False, viewport=None, no_viewport=True,
        args=[f"--disable-extensions-except={EXT}", f"--load-extension={EXT}",
              f"--window-position=0,0", f"--window-size={GH_W},{H}", "--no-first-run", "--disable-infobars"])
    sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker", timeout=15000)
    ext_id = re.match(r"chrome-extension://([a-z]+)/", sw.url).group(1)
    gh = ctx.pages[0]
    gh.goto("https://github.com/langchain-ai/langchain", wait_until="domcontentloaded")

    # preload settings via a temporary extension tab (so the key never appears on screen)
    tmp = ctx.new_page(); tmp.goto(f"chrome-extension://{ext_id}/sidepanel.html")
    tmp.evaluate("([k,m,g]) => chrome.storage.local.set({apiKey:k, model:m, ghToken:g})", [KEY, MODEL, GH])
    gh.bring_to_front(); tmp.wait_for_timeout(500)

    def place(page, left, width):
        cdp = ctx.new_cdp_session(page)
        wid = cdp.send("Browser.getWindowForTarget")["windowId"]
        cdp.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
        cdp.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"left": left, "top": 0, "width": width, "height": H}})
        return cdp.send("Browser.getWindowBounds", {"windowId": wid})["bounds"]

    # open the extension panel in its own window next to the GitHub window, then pin both windows exactly
    with ctx.expect_page() as pop:
        tmp.evaluate(f"chrome.windows.create({{url:'chrome-extension://{ext_id}/sidepanel.html', type:'popup', left:{GH_W}, top:0, width:{PANEL_W}, height:{H}}})")
    panel = pop.value
    tmp.close()
    print("gh bounds", place(gh, 0, GH_W), "panel bounds", place(panel, GH_W, PANEL_W))
    panel.wait_for_selector("#pageBar:not([hidden])", timeout=20000)
    gh.bring_to_front(); gh.wait_for_timeout(800)
    if os.environ.get("DRY"):   # layout check only: one frame of the capture region, then exit
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "gdigrab", "-offset_x", "0", "-offset_y", "0", "-video_size",
                        f"{REC['w']}x{REC['h']}", "-i", "desktop", "-frames:v", "1", str(OUT / "dry.png")])
        ctx.close(); raise SystemExit(0)
    # start the screen recorder
    rec = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "gdigrab", "-framerate", "20",
                            "-offset_x", "0", "-offset_y", "0", "-video_size", f"{REC['w']}x{REC['h']}", "-i", "desktop",
                            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-pix_fmt", "yuv420p", str(video)],
                           stdin=subprocess.PIPE)
    t0 = time.time(); T = lambda: round(time.time() - t0, 1)
    try:
        gh.wait_for_timeout(2500)
        for _ in range(4):
            gh.mouse.wheel(0, 380); gh.wait_for_timeout(1300)
        marks["panel_open"] = T()
        panel.evaluate("document.getElementById('settings').open = true"); panel.wait_for_timeout(3000)
        panel.evaluate("document.getElementById('settings').open = false"); panel.wait_for_timeout(1500)
        marks["use_page"] = T()
        panel.click("#usePage"); panel.wait_for_timeout(3500)
        marks["run"] = T()
        panel.click("#run")
        panel.wait_for_selector("#answerBox:not([hidden])", timeout=25 * 60 * 1000)
        marks["done"] = T()
        panel.wait_for_timeout(4000)
        panel.evaluate("document.getElementById('answerBox').scrollIntoView()")
        panel.wait_for_timeout(8000)
        marks["end"] = T()
        stats = panel.evaluate("[document.getElementById('mIter').textContent, document.getElementById('mTools').textContent]")
    finally:
        try: rec.stdin.write(b"q"); rec.stdin.flush()
        except Exception: pass
        rec.wait(timeout=60)
        ctx.close()
print("marks", marks, stats)
(OUT / "screen_marks.txt").write_text(f"{marks}\n{stats}\n")
