# EAG V4 – Session 3: Agentic AI

## Assignment (from class transcript, 2026-12-19)
Build an **agentic** app or Chrome plug-in (A1 = plain plug-in, A2 = + LLM, A3 = agent with tools).
- The agent must do something an LLM can't alone: exact maths, live data, or multi-step research.
- The LLM must run **in a loop, at least 3 iterations** before answering (otherwise score = 0).
- Submit: **YouTube video + GitHub link**.

## Contents
- `topic_scout.py` – my agent: Gemini (or `--mock`) + tools `calculate`, `web_search` (Wikipedia), `get_page_extract`. Rejects answers before 2 tool uses.
- `practice/` – class demo code (01–12): code.interact, pdb, async, LLM calls, full agent loop, Ollama variant.

## Run
```
pip install -r requirements.txt
cp .env.example .env   # add GEMINI_API_KEY
python agent.py "Find the capital of Bhutan, its population, then compute population * 0.059"
python agent.py --mock   # offline scripted LLM, shows the loop
```
Example loop: search -> page extract -> calculator -> answer (4 iterations).

## Key ideas from class
LLM = closed-book; agent = LLM + tools + loop. Loop: prompt -> LLM JSON -> run tool -> append result -> repeat until `{"answer": ...}`. Guard with `max_iterations`, tolerant JSON parsing, and unknown-tool errors fed back to the model.
