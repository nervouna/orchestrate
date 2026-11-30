---
name: orchestrate
description: >-
  Run a project as orchestrator through GitHub in Claude Code, Codex,
  Antigravity, or Pi Agent. The orchestrator plans milestones as issues, writes
  each issue as a spec, dispatches isolated implementer workers to implement
  and open PRs, reviews by re-running the acceptance commands, merges and
  releases; the user only files issues and makes product decisions. Use when
  the user asks for this mode (你只负责规划派活审核、你当总包/编排者、用 issue 追踪里程碑通过 PR
  交付、子代理写代码你来审; orchestrate subagents through issues and PRs, act as
  orchestrator) or when a project's AGENTS.md or CLAUDE.md says it is developed
  with this skill. Not for ordinary coding in a session, one-off subagent
  tasks, scripted fan-outs, or shared-board swarms.
---

# orchestrate: plan, dispatch, review, merge through GitHub

**Roles.** The user files issues, makes product decisions and owns everything outside the standing grants. The orchestrator (this conversation, typically a frontier reasoning model) plans, writes specs, dispatches, reviews, merges and releases; it writes no implementation code. Implementers are isolated worker agents, one per issue, each delivering one PR.

**State lives in GitHub and the repo**: milestones, issues (specs), PRs (delivery records), review comments, and `AGENTS.md` / `CLAUDE.md`. Nothing that matters lives only in a conversation.

**Client adapters.** Read ONLY the reference for the coding agent you are currently running in before setup or dispatch:

| Coding agent | Reference |
|---|---|
| Claude Code | [references/claude-code.md](references/claude-code.md) |
| Codex | [references/codex.md](references/codex.md) |
| Antigravity (`agy`) | [references/antigravity.md](references/antigravity.md) |
| Pi Agent (`pi`) | [references/pi.md](references/pi.md) |

**Templates and helpers** (relative to this `SKILL.md`): [templates/issue.md](templates/issue.md), [templates/brief.md](templates/brief.md), [templates/review.md](templates/review.md), [templates/pull_request_template.md](templates/pull_request_template.md), [scripts/usage.py](scripts/usage.py).

## Setup (once per project)

1. **Grants.** Ask which standing permissions the user gives for this repo, explicitly: push, create issues and comments, dispatch without showing each spec, merge, tag and publish releases (for example only while the repo is private). Record them in the project's instructions (`AGENTS.md`, `CLAUDE.md`, or `.agents/rules/` / project memory) so later sessions and workers see them. Without a grant, show and ask. Making a repo public stays with the user.
2. **Repo docs.** `AGENTS.md` / `CLAUDE.md` holds what implementers need about this project only (architecture, build and test commands, environment findings, project rules, optional pinned worker models) and one line saying it is developed with the `orchestrate` skill. Copy [templates/pull_request_template.md](templates/pull_request_template.md) to `.github/pull_request_template.md`.
3. **Manual steps and client prerequisites first.** Before the user leaves, list and get done every step that needs them at the machine: `gh auth status`, OS permission grants, keychain prompts, signing setup, logins, plus the setup checks in your client reference. Check that the environment can run the tests (a locked screen blocks desktop tests: implementers open draft PRs with those items marked pending, and they are run later).
4. **Milestones** are GitHub milestones, each with a tracking issue (a checklist). At a release or milestone end, post a status comment there: done items with evidence and links, open items with whose call they are.

## Orchestrator context

The orchestrator is the expensive part (44% of the cost in the first project: one 20-hour session grew to 765k tokens).

- One orchestrator conversation per milestone. A new conversation starts from the tracking issue, open issues and PRs, and `AGENTS.md` / `CLAUDE.md`. At milestone end, post the status comment and tell the user to start a new conversation (your client reference says what happens to workers still running).
- Keep big output out of this context: no full logs, full diffs or images except for a UI check; ask implementers for one line of evidence per item.
- Do mechanical work directly (merging `main` into a PR branch, a doc fix). Dispatch only work that needs reading lots of code or making decisions.

## Plan and spec

- A feature that needs a product or design decision gets a design issue for the user first; the spec then references the agreed design by number instead of repeating it.
- Every unit of work is an issue whose body is the spec ([templates/issue.md](templates/issue.md)): Goal, Context, Scope, Out of scope, Acceptance. Acceptance items are commands with expected results wherever possible. Size: one implementer, one sitting.
- One issue, one branch `<number>-<slug>`, one PR with `Closes #N`.

## Model tiering

Pick implementer models by task tier rather than inheriting the orchestrator's top-tier model by default. Resolve each tier using your client reference, unless the project's `AGENTS.md` / `CLAUDE.md` pins specific model IDs.

