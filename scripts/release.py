#!/usr/bin/env python3
"""shipit release — deterministic version bump + changelog + release notes.

Reads conventional commits since the last tag (feat/fix/chore/breaking),
computes the next semver, prepends a changelog entry and writes release notes.

Usage:
  python3 scripts/release.py --apply [--repo-name NAME]
  python3 scripts/release.py --dry-run
Exit: 0 ok, 2 error.
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


COMMIT_RE = re.compile(r"^(feat|fix|chore|docs|refactor|test|build)(\(([^)]+)\))?(!)?:\s*(.+)$")
SEMVER_PARTS = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def commits_since_last_tag():
    rc, tag, _ = run(["git", "describe", "--tags", "--abbrev=0"])
    ref = tag if rc == 0 else ""
    rc, out, _ = run(["git", "log", "--no-merges", "--pretty=format:%H%x00%s%x00%b%x01"] + ([ref + "..HEAD"] if ref else []))
    commits = []
    for block in out.split("\x01"):
        if not block.strip():
            continue
        parts = block.strip().split("\x00")
        if len(parts) >= 2:
            commits.append({"hash": parts[0][:8], "subject": parts[1], "body": parts[2] if len(parts) > 2 else ""})
    return commits, (tag.lstrip("v") if rc == 0 and tag else None)


def classify(commits):
    feats, fixes, others, breaking = [], [], [], []
    for c in commits:
        m = COMMIT_RE.match(c["subject"])
        if not m:
            continue
        kind, _, scope, bang, msg = m.groups()
        entry = "- %s%s (%s)" % (msg, " (%s)" % scope if scope else "", c["hash"])
        if bang or "BREAKING CHANGE" in c["body"]:
            breaking.append(entry)
        elif kind == "feat":
            feats.append(entry)
        elif kind == "fix":
            fixes.append(entry)
        else:
            others.append(entry)
    return feats, fixes, others, breaking


def next_version(current, feats, fixes, breaking):
    if current is None:
        return "1.0.0"
    major, minor, patch = map(int, SEMVER_PARTS.match(current).groups())
    if breaking:
        return "%d.0.0" % (major + 1)
    if feats:
        return "%d.%d.0" % (major, minor + 1)
    if fixes:
        return "%d.%d.%d" % (major, minor, patch + 1)
    return current


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--repo-name", default=None)
    args = ap.parse_args()

    rc, _, err = run(["git", "rev-parse", "--is-inside-work-tree"])
    if rc != 0:
        print("ERROR not a git repo: " + err, file=sys.stderr)
        return 2

    commits, current = commits_since_last_tag()
    feats, fixes, others, breaking = classify(commits)
    version = next_version(current, feats, fixes, breaking)

    lines = ["## v%s (%s)" % (version, date.today().isoformat())]
    if breaking:
        lines += ["", "### ⚠️ BREAKING CHANGES", *breaking]
    if feats:
        lines += ["", "### Features", *feats]
    if fixes:
        lines += ["", "### Bug fixes", *fixes]
    if others:
        lines += ["", "### Other", *others]
    notes = "\n".join(lines) + "\n"

    if args.dry_run or not args.apply:
        print(json.dumps({"current": current, "next": version,
                          "breaking": len(breaking), "features": len(feats), "fixes": len(fixes)}))
        print()
        print(notes)
        return 0

    # apply: update CHANGELOG.md
    changelog = Path("CHANGELOG.md")
    if changelog.exists():
        old = changelog.read_text()
        changelog.write_text("# Changelog\n\n" + notes.split("\n", 1)[1].lstrip("\n") + "\n" +
                             old.split("\n", 1)[1].lstrip("\n") if old.startswith("# Changelog") else
                             "# Changelog\n\n" + notes + "\n" + old)
    else:
        changelog.write_text("# Changelog\n\n" + notes + "\n")

    notes_file = Path("release-notes.md")
    notes_file.write_text(notes)
    rc, _, err = run(["git", "tag", "v%s" % version])
    if rc != 0:
        print("ERROR tagging failed (tag may exist): " + err, file=sys.stderr)
        return 2
    print(json.dumps({"applied": True, "version": version}))
    print(notes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
