"""The four eligibility rules of the proposal: data access, authorization, connectivity, capacity."""
import pytest

from fognet import Request
from scheduler import HEARTBEAT_TIMEOUT, POLICIES, NodeView, eligible

NOW = 100.0
AREA = 3


def view(**changes):
    fields = dict(node_id=0, cores=2, max_queue=8, areas=frozenset({AREA}), trusted=True,
                  comm_cost=1.0, prop_rtt=0.01, last_hb=NOW)
    return NodeView(**{**fields, **changes})


def request(high_priority=False):
    return Request(0, AREA, 0, NOW, high_priority, 0.5)


def test_healthy_node_is_eligible():
    assert eligible(view(), request(), NOW)
    assert eligible(view(), request(high_priority=True), NOW)


def test_data_access():
    assert not eligible(view(areas=frozenset({AREA + 1})), request(), NOW)


def test_authorization_applies_to_high_priority_requests():
    assert not eligible(view(trusted=False), request(high_priority=True), NOW)
    assert eligible(view(trusted=False), request(), NOW)


@pytest.mark.parametrize("changes", [dict(last_hb=NOW - HEARTBEAT_TIMEOUT - 0.1),
                                     dict(suspect_until=NOW + 1.0)],
                         ids=["missed heartbeats", "suspected after timeouts"])
def test_connectivity(changes):
    assert not eligible(view(**changes), request(), NOW)


def test_capacity():
    assert eligible(view(outstanding=9), request(), NOW)        # one queue slot left
    assert not eligible(view(outstanding=10), request(), NOW)   # 2 cores + 8 queued


@pytest.mark.parametrize("name", POLICIES)
def test_every_policy_applies_the_filter(name):
    views = [view(node_id=0, areas=frozenset({AREA + 1})), view(node_id=1)]
    assert POLICIES[name](views).select(request(), NOW).node_id == 1
    assert POLICIES[name](views[:1]).select(request(), NOW) is None
