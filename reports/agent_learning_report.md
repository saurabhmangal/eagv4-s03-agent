# GitHub Topic Scout Report: learning AI agents by reading code

## Topic 1: agent frameworks tutorials

| Rank | Repo | Score | Stars | Language | Days since push |
|---|---|---|---|---|---|
| 1 | jjyaoao/HelloAgents | 54.3 | 3564 | Python | 79 |
| 2 | datawhalechina/handy-multi-agent | 32.6 | 788 | Jupyter Notebook | 343 |
| 3 | datawhalechina/wow-agent | 28.8 | 204 | Jupyter Notebook | 342 |
| 4 | Don-No7/Hack-SQL | 26.0 | 157 | none | 918 |
| 5 | Balint-H/mj-unity-tutorial | 22.7 | 88 | C# | 766 |

**Recommendation: jjyaoao/HelloAgents.** It has the highest score and its README points beginners to a `learn_version` branch that matches the Datawhale Hello-Agents tutorial. The README is in Chinese. It has had no commits in the last 30 days, and its last push was 79 days ago. Hack-SQL and mj-unity-tutorial are off-topic search matches (a SQL dump and a Unity/MuJoCo tutorial). handy-multi-agent is a good CAMEL-based alternative, but it is stale.

## Topic 2: multi-agent systems

| Rank | Repo | Score | Stars | Language | Days since push |
|---|---|---|---|---|---|
| 1 | ruvnet/ruflo | 96.8 | 85159 | TypeScript | 0 |
| 2 | deepset-ai/haystack | 88.6 | 27325 | Python | 0 |
| 3 | kortix-ai/CompanyOS | 85.4 | 20968 | TypeScript | 0 |
| 4 | muratcankoylan/Agent-Skills-for-Context-Engineering | 78.2 | 18573 | Python | 1 |
| 5 | NirDiamant/GenAI_Agents | 67.9 | 25389 | Jupyter Notebook | 30 |

**Recommendation: NirDiamant/GenAI_Agents.** It has the lowest score here. Its description says it has 50+ tutorials, from basic bots to multi-agent systems, which suits a beginner. I did not read its README, because it was not in the top 2 by score, so this rests on the repo description. ruflo scores highest, but its README presents it as a meta-harness for Claude Code and Codex, which is a tool to use and not a tutorial. The haystack README came back empty, so I could not judge it. If you want a mature codebase to read, haystack is the best fallback.

## Topic 3: agent memory

| Rank | Repo | Score | Stars | Language | Days since push |
|---|---|---|---|---|---|
| 1 | affaan-m/ECC | 99.8 | 328302 | JavaScript | 1 |
| 2 | bytedance/deer-flow | 97.6 | 86773 | Python | 0 |
| 3 | hindsightai/hindsight | 97.1 | 76292 | Python | 0 |
| 4 | ruvnet/ruflo | 96.8 | 85159 | TypeScript | 0 |
| 5 | mem0ai/mem0 | 81.3 | 70955 | Python | 8 |

**Recommendation: mem0ai/mem0.** It is a Python library focused only on agent memory, with an Apache-2.0 license and a 1283-day track record, so the code is easier to read than a large harness. Its score is the lowest in this group, but only because of low recent commit activity (6 commits in 30 days). The two top-scoring repos are broad harnesses: the ECC README is about Claude Code tooling and deer-flow is a full SuperAgent system. Memory is only one part of each. hindsightai/hindsight (97.1, Python, 'Agent Memory That Learns') is the runner-up. I did not read its README.

## Caveats
- Scores measure popularity and maintenance, not how good a repo is for beginners.
- READMEs were read only for the top 2 repos per topic.