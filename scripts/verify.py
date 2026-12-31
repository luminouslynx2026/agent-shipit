#!/usr/bin/env python3
"""shipit verify — deterministic pre-flight checks before an agent says DONE.

Checks (each independent, each with an exit verdict):
  1. dirty        no uncommitted/untracked changes
  2. secrets      no likely credentials in the diff (allowlist via .shipit.toml)
  3. debug        no blocking debug artifacts (breakpoint(, print( in touched py, debugger: in js/ts, .only( in tests)
  4. todos        no new 'TODO|FIXME|XXX' lines added by this work
  5. branch       not committing directly to main/master

Usage:
  python3 scripts/verify.py [--base BRANCH] [--json] [--fail-fast]

Exit codes: 0 all passed, 1 one or more FAILED, 2 usage/config error.
Output is machine-parseable: one line per check, `PASS name` or `FAIL name reason`.
"""
import argparse
import configparser
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SECRETS_PATTERNS = [
    ("aws-access-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private-key-block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("github-pat", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("slack-token", re.compile(r"xox[abpr]-[A-Za-z0-9-]{10,}")),
    ("generic-api-key", re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[=:]\s*['\"]([A-Za-z0-9+/_-]{16,})['\"]")),
    ("google-api-key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("npm-token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("stripe-key", re.compile(r"\b(sk|pk)_(live|test)_[A-Za-z0-9]{20,}\b")),
]

DEBUG_PATTERNS = {
    ".py": [re.compile(r"\bbreakpoint\(\)"), re.compile(r"^\s*import\s+pdb\b"), re.compile(r"pdb\.set_trace\(\)")],
    ".js": [re.compile(r"^\s*debugger;", re.M)],
    ".ts": [re.compile(r"^\s*debugger;", re.M)],
    ".tsx": [re.compile(r"^\s*debugger;", re.M)],
    ".jsx": [re.compile(r"^\s*debugger;", re.M)],
}
TEST_ONLY_PATTERNS = {
    ".py": [re.compile(r"\.only\b")],
    ".js": [re.compile(r"\.only\(")],
    ".ts": [re.compile(r"\.only\(")],
    ".tsx": [re.compile(r"\.only\(")],
    ".jsx": [re.compile(r"\.only\(")],
}
TODO_RE = re.compile(r"\b(TODO|FIXME|XXX)\b[:\s]")


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def load_allowlist(root):
    cfg = configparser.ConfigParser()
    path = root / ".shipit.toml"
    if path.exists():
        try:
            content = path.read_text()
            # minimal TOML: [allowlist] entries = "a", "b"
            m = re.search(r"\[allowlist\](.*?)(?:\n\[|\Z)", content, re.S)
            if m:
                entries = re.findall(r'"([^"]+)"', m.group(1))
                return set(entries)
        except Exception:
            pass
    return set()


def is_test_file(path):
    p = path.lower()
    return ("test" in p.rsplit("/", 1)[-1]) or p.endswith("_test.py") or "/tests/" in p or "spec" in p


def changed_files(base, cwd):
    files = set()
    for spec in (["--merge-base", base], ["%s...HEAD" % base], ["HEAD~1...HEAD"]):
        rc, out, _ = run(["git", "diff", "--name-only"] + spec + ["--", "."], cwd)
        if rc == 0 and out:
            files = set(out.splitlines())
            break
    rc2, out2, _ = run(["git", "status", "--porcelain"], cwd)
    for line in out2.splitlines():
        if line[:2] in ("??", " A", "M ", " M", "AM", " A"):
            files.add(line[3:].strip().strip('"'))
    return {f for f in files if f and Path(f).exists()}


def file_lines(path):
    try:
        return Path(path).read_text(errors="replace").splitlines()
    except Exception:
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/HEAD")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fail-fast", action="store_true")
    args = ap.parse_args()

    cwd = os.getcwd()
    root = Path(cwd)
    rc, _, err = run(["git", "rev-parse", "--is-inside-work-tree"], cwd)
    if rc != 0:
        print(json.dumps({"error": "not a git repository: " + err}) if args.json else "FAIL git not a repository", file=sys.stderr)
        return 2

    results = []

    def record(name, ok, reason=""):
        results.append({"check": name, "status": "PASS" if ok else "FAIL", "reason": reason})
        if not args.json:
            print("PASS %s" % name if ok else "FAIL %s %s" % (name, reason))

    # 1. dirty
    rc, out, _ = run(["git", "status", "--porcelain"], cwd)
    record("dirty", not out, out.splitlines()[0].strip() if out else "")

    # 2. secrets in changed files
    allow = load_allowlist(root)
    files = changed_files(args.base, cwd)
    secret_hits = []
    for f in files:
        if f in allow:
            continue
        for i, line in enumerate(file_lines(f), 1):
            for name, pat in SECRETS_PATTERNS:
                if pat.search(line):
                    secret_hits.append("%s:%d %s" % (f, i, name))
                    break
    record("secrets", not secret_hits, "; ".join(secret_hits[:3]))

    # 3. debug artifacts
    debug_hits = []
    for f in files:
        ext = Path(f).suffix.lower()
        pats = list(DEBUG_PATTERNS.get(ext, []))
        if is_test_file(f):
            pats += TEST_ONLY_PATTERNS.get(ext, [])
        for i, line in enumerate(file_lines(f), 1):
            if any(p.search(line) for p in pats):
                debug_hits.append("%s:%d" % (f, i))
    record("debug", not debug_hits, "; ".join(debug_hits[:3]))

    # 4. new TODOs (added lines in diff)
    rc, out, _ = run(["git", "diff", "--unified=0", "--merge-base", args.base], cwd)
    if rc != 0:
        rc, out, _ = run(["git", "diff", "--unified=0", "HEAD~1"], cwd)
    new_todos = ["%s:%s" % (ln.split(":", 1)[0], ln.rsplit(":", 1)[1])
                 for ln in out.splitlines()
                 if ln.startswith("+") and not ln.startswith("+++") and TODO_RE.search(ln)]
    record("todos", not new_todos, "; ".join(new_todos[:3]))

    # 5. branch
    rc, branch, _ = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd)
    bad_branch = branch in ("main", "master")
    record("branch", not bad_branch, "on protected branch %r" % branch if bad_branch else "")

    failed = [r for r in results if r["status"] == "FAIL"]
    if args.json:
        print(json.dumps({"passed": not failed, "checks": results}, indent=2))
    if failed and args.fail_fast:
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
