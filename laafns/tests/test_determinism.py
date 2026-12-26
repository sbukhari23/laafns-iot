"""The same seed must give the same results (timing columns excluded)."""
import pytest

from experiments import THEFT_MAG, run_once
from scenarios import SCENARIOS
from scheduler import POLICIES


def run(scenario, policy, seed):
    row = run_once((scenario, policy, seed, None, 10.0, THEFT_MAG))
    del row["overhead_ms"]          # wall-clock measurement
    return repr(row)                # repr so that NaN compares equal to NaN


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("policy", POLICIES)
def test_same_seed_same_results(scenario, policy):
    assert run(scenario, policy, 0) == run(scenario, policy, 0)


def test_different_seed_different_results():
    assert run("Low load", "LAA-FNS", 0) != run("Low load", "LAA-FNS", 1)
