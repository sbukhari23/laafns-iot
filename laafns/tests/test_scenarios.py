"""Congestion and failure must hit the intended node profiles, identified by propagation delay."""
from types import SimpleNamespace

import pytest
import simpy

from scenarios import congestion, heterogeneous_fleet, node_failure

SHUFFLE_BUG = pytest.mark.xfail(strict=True, raises=AssertionError,
                                reason="events use fixed indices on a shuffled fleet (phase 2)")


def fake_sim(seed):
    specs = heterogeneous_fleet(seed)
    nodes = [SimpleNamespace(spec=s, up=True, link_penalty=0.0, link_loss_extra=0.0) for s in specs]
    return SimpleNamespace(env=simpy.Environment(), duration=100.0, specs=specs, nodes=nodes)


def by_delay(sim, ranks):
    order = sorted(range(len(sim.specs)), key=lambda i: sim.specs[i].prop_delay)
    return {order[r] for r in ranks}


def check(event, is_hit, ranks, seed):
    sim = fake_sim(seed)
    sim.env.process(event(sim))
    sim.env.run(until=50)           # inside the 30-70 % window
    assert {i for i, n in enumerate(sim.nodes) if is_hit(n)} == by_delay(sim, ranks)
    sim.env.run(until=80)           # after it
    assert not any(is_hit(n) for n in sim.nodes)


@SHUFFLE_BUG
@pytest.mark.parametrize("seed", range(10))
def test_congestion_hits_five_nearest(seed):
    check(congestion(), lambda n: n.link_penalty > 0, range(5), seed)


@SHUFFLE_BUG
@pytest.mark.parametrize("seed", range(10))
def test_failure_hits_p6_p7_p9(seed):
    check(node_failure(), lambda n: not n.up, (5, 6, 8), seed)
