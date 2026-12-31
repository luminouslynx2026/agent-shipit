# Check reference

Exact patterns matched by each `verify.py` check, for transparency and
debugging false positives.

## secrets

| id | pattern |
|---|---|
| aws-access-key | `AKIA[0-9A-Z]{16}` |
| private-key-block | `-----BEGIN ... PRIVATE KEY-----` |
| github-pat | `ghp_`/`gho_`/`ghs_`/`ghu_`/`ghr_` + 20+ chars |
| slack-token | `xox[abpr]-...` |
| generic-api-key | `api_key|secret|token|password` assignment with 16+ char value |
| google-api-key | `AIza...` 35 chars |
| npm-token | `npm_` + 36 chars |
| stripe-key | `sk_live_`, `pk_live_`, etc. |

Scanned only in files changed vs. the base ref (plus untracked). Files in the
`.shipit.toml` allowlist are skipped entirely.

## debug

- Python: `breakpoint()`, `import pdb`, `pdb.set_trace()`
- JS/TS/JSX/TSX: `debugger;` at line start
- Test files additionally: `.only(` / `.only` (focused tests)

A file counts as a test file if its name contains `test`/`spec` or it lives
under `/tests/`.

## todos

Any **added** diff line (`+` lines only) containing `TODO`, `FIXME` or `XXX`
followed by `:` or whitespace. Pre-existing TODOs on untouched lines are not
flagged.

## branch

Fails when `HEAD` is `main` or `master`. This is a guard against agents
committing straight to protected branches; it is informational and can be
waived when the user explicitly asked to work on the default branch (report
the waiver in the ship-report).

## deps_diff unpinned heuristic

A dependency is "unpinned" when its version is `*`, empty, or matches
`^x`, `~x`, `1.x`-style ranges. Exact `==` (Python) and bare versions
(`1.2.3`, npm default-exact) count as pinned. Lockfiles are the real source
of reproducibility; this check is a first-pass signal, not a policy.
