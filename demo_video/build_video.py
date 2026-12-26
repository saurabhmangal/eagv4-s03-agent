"""Assemble raw clips (from record_demo.py) into topic_scout_demo.mp4 with title card, captions, speed-up and outro."""
import ast, glob, subprocess, sys
from pathlib import Path
D = Path(__file__).resolve().parent
RAW = D / "raw"
marks = ast.literal_eval((D / "marks.txt").read_text().splitlines()[0])
loops, tools = ast.literal_eval((D / "marks.txt").read_text().splitlines()[1])
gh = sorted(glob.glob(str(RAW / "gh" / "*.webm")))[0]
panel = sorted(glob.glob(str(RAW / "panel" / "*.webm")))[0]
FONT = "C\\:/Windows/Fonts/segoeui.ttf"
FONTB = "C\\:/Windows/Fonts/segoeuib.ttf"
W, H, FPS = 1280, 800, 25
BG = "0x0f1115"

def dt(text, x, y, size, font=FONT, color="white", extra=""):
    text = text.replace("'", "").replace(":", "\\:").replace("%", "\\%")
    return f"drawtext=fontfile='{FONT if font==FONT else FONTB}':text='{text}':x={x}:y={y}:fontsize={size}:fontcolor={color}{extra}"

def run(args):
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + args, capture_output=True, text=True)
    if r.returncode: print(r.stderr); sys.exit(1)

tmp = D / "_seg"; tmp.mkdir(exist_ok=True)
segs = []

def card(name, lines, secs):
    f = tmp / f"{name}.mp4"
    vf = ",".join(dt(t, "(w-text_w)/2", y, s, fb, c) for (t, y, s, fb, c) in lines)
    run(["-f", "lavfi", "-i", f"color=c={BG}:s={W}x{H}:r={FPS}:d={secs}", "-vf", vf, "-pix_fmt", "yuv420p", str(f)])
    segs.append(f)

card("title", [("GitHub Topic Scout Agent", 270, 64, FONTB, "white"),
               ("An agentic Chrome plug-in: Gemini + GitHub API in a tool-calling loop", 370, 28, FONT, "0x8b93a7"),
               ("EAG V4 - Session 3 assignment", 430, 24, FONT, "0x6ea8fe")], 5)

def clip(name, src, start, end, caption_lines, speed=1.0, panel_layout=False):
    f = tmp / f"{name}.mp4"
    dur = end - start
    if panel_layout:
        base = f"[0:v]trim=start={start}:end={end},setpts=(PTS-STARTPTS)/{speed},scale=-2:{H},fps={FPS},pad={W}:{H}:{W-480}:0:color={BG}"
    else:
        base = f"[0:v]trim=start={start}:end={end},setpts=(PTS-STARTPTS)/{speed},scale={W}:{H},fps={FPS}"
    caps = ",".join(dt(t, 40, 90 + i * 46, 30 if i == 0 else 24, FONTB if i == 0 else FONT, "white" if i == 0 else "0xb8c0d4") for i, t in enumerate(caption_lines))
    if panel_layout:
        base += "," + caps
    else:
        base += f",drawbox=x=0:y={H-110}:w={W}:h=110:color=black@0.65:t=fill,{dt(caption_lines[0], 40, H-80, 30, FONTB)}"
    run(["-i", src, "-filter_complex", base + "[v]", "-map", "[v]", "-an", "-pix_fmt", "yuv420p", str(f)])
    segs.append(f)

clip("gh", gh, 0, 9, ["Real GitHub data - stars, forks, commits. An LLM alone would invent these numbers."])
pre = marks["run"] + 4
clip("p1", panel, 0, pre, ["1. Ask in plain English", "Pick a query. The agent splits it into topics,", "then searches GitHub for each one."], panel_layout=True)
clip("p2", panel, pre, marks["done"], ["2. The agent loop runs (sped up)", f"LLM -> tool call -> tool result -> LLM ...", "Each loop sees the full history.", "Tools: split_topics, search_repos,", "get_repo_stats, score_repo, get_readme,", "calculate, save_report"], speed=max(1.0, (marks["done"] - pre) / 75), panel_layout=True)
clip("p3", panel, marks["done"], marks["end"], ["3. Final recommendation", f"{loops} loops, {tools} tool calls.", "Every score comes from a tool result,", "not from the model's memory."], panel_layout=True)
card("outro", [("Built with 7 custom tools + a completeness guard", 300, 36, FONTB, "white"),
               ("The guard rejects any answer until every topic is searched and every repo scored", 370, 24, FONT, "0x8b93a7"),
               ("github.com/saurabhmangal/eagv4-s03-agent", 450, 30, FONTB, "0x6ea8fe")], 6)

lst = tmp / "list.txt"
lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs))
out = D / "topic_scout_demo.mp4"
run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p", str(out)])
print("built", out, out.stat().st_size // 1024, "KB")
