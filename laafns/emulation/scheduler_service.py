"""Scheduler service: runs one selection policy against the live MQTT fog nodes.

Uses the *same* policy classes as the SimPy simulator (scheduler.py). Each result is
written to a CSV and (if configured) to InfluxDB, where Grafana separates
'suspected imbalance' (alert raised) from 'confirmed theft' (inspection outcome).
"""
import csv, json, os, random, threading, time, urllib.request
from types import SimpleNamespace
import paho.mqtt.client as mqtt
from scheduler import NodeView, POLICIES, RETRY_S, MAX_RETRY

POLICY = os.environ.get("POLICY", "LAA-FNS")
RATE = float(os.environ.get("RATE", "12"))
DURATION = float(os.environ.get("DURATION", "40"))
BROKER = os.environ.get("BROKER", "mosquitto")
NODES = json.loads(os.environ["NODES"])          # [{id, prop_rtt, comm_cost, trusted}]
TIMEOUT = 2.0
INFLUX = os.environ.get("INFLUX_URL")
TOKEN = os.environ.get("INFLUX_TOKEN", "")
DATA = json.load(open("/data/areas.json"))

views = {n["id"]: NodeView(n["id"], 1, 8, frozenset(), n.get("trusted", True), n["comm_cost"], n["prop_rtt"])
         for n in NODES}
policy = POLICIES[POLICY](list(views.values()), rng_seed=1)
pending, rows, lines = {}, [], []
lock = threading.Lock()
now = time.monotonic


def on_message(client, _, msg):
    d = json.loads(msg.payload)
    t = now()
    with lock:
        if msg.topic == "fog/hb":
            v = views[d["node"]]; v.util, v.last_hb = d["util"], t
        else:
            p = pending.pop(d["rid"], None)
            if p is None:
                return
            v, t_sent, t_create, area, win = p
            v.outstanding = max(0, v.outstanding - 1)
            lat = (t - t_create) * 1000
            policy.on_response(v, (t - t_sent) - d["svc"] - d["qwait"], d["svc"], t)
            label = DATA[str(area)]["label"][str(win)]
            rows.append(dict(rid=d["rid"], node=v.node_id, latency_ms=lat, ok=1, flag=int(d["flag"]), label=int(label)))
            ts = time.time_ns()
            lines.append(f"latency,policy={POLICY},node={v.node_id} value={lat:.3f} {ts}")
            if d["flag"]:     # suspected imbalance -> inspected later -> confirmed or false alarm
                lines.append(f"alert,policy={POLICY},status=suspected,area={area} unacc={d['unacc']:.4f} {ts}")
                res = "confirmed" if label else "false_alarm"
                lines.append(f"inspection,policy={POLICY},result={res},area={area} count=1i {ts}")


def label_of(area, win):
    return int(DATA[str(area)]["label"][str(win)])


def dispatch(rid, area, win, t_create, tries=0):
    """Send one request; if no node is eligible, try again later without blocking."""
    req = SimpleNamespace(area=area, window=win, high_priority=False)
    with lock:
        v = policy.select(req, now())
        if v is None:
            if tries < MAX_RETRY:
                threading.Timer(RETRY_S, dispatch, (rid, area, win, t_create, tries + 1)).start()
            else:
                rows.append(dict(rid=rid, node="", latency_ms="", ok=0, flag=0,
                                 label=label_of(area, win), rejected=1))
            return
        v.outstanding += 1
        pending[rid] = (v, now(), t_create, area, win)
    c.publish(f"fog/{v.node_id}/req", json.dumps(dict(rid=rid, area=area, window=win)))


def timeouts():
    while True:
        time.sleep(0.2)
        t = now()
        with lock:
            for rid, (v, ts, tc, a, w) in list(pending.items()):
                if t - ts > TIMEOUT:
                    del pending[rid]
                    v.outstanding = max(0, v.outstanding - 1)
                    policy.on_timeout(v, t, TIMEOUT)
                    rows.append(dict(rid=rid, node=v.node_id, latency_ms="", ok=0, flag=0, label=int(DATA[str(a)]["label"][str(w)])))


def influx_writer():
    while INFLUX:
        time.sleep(2)
        with lock:
            batch, lines[:] = list(lines), []
        if batch:
            try:
                req = urllib.request.Request(f"{INFLUX}/api/v2/write?org=iot&bucket=fog&precision=ns",
                                             data="\n".join(batch).encode(), headers={"Authorization": f"Token {TOKEN}"})
                urllib.request.urlopen(req, timeout=3).read()
            except Exception as e:
                print("influx write failed:", e)


c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.on_message = on_message
for _ in range(60):
    try:
        c.connect(BROKER, 1883); break
    except OSError:
        time.sleep(1)
c.subscribe([("fog/resp", 0), ("fog/hb", 0)])
c.loop_start()
threading.Thread(target=timeouts, daemon=True).start()
threading.Thread(target=influx_writer, daemon=True).start()

time.sleep(3)                                       # let first heartbeats arrive
rng, pool, rid, end = random.Random(3), DATA["pool"], 0, now() + DURATION
nodes_sel = {}
while now() < end:
    time.sleep(rng.expovariate(RATE))
    area, win = pool[rid % len(pool)]
    dispatch(rid, area, win, now())
    rid += 1
time.sleep(MAX_RETRY * RETRY_S + TIMEOUT + 0.5)     # drain
with lock:
    pass
os.makedirs("/results", exist_ok=True)
with open(f"/results/emulation_{POLICY}.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["rid", "node", "latency_ms", "ok", "flag", "label", "rejected"], restval=0)
    w.writeheader(); w.writerows(rows)
    print(f"{POLICY}: {len(rows)} requests, overhead {sum(policy.decision_times)/len(policy.decision_times)*1000:.3f} ms/decision")
if INFLUX:
    time.sleep(2.5)
