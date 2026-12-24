"""
Session 3 - Assignment: Topic Scout Agent
Give it one or more topics (e.g. "AI agents", "MCP servers"). The agent loops:
  search GitHub -> fetch repo stats -> calculate growth score -> recommend what to learn from.

Same pattern as the class demo 10_full_agent.py:
  system prompt + tools dict + response parser + agent loop.

Before running:
  pip install google-genai python-dotenv
  .env next to this script:
    GEMINI_API_KEY=your-key-here
    GEMINI_MODEL=gemini-3.1-flash-lite-preview
    GITHUB_TOKEN=optional (raises GitHub rate limits)

Run:
  python topic_scout.py "AI agents" "MCP servers"
  python topic_scout.py --claude "AI agents"   # use Claude Code CLI as the LLM
  python topic_scout.py --mock "AI agents"     # scripted LLM, no API key needed
"""
import json
import re
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

# ============================================================
# Configuration
# ============================================================
THROTTLE_SECONDS = 10  # Wait before each LLM call to stay under free-tier RPM limits
MOCK = "--mock" in sys.argv
CLAUDE = "--claude" in sys.argv  # use the local Claude Code CLI as the LLM (no Gemini key needed)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252

if not MOCK and not CLAUDE:
    from dotenv import load_dotenv
    from google import genai

    load_dotenv()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite-preview")
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY not set. Create a .env file with GEMINI_API_KEY=...")
    client = genai.Client(api_key=GEMINI_API_KEY)

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")


def call_llm(prompt: str) -> str:
    """Send a prompt to Gemini and return the text response."""
    print(f"  [waiting {THROTTLE_SECONDS}s to respect rate limits...]", flush=True)
    time.sleep(THROTTLE_SECONDS)
    response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
    return response.text


# ============================================================
# System Prompt
# ============================================================
system_prompt = """You are a GitHub Topic Scout agent. You help the user pick the best repositories to learn from for one or more topics.

You have access to the following tools:

1. search_repos(topic: str) -> str
   Search GitHub for the top repositories on a topic (returns up to 3 full names, sorted by stars).
   Examples: search_repos("AI agents"), search_repos("MCP servers")

2. get_repo_stats(full_name: str) -> str
   Get live stats for a repo: stars, forks, age_days, days_since_push, description.
   Examples: get_repo_stats("langchain-ai/langchain")

3. calculate(expression: str) -> str
   Evaluate a mathematical expression using Python syntax.
   Examples: calculate("45000 / (900 / 30)"), calculate("math.log10(45000) * 10")

You must respond in ONE of these two JSON formats:

If you need to use a tool:
{"tool_name": "<name>", "tool_arguments": {"<arg_name>": "<value>"}}

If you have the final answer:
{"answer": "<your final answer>"}

PROCESS (follow it for EVERY topic the user gives):
  1. search_repos for the topic.
  2. get_repo_stats for each repo found.
  3. calculate a growth score for each repo:
        stars_per_month = stars / (age_days / 30)
        growth_score    = stars_per_month / (1 + days_since_push / 30)
     (fast-growing and recently updated repos score higher)
  4. After ALL topics are done, rank the repos by growth_score and recommend which one to learn from.

IMPORTANT RULES:
- Respond with ONLY the JSON. No other text. No markdown code fences.
- ONE tool call per response.
- NEVER invent stars, dates or numbers. ALWAYS use get_repo_stats for data and calculate for math.
- The final answer must list each topic's ranked repos with their growth_score, then your recommendation.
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


def search_repos(topic: str) -> str:
    """Search GitHub for the top 3 repos for a topic"""
    try:
        q = urllib.parse.quote(topic)
        data = _github_get(f"https://api.github.com/search/repositories?q={q}&sort=stars&order=desc&per_page=3")
        repos = [i["full_name"] for i in data.get("items", [])]
        if repos:
            return json.dumps({"topic": topic, "repos": repos})
        return json.dumps({"error": f"No repos found for {topic}"})
    except Exception as e:
        return json.dumps({"error": f"Search failed: {str(e)}"})


def get_repo_stats(full_name: str) -> str:
    """Get live stats for one repo"""
    try:
        r = _github_get(f"https://api.github.com/repos/{full_name}")
        now = datetime.now(timezone.utc)
        created = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        pushed = datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00"))
        return json.dumps({
            "repo": full_name,
            "stars": r["stargazers_count"],
            "forks": r["forks_count"],
            "age_days": (now - created).days,
            "days_since_push": (now - pushed).days,
            "description": (r.get("description") or "")[:150],
        })
    except Exception as e:
        return json.dumps({"error": f"Could not fetch {full_name}: {str(e)}"})


# Tool registry — maps tool names to functions
tools = {
    "search_repos": search_repos,
    "get_repo_stats": get_repo_stats,
    "calculate": calculate,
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
# The Agent Loop
# ============================================================

def run_agent(user_query: str, max_iterations: int = 25, verbose: bool = True):
    """
    User query -> LLM -> [Tool call -> Result -> LLM]* -> Final answer
    Multiple topics need many iterations (search + stats + calculate per repo).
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

            try:
                tool_result = tools[tool_name](**tool_args)
            except TypeError as e:
                tool_result = json.dumps({"error": f"Bad arguments for {tool_name}: {e}"})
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
        out = subprocess.run(["claude", "-p", "--tools", ""], input=prompt, capture_output=True,
                             text=True, encoding="utf-8", shell=(os.name == "nt"), timeout=180)
        return out.stdout


# ============================================================
# Mock LLM (offline test of the loop, no API key)
# ============================================================
if MOCK:
    _script = iter([
        '{"tool_name": "search_repos", "tool_arguments": {"topic": "AI agents"}}',
        '{"tool_name": "get_repo_stats", "tool_arguments": {"full_name": "langchain-ai/langchain"}}',
        '{"tool_name": "calculate", "tool_arguments": {"expression": "100000 / (1200 / 30) / (1 + 0 / 30)"}}',
        '{"answer": "MOCK RUN: loop executed search -> stats -> calculate -> answer."}',
    ])

    def call_llm(prompt: str) -> str:  # noqa: F811
        return next(_script)


# ============================================================
# Run the agent!
# ============================================================

if __name__ == "__main__":
    topics = [a for a in sys.argv[1:] if a not in ("--mock", "--claude")] or ["AI agents", "MCP servers"]
    print("\n" + "=" * 60)
    print("  SESSION 3 ASSIGNMENT: GITHUB TOPIC SCOUT AGENT")
    print("=" * 60)
    run_agent(
        "Scout these GitHub topics and tell me which repo to learn from: "
        + ", ".join(f'"{t}"' for t in topics)
    )
