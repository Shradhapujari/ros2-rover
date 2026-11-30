"""Statistics and results files for the round-trip test. No ROS imports."""

import csv
import json
import math
import subprocess
from pathlib import Path

# docs/plan.md section 7.4: columns are only ever appended.
CSV_COLUMNS = [
    'run',
    'rmw',
    'msg',
    'rate_hz',
    'sent',
    'received',
    'rtt_p50_ms',
    'rtt_p95_ms',
]


def percentile(values, q):
    """Return the q-th percentile (0 to 100) of values, or None if empty.

    Linear interpolation between the closest ranks, the same as numpy's
    default method.
    """
    if not 0 <= q <= 100:
        raise ValueError(f'q must be between 0 and 100, got {q}')
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def summarise(run, rmw, msg, rate_hz, sent, rtts_ms):
    """Build the CSV row for one run. Messages never echoed count as lost."""

    def ms(q):
        value = percentile(rtts_ms, q)
        return '' if value is None else round(value, 3)

    return {
        'run': run,
        'rmw': rmw,
        'msg': msg,
        'rate_hz': rate_hz,
        'sent': sent,
        'received': len(rtts_ms),
        'rtt_p50_ms': ms(50),
        'rtt_p95_ms': ms(95),
    }


def git_commit(cwd='.'):
    """Return HEAD's SHA, with -dirty if there are uncommitted changes."""
    try:
        sha = subprocess.run(
            ['git', 'rev-parse', 'HEAD'], cwd=cwd, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ['git', 'status', '--porcelain'], cwd=cwd, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return 'unknown'
    return f'{sha}-dirty' if dirty else sha


def write_results(out_dir, run_id, row, meta):
    """Write <run_id>.csv (one row) and <run_id>.json; return both paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f'{run_id}.csv'
    json_path = out_dir / f'{run_id}.json'
    with csv_path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerow(row)
    with json_path.open('w') as f:
        json.dump(meta, f, indent=2)
        f.write('\n')
    return csv_path, json_path
