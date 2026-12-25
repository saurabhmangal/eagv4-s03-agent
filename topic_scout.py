"""
Session 3 - Assignment: GitHub Topic Scout Agent
You give ONE free-form query ("best repos to learn AI agents and MCP servers").
The agent loops through tools:
  split_topics -> search_repos (top 5 per topic) -> get_repo_stats -> score_repo
  -> get_readme (for the leaders) -> save_report -> final recommendation.
Repos are judged on standard criteria (popularity, growth, maintenance, activity,
community, health) combined into a 0-100 score by score_repo.

Same pattern as the class demo 10_full_agent.py:
  system prompt + tools dict + response parser + agent loop.

Before running:
  pip install google-genai python-dotenv
  .env next to this script:
    GEMINI_API_KEY=your-key-here
    GEMINI_MODEL=gemini-3.1-flash-lite
    GITHUB_TOKEN=optional (raises GitHub rate limits)

Run:
  python topic_scout.py "best repos to learn AI agents and MCP servers"
  python topic_scout.py --claude "..."   # Claude Code CLI as the LLM (no Gemini key)
  python topic_scout.py --mock "..."     # scripted LLM, offline loop demo
"""
import json
import re
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

# ============================================================
# Configuration
# ============================================================
THROTTLE_SECONDS = 5   # Wait before each LLM call to stay under free-tier RPM limits
MOCK = "--mock" in sys.argv
CLAUDE = "--claude" in sys.argv  # use the local Claude Code CLI as the LLM (no Gemini key needed)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252

if not MOCK and not CLAUDE:
    from dotenv import load_dotenv
    from google import genai

    load_dotenv()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY not set. Create a .env file with GEMINI_API_KEY=...")
    client = genai.Client(api_key=GEMINI_API_KEY)

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
if not GITHUB_TOKEN:
    # Fall back to the GitHub CLI login (kept in memory only - never printed or saved).
    # Unauthenticated GitHub allows just 60 requests/hour; authenticated allows 5000.
    try:
        import subprocess as _sp
        GITHUB_TOKEN = _sp.run(["gh", "auth", "token"], capture_output=True, text=True,
                               shell=(os.name == "nt"), timeout=10).stdout.strip() or None
    except Exception:
        GITHUB_TOKEN = None


def call_llm(prompt: str) -> str:
    """Send a prompt to Gemini and return the text response."""
    print(f"  [waiting {THROTTLE_SECONDS}s to respect rate limits...]", flush=True)
    time.sleep(THROTTLE_SECONDS)
    response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
    return response.text


# ============================================================
# System Prompt
# ============================================================
system_prompt = """You are a GitHub Topic Scout agent. The user gives a free-form query. You find the top 5 GitHub repos for each topic in it, judge them on standard criteria, and recommend which to learn from.

You have access to the following tools:

1. split_topics(query: str) -> str
   Query splitter: extracts the distinct topics from a free-form query, even a few sentences long.
   Examples: split_topics("I want to know repos that talk about RAG and vector databases. Also LLM evals.")

2. search_repos(topic: str) -> str
   Search GitHub for the top 5 RELEVANT repositories for ONE topic (off-topic hits, forks and archived repos excluded).
   Examples: search_repos("AI agents")

3. get_repo_stats(full_name: str) -> str
   Live stats: stars, forks, open_issues, language, license, age_days, days_since_push, commits_last_30d.
   Examples: get_repo_stats("langchain-ai/langchain")

4. score_repo(full_name: str, topic: str) -> str
   Scores a repo 0-100: popularity 25, growth 15, maintenance 15, activity 10, community 5, health 10,
   relevance to the topic 10, learner_fit 10 (tutorial/beginner/examples signals). Call get_repo_stats FIRST.
   Examples: score_repo("langchain-ai/langchain", "ai agents")

5. get_readme(full_name: str) -> str
   First part of the repo's README, to understand what it is and how learner-friendly it is.
   Examples: get_readme("langchain-ai/langchain")

6. calculate(expression: str) -> str
   Evaluate a mathematical expression using Python syntax (use for any extra maths).
   Examples: calculate("math.log10(45000) * 6")

7. save_report(filename: str, content: str) -> str
   Save the final markdown report to the reports/ folder. Call it ONCE, right before your final answer.
   Examples: save_report("ai_agents_report.md", "# Report ...")

You must respond in ONE of these two JSON formats:

If you need to use a tool:
{"tool_name": "<name>", "tool_arguments": {"<arg_name>": "<value>"}}

If you have the final answer:
{"answer": "<your final answer>"}

PROCESS:
  1. split_topics on the user's query.
  2. For EACH topic: search_repos, then for EACH of the 5 repos call get_repo_stats and then score_repo (pass the topic).
  3. For the top 3 repos of each topic (by score), call get_readme to judge learner-friendliness.
  4. Rank the 5 repos per topic by score. Pick one recommended repo per topic using the score AND the README.
     You MUST have read the README of any repo you recommend - if your pick is not one you read, call get_readme on it first.
     If the user is a beginner/learner, prefer readable, documented, tutorial-style repos over big harnesses or products.
  5. save_report with a markdown table per topic, then give the final answer.

IMPORTANT RULES:
- Respond with ONLY the JSON. No other text. No markdown code fences.
- ONE tool call per response.
- NEVER invent stars, dates, scores or numbers. Use the tools.
- The final answer must list, per topic, the 5 repos with their scores, then the recommendation and why.
"""


