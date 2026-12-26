"""Fog-node fleets and scenario definitions."""
import hugepage_fix  # noqa: F401  (must precede numpy)
import numpy as np
from fognet import NodeSpec

N_NODES = 10


def heterogeneous_fleet(seed=0):
    """Ten fog nodes with different CPU capacity, link delay, load and trust."""
    rng = np.random.default_rng(1000 + seed)
    cores = [1, 1, 2, 2, 2, 2, 4, 4, 4, 8]
    speed = [0.8, 1.0, 1.0, 1.2, 1.0, 1.5, 1.0, 1.2, 1.5, 2.0]
    # nearby nodes are weak, distant nodes are strong (classic edge-vs-cloud trade-off)
    prop = [0.002, 0.003, 0.004, 0.006, 0.008, 0.012, 0.018, 0.025, 0.035, 0.050]
    bw = [12e6, 12e6, 10e6, 10e6, 8e6, 8e6, 6e6, 5e6, 5e6, 4e6]
    cost = [1, 1, 1.5, 1.5, 2, 2, 3, 3, 4, 5]
    bg = [0.45, 0.35, 0.20, 0.30, 0.10, 0.25, 0.15, 0.05, 0.10, 0.05]
    order = rng.permutation(N_NODES)           # shuffle which node index gets which profile
    specs = []
    all_areas = list(range(10))
    for k, i in enumerate(order):
        # each node sees 6-8 of the 10 areas (data access); always includes a rotating base set
        n_see = int(rng.integers(6, 9))
        areas = frozenset(rng.choice(all_areas, size=n_see, replace=False).tolist())
        specs.append(NodeSpec(cores=cores[i], speed=speed[i], prop_delay=prop[i], bandwidth=bw[i],
                              jitter=0.4 * prop[i] + 0.001, loss=0.005, comm_cost=cost[i],
                              trusted=bool(i % 4 != 3), areas=areas, bg_load=bg[i]))
    # guarantee every area is covered by >= 3 trusted nodes
    for a in all_areas:
        cov = [s for s in specs if a in s.areas and s.trusted]
        j = 0
        while len(cov) < 3:
            s = specs[j]
            if s.trusted and a not in s.areas:
                specs[j] = NodeSpec(**{**s.__dict__, "areas": s.areas | {a}})
                cov.append(specs[j])
            j += 1
    return specs


def homogeneous_fleet(seed=0):
    return [NodeSpec(cores=2, speed=1.2, prop_delay=0.010, bandwidth=8e6, jitter=0.005, loss=0.005,
                     comm_cost=2, trusted=True, areas=frozenset(range(10)), bg_load=0.15)
            for _ in range(N_NODES)]


# ---- dynamic events (SimPy processes) --------------------------------------------------
def nodes_by_delay(specs, ranks):
    """Node indices at the given propagation-delay ranks (0 = nearest).

    The fleet is shuffled per seed, so events must not use fixed node indices.
    """
    order = sorted(range(len(specs)), key=lambda i: specs[i].prop_delay)
    return [order[r] for r in ranks]


def congestion(frac_start=0.3, frac_end=0.7, ranks=(0, 1, 2, 3, 4), penalty=0.12, extra_loss=0.05):
    """Links of the nearest nodes become congested (added delay + loss)."""
    def ev(sim):
        nodes = nodes_by_delay(sim.specs, ranks)
        yield sim.env.timeout(frac_start * sim.duration)
        for i in nodes:
            sim.nodes[i].link_penalty, sim.nodes[i].link_loss_extra = penalty, extra_loss
        yield sim.env.timeout((frac_end - frac_start) * sim.duration)
        for i in nodes:
            sim.nodes[i].link_penalty, sim.nodes[i].link_loss_extra = 0.0, 0.0
    return ev


def node_failure(frac_start=0.3, frac_end=0.7, ranks=(5, 6, 8)):
    def ev(sim):
        nodes = nodes_by_delay(sim.specs, ranks)
        yield sim.env.timeout(frac_start * sim.duration)
        for i in nodes:
            sim.nodes[i].up = False
        yield sim.env.timeout((frac_end - frac_start) * sim.duration)
        for i in nodes:
            sim.nodes[i].up = True
    return ev


def surge(frac_start=0.3, frac_end=0.7, ranks=(5, 6, 8, 9), bg=0.7):
    """Other tenants load the strongest nodes: static speed ranking becomes wrong."""
    def ev(sim):
        nodes = nodes_by_delay(sim.specs, ranks)
        yield sim.env.timeout(frac_start * sim.duration)
        for i in nodes:
            sim.nodes[i].spec = type(sim.nodes[i].spec)(**{**sim.nodes[i].spec.__dict__, "bg_load": bg})
        yield sim.env.timeout((frac_end - frac_start) * sim.duration)
        for i in nodes:
            sim.nodes[i].spec = type(sim.nodes[i].spec)(**{**sim.nodes[i].spec.__dict__, "bg_load": sim.specs[i].bg_load})
    return ev


# name -> dict(fleet, rate (req/s), p_high, events)
SCENARIOS = {
    "Low load":         dict(fleet=heterogeneous_fleet, rate=25, p_high=0.0, events=[]),
    "High load":        dict(fleet=heterogeneous_fleet, rate=110, p_high=0.0, events=[]),
    "Congested links":  dict(fleet=heterogeneous_fleet, rate=60, p_high=0.0, events=[congestion()]),
    "Node failure":     dict(fleet=heterogeneous_fleet, rate=60, p_high=0.0, events=[node_failure()]),
    "Mixed priority":   dict(fleet=heterogeneous_fleet, rate=70, p_high=0.25, events=[]),
    "Similar nodes":    dict(fleet=homogeneous_fleet, rate=60, p_high=0.0, events=[]),
}
