"""SimPy discrete-event model of the IoT -> fog network.

Meter gateways (one per distribution area) create detection requests. A policy
picks a fog node; the request crosses a link with transmission, propagation,
queueing delay, jitter and loss, waits in the node queue, is processed on a CPU
(energy-balance check), and the response travels back.
"""
import hugepage_fix  # noqa: F401  (must precede numpy)
from dataclasses import dataclass, field
import math
import numpy as np
import simpy

from scheduler import NodeView, RETRY_S, MAX_RETRY
from detection import Detector

HEARTBEAT_PERIOD = 1.0
REQUEST_TIMEOUT = 2.0         # s; later than this the request counts as failed
DEADLINE_NORMAL = 0.5         # s deadline for normal requests
DEADLINE_HIGH = 0.25          # s deadline for high-priority requests
PAYLOAD_BYTES = 4_000         # one window of readings for ~100 meters
RESP_BYTES = 200
WORK_REF_MS = 40.0            # processing work in ms on a speed-1.0 CPU


@dataclass
class NodeSpec:
    cores: int
    speed: float              # CPU speed relative to reference
    prop_delay: float         # one-way propagation delay (s)
    bandwidth: float          # bytes/s
    jitter: float             # mean of exponential jitter (s)
    loss: float               # packet loss probability per direction
    comm_cost: float
    trusted: bool
    areas: frozenset = frozenset()
    max_queue: int = 8
    bg_load: float = 0.0      # mean background CPU utilisation by other tenants


@dataclass
class Request:
    rid: int
    area: int
    window: int
    t_create: float
    high_priority: bool
    deadline: float
    t_done: float = None
    ok: bool = False
    node: int = None
    flag: bool = None
    unacc: float = None
    lost: bool = False
    rejected: bool = False          # still no eligible node after all retries


class FogNode:
    def __init__(self, env, nid, spec, rng):
        self.env, self.nid, self.spec, self.rng = env, nid, spec, rng
        self.cpu = simpy.PriorityResource(env, capacity=spec.cores)
        self.up = True
        self.bg = spec.bg_load
        self.link_penalty = 0.0          # extra one-way delay injected by congestion events
        self.link_loss_extra = 0.0
        self.busy_time = 0.0
        env.process(self._background())

    def _background(self):             # slowly varying background load (random walk)
        while True:
            yield self.env.timeout(2.0)
            m = self.spec.bg_load
            self.bg = float(np.clip(self.bg + 0.3 * (m - self.bg) + 0.08 * self.rng.standard_normal(), 0, 0.9))

    @property
    def utilisation(self):
        used = self.cpu.count / self.spec.cores
        return min(1.0, used + (1 - used) * self.bg)

    def one_way(self, nbytes):
        s = self.spec
        d = s.prop_delay + self.link_penalty + nbytes / s.bandwidth
        d += self.rng.exponential(s.jitter)                    # jitter / queuing in the network
        return d

    def lost(self):
        return self.rng.random() < self.spec.loss + self.link_loss_extra


class FogSim:
    def __init__(self, specs, policy_cls, policy_kwargs, detector, seed, rate, duration,
                 p_high=0.0, window_pool=None, events=None):
        self.env = simpy.Environment()
        self.rng = np.random.default_rng(seed)
        self.specs = specs
        self.nodes = [FogNode(self.env, i, s, np.random.default_rng(seed * 100 + i)) for i, s in enumerate(specs)]
        self.views = [NodeView(i, s.cores, s.max_queue, s.areas, s.trusted, s.comm_cost,
                               2 * (s.prop_delay + PAYLOAD_BYTES / s.bandwidth)) for i, s in enumerate(specs)]
        self.policy = policy_cls(self.views, rng_seed=seed, **policy_kwargs)
        self.detector = detector
        self.rate, self.duration, self.p_high = rate, duration, p_high
        self.requests = []
        self.windows = window_pool          # list of (area, window) pairs for detection
        self.ptr = 0
        self.env.process(self._heartbeats())
        self.env.process(self._source())
        for ev in (events or []):
            self.env.process(ev(self))

    # --- heartbeats: nodes report utilisation, scheduler tracks liveness
    def _heartbeats(self):
        while True:
            for n, v in zip(self.nodes, self.views):
                if n.up and not n.lost():
                    v.util = n.utilisation
                    v.last_hb = self.env.now + n.one_way(100)
            yield self.env.timeout(HEARTBEAT_PERIOD)

    def _source(self):
        i = 0
        while self.env.now < self.duration:
            yield self.env.timeout(self.rng.exponential(1.0 / self.rate))
            area, win = self.windows[self.ptr % len(self.windows)]
            self.ptr += 1
            hp = self.rng.random() < self.p_high
            r = Request(i, area, win, self.env.now, hp, DEADLINE_HIGH if hp else DEADLINE_NORMAL)
            i += 1
            self.requests.append(r)
            self.env.process(self._handle(r))

    def _handle(self, r):
        env = self.env
        view = self.policy.select(r, env.now)
        for _ in range(MAX_RETRY):             # nothing eligible: retry; the wait counts as latency
            if view is not None:
                break
            yield env.timeout(RETRY_S)
            view = self.policy.select(r, env.now)
        if view is None:
            r.rejected = True
            return
        node = self.nodes[view.node_id]
        r.node = node.nid
        view.outstanding += 1
        t_sent = env.now
        done = env.event()
        env.process(self._serve(r, node, view, done))
        outcome = yield done | env.timeout(REQUEST_TIMEOUT)
        view.outstanding = max(0, view.outstanding - 1)
        if done in outcome and done.value is not None:
            svc, qwait = done.value
            r.t_done, r.ok = env.now, True
            r.unacc, r.flag = self.detector.evaluate(r.area, r.window)
            # node reports its service time; transport = total - queue wait - service
            self.policy.on_response(view, (env.now - t_sent) - svc - qwait, svc, env.now)
        else:
            r.lost = True
            self.policy.on_timeout(view, env.now, REQUEST_TIMEOUT)

    def _serve(self, r, node, view, done):
        env = self.env
        if not node.up or node.lost():
            return
        yield env.timeout(node.one_way(PAYLOAD_BYTES))        # uplink
        if not node.up:
            return
        t_q = env.now
        prio = 0 if r.high_priority else 1
        with node.cpu.request(priority=prio) as req:
            yield req
            if not node.up:
                return
            qwait = env.now - t_q
            eff = node.spec.speed * (1 - node.bg)
            svc = WORK_REF_MS / 1000.0 / eff * node.rng.lognormal(0, 0.25)
            yield env.timeout(svc)
        if node.lost():
            return
        yield env.timeout(node.one_way(RESP_BYTES))           # downlink
        if not done.triggered:
            done.succeed((svc, qwait))
