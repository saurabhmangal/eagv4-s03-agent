# EAG V4 - Session 3: GitHub Topic Scout Agent

**Demo video (YouTube): https://youtu.be/nklxQuDYXaY**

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
Popularity 25 - Growth 15 - Maintenance 15 - Activity 10 - Community 5 - Health 10 - Relevance to topic 10 - Learner fit 10 (tutorial/beginner/examples signals). Off-topic search hits are filtered out; the final pick must be backed by its README.

### The loop
`split_topics -> [search_repos -> (get_repo_stats -> score_repo) x5 -> get_readme x2] per topic -> save_report -> answer`
= 30+ LLM iterations for two topics. Same pattern as class demo `10_full_agent.py`: system prompt + tool registry + JSON parser + agent loop.

## Assignment checklist (from the lesson page)
- [x] Agent handles what an LLM can't do alone: live GitHub data + exact scoring maths
- [x] LLM called in a loop; every query carries all past interaction (`messages` list is rebuilt into the prompt each iteration)
- [x] Reasoning chain shown: each LLM reply, tool call and tool result is printed
- [x] 7 custom tools, each with a name, a described schema (`TOOL_SCHEMAS` in code) and helpful error messages
- [x] LLM logs in `demo/` (copy of the full conversation, tool calls and results)
- [x] Completeness guard: the final answer is rejected until every topic is searched and every repo scored (stops the LLM inventing data)

## Which tools the agent used in each example (from the logs in `demo/`)
| Example (log file) | LLM | Iterations | Tools used (calls) |
|---|---|---|---|
| "best repos to learn AI agents and MCP servers" (`demo/sample_run_claude_cli.txt`) | Claude CLI | 32 | split_topics 1, search_repos 2, get_repo_stats 10, score_repo 10, get_readme 7, save_report 1 |
| Beginner query: agent frameworks, multi-agent systems, agent memory (`demo/sample_run_beginner_query_v2.txt`) | Claude CLI | 46 | split_topics 1, search_repos 4, get_repo_stats 14, score_repo 15, get_readme 10, save_report 1 |
| Same beginner query (`demo/sample_run_gemini_beginner_query.txt`) | Gemini | 41 | split_topics 1, search_repos 3, get_repo_stats 14, score_repo 14, get_readme 4, save_report 2 (guard rejected 2 early answers) |

`calculate` is available for extra maths; the scoring maths itself runs inside `score_repo`.

## Run
```
pip install -r requirements.txt
cp .env.example .env                  # add GEMINI_API_KEY (and optional GITHUB_TOKEN)
python topic_scout.py "best repos to learn AI agents and MCP servers"            # Gemini
python topic_scout.py --claude "best repos to learn AI agents and MCP servers"   # Claude Code CLI as the LLM
python topic_scout.py --mock                                                     # scripted LLM, offline loop demo
```

## Proof
- `demo/sample_run_claude_cli.txt` and `demo/sample_run_beginner_query_v2.txt` (46 iterations) - full real runs
- `reports/` - reports written by the agent
- `demo/sample_run_gemini_beginner_query.txt` - real Gemini run (41 iterations). `demo/_bad_gemini_run_hallucinated.txt` is an earlier Gemini run where the model stopped early and invented two topics - this is why `missing_work()` guards the final answer.

## Layout
- `topic_scout.py` - the assignment
- `practice/` - class demo code 01-12
