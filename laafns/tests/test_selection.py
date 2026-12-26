"""Assignment 1, Table 4: totals A=90, B=55, C=60 ms; LAA-FNS must pick B."""
import pytest

from fognet import Request
from scheduler import LAAFNS, NodeView

# name: (network + queue delay, processing delay) in ms
TABLE4 = {"A": (80, 10), "B": (40, 15), "C": (45, 15)}
NOW = 10.0


def test_table4_example_picks_fog_b():
    views = [NodeView(i, cores=1, max_queue=8, areas=frozenset(), trusted=True, comm_cost=1.0,
                      prop_rtt=0.0, rtt=rtt / 1000, proc=proc / 1000, util=0.0,
                      last_hb=NOW, last_update=NOW)
             for i, (rtt, proc) in enumerate(TABLE4.values())]
    policy = LAAFNS(views)
    assert [policy._est_latency(v, NOW) * 1000 for v in views] == pytest.approx([90, 55, 60])
    chosen = policy.select(Request(0, 0, 0, NOW, False, 0.5), NOW)
    assert list(TABLE4)[chosen.node_id] == "B"
