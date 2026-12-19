# Traffic stats

GitHub keeps clone/view numbers for only 14 days. `scripts/collect_traffic.py` (on main) merges
them into `traffic.csv` (daily clones, unique cloners, views, unique visitors) and appends a
stars/forks snapshot to `repo.csv` on each run. Updated weekly.
