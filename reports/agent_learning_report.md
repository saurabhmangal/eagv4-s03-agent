# GitHub Topic Scout Report: learning AI agents by reading code

Reader profile: beginner who wants to learn by reading code and following tutorials.

## Topic 1: agent frameworks

| Rank | Repo | Score | Stars | Notes |
|---|---|---|---|---|
| 1 | crewAIInc/crewAI | 81.0 | 62,232 | Python, MIT, very active (100 commits in 30d), role-based agents (Crews) and event-driven Flows |
| 2 | AstrBotDevs/AstrBot | 77.2 | 48,808 | Chatbot platform for messaging apps, AGPL-3.0, more of a product than a tutorial |
| 3 | streamlit/streamlit | 76.8 | 46,962 | Data-app framework, not an agent framework |
| 4 | obra/superpowers | 73.2 | 343,408 | Shell, a skills and methodology repo for coding agents |
| 5 | FoundationAgents/MetaGPT | 55.7 | 71,856 | Multi-agent framework, but last push was 337 days ago |

**Recommendation: crewAIInc/crewAI.** It has the top score and is actively maintained. Its README explains Crews and Flows in plain terms and points to docs. It is plain Python with a small set of core concepts (agent, task, crew), so it is a reasonable first framework to read. Caveat: the repo is large (1,770 open issues), and none of the five repos scored well on learner_fit.

## Topic 2: multi-agent systems

| Rank | Repo | Score | Stars | Notes |
|---|---|---|---|---|
| 1 | ruvnet/ruflo | 82.3 | 85,159 | TypeScript harness for Claude Code and Codex, product-style |
| 2 | muratcankoylan/Agent-Skills-for-Context-Engineering | 73.6 | 18,573 | Skills for coding agents that debug other agents, advanced |
| 3 | deepset-ai/haystack | 71.1 | 27,325 | Production LLM orchestration framework, relevance scored 0 |
| 4 | NirDiamant/GenAI_Agents | 70.6 | 25,389 | 50+ tutorials and notebooks, from basic bots to multi-agent systems |
| 5 | kortix-ai/CompanyOS | 57.4 | 20,969 | Agent platform for companies, relevance scored 0 |

**Recommendation: NirDiamant/GenAI_Agents.** It ranks 4th on raw score, but it is the only repo here built as a tutorial collection, with the highest relevance (10) and the only non-zero learner_fit (5). It is the best fit for learning by reading code. The 1st-ranked ruflo is a meta-harness to use, not a codebase to learn from. Caveats: no commits in the last 30 days (last push 30 days ago), the license is listed as NOASSERTION, and the README promotes a paid book.

## Topic 3: agent memory

| Rank | Repo | Score | Stars | Notes |
|---|---|---|---|---|
| 1 | hindsightai/hindsight | 92.5 | 76,302 | Python, MIT, docs, cookbook and paper, very active |
| 2 | affaan-m/ECC | 89.8 | 328,322 | Harness optimization system covering skills and memory, broad scope |
| 3 | ruvnet/ruflo | 87.3 | 85,159 | Meta-harness with agent memory among its features |
| 4 | bytedance/deer-flow | 83.1 | 86,773 | Long-horizon SuperAgent harness, memory is one part |
| 5 | mem0ai/mem0 | 76.7 | 70,959 | Memory layer for agents, Python, Apache-2.0, benchmarks in README |

**Recommendation: hindsightai/hindsight.** It has the top score and is the most focused on memory itself. It has a cookbook and docs for learning, plus a paper explaining the design. The three repos just below it (ECC, ruflo, deer-flow) are broad harnesses where memory is only one feature. Runner-up: mem0ai/mem0, a simpler drop-in memory layer that is easier to read as a first example, but its score is lower because of less recent activity.

## Suggested learning order
1. crewAI, to learn what an agent framework looks like.
2. GenAI_Agents, to work through multi-agent tutorials in notebooks.
3. hindsight (or mem0), to add memory to your agents.

Note: scores favour popularity and activity. learner_fit carries only 10 of 100 points, so the recommendations also weigh the README content.