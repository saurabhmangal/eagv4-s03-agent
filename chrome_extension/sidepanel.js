import { runAgent, makeGeminiCaller } from "./agent.js";

const $ = (id) => document.getElementById(id);
const EXAMPLES = [
  "I am new to AI agents and want to learn by reading code. Which repos have good beginner tutorials on agent frameworks, multi-agent systems and agent memory?",
  "I am building a browser automation tool. Which repos talk about web scraping with playwright and agent memory?",
  "I want to know the repos that talk about retrieval augmented generation and vector databases. Also show me anything on LLM evaluation.",
];

let viewed = null; // {full, description, topics} for the GitHub repo in the active tab
let controller = null, iterations = 0, toolCalls = 0, reportName = "", reportText = "";

// ---- settings (kept only in this browser's chrome.storage.local)
chrome.storage.local.get(["apiKey", "model", "ghToken", "query"]).then((s) => {
  if (s.apiKey) $("apiKey").value = s.apiKey;
  if (s.model) $("model").value = s.model;
  if (s.ghToken) $("ghToken").value = s.ghToken;
  if (s.query) $("query").value = s.query;
  if (!s.apiKey) $("settings").open = true;
});
$("saveSettings").onclick = async () => {
  await chrome.storage.local.set({ apiKey: $("apiKey").value.trim(), model: $("model").value.trim(), ghToken: $("ghToken").value.trim() });
  $("saved").textContent = "Saved";
  setTimeout(() => ($("saved").textContent = ""), 1500);
};
for (const q of EXAMPLES) {
  const c = document.createElement("span");
  c.className = "chip"; c.textContent = q.slice(0, 48) + "...";
  c.title = q; c.onclick = () => ($("query").value = q);
  $("chips").appendChild(c);
}

// ---- page awareness: detect the GitHub repo open in the active tab
const NOT_OWNERS = new Set(["settings", "features", "topics", "orgs", "marketplace", "explore", "notifications", "login", "sponsors", "pulls", "issues", "new", "search", "trending", "collections", "about", "pricing"]);
async function detectPage() {
  try {
    // Active tab of every normal browser window: in the real side panel this is just the current window's tab;
    // if the panel is opened in its own window, we still find the GitHub repo tab next to it.
    const tabs = await chrome.tabs.query({ active: true, windowType: "normal" });
    let m = null;
    for (const t of tabs) {
      const mm = t.url && t.url.match(/^https:\/\/github\.com\/([\w.-]+)\/([\w.-]+)/);
      if (mm && !NOT_OWNERS.has(mm[1].toLowerCase())) { m = mm; break; }
    }
    if (!m) { viewed = null; $("pageBar").hidden = true; return; }
    const full = `${m[1]}/${m[2]}`;
    if (viewed && viewed.full === full) return;
    const headers = { Accept: "application/vnd.github+json" };
    const { ghToken } = await chrome.storage.local.get("ghToken");
    if (ghToken) headers.Authorization = `Bearer ${ghToken}`;
    const res = await fetch(`https://api.github.com/repos/${full}`, { headers });
    if (!res.ok) { viewed = null; $("pageBar").hidden = true; return; }
    const r = await res.json();
    viewed = { full: r.full_name, description: r.description || "", topics: r.topics || [] };
    $("pageRepo").textContent = viewed.full;
    $("pageBar").hidden = false;
  } catch (e) { $("pageBar").hidden = true; }
}
$("usePage").onclick = () => {
  if (!viewed) return;
  const topics = viewed.topics.slice(0, 4).join(", ");
  $("query").value =
    `I am looking at the GitHub repo ${viewed.full}` + (viewed.description ? ` (${viewed.description})` : "") + `. ` +
    `Which similar repos${topics ? ` on topics like ${topics}` : ""} are better for me to learn from as a beginner? Compare them with ${viewed.full}.`;
};
chrome.tabs.onActivated.addListener(detectPage);
chrome.tabs.onUpdated.addListener((id, info) => { if (info.url || info.status === "complete") detectPage(); });
detectPage();

// ---- rendering the stream of agent events
function add(cls, tag, html, extra = "") {
  const d = document.createElement("div");
  d.className = `step ${cls}`;
  d.innerHTML = `<span class="tag">${tag}</span>${html}${extra}`;
  $("steps").appendChild(d);
  d.scrollIntoView({ block: "end", behavior: "smooth" });
}
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
const short = (s, n = 160) => (s.length > n ? s.slice(0, n) + "..." : s);

function onEvent(e) {
  switch (e.type) {
    case "iteration":
      iterations = e.n; $("mIter").textContent = iterations;
      $("steps").insertAdjacentHTML("beforeend", `<div class="iter">Loop ${e.n}</div>`);
      break;
    case "llm":
      add("llm", "LLM reply", `<code>${esc(short(e.text, 110))}</code>`, `<details><summary>full reply</summary><pre>${esc(e.text)}</pre></details>`);
      break;
    case "tool_call":
      toolCalls++; $("mTools").textContent = toolCalls;
      add("tool_call", "Tool call", `<code>${esc(e.name)}(${esc(JSON.stringify(e.args))})</code>`);
      break;
    case "tool_result":
      add("tool_result", "Tool result", `<code>${esc(short(e.content))}</code>`, `<details><summary>full result</summary><pre>${esc(e.content)}</pre></details>`);
      break;
    case "rejected": add("rejected", "Guard", esc(e.text)); break;
    case "parse_error": add("parse_error", "Parse error", esc(e.text)); break;
    case "error": add("error", "Error", esc(e.text)); break;
    case "answer":
      $("answerBox").hidden = false; $("answer").textContent = e.text;
      $("answerBox").scrollIntoView({ behavior: "smooth" });
      break;
  }
}

// ---- run / stop
$("run").onclick = async () => {
  const query = $("query").value.trim();
  const apiKey = $("apiKey").value.trim();
  if (!apiKey) { $("settings").open = true; alert("Add your Gemini API key in Settings first."); return; }
  if (!query) return;
  await chrome.storage.local.set({ apiKey, model: $("model").value.trim(), ghToken: $("ghToken").value.trim(), query });

  $("steps").innerHTML = ""; $("answerBox").hidden = true; $("download").hidden = true;
  iterations = toolCalls = 0; $("mIter").textContent = $("mTools").textContent = "0";
  reportName = reportText = "";
  controller = new AbortController();
  $("run").disabled = true; $("stop").disabled = false;

  const callLLM = makeGeminiCaller({ apiKey, model: $("model").value.trim() || "gemini-3.1-flash-lite", signal: controller.signal });
  try {
    await runAgent(query, {
      callLLM, onEvent, signal: controller.signal, viewedRepo: (viewed && query.includes(viewed.full)) ? viewed.full : "", githubToken: $("ghToken").value.trim(),
      onReport: (name, text) => { reportName = name; reportText = text; $("download").hidden = false; },
    });
  } catch (e) {
    if (e.name !== "AbortError") onEvent({ type: "error", text: e.message });
  }
  $("run").disabled = false; $("stop").disabled = true;
};
$("stop").onclick = () => controller && controller.abort();
$("download").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([reportText], { type: "text/markdown" }));
  a.download = reportName || "report.md"; a.click();
};
