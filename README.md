# EAG V4 - Session 3: GitHub Topic Scout Agent

## Assignment (from class, 2026-12-19)
Build an **agentic** app/plug-in: it must do what an LLM can't alone (live data, exact maths, multi-step research),
and the LLM must run **in a loop at least 3 times** before answering (fewer = score 0). Submit YouTube video + GitHub link.

## What this is
Give **one free-form query** - e.g. `best repos to learn AI agents and MCP servers`. The agent finds the top 5 GitHub repos
for **each topic in it**, judges them on standard criteria, reads the leaders' READMEs and recommends what to learn from.

### Tools (7)
| Tool | What it does |
|---|---|
| `split_topics(query)` | Query splitter: free-form query -> distinct topics ("and", commas, "vs") |
| `search_repos(topic)` | Top 5 non-archived repos on GitHub for a topic |
| `get_repo_stats(repo)` | Stars, forks, open issues, license, age, days since push, commits in last 30 days |
| `score_repo(repo)` | 0-100 score on standard criteria (below) |
| `get_readme(repo)` | README intro - is it learner-friendly? |
| `calculate(expr)` | Exact maths |
| `save_report(file, md)` | Writes the markdown report to `reports/` |

### Scoring criteria (100 pts)
Popularity 30 (log stars) - Growth 20 (stars/month) - Maintenance 20 (recent push) - Activity 15 (commits/30d) - Community 5 (fork ratio) - Health 10 (license, not archived). Final pick also weighs the README.

### The loop
`split_topics -> [search_repos -> (get_repo_stats -> score_repo) x5 -> get_readme x2] per topic -> save_report -> answer`
= 30+ LLM iterations for two topics. Same pattern as class demo `10_full_agent.py`: system prompt + tool registry + JSON parser + agent loop.

## Run
```
pip install -r requirements.txt
cp .env.example .env                  # add GEMINI_API_KEY (and optional GITHUB_TOKEN)
python topic_scout.py "best repos to learn AI agents and MCP servers"            # Gemini
python topic_scout.py --claude "best repos to learn AI agents and MCP servers"   # Claude Code CLI as the LLM
python topic_scout.py --mock                                                     # scripted LLM, offline loop demo
```

## Proof
- `demo/sample_run_claude_cli.txt` - full real run output
- `reports/` - report written by the agent

## Layout
- `topic_scout.py` - the assignment
- `practice/` - class demo code 01-12