# ============================================================
# Tools
# ============================================================

def _github_get(url: str) -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "eag-topic-scout"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def calculate(expression: str) -> str:
    """Evaluate a mathematical expression safely"""
    try:
        allowed = {
            "math": math, "abs": abs, "round": round, "pow": pow,
            "sum": sum, "min": min, "max": max, "range": range, "list": list,
        }
        result = eval(expression, {"__builtins__": {}}, allowed)
        return json.dumps({"result": str(result)})
    except Exception as e:
        return json.dumps({"error": f"Calculation failed: {str(e)}"})


PROGRESS = {"topics": [], "searched": {}, "scored": set(), "readmes": set(), "saved": False}
STATS_CACHE = {}  # full_name -> stats, so score_repo can reuse what get_repo_stats fetched


def _split_topics_rules(query: str) -> list:
    """Fallback splitter (no LLM): strip filler words, split on and/commas/vs/sentences"""
    q = query.lower()
    q = re.sub(r"\b(i want to know|i want|i am building|i'm building|i need|show me|give me|find me|find|"
               r"what are|what is|which|the|best|top \d+|top|also|anything|github|repos?|repositories|projects?|"
               r"that talk about|talk about|talks about|that|to learn|learn|learning|for|about|related to|on|in|with)\b",
               " ", q)
    parts = re.split(r"[.,;?!]|&|\+|\band\b|\bvs\.?\b|\bversus\b|\bplus\b", q)
    return [t for t in (re.sub(r"\s+", " ", p).strip() for p in parts) if t]


def split_topics(query: str) -> str:
    """Query splitter: free-form query (even 2-3 sentences) -> list of distinct GitHub search topics.
    Uses the LLM for understanding natural language; falls back to simple rules if that fails."""
    topics, method = [], "llm"
    try:
        if MOCK:
            raise RuntimeError("mock mode: use rules")
        prompt = (
            "Extract the distinct technical topics from the user's request, as short GitHub search keyword "
            "phrases (2-4 words each, no filler words, do NOT include words like tutorial/beginner/best). Maximum 3 topics (merge overlapping ones). "
            'Respond with ONLY a JSON list of strings, e.g. ["rag pipelines", "vector databases"].\n\n'
            f"Request: {query}"
        )
        raw = call_llm(prompt)
        m = re.search(r"\[.*?\]", raw, re.DOTALL)
        topics = [str(t).strip() for t in json.loads(m.group())] if m else []
    except Exception:
        topics = []
    if not topics:
        topics, method = _split_topics_rules(query), "rules"
    topics = topics[:3]
    if not topics:
        return json.dumps({"error": "Could not find any topic in the query"})
    PROGRESS["topics"] = topics
    return json.dumps({"query": query, "topics": topics, "method": method})


LEARN_WORDS = ("tutorial", "beginner", "learn", "course", "cookbook", "examples", "guide", "from scratch", "workshop", "lesson")
NOISE_WORDS = {"tutorial", "tutorials", "beginner", "beginners", "learn", "learning", "guide", "best", "top", "repos", "repo"}


def _topic_words(topic: str) -> list:
    return [w for w in re.findall(r"[a-z0-9\-\+]+", topic.lower()) if w not in NOISE_WORDS and len(w) > 2]


def _relevance(topic: str, text: str) -> float:
    """Fraction of the topic's words that appear in the repo's name/description/topics (0..1)"""
    words = _topic_words(topic)
    if not words:
        return 1.0
    text = text.lower().replace("-", " ").replace("_", " ")
    return sum(1 for w in words if w.replace("-", " ") in text) / len(words)


