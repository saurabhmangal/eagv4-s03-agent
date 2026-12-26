// GitHub Topic Scout - agent core (same design as topic_scout.py / class demo 10_full_agent.py):
//   system prompt + tools + response parser + agent loop. The LLM is called repeatedly; every call sees
//   the whole history (query, LLM replies, tool calls, tool results).
// Works in the extension side panel and in Node (for tests): the LLM and UI are injected.

const LEARN_WORDS = ["tutorial", "beginner", "learn", "course", "cookbook", "examples", "guide", "from scratch", "workshop", "lesson"];
const NOISE_WORDS = new Set(["tutorial", "tutorials", "beginner", "beginners", "learn", "learning", "guide", "best", "top", "repos", "repo"]);

export const TOOL_SCHEMAS = {
  split_topics:   { description: "Split a free-form query into distinct GitHub search topics", args: { query: "str" } },
  search_repos:   { description: "Top 5 relevant, non-archived, non-fork repos for ONE topic", args: { topic: "str" } },
  get_repo_stats: { description: "Stars, forks, issues, license, age, last push, commits in 30 days", args: { full_name: "str 'owner/repo'" } },
  score_repo:     { description: "0-100 score on 8 criteria; needs get_repo_stats first", args: { full_name: "str 'owner/repo'", topic: "str (optional)" } },
  get_readme:     { description: "First 700 chars of a repo's README", args: { full_name: "str 'owner/repo'" } },
  calculate:      { description: "Evaluate a maths expression (Math.* functions allowed)", args: { expression: "str" } },
  save_report:    { description: "Save the final markdown report (shown with a download button)", args: { filename: "str", content: "str" } },
};

export const SYSTEM_PROMPT = `You are a GitHub Topic Scout agent. The user gives a free-form query. You find the top 5 GitHub repos for each topic in it, judge them on standard criteria, and recommend which to learn from.

You have access to the following tools:

1. split_topics(query: str) -> str
   Query splitter: extracts the distinct topics from a free-form query, even a few sentences long.
2. search_repos(topic: str) -> str
   Search GitHub for the top 5 RELEVANT repositories for ONE topic (off-topic hits, forks and archived repos excluded).
3. get_repo_stats(full_name: str) -> str
   Live stats: stars, forks, open_issues, language, license, age_days, days_since_push, commits_last_30d.
4. score_repo(full_name: str, topic: str) -> str
   Scores a repo 0-100: popularity 25, growth 15, maintenance 15, activity 10, community 5, health 10,
   relevance to the topic 10, learner_fit 10 (tutorial/beginner/examples signals). Call get_repo_stats FIRST.
5. get_readme(full_name: str) -> str
   First part of the repo's README, to understand what it is and how learner-friendly it is.
6. calculate(expression: str) -> str
   Evaluate a mathematical expression (JavaScript syntax, Math.* allowed).
7. save_report(filename: str, content: str) -> str
   Save the final markdown report. Call it ONCE, right before your final answer.

You must respond in ONE of these two JSON formats:

If you need to use a tool:
{"tool_name": "<name>", "tool_arguments": {"<arg_name>": "<value>"}}

If you have the final answer:
{"answer": "<your final answer>"}

PROCESS:
  1. split_topics on the user's query.
  2. For EACH topic: search_repos, then for EACH of the 5 repos call get_repo_stats and then score_repo (pass the topic).
  2b. If the user says they are viewing a specific repo (owner/repo), ALSO call get_repo_stats and score_repo for that repo
      (topic = its main topic) and compare it with the alternatives you found.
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
`;

