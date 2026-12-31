---
name: agent-shipit
description: Deterministic pre-flight verification and release for AI agent work. Use before declaring any task done, before opening a PR, before committing to main, or when the user asks to "ship", "release", "verify the work", or "check if it's ready". Runs executable checks (dirty files, secrets, debug artifacts, new TODOs, dependency changes, version bump, changelog) that are impossible to skip or hallucinate — unlike prose-only checklists.
license: MIT
compatibility: Requires git and Python 3.10+. Works in any repository; language-agnostic with extra checks for Python, JavaScript and TypeScript.
metadata:
  author: luminouslynx2026
  version: "1.0.0"
  repository: https://github.com/luminouslynx2026/agent-shipit
allowed-tools: Bash(python3 scripts/*) Bash(git *) Read
---

# agent-shipit

You are about to tell the user the work is done. **Do not trust your own
assessment of "done".** Run the deterministic checks below; they are scripts,
so their verdict is fact, not opinion.

## When to run

- Before saying "done", "finished" or summarizing completed work
- Before opening a PR or asking for review
- Before any release (then also run the release script)
- When the user asks to verify, check, audit or "ship" work

## Step 1 — Verify (always)

```bash
python3 <skills-dir>/agent-shipit/scripts/verify.py --base origin/HEAD
```

Use `--base <branch>` when merging into something other than the default
branch. Add `--json` to parse results programmatically.

Five checks, each reported as `PASS name` or `FAIL name reason`:

| Check | Meaning | Fix by |
|---|---|---|
| `dirty` | uncommitted or untracked changes | commit or clean them |
| `secrets` | likely credentials in changed files | remove + rotate the secret |
| `debug` | breakpoints / `debugger;` / `.only(` left behind | remove them |
| `todos` | new TODO/FIXME/XXX lines added by this work | resolve or remove |
| `branch` | committing straight to main/master | create a feature branch |

**Rules:**
- If any check FAILs, fix the cause and re-run until all PASS, or explicitly
  report each failure to the user with the file:line from the reason. Never
  silently ignore a FAIL.
- `.shipit.toml` may contain an `[allowlist]` section listing files exempt
  from the secrets check (quoted paths, comma-separated). Suggest adding one
  only for test fixtures with fake credentials.

## Step 2 — Dependency report (when dependencies may have changed)

```bash
python3 <skills-dir>/agent-shipit/scripts/deps_diff.py --base origin/HEAD
```

Reports added / removed / changed / unpinned dependencies across
`package.json`, `pyproject.toml` and `requirements*.txt`. Include this report
in your summary whenever it is non-empty. Exit code 1 means unpinned
dependencies exist — flag them to the user (unpinned = not reproducible).

## Step 3 — Release (only when releasing)

First dry-run:

```bash
python3 <skills-dir>/agent-shipit/scripts/release.py --dry-run
```

It classifies conventional commits since the last tag, computes the next
semver (breaking→major, feat→minor, fix→patch) and previews the changelog.
Show the preview to the user. Only after explicit approval:

```bash
python3 <skills-dir>/agent-shipit/scripts/release.py --apply
```

This writes `CHANGELOG.md`, `release-notes.md` and tags `v<next>`. It does
**not** push — leaving push/publish to the user (or their explicit request).

## Reporting format

Always end with a ship-report:

```
🚢 shipit report
verify:  dirty ✓ secrets ✓ debug ✓ todos ✓ branch ✓   (or list failures)
deps:    no changes | added X@1.2.3, unpinned: y (*)
release: v0.3.0 prepared | not a release
```

If anything failed and you could not fix it, the report says so plainly.
Honest failure beats fake done.

## References

- `references/checks.md` — what each check matches exactly (patterns, edge cases)
- `references/shipit-toml.md` — configuration/allowlist format
