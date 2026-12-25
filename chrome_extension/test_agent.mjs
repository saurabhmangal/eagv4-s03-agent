// Offline test of the extension's agent core in Node: scripted LLM + REAL GitHub API calls.
import { runAgent } from "./agent.js";
import { execSync } from "node:child_process";
let token = process.env.GITHUB_TOKEN || "";
if (!token) { try { token = execSync("gh auth token", { encoding: "utf8" }).trim(); } catch {} }

const script = [
  { tool_name: "split_topics", tool_arguments: { query: "x" } },
];
let step = 0, topics = [], repos = [], phase = "split";
// A tiny rule-based fake LLM that follows the process, so we can test every tool + the guard.
const state = { topics: [], searched: {}, stats: new Set(), scored: new Set(), readme: 0, saved: false, triedEarly: false };
const events = [];
async function callLLM(prompt, { json }) {
  if (!json) return '["ai agents", "agent memory"]';           // split_topics sub-call
  const results = [...prompt.matchAll(/Tool Result: (\{.*\})/g)].map((m) => JSON.parse(m[1]));
  const last = results[results.length - 1];
  if (last && last.method) state.topics = last.topics;
  if (last && last.repos) state.searched[last.topic] = last.repos.map((r) => r.repo);
  if (!state.topics.length) return JSON.stringify({ tool_name: "split_topics", tool_arguments: { query: "x" } });
  if (!state.triedEarly) { state.triedEarly = true; return JSON.stringify({ answer: "invented answer" }); } // guard must reject
  for (const t of state.topics) {
    if (!(t in state.searched)) return JSON.stringify({ tool_name: "search_repos", tool_arguments: { topic: t } });
    for (const r of state.searched[t]) {
      if (!state.stats.has(r)) { state.stats.add(r); return JSON.stringify({ tool_name: "get_repo_stats", tool_arguments: { full_name: r } }); }
      if (!state.scored.has(r)) { state.scored.add(r); return JSON.stringify({ tool_name: "score_repo", tool_arguments: { full_name: r, topic: t } }); }
    }
  }
  if (state.readme < 1) { state.readme++; const r = Object.values(state.searched)[0][0]; return JSON.stringify({ tool_name: "get_readme", tool_arguments: { full_name: r } }); }
  if (!state.saved) { state.saved = true; return JSON.stringify({ tool_name: "save_report", tool_arguments: { filename: "t.md", content: "# test" } }); }
  if (state.calc === undefined) { state.calc = 1; return JSON.stringify({ tool_name: "calculate", tool_arguments: { expression: "Math.log10(45000) * 6" } }); }
  return JSON.stringify({ answer: "done" });
}
let report = null;
const ans = await runAgent("test", { callLLM, githubToken: token, onEvent: (e) => events.push(e), onReport: (n, t) => (report = [n, t]) });
if (process.env.TRACE) events.forEach((e) => console.log(e.type, (e.name || ""), (e.content || e.text || "").slice(0, 110)));
const count = (t) => events.filter((e) => e.type === t).length;
const tools = {}; events.filter((e) => e.type === "tool_call").forEach((e) => (tools[e.name] = (tools[e.name] || 0) + 1));
console.log({ answer: ans, loops: count("iteration"), rejected: count("rejected"), tools, report: report && report[0] });
const ce = events.find((e) => e.name === "calculate" && e.type === "tool_result"); console.log("calc result:", ce && ce.content);
const errs = events.filter((e) => e.type === "tool_result" && e.content.includes('"error"'));
console.log("tool errors:", errs.length, errs.map((e) => e.content.slice(0, 120)));
