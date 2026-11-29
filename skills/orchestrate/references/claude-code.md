# Claude Code Adapter

Use this reference when running `orchestrate` inside Claude Code.

## Project conventions

- Project documentation and standing grants live in `CLAUDE.md` (or `AGENTS.md` when the repo uses it) and project memory.
- If the repository also uses `delegate` for external workers (Codex, Gemini, GLM, image generation, cross-family second opinions), route external workers through `delegate` rather than improvising raw CLI calls here.

## Model mapping

Claude Code's `Agent` tool accepts stable family aliases rather than dated snapshot IDs:

| Tier | `Agent` `model` | Use for |
|---|---|---|
| Fast (default) | `haiku` | Well-specified work, single-subsystem features, tests, docs, moderate desktop work |
| Strong | `sonnet` | Cross-subsystem work, heavy live desktop driving, tricky concurrency, or ambiguous specs |
| External workers | Via `delegate` skill | Image generation or a cross-family read-only second opinion on a high-risk PR |

The orchestrator session typically runs on `opus`.

## Dispatch

- Fill [../templates/brief.md](../templates/brief.md) and pass it as the `Agent` prompt with `model`, `isolation: "worktree"`, and `run_in_background: true`.
- If the project uses a machine-wide queue (such as `simq` for iOS simulators), include the exact queue wrapper command under `Environment facts` in the brief.
- Never perform an action an implementer was refused by a safety or permission check (screenshots, input events, permission changes); surface it to the user.

## Rework, merge, and metrics

- **Rework**: resume with `SendMessage` to the subagent's agent ID if its context is still small; otherwise dispatch a fresh `Agent` with the defect brief and the PR branch.
- **Metrics**: read the implementer's resolved model, tokens, and tool calls directly from the `Agent` tool result when filling the PR delivery record.
- **Cleanup**: Claude Code manages worktrees created by `isolation: "worktree"`; verify no stray processes remain via `ps -axo pid,ppid,etime,command`.
