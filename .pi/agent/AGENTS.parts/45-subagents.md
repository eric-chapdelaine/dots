## Subagents

- Delegate with the `subagents` skill (`subagent_spawn`): parallel exploration, known noisy tasks, independent review. Pick the least capable preset and only the MCP servers the task needs.
- Default to subagents, without being asked, for: writing an agreed PR (a `worker`, then a `reviewer` on its diff), one investigator per competing hypothesis, and watching a job or rollout. Keep working in the main session meanwhile.
- Close finished subagents before ending your turn, and say which are still running.
- Subagents follow this file exactly as you do. **Only I approve.** Never approve on my behalf: when a subagent asks for approval, or for a cloud command (subagents have no cloud credentials), bring me the exact command and pass my answer back.
