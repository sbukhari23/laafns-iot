"""Fog node selection policies: LAA-FNS and the three baselines.

All policies share the same eligibility filter (capacity, connectivity, data
access, authorization), so the comparison isolates the *ranking* rule.
"""
import math
import random
import time
from dataclasses import dataclass, field

# Default weights of the LAA-FNS score (latency, workload, comm. cost, resource pressure)
DEFAULT_WEIGHTS = (0.50, 0.25, 0.10, 0.15)
EWMA_ALPHA = 0.3
HEARTBEAT_TIMEOUT = 3.0       # s without heartbeat -> node considered unreachable
SUSPECT_TIME = 4.0            # s a node stays ineligible after repeated timeouts
SUSPECT_AFTER = 2             # consecutive timeouts before a node is suspected
STALE_TAU = 15.0              # s; old measurements fade back to the static prior


@dataclass
class NodeView:
    """What the scheduler knows about one node (measured, possibly stale)."""
    node_id: int
    cores: int
    max_queue: int
    areas: frozenset            # data-access list
    trusted: bool               # authorization level
    comm_cost: float            # cost per request payload (relative units)
    prop_rtt: float             # static configured propagation RTT (s) - used by 'nearest'
    rtt: float = None           # EWMA of measured round-trip transport time (s)
    proc: float = None          # EWMA of measured processing time (s)
    outstanding: int = 0        # requests dispatched and not yet answered
    util: float = 0.0           # utilisation reported in last heartbeat (0..1)
    last_hb: float = 0.0
    suspect_until: float = 0.0
    timeouts: int = 0           # consecutive timeouts
    last_update: float = 0.0    # time of last measurement (for estimate ageing)


def eligible(view, req, now):
    if view.areas and req.area not in view.areas:                 # data access
        return False
    if req.high_priority and not view.trusted:                    # authorization
        return False
    if now - view.last_hb > HEARTBEAT_TIMEOUT or now < view.suspect_until:   # connectivity
        return False
    if view.outstanding >= view.cores + view.max_queue:           # capacity
        return False
    return True


class Policy:
    name = "base"

    def __init__(self, views, rng_seed=0):
        self.views = views
        self.rng = random.Random(rng_seed)
        self.decision_times = []     # scheduler overhead per decision (s)

    def select(self, req, now):
        t0 = time.perf_counter()
        cands = [v for v in self.views if eligible(v, req, now)]
        choice = self._choose(cands, req, now) if cands else None
        self.decision_times.append(time.perf_counter() - t0)
        return choice

    def _choose(self, cands, req, now):
        raise NotImplementedError

    # --- feedback from the network ---------------------------------------
    def on_response(self, view, rtt, proc, now=0.0):
        a = EWMA_ALPHA
        view.timeouts, view.last_update = 0, now
        view.rtt = rtt if view.rtt is None else (1 - a) * view.rtt + a * rtt
        view.proc = proc if view.proc is None else (1 - a) * view.proc + a * proc

    def on_timeout(self, view, now, timeout):
        view.timeouts += 1
        if view.timeouts >= SUSPECT_AFTER:
            view.suspect_until = now + SUSPECT_TIME
            view.rtt = None            # probation: re-measure after the suspect period
            view.timeouts = 0
        else:                           # one timeout is weak evidence (could be packet loss)
            view.rtt = timeout / 4 if view.rtt is None else 0.7 * view.rtt + 0.3 * timeout
        view.last_update = now


class RandomPolicy(Policy):
    name = "Random"

    def _choose(self, cands, req, now):
        return self.rng.choice(cands)


class NearestPolicy(Policy):
    name = "Nearest"

    def _choose(self, cands, req, now):
        return min(cands, key=lambda v: v.prop_rtt)


class LeastLoadedPolicy(Policy):
    name = "Least-loaded"

    def _choose(self, cands, req, now):
        return min(cands, key=lambda v: (v.outstanding + v.util * v.cores) / v.cores)


class LAAFNS(Policy):
    """Latency-Aware Adaptive Fog Node Selection.

    score = w_lat*L + w_load*W + w_comm*C + w_res*R, each term min-max normalised
    over the eligible set (lower is better); the node with the lowest score wins.
      L: estimated latency = RTT_ewma + (wait_for_free_core + 1) * proc_ewma
      W: workload  = outstanding requests per core
      C: communication cost of sending the request to the node
      R: resource pressure = utilisation reported by the node's heartbeat
    """
    name = "LAA-FNS"

    def __init__(self, views, weights=DEFAULT_WEIGHTS, rng_seed=0):
        super().__init__(views, rng_seed)
        self.w = weights

    @staticmethod
    def _norm(vals):
        lo, hi = min(vals), max(vals)
        return [0.0] * len(vals) if hi - lo < 1e-12 else [(v - lo) / (hi - lo) for v in vals]

    def _est_latency(self, v, now):
        if v.rtt is None:
            rtt = v.prop_rtt
        else:                           # measurements age: fade toward the static prior
            w = math.exp(-(now - v.last_update) / STALE_TAU)
            rtt = v.prop_rtt + w * (v.rtt - v.prop_rtt)
        proc = v.proc if v.proc is not None else 0.05
        # a new request waits only if every core is busy: (jobs ahead beyond the free cores)/cores
        wait = max(0.0, v.outstanding - v.cores + 1) / v.cores
        return rtt + (wait + 1.0) * proc

    def _choose(self, cands, req, now):
        if len(cands) == 1:
            return cands[0]
        L = self._norm([self._est_latency(v, now) for v in cands])
        W = self._norm([v.outstanding / v.cores for v in cands])
        C = self._norm([v.comm_cost for v in cands])
        R = self._norm([v.util for v in cands])
        wl, ww, wc, wr = self.w
        # high-priority requests weight latency more heavily
        if req.high_priority:
            wl, ww = wl + 0.2, max(0.0, ww - 0.1)
            wc = max(0.0, wc - 0.1)
        scores = [wl * L[i] + ww * W[i] + wc * C[i] + wr * R[i] for i in range(len(cands))]
        return cands[min(range(len(cands)), key=scores.__getitem__)]


POLICIES = {"Random": RandomPolicy, "Nearest": NearestPolicy,
            "Least-loaded": LeastLoadedPolicy, "LAA-FNS": LAAFNS}
