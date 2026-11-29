# Codex Adapter

Use this reference when running `orchestrate` inside Codex (desktop app or CLI).

## Setup checks

1. Verify `gh auth status` and `codex --version`.
2. Inspect `$CODEX_HOME/config.toml` (or `~/.codex/config.toml`) to check the active model, reasoning effort, and whether network access is enabled for `git` / `gh` (`sandbox_workspace_write.network_access` or approval rules).
3. Choose a worktree parent directory outside the repository (such as `../<repo>-worktrees`) so workers never pollute the main checkout.

## Model and reasoning tiering

Do not hardcode dated model versions. Pair the model available in your Codex configuration with `model_reasoning_effort` (`-c model_reasoning_effort=...`), unless the project's `AGENTS.md` pins exact model IDs:

| Tier | Model & reasoning guidance | Use for |
|---|---|---|
| Fast (default) | Lighter/mini coding model if enabled on the account, or the configured Codex model with `low`–`medium` reasoning effort | Well-specified work, single-subsystem features, tests, docs |
| Strong | Flagship coding model (configured default or strong tier) with `high`–`xhigh` reasoning effort | Cross-subsystem work, heavy desktop/UI work, tricky concurrency, or ambiguous specs |
| Read-only second opinion | `codex review` or a read-only subagent (`spawn_agent`) | High-risk PR review or codebase survey |

## Dispatch

Prefer explicit git worktree isolation for every implementer PR:

1. Fetch and create the worktree outside the repo:
   ```sh
   git fetch origin
   git worktree add -b <N>-<slug> "../<repo>-worktrees/<N>-<slug>" origin/main
   ```
2. Write the filled [../templates/brief.md](../templates/brief.md) to a temporary file outside the git tree (for example `/tmp/brief-<N>.md`) and invoke `codex exec` in that worktree:
   ```sh
   codex exec -C "../<repo>-worktrees/<N>-<slug>" \
     -c model_reasoning_effort=medium - < /tmp/brief-<N>.md
   ```
   Pass `-m <model>` when overriding the configured model for the selected tier. Record the worktree path and session ID printed by `codex exec`.
3. **Native subagents (`spawn_agent` / `send_input` / `wait` / `close_agent`)**: because native Codex subagents share the parent working tree by default, use them for read-only research/review or only when each implementer is explicitly instructed to work inside its own pre-created git worktree (and never on overlapping files).

## Rework, merge, and cleanup

- **Rework**: if the worker's prior context is still small, resume it with `codex exec resume <session-id>` inside the PR worktree (or `send_input` if using a native subagent). If its context is large, run a fresh `codex exec` in the existing PR worktree with the defect brief.
- **Metrics**: record the resolved model from `$CODEX_HOME/config.toml` or the worker output, token totals when reported by the run, rework rounds, and elapsed time in the PR delivery record.
- **Cleanup**: after the PR is merged (never before commits are pushed or merged), remove the worktree and temp brief file:
  ```sh
  git worktree remove "../<repo>-worktrees/<N>-<slug>"
  rm -f /tmp/brief-<N>.md
  ```