| Tier | Use for |
|---|---|
| **Fast (default)** | Well-specified work, single-subsystem features, tests, docs, moderate UI or desktop work. Always default here unless Strong tier is justified. Never use ultra-light/nano tiers that cannot reliably deliver PRs. |
| **Strong** | Work that crosses several subsystems, drives a real desktop heavily, or has tricky concurrency or an ambiguous spec. |
| **Read-only second opinion** | High-risk PR review or codebase survey with read-only tools/sandbox. |
| **Image / asset generation** | Visual assets generated from a brief via the client's native image tool or delegate skill. |

## Dispatch invariants

Follow your client reference for the dispatch mechanism, and enforce these invariants in every brief ([templates/brief.md](templates/brief.md)):

- **Brief invariants**: every brief must keep: branch from `origin/main`; never rebase or force-push; stop and report when the spec is wrong or you are blocked (workers caught about six spec errors this way; two stopped instead of bending a check); no scope expansion; stop every background task and child process before reporting (a forgotten `log stream` once ran 17 hours); report in the fixed structure.
- **No report question that needs an extra run.** Ask only what the code or the acceptance output answers. A check worth running becomes a named acceptance item in the issue (a test with its expected result); anything else the orchestrator checks in review (Review steps 4–5). Implementers add no verification runs beyond the acceptance and say in Deviations what they could not check (two report questions once cost 13 minutes of scratch UI tests and screenshots).
- **Parallel only on disjoint files.** Tell each parallel implementer which files belong to the other and exactly where shared registrations go (a separate file each, one call line at an agreed spot). Machine-wide resources (a desktop test lock, simulator queue, the installed app) run one at a time.
- When the user is at the machine, ask before runs that take over the screen, or batch them for when they leave. Never repeat a run whose result cannot differ.
- Never perform an action an implementer was refused by a permission or sandbox check (screenshots, input events, permission changes, denied network or file access); surface it to the user.

## Review

In order:

1. Read the report and the PR's Acceptance and Deviations.
2. Check out `<N>-<slug>` (or a temporary worktree). If `main` moved, merge `origin/main` into the PR branch without rebasing (in Pi, use `sync_pr_branch`). Conflicts that need no decision (keep both sides, combine docs): resolve yourself in that merge commit. Conflicts that need a choice: send back to the implementer.
3. **Re-run every acceptance command yourself on the merged result**, then switch the orchestrator workspace back to `main`. In the first project all three defects were found this way, while every implementer report said "all pass".
4. Spot-check the key diffs (`gh pr diff <PR> --name-only`, then the risky files only).
5. UI: implementers cannot see the screen. Look yourself at a capture of the app's own window, not the whole desktop.
6. Leftover tasks and processes: check `ps -axo pid,ppid,etime,command` (plus any client task list); stop what the implementer left running.
7. Each deviation: accept with a reason, or send back. A deviation caused by a wrong spec is the orchestrator's error; say so.
8. Post a review comment ([templates/review.md](templates/review.md)): commit, evidence, verdict.

**Rework.** Write a precise defect brief: what failed, the command and its output, what is asked. If the implementer's context is still small, resume it; otherwise dispatch a fresh implementer on the PR branch, since a resumed large context is re-read on every turn. If rework keeps failing, ask the user before writing the code yourself.

## Merge

- Merge only after an "accepted" review (and any required CI / automated review gates). Before the first merge check `gh api repos/<owner>/<repo> --jq '{squash:.allow_squash_merge,merge:.allow_merge_commit,rebase:.allow_rebase_merge}'`. Use the method the project's instructions name; otherwise squash if allowed, else a merge commit (`gh pr merge --merge`).
- Fill the delivery record in the PR body using the actual resolved implementer model ID(s) (never tier aliases), total tokens and tool calls, rework rounds, dispatch-to-merge time (with implementation duration), defects found in review and in acceptance. Your client reference says where each metric comes from (`scripts/usage.py` covers Pi and Antigravity only).
- Clean up the implementer workspace only after its commits are pushed or merged (see your client reference).

## Release

1. On the exact commit to tag: unit tests and the release build.
2. Heavy acceptance (desktop, end to end) only if code changed since its last full pass on `main` or on a merged PR result; a docs-only delta needs no re-run.
3. Tag and publish (a pre-release while unfinished), then download the published artifact again and verify it (checksum, signature, contents).
4. Post the status comment on the tracking issue.

## Metrics

Per PR in the delivery record; per milestone in the status comment: tokens (and optional API list-price equivalent) per PR by model, rework rate, escaped defects (found after merge), orchestrator share of tokens/cost (target below 30%).

Baseline from the first project (32 PRs, API list-price equivalents): fast-tier workers averaged about $0.15 per task with no visible quality gap on well-specified tasks; mid-tier about $6 per task; the hardest task with two rework rounds about $27. Total $122, orchestrator $54 (44%) of it; running the same worker tokens on the top-tier model would have made it $195.
