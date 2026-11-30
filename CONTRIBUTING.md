# Contributing

This is a personal project. Bug reports and fixes are welcome. For a new feature or a change to the workflow in `skills/orchestrate/SKILL.md`, open an issue first so we can agree on it before you write it.

## How it is organised

- `skills/orchestrate/SKILL.md` is the workflow shared by all agents; `references/<agent>.md` holds what differs per agent; `templates/` holds the issue, brief, review and PR templates the workflow copies into projects.
- `skills/orchestrate/pi-extension/` is the Pi Agent extension (TypeScript, loaded by Pi without a build step).
- `skills/orchestrate/scripts/orch.py` performs the workflow's mechanical steps from parameters; `usage.py` summarizes Pi, Codex and Antigravity session usage. Both use the standard library only.

## Checks

Run these before opening a pull request:

```sh
node --test skills/orchestrate/pi-extension/index.test.mjs skills/orchestrate/pi-extension/runtime.test.mjs
/usr/bin/python3 -m py_compile skills/orchestrate/scripts/*.py               # or any Python 3.9+
/usr/bin/python3 -m unittest discover -s skills/orchestrate/scripts
```

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs these same checks on every pull request and on every push to `main`, with Node.js 24 and Python 3.9 and without Pi, so `runtime.test.mjs` is skipped there.

- The tests need Node.js 22.19 or later (they import the `.ts` files directly), `git`, and Python 3. `runtime.test.mjs` drives the extension with a stand-in for Pi and `gh`; it is skipped when Pi (`@earendil-works/pi-coding-agent`) is not installed globally.
- If you change the extension, also check that Pi loads it: `pi -ne -e skills/orchestrate/pi-extension/index.ts --list-models` must not print `Failed to load extension`.
- Keep the scripts compatible with Python 3.9 (macOS's system Python) and free of third-party packages. `test_orch.py` runs them against real git repositories and a stand-in for `gh`.

## Docs

- Documentation and code comments are in English.
- The references must match the code and the agents' real behaviour. Check claims about an agent against its source, its docs, or a run, and say in the pull request how you checked.
- Never write a path from your own machine as a default; use the agent's documented default and its environment variable.

## Commits and pull requests

- Commits follow [Conventional Commits](https://www.conventionalcommits.org/) in English, for example `fix(pi): refuse to resume a session from another directory`.
- Open pull requests against `main`, one topic each. Installed copies pick up a merged change with `npx skills update`.