// ---------------------------------------------------------------- tools
export function createTools({ githubToken = "", callLLM = null, onReport = () => {}, viewedRepo = "" } = {}) {
  const progress = { topics: [], searched: {}, scored: new Set(), readmes: new Set(), saved: false, mustScore: viewedRepo };
  const statsCache = {};

  async function gh(url, accept = "application/vnd.github+json", raw = false) {
    const headers = { Accept: accept };
    if (githubToken) headers.Authorization = `Bearer ${githubToken}`;
    const res = await fetch(url, { headers });
    if (!res.ok) throw new Error(`HTTP ${res.status} ${res.statusText}`);
    return raw ? res.text() : res.json();
  }

  const topicWords = (topic) =>
    (topic.toLowerCase().match(/[a-z0-9\-+]+/g) || []).filter((w) => !NOISE_WORDS.has(w) && w.length > 2);
  const relevance = (topic, text) => {
    const words = topicWords(topic);
    if (!words.length) return 1;
    text = text.toLowerCase().replace(/[-_]/g, " ");
    return words.filter((w) => text.includes(w.replace(/-/g, " "))).length / words.length;
  };
  const isTopicFiller = /\b(i want to know|i want|i am building|i'm building|i need|show me|give me|find me|find|what are|what is|which|the|best|top \d+|top|also|anything|github|repos?|repositories|projects?|that talk about|talk about|talks about|that|to learn|learn|learning|for|about|related to|on|in|with)\b/g;

  const tools = {
    async split_topics({ query }) {
      let topics = [], method = "llm";
      try {
        if (!callLLM) throw new Error("no llm");
        const prompt =
          "Extract the distinct technical topics from the user's request, as short GitHub search keyword phrases " +
          "(2-4 words each, no filler words, do NOT include words like tutorial/beginner/best). Maximum 3 topics (merge overlapping ones). " +
          'Respond with ONLY a JSON list of strings, e.g. ["rag pipelines", "vector databases"].\n\nRequest: ' + query;
        const raw = await callLLM(prompt, { json: false });
        const m = raw.match(/\[[\s\S]*?\]/);
        topics = m ? JSON.parse(m[0]).map((t) => String(t).trim()) : [];
      } catch (e) { topics = []; }
      if (!topics.length) {
        method = "rules";
        topics = query.toLowerCase().replace(isTopicFiller, " ").split(/[.,;?!]|&|\+|\band\b|\bvs\.?\b|\bversus\b|\bplus\b/)
          .map((t) => t.replace(/\s+/g, " ").trim()).filter(Boolean);
      }
      topics = topics.slice(0, 3);
      if (!topics.length) return { error: "Could not find any topic in the query. Ask the user to rephrase." };
      progress.topics = topics;
      return { query, topics, method };
    },

    async search_repos({ topic }) {
      try {
        const words = topicWords(topic);
        const q = encodeURIComponent(`${(words.length ? words : topic.split(" ")).join(" ")} in:name,description,topics archived:false fork:false`);
        const data = await gh(`https://api.github.com/search/repositories?q=${q}&sort=stars&order=desc&per_page=15`);
        const repos = [];
        for (const i of data.items || []) {
          const text = `${i.full_name} ${i.description || ""} ${(i.topics || []).join(" ")}`;
          if (relevance(topic, text) >= 0.5) repos.push({ repo: i.full_name, description: (i.description || "").slice(0, 100) });
        }
        const top = repos.slice(0, 5);
        progress.searched[topic] = top.map((r) => r.repo);
        return top.length ? { topic, repos: top } : { error: `No relevant repos found for "${topic}". Try a shorter or broader topic.` };
      } catch (e) {
        return { error: `Search failed: ${e.message}. If 403/rate limit: add a GitHub token in settings or wait a minute.` };
      }
    },

    async get_repo_stats({ full_name }) {
      if (statsCache[full_name]) return statsCache[full_name];
      try {
        const r = await gh(`https://api.github.com/repos/${full_name}`);
        const now = Date.now();
        const day = 86400000;
        let commits = 0;
        try {
          const since = new Date(now - 30 * day).toISOString().replace(/\.\d+Z$/, "Z");
          commits = (await gh(`https://api.github.com/repos/${full_name}/commits?since=${since}&per_page=100`)).length;
        } catch (e) { /* empty repos / rate limit: leave 0 */ }
        const stats = {
          repo: full_name, stars: r.stargazers_count, forks: r.forks_count, open_issues: r.open_issues_count,
          language: r.language, license: r.license ? r.license.spdx_id : null, archived: r.archived,
          age_days: Math.max(Math.floor((now - new Date(r.created_at)) / day), 1),
          days_since_push: Math.floor((now - new Date(r.pushed_at)) / day),
          commits_last_30d: commits, description: (r.description || "").slice(0, 150), topics: (r.topics || []).slice(0, 8),
        };
        statsCache[full_name] = stats;
        return stats;
      } catch (e) {
        return { error: `Could not fetch ${full_name}: ${e.message}. full_name must look like 'owner/repo' and come from search_repos; 403 means GitHub rate limit.` };
      }
    },

    async score_repo({ full_name, topic = "" }) {
      const st = statsCache[full_name];
      if (!st) return { error: `No stats for ${full_name}. Call get_repo_stats first.` };
      const spm = st.stars / (st.age_days / 30);
      const text = `${full_name} ${st.description} ${(st.topics || []).join(" ")}`.toLowerCase();
      const learnerHits = LEARN_WORDS.filter((w) => text.includes(w)).length;
      const b = {
        "popularity (25)": Math.min(25, 5 * Math.log10(Math.max(st.stars, 1))),
        "growth (15)": 15 * Math.min(1, Math.log10(spm + 1) / 4),
        "maintenance (15)": 15 * Math.max(0, 1 - st.days_since_push / 180),
        "activity (10)": 10 * Math.min(1, st.commits_last_30d / 30),
        "community (5)": 5 * Math.min(1, st.forks / Math.max(st.stars, 1) / 0.15),
        "health (10)": (st.license && st.license !== "NOASSERTION" ? 5 : 0) + (st.archived ? 0 : 5),
        "relevance (10)": topic ? 10 * relevance(topic, text) : 0,
        "learner_fit (10)": 10 * Math.min(1, learnerHits / 2),
      };
      for (const k in b) b[k] = Math.round(b[k] * 10) / 10;
      progress.scored.add(full_name);
      const score = Math.round(Object.values(b).reduce((a, c) => a + c, 0) * 10) / 10;
      return { repo: full_name, score, stars_per_month: Math.round(spm * 10) / 10, breakdown: b };
    },

    async get_readme({ full_name }) {
      try {
        let text = await gh(`https://api.github.com/repos/${full_name}/readme`, "application/vnd.github.raw+json", true);
        text = text.replace(/<[^>]+>|!\[[^\]]*\]\([^)]*\)/g, "").replace(/\n{2,}/g, "\n").trim().slice(0, 700);
        progress.readmes.add(full_name);
        return { repo: full_name, readme_start: text };
      } catch (e) {
        return { error: `No README for ${full_name}: ${e.message}. Judge it from its description and topics instead.` };
      }
    },

    async calculate({ expression }) {
      try {
        const expr = String(expression).replace(/\bmath\./gi, "Math.");
        if (!/^[0-9+\-*/%().,\s eE]*$/.test(expr.replace(/Math\.[A-Za-z0-9_]+/g, ""))) throw new Error("only numbers, operators and Math.* are allowed");
        const result = Function(`"use strict"; return (${expr});`)();
        return { result: String(result) };
      } catch (e) {
        return { error: `Calculation failed: ${e.message}. Use JavaScript syntax, e.g. Math.log10(45000) * 6.` };
      }
    },

    async save_report({ filename, content }) {
      const name = String(filename).replace(/[^\w.\-]/g, "_") || "report.md";
      progress.saved = true;
      onReport(name, String(content));
      return { saved: name, chars: String(content).length };
    },
  };
  return { tools, progress };
}

