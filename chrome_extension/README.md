# Topic Scout - Chrome extension (agentic AI)

Side-panel Chrome extension. Type a question in plain English; the agent runs a **Gemini tool-calling loop** against
the **GitHub API**, shows every loop / tool call / tool result live, and ends with a recommendation + downloadable report.

## Install (2 minutes)
1. Chrome -> `chrome://extensions` -> turn on **Developer mode**.
2. **Load unpacked** -> select this `chrome_extension` folder.
3. Pin the extension, click its icon: the side panel opens.
4. **Settings**: paste your Gemini API key (stored only in this browser's `chrome.storage.local`). Optionally add a GitHub token (raises the API limit from 60 to 5000 requests/hour - recommended for the demo).
5. Pick an example chip or type a query, press **Run agent**.

## Page-aware
Open any GitHub repo page: the panel shows "You are viewing owner/repo" with a **Use this page** button that builds a query from that repo (description + topics). The agent must also score the viewed repo and compare it with the alternatives it finds. Needs the `tabs` permission (to read the active tab URL); nothing is read from the page itself - repo details come from the GitHub API.

## What you see
`Loop 1` -> LLM reply -> **Tool call** `split_topics(...)` -> **Tool result** -> `Loop 2` -> ... -> **Guard** (rejects answers
until every topic is searched and every repo scored) -> **Final answer** + *Download report*.

## Files
- `agent.js` - the agent: system prompt, 7 tools with schemas, JSON parser, completeness guard, loop, Gemini caller
- `sidepanel.html/.css/.js` - UI that renders the event stream
- `background.js` - opens the side panel on icon click
- `run_live.mjs` - run the same agent core in Node with real Gemini (reads ../.env); log in `../demo/extension_run_gemini.txt`
- `test_agent.mjs` - Node test: scripted LLM + real GitHub calls (`node test_agent.mjs`)
