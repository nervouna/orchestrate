# Pi Agent (`pi`) Adapter

Use this reference when running `orchestrate` inside Pi Agent (`pi`).

## First-use extension setup

This skill bundles a companion Pi extension in [../pi-extension](../pi-extension) providing non-blocking worktree workers (`dispatch_worker`, `resume_worker`, `list_workers`, `kill_worker`, `cleanup_worktree`) and PR delivery helpers (`sync_pr_branch`, `watch_pr`, `finalize_pr`).

Before dispatching in Pi, check whether `dispatch_worker` is available in this session's tool list. If it is missing:

1. Ask the user how they want to proceed, recommending global installation:
   - **Install globally (Recommended)**: `pi install "<skill-dir>/pi-extension"` (registers the local path in Pi's global `settings.json` without copying, so `npx skills update` keeps the extension updated too).
   - **Install for this project only**: `pi install -l "<skill-dir>/pi-extension"` (writes to `.pi/settings.json` so non-orchestrate Pi sessions stay untouched).
   - **Skip for now**: continue this session with the zero-extension `git worktree` + `pi -p` fallback below.
2. Run the user's chosen `pi install` command.
3. Ask the user to run `/reload` once in this Pi session (Pi does not hot-reload newly installed extensions mid-turn; `/reload` keeps the current conversation intact).

## Setup checks and model tiering

1. Verify `gh auth status` and `pi auth check`.
2. Inspect the user's available models with `pi --list-models` (and their configured `enabledModels` in `$PI_CODING_AGENT_DIR/settings.json` or `~/.pi/agent/settings.json`).
3. Pi is multi-provider: do not assume a fixed provider or hardcoded model ID. Pick one **Fast (default)** model and one **Strong** model from the providers enabled on this machine and record the pair in the project's `AGENTS.md`:
   - **Fast (default) examples**: Gemini Flash / Hydrogen, Claude Haiku, GPT mini.
   - **Strong examples**: GPT Codex / Sol, Claude Sonnet, Gemini Pro / Neon.
   - **Read-only second opinion**: pass `tools: "read,grep,find,ls"` (or `--tools read,grep,find,ls --no-session`).
   - **Image / asset generation**: `codemode` `models.generateImages()` when configured.
4. Always pass `model` explicitly to `dispatch_worker` according to the task tier (if omitted, the extension checks `PI_ORCHESTRATE_DEFAULT_MODEL` and otherwise falls back to Pi's configured default model).
5. Pick a worktree parent directory outside the repo (default `../<repo>-worktrees`) so workers never pollute the main checkout.

## Primary async path (`orchestrate-worker` extension)

- Run `git fetch origin` first so `origin/main` is current, then call `dispatch_worker` with `issue`, `branch` (`<N>-<slug>`), `model`, optional `thinking` / `baseRef` / `sessionId`, and the filled [../templates/brief.md](../templates/brief.md) as `prompt`.
- `dispatch_worker` creates or reuses the isolated worktree (default `../<repo>-worktrees/<branch>`), starts `pi -p [--model <model>] --session-id <sessionId>` in the background, and returns immediately with `jobId`, `sessionId`, `worktreePath`, `pid`, and `logFile`.
- Record `jobId`, `sessionId`, and `worktreePath`, then end the turn (or dispatch another worker on disjoint files, or review another PR) without polling. When a worker exits, `worker-result` wakes up this conversation with available usage metrics, its open PR number, and whether it is behind local `origin/main`.
- Use `list_workers` to inspect active or finished workers and `kill_worker` to terminate a stuck worker (the worktree is preserved until `cleanup_worktree` is called explicitly).

### Review, PR gates, rework, and merge with the extension

- **Branch sync**: if `main` moved, use `sync_pr_branch(jobId=...)` (or pass `worktreePath` or `branch`) to fetch, merge `origin/main` without rebasing, and push. It reports the resulting SHA or aborts and lists conflicting files.
- **PR gates**: start `watch_pr(prNumber=..., commitSha=...)` on the reviewed head and continue other work. It returns a watch ID immediately and wakes the session with `pr-gate-result`. CI and Codex are both watched by default; pass `waitForCodex=false` on repositories that do not use Codex review, or `requestCodexReview=true` to post `@codex review` when a new round needs it. Rewatching the same SHA does not spend a round (default cap: 2 distinct heads per PR). A settled watch with findings is not approval. If the head changes, start a new watch for the new SHA.
- **Rework**: check `last_context_tokens` from `worker-result` or [../scripts/usage.py](../scripts/usage.py):
  - Small context: `resume_worker(jobId="<jobId>", message="<defect brief>")` (or pass `sessionId` and `worktreePath` directly).
  - Large context: `dispatch_worker` targeting the existing PR `worktreePath` and `branch` with a fresh `sessionId` (for example `<repo>-issue-<N>-r2`) after `git fetch origin`.
- **Merge & cleanup**: once acceptance and required PR gates pass on the current head, call `finalize_pr(prNumber=..., expectedHeadSha=..., jobIds=[...])` (or pass `sessionIds`). `expectedHeadSha` verifies the live PR head matches the accepted commit SHA (defaulting to the last `watch_pr` accepted SHA for that PR when available). It fills available Delivery record metrics without overwriting manual entries, optionally posts `reviewBody`, confirms the merge, pulls `main`, and cleans up safe local worktrees and branches. Use `cleanup_worktree(jobId="<jobId>", deleteBranch=true)` for manual cleanup after merge.

## Zero-extension fallback (`git worktree` + `pi -p`)

If the extension is not loaded:

```sh
git fetch origin
git worktree add -b <N>-<slug> "../<repo>-worktrees/<N>-<slug>" origin/main
(cd "../<repo>-worktrees/<N>-<slug>" && pi -p --model "<selected-model>" --session-id "issue-<N>-r1" < /tmp/brief-<N>.md)
```

- Write the filled brief outside the git tree (for example `/tmp/brief-<N>.md`). Pass `--thinking` when a task needs a non-default reasoning level.
- For parallel workers without the extension, run independent `tools.bash(...)` calls concurrently via `codemode` (`Promise.allSettled`), each in its own worktree and with its own `--session-id`; never let two workers share a worktree.
- Rework: `(cd "<worktree>" && pi --session "<session-id-or-path>" -p "<defect brief>")` when context is small, or `pi -p --session-id "issue-<N>-r2"` in the PR worktree when context is large.
- Usage: `python3 <skill-dir>/scripts/usage.py <session-id> [...]` (add `--pi-agent-dir <dir>` if not using `$PI_CODING_AGENT_DIR` or default locations; pass `$PI_SESSION_FILE` or `$PI_SESSION_ID` for the orchestrator's own session).
- Cleanup after merge: `git worktree remove "<worktree>"` and delete the temp brief file.
