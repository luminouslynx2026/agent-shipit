# .shipit.toml configuration

Place a `.shipit.toml` at the repository root.

```toml
# Files exempt from the secrets scan (e.g. fixtures with fake credentials).
[allowlist]
entries = "tests/fixtures/fake_keys.py", "docs/examples.md"
```

Notes:
- Paths are relative to the repo root, exact match.
- Only the `[allowlist]` section is currently read; unknown sections are ignored.
- Keep the allowlist minimal — a real secret in an allowlisted file is still a real secret.
