# Security policy

`orchestrate` tells a coding agent to work on your GitHub repositories with your credentials: it pushes branches, posts comments, merges pull requests and, under the grants you give it, publishes releases. The bundled Pi extension starts worker processes with your account's permissions, runs `git` and `gh` in your checkouts, removes worktrees and branches, and merges pull requests. `scripts/usage.py` reads local agent session transcripts. A flaw here can merge code nobody reviewed, delete work, or expose what is in your sessions.

## Reporting a vulnerability

Report it privately through **Security → Report a vulnerability** on this repository, or directly at <https://github.com/nervouna/orchestrate/security/advisories/new>. Please do not open a public issue.

Include:

- what happens and how to reproduce it, step by step;
- which coding agent and version you used (Claude Code, Codex, Antigravity, Pi Agent);
- the commit of this repository you installed, and your OS.

You should get an answer within a week. Fixes land on `main`; there are no release branches, so update with `npx skills update`.

## In scope

- The Pi extension merging a commit other than the one the orchestrator accepted, or merging without the checks it documents.
- The Pi extension or the skill text deleting unpushed work, or touching files outside the worker's worktree.
- Tool parameters, issue or PR text reaching a shell or a command line in a way that runs commands they should not.
- Credentials or session contents written somewhere other than where the docs say (for example worker logs).
- Skill or reference text that tells an agent to take an outward-facing action without the grant or confirmation the workflow requires.

## Out of scope

- Vulnerabilities in the coding agents themselves, `gh`, `git` or `npx skills`: report those to their maintainers.
- What a model does with permissions you granted, including prompt injection through repository content, beyond what the skill text instructs.
- Running workers without a sandbox (for example Codex `-s danger-full-access`) as the Codex reference documents, when you chose that setting.
