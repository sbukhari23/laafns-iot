"""Run every experiment of the proposal and write CSV/JSON results.

    python experiments.py            # full run (~5 min on 8 cores)
    python experiments.py --quick    # 3 seeds, 40 s runs (smoke test), writes results_quick/
"""
import hugepage_fix  # noqa: F401  (must precede numpy)
import argparse, json, os, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from scipy import stats

from data import make_dataset, STEPS_PER_DAY
from detection import Detector, precision_recall
from fognet import FogSim
from scheduler import POLICIES, LAAFNS, DEFAULT_WEIGHTS
from scenarios import SCENARIOS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "results")
QUICK_OUT = os.path.join(HERE, "..", "results_quick")
SEEDS = list(range(10))
DURATION = 120.0
THEFT_MAG = 0.05


def ci95(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 2:
        return float(x.mean()) if len(x) else float("nan"), 0.0
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return float(x.mean()), float(h)


# ---------------------------------------------------------------- one simulation run
def run_once(args):
    scenario, policy, seed, weights, duration, mag = args
    cfg = SCENARIOS[scenario]
    areas, t0 = make_dataset(seed, mag)
    det = Detector(areas, t0)
    pool = [(a, w) for a in range(len(areas)) for w in range(t0, len(areas[0].label))]
    np.random.default_rng(seed).shuffle(pool)
    kw = {"weights": weights} if policy == "LAA-FNS" and weights else {}
    sim = FogSim(cfg["fleet"](seed), POLICIES[policy], kw, det, seed, cfg["rate"], duration,
                 cfg["p_high"], pool, [e for e in cfg["events"]])
    sim.env.run(until=duration + 5)           # 5 s drain; anything still open is "pending"
    R = sim.requests
    ok = np.array([r.ok for r in R])
    lat = np.array([(r.t_done - r.t_create) * 1000 if r.ok else np.nan for r in R])
    hp = np.array([r.high_priority for r in R])
    ontime = np.array([r.ok and (r.t_done - r.t_create) <= r.deadline for r in R])
    pred = np.array([bool(r.ok and r.flag) for r in R])           # lost/pending -> no alert
    lab = np.array([areas[r.area].label[r.window] for r in R])
    prec, rec, *_ = precision_recall(pred, lab)
    pred_t = pred & ontime
    prec_t, rec_t, *_ = precision_recall(pred_t, lab)
    okl = lat[ok]
    return dict(scenario=scenario, policy=policy, seed=seed, n=len(R),
                mean_ms=float(np.nanmean(lat)), p95_ms=float(np.nanpercentile(okl, 95)),
                p99_ms=float(np.nanpercentile(okl, 99)),
                completion=float(ok.mean()), ontime=float(ontime.mean()),
                lost=float(np.mean([r.lost for r in R])),
                rejected=float(np.mean([r.rejected for r in R])),
                pending=float(np.mean([not (r.ok or r.lost or r.rejected) for r in R])),
                hp_mean_ms=float(np.nanmean(lat[hp])) if hp.any() else np.nan,
                hp_p95_ms=float(np.nanpercentile(lat[hp & ok], 95)) if (hp & ok).any() else np.nan,
                hp_ontime=float(ontime[hp].mean()) if hp.any() else np.nan,
                precision=prec, recall=rec, precision_timely=prec_t, recall_timely=rec_t,
                overhead_ms=float(np.mean(sim.policy.decision_times) * 1000),
                node_share=json.dumps(np.bincount([r.node for r in R if r.node is not None], minlength=10).tolist()))


def pmap(fn, jobs, workers=None):
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, jobs, chunksize=2))


# ---------------------------------------------------------------- detection sweep (no network)
def detection_job(args):
    kind, mag, seed, k = args
    areas, t0 = make_dataset(seed, mag, theft_kind=kind)
    det = Detector(areas, t0, k=k)
    pred = np.concatenate([a.unaccounted[t0:] > det.theta[a.area_id] for a in areas])
    lab = np.concatenate([a.label[t0:] for a in areas])
    p, r, tp, fp, fn = precision_recall(pred, lab)
    fpr = fp / max(1, int((~lab).sum()))
    return dict(kind=kind, magnitude=mag, seed=seed, k=k, precision=p, recall=r, fpr=fpr)


