#!/usr/bin/env python3
"""Verify that a bulk report reorganisation lost no file content.

Compares git blob hashes in a baseline ref (old month-first layout) against
all working-tree files under --scan-root (new company-first layout). Paths are
ignored; content hashes are compared as multisets.

Exit 0 only when every baseline blob still exists and (unless --allow-extra)
no working-tree blob is unaccounted for.

CRITICAL: a git blob id is sha1(b"blob <len>\\0" + data), NOT sha1(data).
Using a bare content SHA1 makes every file look missing/extra.

Example:
  python verify_report_move_integrity.py --repo /home/admin/workspace/invest-analysis \\
    --baseline HEAD --old-months 202607,202608,202609,202610,202611,202612 \\
    --scan-root reports --exclude-prefix reports/202606,reports/202512
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from collections import Counter, defaultdict


def git_blob_sha1(data: bytes) -> str:
    h = hashlib.sha1()
    h.update(b"blob " + str(len(data)).encode("ascii") + b"\0")
    h.update(data)
    return h.hexdigest()


def baseline_blobs(repo: str, ref: str, months: list[str]) -> dict[str, str]:
    pathspecs = [f"reports/{m}/" for m in months]
    proc = subprocess.run(
        ["git", "ls-tree", "-r", "-z", ref, "--", *pathspecs],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    entries: dict[str, str] = {}
    for record in proc.stdout.split(b"\0"):
        if not record:
            continue
        meta, path = record.split(b"\t", 1)
        _mode, objtype, sha = meta.decode("utf-8").split()
        if objtype == "blob":
            entries[path.decode("utf-8", "surrogateescape")] = sha
    return entries


def current_blobs(
    repo: str,
    scan_root: str,
    excludes: list[str],
    include_root_files: bool,
) -> dict[str, str]:
    out: dict[str, str] = {}
    scan_abs = os.path.join(repo, scan_root)
    for root, dirs, files in os.walk(scan_abs):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            full = os.path.join(root, name)
            rel = os.path.relpath(full, repo).replace(os.sep, "/")
            if any(
                rel == e.rstrip("/") or rel.startswith(e.rstrip("/") + "/")
                for e in excludes
            ):
                continue
            # reports/<file> at the root are legacy flat archives, not part of
            # a monthly->company reorganisation. Skip by default.
            if not include_root_files and rel.count("/") < 2:
                continue
            with open(full, "rb") as fh:
                out[rel] = git_blob_sha1(fh.read())
    return out


def surplus_paths(
    paths_by_hash: dict[str, list[str]], base_count: Counter, cur_count: Counter
) -> list[str]:
    result: list[str] = []
    for sha, n in cur_count.items():
        extra = n - base_count.get(sha, 0)
        if extra > 0:
            result.extend(sorted(paths_by_hash[sha])[:extra])
    return result


def deficit_paths(base: dict[str, str], cur_count: Counter) -> list[str]:
    paths_by_hash: dict[str, list[str]] = defaultdict(list)
    for path, sha in base.items():
        paths_by_hash[sha].append(path)
    result: list[str] = []
    for sha, n in Counter(base.values()).items():
        deficit = n - cur_count.get(sha, 0)
        if deficit > 0:
            result.extend(sorted(paths_by_hash[sha])[:deficit])
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, help="path to git repository")
    parser.add_argument("--baseline", default="HEAD", help="baseline ref (default HEAD)")
    parser.add_argument(
        "--old-months",
        default="202607,202608,202609,202610,202611,202612",
        help="comma-separated month-first directories under reports/",
    )
    parser.add_argument("--scan-root", default="reports")
    parser.add_argument(
        "--exclude-prefix",
        action="append",
        default=["reports/202606", "reports/202512"],
        help="repeatable; comma-separated values also accepted",
    )
    parser.add_argument(
        "--include-root-files",
        action="store_true",
        help="include files directly under scan-root (legacy flat archives)",
    )
    parser.add_argument(
        "--allow-extra",
        action="store_true",
        help="do not fail when working tree has content absent from baseline",
    )
    args = parser.parse_args()

    months = [m.strip() for m in args.old_months.split(",") if m.strip()]
    excludes: list[str] = []
    for item in args.exclude_prefix:
        excludes.extend(x.strip() for x in item.split(",") if x.strip())

    base = baseline_blobs(args.repo, args.baseline, months)
    cur = current_blobs(
        args.repo, args.scan_root, excludes, args.include_root_files
    )

    base_count = Counter(base.values())
    cur_count = Counter(cur.values())
    paths_by_hash: dict[str, list[str]] = defaultdict(list)
    for path, sha in cur.items():
        paths_by_hash[sha].append(path)

    missing = deficit_paths(base, cur_count)
    extra = surplus_paths(paths_by_hash, base_count, cur_count)

    print(
        f"baseline({args.baseline}) blobs={len(base)}  "
        f"working-tree blobs={len(cur)}"
    )
    print(f"missing={len(missing)}  extra={len(extra)}")
    for path in missing:
        print(f"  MISSING: {path}")
    for path in extra:
        print(f"  EXTRA:   {path}")

    if missing or (extra and not args.allow_extra):
        print("FAIL: content set differs; do not commit yet.")
        return 1
    print("OK: zero-loss move verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
