import csv
import json

import pytest
from rover_network.rtt_results import CSV_COLUMNS, percentile, summarise, write_results


def test_percentile_interpolates_like_numpy():
    values = [4.0, 1.0, 3.0, 2.0]
    assert percentile(values, 0) == 1.0
    assert percentile(values, 50) == 2.5
    assert percentile(values, 95) == pytest.approx(3.85)
    assert percentile(values, 100) == 4.0


def test_percentile_edge_cases():
    assert percentile([], 50) is None
    assert percentile([7.0], 95) == 7.0
    with pytest.raises(ValueError):
        percentile([1.0], 101)


def test_summarise_counts_unanswered_messages_as_lost():
    row = summarise(2, 'rmw_fastrtps_cpp', 'twist', 50.0, sent=5, rtts_ms=[1.0, 2.0, 3.0])
    assert row == {
        'run': 2,
        'rmw': 'rmw_fastrtps_cpp',
        'msg': 'twist',
        'rate_hz': 50.0,
        'sent': 5,
        'received': 3,
        'rtt_p50_ms': 2.0,
        'rtt_p95_ms': 2.9,
    }


def test_summarise_with_nothing_received_leaves_times_empty():
    row = summarise(1, 'rmw_fastrtps_cpp', 'scan', 10.0, sent=4, rtts_ms=[])
    assert row['received'] == 0
    assert row['rtt_p50_ms'] == ''
    assert row['rtt_p95_ms'] == ''


def test_write_results_matches_plan_columns(tmp_path):
    row = summarise(1, 'rmw_fastrtps_cpp', 'twist', 50.0, sent=2, rtts_ms=[1.0, 3.0])
    meta = {'commit': 'abc', 'config': None, 'date': '2026-11-30T00:00:00+00:00'}
    csv_path, json_path = write_results(tmp_path / 'network', 'run-1', row, meta)

    with csv_path.open() as f:
        rows = list(csv.reader(f))
    # plan section 7.4, results area "network"
    assert rows[0] == [
        'run',
        'rmw',
        'msg',
        'rate_hz',
        'sent',
        'received',
        'rtt_p50_ms',
        'rtt_p95_ms',
    ]
    assert rows[0] == CSV_COLUMNS
    assert rows[1] == ['1', 'rmw_fastrtps_cpp', 'twist', '50.0', '2', '2', '2.0', '2.9']
    assert json.loads(json_path.read_text()) == meta