def search_repos(topic: str) -> str:
    """Search GitHub for the top 5 RELEVANT repos for a topic (searches the topic only, then filters off-topic hits)"""
    try:
        words = _topic_words(topic) or topic.split()
        q = urllib.parse.quote(f"{' '.join(words)} in:name,description,topics archived:false fork:false")
        data = _github_get(f"https://api.github.com/search/repositories?q={q}&sort=stars&order=desc&per_page=15")
        repos = []
        for i in data.get("items", []):
            text = f"{i['full_name']} {i.get('description') or ''} {' '.join(i.get('topics', []))}"
            if _relevance(topic, text) >= 0.5:  # drop off-topic hits (e.g. a SQL dump matching 'tutorial')
                repos.append({"repo": i["full_name"], "description": (i.get("description") or "")[:100]})
        repos = repos[:5]
        PROGRESS["searched"][topic] = [r["repo"] for r in repos]
        if repos:
            return json.dumps({"topic": topic, "repos": repos})
        return json.dumps({"error": f"No relevant repos found for {topic}"})
    except Exception as e:
        return json.dumps({"error": f"Search failed: {str(e)}. If this says 403/rate limit, wait a minute or set GITHUB_TOKEN; otherwise try a shorter topic."})


def get_repo_stats(full_name: str) -> str:
    """Get live stats for one repo"""
    if full_name in STATS_CACHE:
        return json.dumps(STATS_CACHE[full_name])
    try:
        r = _github_get(f"https://api.github.com/repos/{full_name}")
        now = datetime.now(timezone.utc)
        created = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        pushed = datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00"))
        since = (now - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            commits = len(_github_get(f"https://api.github.com/repos/{full_name}/commits?since={since}&per_page=100"))
        except Exception:
            commits = 0
        stats = {
            "repo": full_name,
            "stars": r["stargazers_count"],
            "forks": r["forks_count"],
            "open_issues": r["open_issues_count"],
            "language": r.get("language"),
            "license": (r.get("license") or {}).get("spdx_id"),
            "archived": r.get("archived", False),
            "age_days": max((now - created).days, 1),
            "days_since_push": (now - pushed).days,
            "commits_last_30d": commits,
            "description": (r.get("description") or "")[:150],
            "topics": r.get("topics", [])[:8],
        }
        STATS_CACHE[full_name] = stats
        return json.dumps(stats)
    except Exception as e:
        return json.dumps({"error": f"Could not fetch {full_name}: {str(e)}. full_name must look like 'owner/repo' and come from search_repos; 403 means GitHub rate limit."})


def score_repo(full_name: str, topic: str = "") -> str:
    """Score a repo 0-100 on standard criteria (uses stats fetched by get_repo_stats)"""
    st = STATS_CACHE.get(full_name)
    if not st:
        return json.dumps({"error": f"No stats for {full_name}. Call get_repo_stats first."})
    stars_per_month = st["stars"] / (st["age_days"] / 30)
    text = f"{full_name} {st['description']} {' '.join(st.get('topics', []))}"
    learner_hits = sum(1 for w in LEARN_WORDS if w in text.lower())
    breakdown = {
        "popularity (25)": min(25, 5 * math.log10(max(st["stars"], 1))),
        "growth (15)": 15 * min(1, math.log10(stars_per_month + 1) / 4),
        "maintenance (15)": 15 * max(0, 1 - st["days_since_push"] / 180),
        "activity (10)": 10 * min(1, st["commits_last_30d"] / 30),
        "community (5)": 5 * min(1, (st["forks"] / max(st["stars"], 1)) / 0.15),
        "health (10)": (5 if st["license"] and st["license"] != "NOASSERTION" else 0) + (0 if st["archived"] else 5),
        "relevance (10)": 10 * _relevance(topic, text) if topic else 0,
        "learner_fit (10)": 10 * min(1, learner_hits / 2),
    }
    breakdown = {k: round(v, 1) for k, v in breakdown.items()}
    PROGRESS["scored"].add(full_name)
    return json.dumps({"repo": full_name, "score": round(sum(breakdown.values()), 1),
                       "stars_per_month": round(stars_per_month, 1), "breakdown": breakdown})


def get_readme(full_name: str) -> str:
    """Get the first part of a repo's README"""
    try:
        headers = {"Accept": "application/vnd.github.raw+json", "User-Agent": "eag-topic-scout"}
        if GITHUB_TOKEN:
            headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
        req = urllib.request.Request(f"https://api.github.com/repos/{full_name}/readme", headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        text = re.sub(r"<[^>]+>|!\[[^\]]*\]\([^)]*\)", "", text)  # drop html tags / images
        PROGRESS["readmes"].add(full_name)
        return json.dumps({"repo": full_name, "readme_start": re.sub(r"\n{2,}", "\n", text).strip()[:700]})
    except Exception as e:
        return json.dumps({"error": f"No README for {full_name}: {str(e)}. Judge it from its description and topics instead."})


def save_report(filename: str, content: str) -> str:
    """Save the markdown report into reports/"""
    try:
        os.makedirs("reports", exist_ok=True)
        path = os.path.join("reports", os.path.basename(filename))
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        PROGRESS["saved"] = True
        return json.dumps({"saved": path, "chars": len(content)})
    except Exception as e:
        return json.dumps({"error": f"Could not save report: {str(e)}"})


# Tool schemas - name, description and typed arguments for each tool (also validated in the agent loop)
TOOL_SCHEMAS = {
    "split_topics":   {"description": "Split a free-form query into distinct GitHub search topics", "args": {"query": "str"}},
    "search_repos":   {"description": "Top 5 relevant, non-archived, non-fork repos for ONE topic", "args": {"topic": "str"}},
    "get_repo_stats": {"description": "Stars, forks, issues, license, age, last push, commits in 30 days", "args": {"full_name": "str 'owner/repo'"}},
    "score_repo":     {"description": "0-100 score on 8 criteria; needs get_repo_stats first", "args": {"full_name": "str 'owner/repo'", "topic": "str (optional)"}},
    "get_readme":     {"description": "First 700 chars of a repo's README", "args": {"full_name": "str 'owner/repo'"}},
    "calculate":      {"description": "Evaluate a Python maths expression", "args": {"expression": "str"}},
    "save_report":    {"description": "Save a markdown report to reports/", "args": {"filename": "str", "content": "str"}},
}

# Tool registry — maps tool names to functions
tools = {
    "split_topics": split_topics,
    "search_repos": search_repos,
    "get_repo_stats": get_repo_stats,
    "score_repo": score_repo,
    "get_readme": get_readme,
    "calculate": calculate,
    "save_report": save_report,
}


# ============================================================
# Response Parser — Handles messy LLM output
# ============================================================

def parse_llm_response(text: str) -> dict:
    """Parse the LLM's response, handling common formatting issues"""
    text = text.strip()

    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
        if text.startswith("json"):
            text = text[4:].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    json_match = re.search(r'\{.*\}', text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    raise ValueError(f"Could not parse LLM response: {text[:200]}")


# ============================================================
# Completeness guard - an LLM may stop early and invent the rest, so the code checks the work was done
# ============================================================

def missing_work() -> str:
    """Return what the agent still has to do before it may give a final answer ('' if complete)"""
    p = PROGRESS
    if not p["topics"]:
        return "You have not called split_topics yet."
    todo = []
    for t in p["topics"]:
        if t not in p["searched"]:
            todo.append(f'search_repos("{t}")')
        else:
            todo += [f"get_repo_stats + score_repo for {r}" for r in p["searched"][t] if r not in p["scored"]]
    if not p["saved"] and not todo:
        todo.append("save_report")
    return "; ".join(todo[:6])


# ============================================================
# The Agent Loop
# ============================================================

def run_agent(user_query: str, max_iterations: int = 90, verbose: bool = True):
    """
    User query -> LLM -> [Tool call -> Result -> LLM]* -> Final answer
    Multiple topics need many iterations (stats + score per repo, readmes, report).
    """
    if verbose:
        print(f"\n{'='*60}")
        print(f"  User: {user_query}")
        print(f"{'='*60}")

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_query},
    ]

    for iteration in range(max_iterations):
        if verbose:
            print(f"\n--- Iteration {iteration + 1} ---")

        # Each iteration, the LLM sees EVERYTHING that happened before
        prompt = ""
        for msg in messages:
            if msg["role"] == "system":
                prompt += msg["content"] + "\n\n"
            elif msg["role"] == "user":
                prompt += f"User: {msg['content']}\n\n"
            elif msg["role"] == "assistant":
                prompt += f"Assistant: {msg['content']}\n\n"
            elif msg["role"] == "tool":
                prompt += f"Tool Result: {msg['content']}\n\n"

        response_text = call_llm(prompt)
        if verbose:
            print(f"LLM: {response_text.strip()}")

        try:
            parsed = parse_llm_response(response_text)
        except (ValueError, json.JSONDecodeError) as e:
            if verbose:
                print(f"Parse error: {e}")
                print("Asking LLM to retry...")
            messages.append({"role": "assistant", "content": response_text})
            messages.append({"role": "user", "content": "Please respond with valid JSON only. No markdown, no extra text."})
            continue

        if "answer" in parsed and not MOCK and missing_work():
            todo = missing_work()
            if verbose:
                print(f"\u2192 Answer rejected - work not finished. Still to do: {todo}")
            messages.append({"role": "assistant", "content": response_text})
            messages.append({"role": "user", "content": f"You cannot answer yet - you must not invent data. Still to do: {todo}. Continue with tool calls."})
            continue

        if "answer" in parsed:
            if verbose:
                print(f"\n{'='*60}")
                print(f"  Agent Answer: {parsed['answer']}")
                print(f"{'='*60}")
            return parsed["answer"]

        if "tool_name" in parsed:
            tool_name = parsed["tool_name"]
            tool_args = parsed.get("tool_arguments", {})

            if verbose:
                print(f"→ Calling tool: {tool_name}({tool_args})")

            if tool_name not in tools:
                error_msg = json.dumps({"error": f"Unknown tool: {tool_name}. Available: {list(tools.keys())}"})
                if verbose:
                    print(f"→ Error: {error_msg}")
                messages.append({"role": "assistant", "content": response_text})
                messages.append({"role": "tool", "content": error_msg})
                continue

            required = [a for a in TOOL_SCHEMAS[tool_name]["args"] if "optional" not in TOOL_SCHEMAS[tool_name]["args"][a]]
            missing = [a for a in required if a not in tool_args]
            if missing:
                tool_result = json.dumps({"error": f"{tool_name} is missing argument(s) {missing}. Schema: {TOOL_SCHEMAS[tool_name]['args']}"})
            else:
                try:
                    tool_result = tools[tool_name](**tool_args)
                except TypeError as e:
                    tool_result = json.dumps({"error": f"Bad arguments for {tool_name}: {e}. Schema: {TOOL_SCHEMAS[tool_name]['args']}"})
            if verbose:
                print(f"→ Result: {tool_result}")

            messages.append({"role": "assistant", "content": response_text})
            messages.append({"role": "tool", "content": tool_result})

    print("\nMax iterations reached. Agent could not complete the task.")
    if verbose:
        print(f"\n{'='*60}")
        print("Full conversation history:")
        print(f"{'='*60}")
        for i, msg in enumerate(messages):
            print(f"[{i}] {msg['role']}: {msg['content'][:100]}...")
    return None


# ============================================================
# Claude CLI backend:  python topic_scout.py --claude "AI agents"
# ============================================================
if CLAUDE:
    import subprocess

    def call_llm(prompt: str) -> str:  # noqa: F811
        # --tools "" => Claude may only answer with text (our agent loop runs the tools)
        for attempt in range(3):  # the CLI occasionally hangs - retry instead of crashing the loop
            try:
                out = subprocess.run(["claude", "-p", "--tools", ""], input=prompt, capture_output=True,
                                     text=True, encoding="utf-8", shell=(os.name == "nt"), timeout=120)
                if out.stdout.strip():
                    return out.stdout
            except subprocess.TimeoutExpired:
                print("  [claude CLI timed out, retrying...]", flush=True)
        return ""


# ============================================================
# Mock LLM (offline test of the loop, no API key)
# ============================================================
if MOCK:
    _script = iter([
        '{"tool_name": "split_topics", "tool_arguments": {"query": "best repos to learn AI agents and MCP servers"}}',
        '{"tool_name": "search_repos", "tool_arguments": {"topic": "ai agents"}}',
        '{"tool_name": "get_repo_stats", "tool_arguments": {"full_name": "langchain-ai/langchain"}}',
        '{"tool_name": "score_repo", "tool_arguments": {"full_name": "langchain-ai/langchain", "topic": "ai agents"}}',
        '{"tool_name": "get_readme", "tool_arguments": {"full_name": "langchain-ai/langchain"}}',
        '{"tool_name": "save_report", "tool_arguments": {"filename": "mock_report.md", "content": "# Mock report"}}',
        '{"answer": "MOCK RUN: split -> search -> stats -> score -> readme -> report -> answer."}',
    ])

    def call_llm(prompt: str) -> str:  # noqa: F811
        return next(_script)


# ============================================================
# Run the agent!
# ============================================================

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a not in ("--mock", "--claude")]
    query = " ".join(args) or "best repos to learn AI agents and MCP servers"
    print("\n" + "=" * 60)
    print("  SESSION 3 ASSIGNMENT: GITHUB TOPIC SCOUT AGENT")
    print("=" * 60)
    run_agent(query)
