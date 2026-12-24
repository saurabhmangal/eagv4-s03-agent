# EAG V4 - Session 3: GitHub Topic Scout Agent

## Assignment (from class, 2026-12-19)
Build an **agentic** app/plug-in: it must do what an LLM can't alone (live data, exact maths, multi-step research),
and the LLM must run **in a loop at least 3 times** before answering (fewer = score 0). Submit YouTube video + GitHub link.

## What this is
`topic_scout.py` - give it one or more topics ("AI agents", "MCP servers"). The agent loops:
1. `search_repos(topic)` - top GitHub repos (live GitHub API)
2. `get_repo_stats(repo)` - stars, forks, age, days since last push
3. `calculate(expr)` - `growth_score = (stars / (age_days/30)) / (1 + days_since_push/30)`
4. ranks repos per topic and overall, recommends what to learn from.

Same pattern as class demo `10_full_agent.py`: system prompt + tool registry + JSON parser + agent loop (messages = working memory).

## Run
```
pip install -r requirements.txt
cp .env.example .env                  # add GEMINI_API_KEY (and optional GITHUB_TOKEN)
python topic_scout.py "AI agents" "MCP servers"            # Gemini
python topic_scout.py --claude "AI agents" "MCP servers"   # Claude Code CLI as the LLM, no key
python topic_scout.py --mock "AI agents"                   # scripted LLM, offline loop demo
```

## Proof of loop
`demo/sample_run_claude_cli.txt` - real run, 2 topics, **16 iterations** (search -> stats -> calculate per repo -> final ranking).

## Repo layout
- `topic_scout.py` - the assignment
- `practice/` - class demo code 01-12
