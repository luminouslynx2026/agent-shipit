#!/usr/bin/env python3
"""shipit deps-diff — report dependency changes between base and HEAD.

Parses package.json, pyproject.toml and requirements*.txt, prints added /
removed / version-changed deps, and flags any dep without a pinned version.

Usage: python3 scripts/deps_diff.py [--base origin/HEAD] [--json]
Exit: 0 ok, 1 unpinned deps found, 2 error.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def parse_deps(text, fname):
    deps = {}
    if fname == "package.json":
        try:
            data = json.loads(text)
        except Exception:
            return deps
        for section in ("dependencies", "devDependencies", "peerDependencies"):
            for k, v in (data.get(section) or {}).items():
                deps[k] = v
    elif fname == "pyproject.toml":
        m = re.search(r"\[project\](.*?)(?:\n\[|\Z)", text, re.S)
        if m:
            mm = re.search(r"dependencies\s*=\s*\[(.*?)\]", m.group(1), re.S)
            if mm:
                for dep in re.findall(r'"([^"]+)"', mm.group(1)):
                    name, _, ver = dep.partition("==")
                    deps[name.split("[")[0].strip()] = ver or "*"
        for sec in re.findall(r"\[project\.optional-dependencies\.(.+?)\](.*?)(?:\n\[|\Z)", text, re.S):
            for dep in re.findall(r'"([^"]+)"', sec[1]):
                name, _, ver = dep.partition("==")
                deps[name.split("[")[0].strip()] = ver or "*"
    elif fname.startswith("requirements"):
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            name, _, ver = re.split(r"(?:==|>=|~=|!=)", line, 1)[0], None, None
            m = re.match(r"^([A-Za-z0-9_.-]+)\s*(.*)$", line)
            if m:
                deps[m.group(1).lower()] = m.group(2) or "*"
    return deps


def deps_at(ref, cwd):
    rc, files, _ = run(["git", "ls-tree", "-r", "--name-only", ref], cwd)
    out = {}
    if rc != 0:
        return out
    for f in files.splitlines():
        base = Path(f).name
        if base in ("package.json", "pyproject.toml") or base.startswith("requirements"):
            rc2, content, _ = run(["git", "show", "%s:%s" % (ref, f)], cwd)
            if rc2 == 0:
                for k, v in parse_deps(content, base).items():
                    out[k] = (v, f)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/HEAD")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    cwd = Path.cwd()

    base_ref = args.base
    rc, _, _ = run(["git", "rev-parse", "--verify", base_ref], str(cwd))
    if rc != 0:
        base_ref = "HEAD~1"
        rc, _, _ = run(["git", "rev-parse", "--verify", base_ref], str(cwd))
        if rc != 0:
            print("ERROR no valid base ref", file=sys.stderr)
            return 2

    old = deps_at(base_ref, str(cwd))
    new = deps_at("HEAD", str(cwd))

    added = {k: new[k][0] for k in new.keys() - old.keys()}
    removed = {k: old[k][0] for k in old.keys() - new.keys()}
    changed = {k: {"from": old[k][0], "to": new[k][0]} for k in old.keys() & new.keys() if old[k][0] != new[k][0]}
    unpinned = {k: v for k, v in new.items() if v[0] in ("*", "") or re.match(r"^[\^~><=]*\d+\.x", v[0])}

    result = {
        "added": added, "removed": removed, "changed": changed,
        "unpinned": {k: v[0] for k, v in unpinned.items()},
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if added:
            print("ADDED:   " + ", ".join("%s@%s" % kv for kv in sorted(added.items())))
        if removed:
            print("REMOVED: " + ", ".join(sorted(removed)))
        if changed:
            print("CHANGED: " + ", ".join("%s %s→%s" % (k, c["from"], c["to"]) for k, c in sorted(changed.items())))
        if unpinned:
            print("UNPINNED: " + ", ".join("%s (%s)" % (k, v[0]) for k, v in sorted(unpinned.items())))
        if not (added or removed or changed or unpinned):
            print("No dependency changes.")
    return 1 if unpinned else 0


if __name__ == "__main__":
    sys.exit(main())