def overhead_bench():
    """Per-decision cost of each policy vs. number of candidate fog nodes."""
    import time as _t
    from scheduler import NodeView
    from fognet import Request
    rows = []
    rng = np.random.default_rng(0)
    for n in (10, 50, 100, 500, 1000):
        views = [NodeView(i, int(rng.integers(1, 8)), 8, frozenset(range(10)), True, float(rng.random() * 5),
                          float(rng.random() * 0.05), rtt=float(rng.random() * 0.05), proc=float(rng.random() * 0.08),
                          outstanding=int(rng.integers(0, 6)), util=float(rng.random()), last_hb=0.0) for i in range(n)]
        req = Request(0, 3, 0, 0.0, False, 0.5)
        for name, P in POLICIES.items():
            pol = P(views)
            for _ in range(300):
                pol.select(req, 1.0)
            rows.append(dict(nodes=n, policy=name, overhead_ms=float(np.mean(pol.decision_times[50:]) * 1000)))
    return rows


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    seeds, dur = (SEEDS[:3], 40.0) if a.quick else (SEEDS, DURATION)
    out = QUICK_OUT if a.quick else OUT
    os.makedirs(out, exist_ok=True)
    t = time.time()

    # 1. main scenarios x policies
    jobs = [(sc, p, s, None, dur, THEFT_MAG) for sc in SCENARIOS for p in POLICIES for s in seeds]
    df = pd.DataFrame(pmap(run_once, jobs))
    df.to_csv(os.path.join(out, "runs.csv"), index=False)
    print(f"scenarios done ({time.time()-t:.0f}s)")

    # 2. latency reduction of LAA-FNS vs each baseline (paired by seed)
    rows = []
    for sc in SCENARIOS:
        d = df[df.scenario == sc]
        laa = d[d.policy == "LAA-FNS"].set_index("seed")
        for base in ("Random", "Nearest", "Least-loaded"):
            b = d[d.policy == base].set_index("seed")
            for metric in ("mean_ms", "p95_ms"):
                red = (b[metric] - laa[metric]) / b[metric] * 100
                m, h = ci95(red)
                rows.append(dict(scenario=sc, baseline=base, metric=metric, reduction_pct=m, ci95=h,
                                 p_value=float(stats.ttest_rel(b[metric], laa[metric]).pvalue)))
    pd.DataFrame(rows).to_csv(os.path.join(out, "reduction.csv"), index=False)

    # 3. detection sweep
    dj = [(k, m, s, 3.0) for k in ("hidden", "underreport") for m in (0.0, 0.01, 0.02, 0.05, 0.10, 0.20) for s in seeds]
    dj += [("hidden", m, s, kk) for kk in (2.0, 4.0) for m in (0.0, 0.02, 0.05) for s in seeds]
    pd.DataFrame(pmap(detection_job, dj)).to_csv(os.path.join(out, "detection.csv"), index=False)
    print(f"detection done ({time.time()-t:.0f}s)")

    # 4. weight sensitivity (separate seeds from the main evaluation -> no tuning on test seeds)
    sens_seeds = [100 + s for s in seeds]
    W = {"default (0.6,.2,.1,.1)": DEFAULT_WEIGHTS, "latency only": (1, 0, 0, 0), "equal": (.25, .25, .25, .25),
         "no latency term": (0, .4, .2, .4), "cost heavy": (.3, .1, .5, .1), "load heavy": (.2, .6, .1, .1)}
    for wl in (0.0, 0.25, 0.5, 0.75, 1.0):
        rest = np.array(DEFAULT_WEIGHTS[1:]) / sum(DEFAULT_WEIGHTS[1:]) * (1 - wl)
        w = (wl, *rest.tolist())
        if w not in W.values():          # e.g. w_lat=1 is already "latency only"
            W[f"w_lat={wl:.2f}"] = w
    sj = [(sc, "LAA-FNS", s, w, dur, THEFT_MAG) for sc in ("High load", "Congested links") for w in W.values() for s in sens_seeds[:len(seeds)]]
    sdf = pd.DataFrame(pmap(run_once, sj))
    sdf["weights"] = [name for _ in ("High load", "Congested links") for name in W for _ in sens_seeds]
    sdf.to_csv(os.path.join(out, "sensitivity.csv"), index=False)
    print(f"sensitivity done ({time.time()-t:.0f}s)")

    # 5. scheduler overhead scaling
    pd.DataFrame(overhead_bench()).to_csv(os.path.join(out, "overhead_scaling.csv"), index=False)
    print(f"all done in {time.time()-t:.0f}s")


if __name__ == "__main__":
    main()
