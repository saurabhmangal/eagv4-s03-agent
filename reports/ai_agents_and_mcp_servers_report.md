# GitHub Topic Scout Report

Query: best repos to learn AI agents and MCP servers

## Topic: ai agents

| Rank | Repo | Score | Stars | Language | Notes |
|---|---|---|---|---|---|
| 1 | firecrawl/firecrawl | 95.9 | 223644 | TypeScript | Web data infrastructure for agents (AGPL-3.0) |
| 2 | NousResearch/hermes-agent | 95.0 | 275889 | Python | Self-improving agent, real agent codebase, docs and Discord |
| 3 | Significant-Gravitas/AutoGPT | 93.1 | 188707 | Python | README is product/marketing oriented |
| 4 | DietrichGebert/ponytail | 93.0 | 219142 | JavaScript | Prompt/behaviour tool for agents |
| 5 | obra/superpowers | 83.5 | 343155 | Shell | Skills framework, low recent commit activity |

**Recommended: NousResearch/hermes-agent.** Score 95.0, 100 commits in the last 30 days, and Python. It is an actual agent (memory, skills, tool use, model switching) with docs, so it fits learning how agents work. Firecrawl scores slightly higher, but its README is about a hosted web-data product for agents, not about building one.

## Topic: mcp servers

| Rank | Repo | Score | Stars | Language | Notes |
|---|---|---|---|---|---|
| 1 | koala73/worldmonitor | 99.5 | 96134 | TypeScript | Geopolitics dashboard that also ships an MCP server; MCP is a side feature |
| 2 | punkpeye/awesome-mcp-servers | 97.9 | 99547 | n/a | Curated list with What is MCP, clients, tutorials |
| 3 | headroomlabs-ai/headroom | 96.3 | 82538 | Python | Token compression for LLM inputs, not an MCP tutorial |
| 4 | microsoft/playwright-mcp | 86.0 | 41413 | TypeScript | Reference-quality MCP server for browser automation |
| 5 | zylon-ai/private-gpt | 81.5 | 57692 | Python | Private AI API layer; MCP is one feature |

**Recommended: punkpeye/awesome-mcp-servers.** Score 97.9, updated daily, and it opens with What is MCP, clients and tutorials, then links to many server implementations. Follow it with microsoft/playwright-mcp (86.0) as a concrete, well-maintained server to read. Worldmonitor ranks first on score, but it is a dashboard application, so it is a weaker fit for learning MCP.
