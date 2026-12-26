"""Containerised fog node: MQTT in, CPU-bound energy-balance check, MQTT out."""
import json, os, queue, threading, time
import paho.mqtt.client as mqtt

NODE = int(os.environ["NODE_ID"])
SPEED = float(os.environ.get("SPEED", "1.0"))
BROKER = os.environ.get("BROKER", "mosquitto")
WORK_MS = float(os.environ.get("WORK_MS", "40"))
DATA = json.load(open("/data/areas.json"))      # per area: window -> [transformer, sum_meter, loss], theta

q = queue.Queue()
busy = threading.Event()


def spin(seconds):
    """Burn `seconds` of this thread's CPU time (so docker CPU quota and stress-ng contention are felt)."""
    end = time.thread_time() + seconds
    x = 0
    while time.thread_time() < end:
        x += 1


def worker(client):
    while True:
        req, t_arrive = q.get()
        t0 = time.perf_counter()
        qwait = t0 - t_arrive
        busy.set()
        spin(WORK_MS / 1000.0 / SPEED)               # processing cost
        a = DATA[str(req["area"])]
        trans, meters, loss = a["w"][str(req["window"])]
        unacc = trans - meters - loss                # E_unaccounted
        busy.clear()
        svc = time.perf_counter() - t0
        client.publish("fog/resp", json.dumps(dict(rid=req["rid"], node=NODE, svc=svc, qwait=qwait,
                                                   unacc=unacc, flag=unacc > a["theta"])))


def on_message(client, _, msg):
    q.put((json.loads(msg.payload), time.perf_counter()))


def heartbeat(client):
    while True:
        client.publish("fog/hb", json.dumps(dict(node=NODE, util=1.0 if busy.is_set() else 0.0, qlen=q.qsize())))
        time.sleep(1.0)


c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.on_message = on_message
for _ in range(60):
    try:
        c.connect(BROKER, 1883); break
    except OSError:
        time.sleep(1)
c.subscribe(f"fog/{NODE}/req", qos=0)
threading.Thread(target=worker, args=(c,), daemon=True).start()
threading.Thread(target=heartbeat, args=(c,), daemon=True).start()
c.loop_forever()
