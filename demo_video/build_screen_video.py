"""Build topic_scout_demo.mp4 from the REAL screen recording (screen_run.mp4 + screen_marks.txt)."""
import ast, subprocess, sys
from pathlib import Path
D = Path(__file__).resolve().parent
lines = (D / "screen_marks.txt").read_text().splitlines()
marks = ast.literal_eval(lines[0]); loops, tools = ast.literal_eval(lines[1])
SRC = D / "screen_run.mp4"
W, H, FPS, BG = 1280, 800, 25, "0x0f1115"
FONT, FONTB = "C\\:/Windows/Fonts/segoeui.ttf", "C\\:/Windows/Fonts/segoeuib.ttf"
CROP = "crop=1640:1000:0:0"          # drop the desktop edge visible around the two windows

def dt(text, x, y, size, bold=False, color="white"):
    text = text.replace("'", "").replace(":", "\\:").replace("%", "\\%")
    return f"drawtext=fontfile='{FONTB if bold else FONT}':text='{text}':x={x}:y={y}:fontsize={size}:fontcolor={color}"

def run(args):
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + args, capture_output=True, text=True)
    if r.returncode: print(r.stderr); sys.exit(1)

tmp = D / "_seg"; tmp.mkdir(exist_ok=True); segs = []

def card(name, rows, secs):
    f = tmp / f"s_{name}.mp4"
    vf = ",".join(dt(t, "(w-text_w)/2", y, s, b, c) for (t, y, s, b, c) in rows)
    run(["-f", "lavfi", "-i", f"color=c={BG}:s={W}x{H}:r={FPS}:d={secs}", "-vf", vf, "-pix_fmt", "yuv420p", str(f)]); segs.append(f)

def clip(name, start, end, caption, speed=1.0):
    f = tmp / f"s_{name}.mp4"
    vf = (f"trim=start={start}:end={end},setpts=(PTS-STARTPTS)/{speed},{CROP},scale={W}:-2,fps={FPS},"
          f"pad={W}:{H}:0:(oh-ih)/2:color={BG},drawbox=x=0:y={H-96}:w={W}:h=96:color=black@0.7:t=fill,"
          + dt(caption, 36, H - 68, 30, True))
    run(["-i", str(SRC), "-vf", vf, "-an", "-pix_fmt", "yuv420p", str(f)]); segs.append(f)

card("title", [("GitHub Topic Scout Agent", 270, 64, True, "white"),
               ("An agentic Chrome plug-in: Gemini + GitHub API in a tool-calling loop", 370, 28, False, "0x8b93a7"),
               ("EAG V4 - Session 3 assignment", 430, 24, False, "0x6ea8fe")], 5)
clip("a", 2, marks["use_page"], "Real GitHub data - an LLM alone would invent stars, forks and commits")
clip("b", marks["use_page"], marks["run"] + 6, "The plug-in sees the repo I am viewing and builds a query from it")
# the screen capture briefly went black twice (display glitch) - detect and cut those ranges out
import re
bd = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(SRC), "-vf", "crop=1640:1000:0:0,blackdetect=d=0.2:pic_th=0.85:pix_th=0.12", "-an", "-f", "null", "-"],
                    capture_output=True, text=True).stderr
black = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bd)]
start_c, end_c = marks["run"] + 6, marks["done"]
ranges, cur = [], start_c
for a, b in sorted(black):
    if b <= cur or a >= end_c: continue
    if a > cur: ranges.append((cur, a))
    cur = max(cur, b)
if cur < end_c: ranges.append((cur, end_c))
total = sum(b - a for a, b in ranges)
speed = max(1.0, total / 80)
for i, (a, b) in enumerate(ranges):
    clip(f"c{i}", a, b, "The agent loop (sped up): LLM -> tool call -> tool result -> LLM, with full history", speed)
clip("d", marks["done"], marks["end"], f"Final recommendation - {loops} loops, {tools} tool calls, every number from a tool")
card("outro", [("7 custom tools + a completeness guard", 300, 38, True, "white"),
               ("The guard rejects any answer until every topic is searched and every repo scored", 370, 24, False, "0x8b93a7"),
               ("github.com/saurabhmangal/eagv4-s03-agent", 450, 30, True, "0x6ea8fe")], 6)

lst = tmp / "list.txt"; lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs))
out = D / "topic_scout_demo.mp4"
run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p", str(out)])
print("built", out, out.stat().st_size // 1024, "KB")
