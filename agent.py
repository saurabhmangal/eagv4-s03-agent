"""
EAG V4 - Session 3 assignment: an agentic app (multi-step loop, >= 3 iterations).

Tools the LLM can't replace on its own:
  - calculate(expression)  : exact maths (LLMs hallucinate on 345**0.059 etc.)
  - web_search(query)      : live Wikipedia lookup (facts / numbers not in the model's memory)
  - get_page_extract(title): fuller text of a Wikipedia page

Run:  python agent.py "Find the capital of Bhutan, its population, then compute population * 0.059"
Use --mock to run offline with a scripted LLM (demonstrates the loop without an API key).
"""
import json, math, os, re, sys, time, urllib.parse, urllib.request

THROTTLE = 4
SYSTEM = """You are an agent that solves tasks step by step using tools.
Tools:
1. calculate(expression: str)  - Python math expression, may use math.*
2. web_search(query: str)       - search Wikipedia, returns titles + snippets
3. get_page_extract(title: str) - intro text of a Wikipedia page
Reply with ONLY one JSON object, no markdown:
  tool call: {"tool_name": "<name>", "tool_arguments": {"<arg>": "<value>"}}
  final:     {"answer": "<answer>"}
Rules: never do maths or recall live facts yourself - use tools. One tool call per turn.
You MUST use at least two tools before answering."""

def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "eag-s3-agent/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)

def calculate(expression: str) -> str:
    try:
        env = {"math": math, "abs": abs, "round": round, "pow": pow, "sum": sum, "min": min, "max": max}
        return json.dumps({"result": str(eval(expression, {"__builtins__": {}}, env))})
    except Exception as e:
        return json.dumps({"error": str(e)})

def web_search(query: str) -> str:
    try:
        u = "https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit=3&srsearch=" + urllib.parse.quote(query)
        hits = _get(u)["query"]["search"]
        return json.dumps([{"title": h["title"], "snippet": re.sub("<.*?>", "", h["snippet"])} for h in hits])
    except Exception as e:
        return json.dumps({"error": str(e)})

def get_page_extract(title: str) -> str:
    try:
        u = ("https://en.wikipedia.org/w/api.php?action=query&prop=extracts&exintro=1&explaintext=1&format=json&titles="
             + urllib.parse.quote(title))
        page = next(iter(_get(u)["query"]["pages"].values()))
        return json.dumps({"title": page.get("title"), "extract": page.get("extract", "")[:1500]})
    except Exception as e:
        return json.dumps({"error": str(e)})

TOOLS = {"calculate": calculate, "web_search": web_search, "get_page_extract": get_page_extract}

def parse(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group())
        raise ValueError(f"unparseable: {text[:200]}")

def make_llm(mock: bool):
    if mock:
        script = iter([
            '{"tool_name":"web_search","tool_arguments":{"query":"Thimphu population"}}',
            '{"tool_name":"get_page_extract","tool_arguments":{"title":"Thimphu"}}',
            '{"tool_name":"calculate","tool_arguments":{"expression":"114551 * 0.059"}}',
            '{"answer":"Scripted mock run: used search, page extract and calculator in 3 loop iterations."}',
        ])
        return lambda prompt: next(script)
    from dotenv import load_dotenv
    from google import genai
    load_dotenv()
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    def call(prompt):
        time.sleep(THROTTLE)
        return client.models.generate_content(model=model, contents=prompt).text
    return call

def run_agent(query: str, llm, max_iterations: int = 8):
    print(f"\n{'='*60}\nUser: {query}\n{'='*60}")
    msgs = [("system", SYSTEM), ("user", query)]
    tools_used = 0
    for i in range(1, max_iterations + 1):
        print(f"\n--- Iteration {i} ---")
        prompt = "\n\n".join(
            c if r == "system" else f"{ {'user':'User','assistant':'Assistant','tool':'Tool Result'}[r] }: {c}"
            for r, c in msgs)
        raw = llm(prompt)
        print("LLM:", raw.strip())
        try:
            p = parse(raw)
        except ValueError as e:
            msgs += [("assistant", raw), ("user", "Reply with valid JSON only.")]
            continue
        if "answer" in p:
            if tools_used < 2:
                msgs += [("assistant", raw), ("user", "Use at least two tools before answering.")]
                continue
            print(f"\n{'='*60}\nAnswer: {p['answer']}\n{'='*60}")
            return p["answer"]
        name, args = p.get("tool_name"), p.get("tool_arguments", {})
        fn = TOOLS.get(name)
        result = fn(**args) if fn else json.dumps({"error": f"unknown tool {name}", "available": list(TOOLS)})
        tools_used += bool(fn)
        print(f"-> {name}({args})\n-> {result[:300]}")
        msgs += [("assistant", raw), ("tool", result)]
    print("Max iterations reached.")

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--mock"]
    q = " ".join(args) or ("Find the capital of Bhutan, find its population, then compute population * 0.059 "
                          "(use the calculator).")
    run_agent(q, make_llm("--mock" in sys.argv))