// ---------------------------------------------------------------- parser
export function parseLLMResponse(text) {
  text = text.trim().replace(/^```(?:json)?\s*|\s*```$/g, "").trim();
  try { return JSON.parse(text); } catch (e) { /* fall through */ }
  const m = text.match(/\{[\s\S]*\}/);
  if (m) { try { return JSON.parse(m[0]); } catch (e) { /* fall through */ } }
  throw new Error(`Could not parse LLM response: ${text.slice(0, 200)}`);
}

// ---------------------------------------------------------------- completeness guard
export function missingWork(progress) {
  if (!progress.topics.length) return "You have not called split_topics yet.";
  const todo = [];
  for (const t of progress.topics) {
    if (!(t in progress.searched)) todo.push(`search_repos("${t}")`);
    else for (const r of progress.searched[t]) if (!progress.scored.has(r)) todo.push(`get_repo_stats + score_repo for ${r}`);
  }
  if (progress.mustScore && !progress.scored.has(progress.mustScore)) todo.push(`get_repo_stats + score_repo for the repo the user is viewing: ${progress.mustScore}`);
  if (!progress.saved && !todo.length) todo.push("save_report");
  return todo.slice(0, 6).join("; ");
}

// ---------------------------------------------------------------- the agent loop
// onEvent receives: {type:'iteration'|'llm'|'tool_call'|'tool_result'|'rejected'|'parse_error'|'answer'|'error', ...}
export async function runAgent(query, { callLLM, onEvent = () => {}, githubToken = "", onReport = () => {}, maxIterations = 90, signal, viewedRepo = "" } = {}) {
  const { tools, progress } = createTools({ githubToken, callLLM, onReport, viewedRepo });
  const messages = [{ role: "system", content: SYSTEM_PROMPT }, { role: "user", content: query }];

  for (let i = 1; i <= maxIterations; i++) {
    if (signal && signal.aborted) { onEvent({ type: "error", text: "Stopped by user." }); return null; }
    onEvent({ type: "iteration", n: i });

    // each iteration the LLM sees EVERYTHING that happened before
    const prompt = messages.map((m) =>
      m.role === "system" ? m.content + "\n\n" :
      m.role === "user" ? `User: ${m.content}\n\n` :
      m.role === "assistant" ? `Assistant: ${m.content}\n\n` : `Tool Result: ${m.content}\n\n`).join("");

    let responseText;
    try { responseText = await callLLM(prompt, { json: true }); }
    catch (e) { onEvent({ type: "error", text: `LLM call failed: ${e.message}` }); return null; }
    onEvent({ type: "llm", text: responseText.trim() });

    let parsed;
    try { parsed = parseLLMResponse(responseText); }
    catch (e) {
      onEvent({ type: "parse_error", text: e.message });
      messages.push({ role: "assistant", content: responseText }, { role: "user", content: "Please respond with valid JSON only. No markdown, no extra text." });
      continue;
    }

    if ("answer" in parsed) {
      const todo = missingWork(progress);
      if (todo) {
        onEvent({ type: "rejected", text: `Answer rejected - work not finished. Still to do: ${todo}` });
        messages.push({ role: "assistant", content: responseText },
          { role: "user", content: `You cannot answer yet - you must not invent data. Still to do: ${todo}. Continue with tool calls.` });
        continue;
      }
      onEvent({ type: "answer", text: typeof parsed.answer === "string" ? parsed.answer : JSON.stringify(parsed.answer, null, 2) });
      return parsed.answer;
    }

    if ("tool_name" in parsed) {
      const name = parsed.tool_name, args = parsed.tool_arguments || {};
      onEvent({ type: "tool_call", name, args });
      let result;
      if (!tools[name]) result = { error: `Unknown tool: ${name}. Available: ${Object.keys(tools).join(", ")}` };
      else {
        const schema = TOOL_SCHEMAS[name].args;
        const missing = Object.keys(schema).filter((a) => !schema[a].includes("optional") && !(a in args));
        result = missing.length
          ? { error: `${name} is missing argument(s) ${JSON.stringify(missing)}. Schema: ${JSON.stringify(schema)}` }
          : await tools[name](args);
      }
      const resultText = JSON.stringify(result);
      onEvent({ type: "tool_result", name, content: resultText });
      messages.push({ role: "assistant", content: responseText }, { role: "tool", content: resultText });
    } else {
      messages.push({ role: "assistant", content: responseText }, { role: "user", content: 'Respond with {"tool_name": ...} or {"answer": ...}.' });
    }
  }
  onEvent({ type: "error", text: "Max iterations reached. Agent could not complete the task." });
  return null;
}

// ---------------------------------------------------------------- Gemini caller
export function makeGeminiCaller({ apiKey, model = "gemini-3.1-flash-lite", throttleMs = 4000, signal } = {}) {
  return async function callLLM(prompt, { json = true } = {}) {
    await new Promise((r) => setTimeout(r, throttleMs)); // stay under free-tier requests/minute
    for (let attempt = 0; attempt < 4; attempt++) {
      const res = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
        method: "POST",
        signal,
        headers: { "Content-Type": "application/json", "x-goog-api-key": apiKey },
        body: JSON.stringify({
          contents: [{ role: "user", parts: [{ text: prompt }] }],
          ...(json ? { generationConfig: { responseMimeType: "application/json" } } : {}),
        }),
      });
      if (res.status === 429 || res.status === 503) { await new Promise((r) => setTimeout(r, 8000 * (attempt + 1))); continue; }
      if (!res.ok) throw new Error(`Gemini HTTP ${res.status}: ${(await res.text()).slice(0, 200)}`);
      const data = await res.json();
      const parts = (data.candidates && data.candidates[0] && data.candidates[0].content.parts) || [];
      return parts.map((p) => p.text || "").join("");
    }
    throw new Error("Gemini rate limit - try again in a minute");
  };
}
