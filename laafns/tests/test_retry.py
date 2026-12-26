"""No eligible node: retry 100 ms later, up to 3 times, then record the request as rejected."""
import builtins
import csv
import json
import os
import runpy
import sys
from dataclasses import replace
from types import ModuleType, SimpleNamespace

import pytest

import scheduler
from experiments import THEFT_MAG, run_once
from fognet import FogSim, Request
from scenarios import homogeneous_fleet

SERVICE = os.path.join(os.path.dirname(__file__), "..", "emulation", "scheduler_service.py")


# ---------------------------------------------------------------- simulator
def one_request(monkeypatch, eligible_from):
    """Send a single request when no node is eligible before `eligible_from` seconds."""
    attempts = []

    def eligible(view, req, now):
        if view.node_id == 0:
            attempts.append(now)
        return now >= eligible_from

    monkeypatch.setattr(scheduler, "eligible", eligible)
    specs = [replace(s, loss=0.0) for s in homogeneous_fleet()]
    detector = SimpleNamespace(evaluate=lambda area, window: (0.0, False))
    sim = FogSim(specs, scheduler.LAAFNS, {}, detector, seed=0, rate=1, duration=0, window_pool=[(0, 0)])
    r = Request(0, 0, 0, 0.0, False, 0.5)
    sim.env.process(sim._handle(r))
    sim.env.run(until=3)
    return r, attempts


@pytest.mark.parametrize("eligible_from, waited", [(0.05, 0.1), (0.25, 0.3)])
def test_retry_succeeds_and_wait_is_part_of_latency(monkeypatch, eligible_from, waited):
    direct, _ = one_request(monkeypatch, 0.0)
    late, attempts = one_request(monkeypatch, eligible_from)
    assert late.ok and not late.rejected and not late.lost
    assert attempts[-1] == pytest.approx(waited)
    assert late.t_done - late.t_create == pytest.approx(direct.t_done - direct.t_create + waited)


def test_rejected_after_three_retries(monkeypatch):
    r, attempts = one_request(monkeypatch, 99.0)
    assert attempts == pytest.approx([0.0, 0.1, 0.2, 0.3])
    assert r.rejected and not r.lost and not r.ok and r.node is None


@pytest.mark.filterwarnings("ignore:Mean of empty slice")     # nothing completed, so no latency
def test_rejected_requests_are_counted_separately(monkeypatch):
    monkeypatch.setattr(scheduler, "eligible", lambda view, req, now: False)
    row = run_once(("Low load", "LAA-FNS", 0, None, 2.0, THEFT_MAG))
    assert (row["rejected"], row["lost"], row["pending"], row["completion"]) == (1.0, 0.0, 0.0, 0.0)


# ---------------------------------------------------------------- emulation scheduler service
class FakeMqtt:
    """Stands in for the broker and the fog nodes: answers every request at once."""

    def __init__(self, *_):
        self.on_message = None

    def connect(self, *_): pass
    def subscribe(self, *_): pass
    def loop_start(self): pass

    def publish(self, topic, payload):
        d = json.loads(payload)
        reply = dict(rid=d["rid"], node=1, svc=0.0, qwait=0.0, unacc=0.0, flag=False)
        self.on_message(self, None, SimpleNamespace(topic="fog/resp", payload=json.dumps(reply)))


def run_service(monkeypatch, tmp_path, eligible):
    areas = {"0": {"label": {str(w): True for w in range(100)}}, "pool": [[0, w] for w in range(100)]}
    (tmp_path / "areas.json").write_text(json.dumps(areas))
    paths = {"/data/areas.json": tmp_path / "areas.json", "/results/emulation_LAA-FNS.csv": tmp_path / "out.csv"}
    real_open, real_makedirs = builtins.open, os.makedirs
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: real_open(paths.get(f, f), *a, **k))
    monkeypatch.setattr(os, "makedirs", lambda p, *a, **k: None if p == "/results" else real_makedirs(p, *a, **k))
    client = ModuleType("paho.mqtt.client")
    client.Client, client.CallbackAPIVersion = FakeMqtt, SimpleNamespace(VERSION2=2)
    paho, mqtt = ModuleType("paho"), ModuleType("paho.mqtt")
    paho.mqtt, mqtt.client = mqtt, client
    for name, module in (("paho", paho), ("paho.mqtt", mqtt), ("paho.mqtt.client", client)):
        monkeypatch.setitem(sys.modules, name, module)
    for key, value in dict(NODES='[{"id": 1, "prop_rtt": 0.01, "comm_cost": 1}]', DURATION="0.5",
                           RATE="10", POLICY="LAA-FNS").items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("INFLUX_URL", raising=False)
    monkeypatch.setattr(scheduler, "eligible", eligible)
    runpy.run_path(SERVICE)
    with real_open(tmp_path / "out.csv", newline="") as f:
        return list(csv.DictReader(f))


def test_service_retries_then_sends(monkeypatch, tmp_path):
    calls = {}

    def third_time_lucky(view, req, now):
        calls[req.window] = calls.get(req.window, 0) + 1
        return calls[req.window] >= 3

    rows = run_service(monkeypatch, tmp_path, third_time_lucky)
    assert rows and set(calls.values()) == {3}
    assert all(r["ok"] == "1" and r["rejected"] == "0" for r in rows)
    assert all(float(r["latency_ms"]) >= 180 for r in rows)      # two 100 ms waits (timer tolerance)


def test_service_records_rejected_with_true_label(monkeypatch, tmp_path):
    calls = {}

    def never(view, req, now):
        calls[req.window] = calls.get(req.window, 0) + 1
        return False

    rows = run_service(monkeypatch, tmp_path, never)
    assert rows and set(calls.values()) == {4}
    assert all(r["rejected"] == "1" and r["ok"] == "0" and r["label"] == "1" for r in rows)
