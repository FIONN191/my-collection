#!/usr/bin/env python3
"""Calculate the My Collection running order from a local IG/TikTok snapshot."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean


PLATFORMS = {"ig": ("ig", "ig_views"), "tt": ("tt", "sample")}


def subject(row):
    name = row.get("subject") or row.get("actor")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Each appearance needs a subject or actor")
    return name.strip()


def metric_ranks(rows, key):
    values = []
    for row in rows:
        metric = row.get(key)
        if metric is not None and not isinstance(metric, dict):
            raise ValueError(f"{subject(row)}: expected an object for {key}")
        value = (metric or {}).get("count")
        if value is not None and (type(value) not in (int, float)
                                  or not math.isfinite(value) or value < 0):
            raise ValueError(f"{subject(row)}: invalid {key} count")
        values.append(value)
    observed = [v for v in values if v is not None]
    if len(observed) < 2:
        return [None] * len(rows)
    # Equal values share the mean of the positions they occupy.
    return [None if v is None else 1 + sum(x > v for x in observed)
            + (observed.count(v) - 1) / 2 for v in values]


def rank(rows):
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ValueError("Provide a nonempty rows array")
    if len({subject(r).casefold() for r in rows}) != len(rows):
        raise ValueError("Duplicate subject. Distinguish the roles or collectibles.")
    ranks = {k: metric_ranks(rows, k) for keys in PLATFORMS.values() for k in keys}
    result = []
    for i, row in enumerate(rows):
        scores = {}
        for platform, keys in PLATFORMS.items():
            available = [ranks[k][i] for k in keys if ranks[k][i] is not None]
            if available:
                scores[platform] = mean(available)
        result.append({
            "subject": subject(row), "ig_rank": scores.get("ig"),
            "tt_rank": scores.get("tt"),
            "weighted_rank": mean(scores.values()) if scores else None,
            "coverage": "+".join(scores) or "unverified",
        })
    # Preserve the supplied tie order after preferring coverage on both platforms.
    return sorted(result, key=lambda x: (x["weighted_rank"] or math.inf,
                                         x["coverage"] != "ig+tt"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="Path to references/popularity.json")
    args = parser.parse_args()
    try:
        data = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
        print(json.dumps(rank(data["rows"]), ensure_ascii=False, indent=2))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))
