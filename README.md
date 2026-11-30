# orchestrate

A cross-agent skill for running software projects through GitHub as an orchestrator: plan milestones as issues, write each issue as a spec, dispatch isolated implementer workers to deliver one PR per issue, independently re-run acceptance commands in review, merge, and release.

Supports **Claude Code**, **Codex**, **Antigravity**, and **Pi Agent** from one repository managed with [`npx skills`](https://github.com/vercel-labs/skills).

## Install

Install globally for all four agents:

```sh
npx skills add nervouna/orchestrate -g \
  -a codex -a claude-code -a antigravity -a antigravity-cli -a pi
```

Or target only the agents you use by adjusting `-a`.

Update later (including the bundled Pi extension source):

```sh
npx skills update
```

## Pi Agent extension

Pi's primary async workflow (`dispatch_worker`, `resume_worker`, `list_workers`, `kill_worker`, `cleanup_worktree`, `sync_pr_branch`, `watch_pr`, `finalize_pr`) lives inside `skills/orchestrate/pi-extension/` so `npx skills` distributes and updates it alongside the skill.

On first use in Pi, if `dispatch_worker` is not loaded yet, the skill asks whether to install the bundled extension globally (recommended) or project-locally and then prompts you to run `/reload`. You can also install it ahead of time:

```sh
# Global (recommended)
pi install ~/.agents/skills/orchestrate/pi-extension

# Or project-local (.pi/settings.json)
pi install -l ~/.agents/skills/orchestrate/pi-extension
```

Because `pi install` registers a local path in place without copying files, future `npx skills update` runs update the extension automatically on next Pi launch or `/reload`.

Workers and PR watches belong to the Pi process: they keep running across `/reload`, `/new`, `/resume` and `/fork`, and report to whichever session is active when they finish. Quitting Pi stops them.

## Repository layout

```text
skills/orchestrate/
├── SKILL.md                  # Shared workflow and capability tiering policy
├── references/
│   ├── claude-code.md        # Claude Code Agent worktree dispatch
│   ├── codex.md              # Codex worktree and subagent dispatch
│   ├── antigravity.md        # Antigravity invoke_subagent dispatch
│   └── pi.md                 # Pi extension setup, dispatch, and fallback
├── templates/
│   ├── issue.md
│   ├── brief.md
│   ├── review.md
│   └── pull_request_template.md
├── scripts/
│   └── usage.py              # Session/transcript usage summary (Pi and Antigravity only)
└── pi-extension/
    ├── package.json          # Pi package manifest (extensions only)
    ├── index.ts
    ├── pr-delivery.ts
    ├── pr-watch.ts
    ├── commands.ts
    ├── worktree.ts
    ├── helpers.mjs
    ├── index.test.mjs
    └── runtime.test.mjs      # Drives the extension with a fake Pi (needs Pi installed globally)
```

## Verification

```sh
node --test skills/orchestrate/pi-extension/index.test.mjs skills/orchestrate/pi-extension/runtime.test.mjs
python3 -m py_compile skills/orchestrate/scripts/usage.py
```

## License

[MIT](LICENSE)
