// Run the extension's agent core in Node with the real Gemini API (key read from ../.env, never printed).
// Usage: node run_live.mjs "query" [owner/repo viewed]
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { execSync } from "node:child_process";
import { runAgent, makeGeminiCaller } from "./agent.js";

const env = Object.fromEntries(readFileSync(new URL("../.env", import.meta.url), "utf8").split(/\r?\n/).filter((l) => l.includes("=")).map((l) => [l.split("=")[0], l.slice(l.indexOf("=") + 1).trim()]));
let gh = process.env.GITHUB_TOKEN || ""; if (!gh) { try { gh = execSync("gh auth token", { encoding: "utf8" }).trim(); } catch {} }
const query = process.argv[2], viewedRepo = process.argv[3] || "";
let iter = 0, calls = 0;
const out = (s) => console.log(s);
out(`User: ${query}${viewedRepo ? `\n(viewing: ${viewedRepo})` : ""}\n`);
const answer = await runAgent(query, {
  viewedRepo, githubToken: gh,
  callLLM: makeGeminiCaller({ apiKey: env.GEMINI_API_KEY, model: env.GEMINI_MODEL || "gemini-3.1-flash-lite" }),
  onReport: (n, t) => { mkdirSync("reports", { recursive: true }); writeFileSync(`reports/ext_${n}`, t); out(`[report saved: reports/ext_${n}]`); },
  onEvent: (e) => {
    if (e.type === "iteration") { iter = e.n; out(`\n--- Loop ${e.n} ---`); }
    else if (e.type === "llm") out(`LLM: ${e.text.slice(0, 300)}`);
    else if (e.type === "tool_call") { calls++; out(`-> Tool call: ${e.name}(${JSON.stringify(e.args)})`); }
    else if (e.type === "tool_result") out(`-> Result: ${e.content.slice(0, 300)}`);
    else if (e.type === "rejected" || e.type === "parse_error" || e.type === "error") out(`!! ${e.text}`);
    else if (e.type === "answer") out(`\n=== Final answer ===\n${e.text}`);
  },
});
out(`\nLoops: ${iter}, tool calls: ${calls}, answered: ${answer != null}`);
