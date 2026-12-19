#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Cmacle and contributors
"""Accumulate GitHub traffic stats for a repository beyond GitHub's 14-day window.

GitHub's traffic API (clones, views, referrers) only covers the last 14 days and needs push
access to the repository. Run this at least weekly. It merges the daily numbers into
traffic.csv, keeping the highest count seen for each day because the current day is still
partial, records stars/forks, and prints a short summary.

usage: collect_traffic.py OWNER/REPO DATA_DIR     (needs the `gh` CLI, authenticated)
"""
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def gh(path):
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def main():
    repo, data = sys.argv[1], Path(sys.argv[2])
    data.mkdir(parents=True, exist_ok=True)
    clones = gh(f"repos/{repo}/traffic/clones")["clones"]
    views = gh(f"repos/{repo}/traffic/views")["views"]
    info = gh(f"repos/{repo}")

    daily = {}
    f = data / "traffic.csv"
    if f.exists():
        for r in csv.DictReader(f.open()):
            daily[r["date"]] = {k: int(v) for k, v in r.items() if k != "date"}
    for kind, rows in (("clones", clones), ("views", views)):
        for r in rows:
            d = r["timestamp"][:10]
            cur = daily.setdefault(d, {"clones": 0, "clone_uniques": 0, "views": 0, "view_uniques": 0})
            ukey = "clone_uniques" if kind == "clones" else "view_uniques"
            cur[kind] = max(cur[kind], r["count"])
            cur[ukey] = max(cur[ukey], r["uniques"])
    with f.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "clones", "clone_uniques", "views", "view_uniques"])
        for d in sorted(daily):
            r = daily[d]
            w.writerow([d, r["clones"], r["clone_uniques"], r["views"], r["view_uniques"]])

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    snap = data / "repo.csv"
    new = not snap.exists()
    with snap.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["date", "stars", "forks", "watchers", "open_issues", "private"])
        w.writerow([now, info["stargazers_count"], info["forks_count"], info["subscribers_count"],
                    info["open_issues_count"], info["private"]])

    try:
        refs = gh(f"repos/{repo}/traffic/popular/referrers")
        (data / f"referrers-{now}.json").write_text(json.dumps(refs, indent=1))
    except subprocess.CalledProcessError:
        refs = []

    tot = lambda k: sum(r[k] for r in daily.values())
    last7 = sorted(daily)[-7:]
    print(f"{repo}: {'private' if info['private'] else 'public'}, {info['stargazers_count']} stars, "
          f"{info['forks_count']} forks")
    print(f"all time (since tracking began {min(daily) if daily else now}): {tot('clones')} clones "
          f"({tot('clone_uniques')} daily-unique), {tot('views')} views")
    print(f"last 7 days: {sum(daily[d]['clones'] for d in last7)} clones, "
          f"{sum(daily[d]['views'] for d in last7)} views")
    if refs:
        print("top referrers: " + ", ".join(f"{r['referrer']} ({r['count']})" for r in refs[:5]))


if __name__ == "__main__":
    main()
