"""Compare container emulation with the SimPy model of the same 5-node fleet."""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import hugepage_fix  # noqa: F401
import numpy as np, pandas as pd
from data import make_dataset
from detection import Detector
from fognet import FogSim, NodeSpec
from scheduler import POLICIES

FLEET = [(0.8, 4, 1, 40, 1), (1.0, 16, 3, 20, 2), (1.2, 30, 5, 10, 3), (1.5, 60, 8, 5, 4), (2.0, 100, 10, 0, 5)]
RATE, DUR = float(os.environ.get("RATE", 10)), float(os.environ.get("DURATION", 40))


def sim_fleet():
    return [NodeSpec(cores=1, speed=s, prop_delay=d / 2000.0, bandwidth=100e6, jitter=j / 1000.0, loss=0.005,
                     comm_cost=c, trusted=True, areas=frozenset(range(10)), bg_load=bg / 100.0)
            for s, d, j, bg, c in FLEET]


rows = []
for p in POLICIES:
    f = os.path.join(HERE, "..", "results", f"emulation_{p}.csv")
    em = pd.read_csv(f) if os.path.exists(f) else None
    sims = []
    for seed in range(10):
        areas, t0 = make_dataset(seed, 0.05); det = Detector(areas, t0)
        pool = [(a, w) for a in range(10) for w in range(t0, len(areas[0].label))]
        sim = FogSim(sim_fleet(), POLICIES[p], {}, det, seed, RATE, DUR, 0.0, pool, [])
        sim.env.run(until=DUR + 5)
        lat = [(r.t_done - r.t_create) * 1000 for r in sim.requests if r.ok]
        share = np.bincount([r.node for r in sim.requests if r.node is not None], minlength=5) / max(1, len(sim.requests))
        sims.append((np.mean(lat), np.percentile(lat, 95), share))
    row = dict(policy=p, sim_mean_ms=np.mean([s[0] for s in sims]), sim_p95_ms=np.mean([s[1] for s in sims]),
               sim_share=json.dumps(np.round(np.mean([s[2] for s in sims], axis=0), 3).tolist()))
    if em is not None:
        ok = em[em.ok == 1]
        row.update(emu_mean_ms=ok.latency_ms.mean(), emu_p95_ms=ok.latency_ms.quantile(.95), emu_n=len(em),
                   emu_share=json.dumps(np.round(np.bincount(em.node.dropna().astype(int) - 1, minlength=5) / len(em), 3).tolist()))
    rows.append(row)
df = pd.DataFrame(rows)
df.to_csv(os.path.join(HERE, "..", "results", "emulation_vs_sim.csv"), index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 20)
print(df.round(1))
if "emu_mean_ms" in df:
    from scipy.stats import spearmanr
    print("Spearman rank corr of policy mean latency (emu vs sim):", round(spearmanr(df.emu_mean_ms, df.sim_mean_ms)[0], 3))
