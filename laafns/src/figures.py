"""Create all report/presentation figures from results/*.csv."""
import hugepage_fix  # noqa: F401
import os, json
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from scipy import stats
from data import make_dataset
from detection import Detector

HERE = os.path.dirname(os.path.abspath(__file__))
R, F = os.path.join(HERE, "..", "results"), os.path.join(HERE, "..", "figures")
os.makedirs(F, exist_ok=True)
POL = ["Random", "Nearest", "Least-loaded", "LAA-FNS"]
COL = {"Random": "#9aa5b1", "Nearest": "#d4a373", "Least-loaded": "#5b8def", "LAA-FNS": "#e4572e"}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.alpha": .25, "figure.dpi": 150, "savefig.bbox": "tight", "axes.axisbelow": True})


def ci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    return stats.t.ppf(.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else 0


runs = pd.read_csv(f"{R}/runs.csv")
scen = list(dict.fromkeys(runs.scenario))

# 1. mean and p95 latency
fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), sharey=False)
for ax, metric, title in zip(axs, ["mean_ms", "p95_ms"], ["Mean end-to-end latency (ms)", "95th-percentile latency (ms)"]):
    w = 0.2
    for i, p in enumerate(POL):
        g = runs[runs.policy == p].groupby("scenario")[metric]
        m = g.mean().reindex(scen); e = g.apply(ci).reindex(scen)
        ax.bar(np.arange(len(scen)) + (i - 1.5) * w, m, w, yerr=e, color=COL[p], label=p, capsize=2, error_kw={"lw": .8})
    ax.set_xticks(range(len(scen))); ax.set_xticklabels([s.replace(" ", "\n", 1) for s in scen], fontsize=8)
    ax.set_title(title, fontsize=10, loc="left")
axs[0].legend(ncol=2, fontsize=8, frameon=False)
fig.suptitle("Latency by scenario (mean ± 95% CI over 10 runs)", x=0.01, ha="left", fontsize=11)
fig.savefig(f"{F}/latency.png"); plt.close(fig)

# 2. reduction vs baselines
red = pd.read_csv(f"{R}/reduction.csv"); red = red[red.metric == "p95_ms"]
fig, ax = plt.subplots(figsize=(8.5, 3.6))
w = 0.26
for i, b in enumerate(["Random", "Nearest", "Least-loaded"]):
    d = red[red.baseline == b].set_index("scenario").reindex(scen)
    ax.bar(np.arange(len(scen)) + (i - 1) * w, d.reduction_pct, w, yerr=d.ci95, color=COL[b], label=f"vs {b}", capsize=2, error_kw={"lw": .8})
ax.axhline(0, color="k", lw=.8)
ax.set_xticks(range(len(scen))); ax.set_xticklabels([s.replace(" ", "\n", 1) for s in scen], fontsize=8)
ax.set_ylabel("p95 latency reduction (%)"); ax.legend(frameon=False, fontsize=8)
ax.set_title("LAA-FNS p95 latency reduction (paired, 95% CI)", loc="left", fontsize=10)
fig.savefig(f"{F}/reduction.png"); plt.close(fig)

# 3. completion and on-time
fig, ax = plt.subplots(figsize=(8.5, 3.4))
for i, p in enumerate(POL):
    g = runs[runs.policy == p].groupby("scenario")["ontime"]
    ax.bar(np.arange(len(scen)) + (i - 1.5) * .2, g.mean().reindex(scen) * 100, .2, yerr=g.apply(ci).reindex(scen) * 100, color=COL[p], label=p, capsize=2, error_kw={"lw": .8})
ax.set_ylim(55, 101); ax.set_ylabel("requests answered within deadline (%)")
ax.set_xticks(range(len(scen))); ax.set_xticklabels([s.replace(" ", "\n", 1) for s in scen], fontsize=8)
ax.legend(ncol=4, fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.17))
ax.set_title("Timely completion rate (lost and pending requests count as failures)", loc="left", fontsize=10)
fig.savefig(f"{F}/completion.png"); plt.close(fig)

# 4. detection
det = pd.read_csv(f"{R}/detection.csv"); d3 = det[det.k == 3]
fig, axs = plt.subplots(1, 2, figsize=(10, 3.5))
for kind, mk, ls in (("hidden", "o", "-"), ("underreport", "s", "--")):
    g = d3[(d3.kind == kind) & (d3.magnitude > 0)]
    for ax, met in zip(axs, ["recall", "precision"]):
        m = g.groupby("magnitude")[met].mean(); e = g.groupby("magnitude")[met].apply(ci)
        ax.errorbar(m.index * 100, m.values, e.values, marker=mk, ls=ls, color="#e4572e" if kind == "hidden" else "#5b8def", label={"hidden": "hidden load", "underreport": "meter under-reporting"}[kind], capsize=3)
for ax, t in zip(axs, ["Recall", "Precision"]):
    ax.set_xscale("log"); ax.set_xticks([1, 2, 5, 10, 20]); ax.set_xticklabels(["1", "2", "5", "10", "20"])
    ax.set_xlabel("stolen energy (% of area energy)"); ax.set_title(t, loc="left", fontsize=10); ax.set_ylim(0, 1.05)
axs[0].legend(frameon=False, fontsize=8)
fig.suptitle("Energy-balance detection, theta = mean + 3 sd (mean ± 95% CI, 10 runs)", x=0.01, ha="left", fontsize=11)
fig.savefig(f"{F}/detection.png"); plt.close(fig)

# 5. weight sensitivity
sens = pd.read_csv(f"{R}/sensitivity.csv")
names = ["default (0.6,.2,.1,.1)", "latency only", "equal", "no latency term", "cost heavy", "load heavy"]
fig, axs = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
for ax, sc in zip(axs, ["High load", "Congested links"]):
    d = sens[sens.scenario == sc]
    m = d.groupby("weights").p95_ms.mean().reindex(names); e = d.groupby("weights").p95_ms.apply(ci).reindex(names)
    ax.barh(range(len(names)), m, xerr=e, color=["#e4572e"] + ["#9aa5b1"] * 5, capsize=2, error_kw={"lw": .8})
    ax.set_yticks(range(len(names))); ax.set_yticklabels([n.replace(" (0.6,.2,.1,.1)", "") for n in names]); ax.invert_yaxis()
    ax.set_title(f"{sc}: p95 latency (ms)", loc="left", fontsize=10)
fig.savefig(f"{F}/sensitivity.png"); plt.close(fig)

# 6. overhead scaling
ov = pd.read_csv(f"{R}/overhead_scaling.csv")
fig, ax = plt.subplots(figsize=(5.6, 3.4))
for p in POL:
    d = ov[ov.policy == p]; ax.plot(d.nodes, d.overhead_ms, marker="o", color=COL[p], label=p)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("candidate fog nodes"); ax.set_ylabel("ms per decision")
ax.legend(frameon=False, fontsize=8); ax.set_title("Scheduler overhead per decision", loc="left", fontsize=10)
fig.savefig(f"{F}/overhead.png"); plt.close(fig)

# 7. node selection share (high load, mean over runs)
d = runs[(runs.scenario == "High load")]
fig, ax = plt.subplots(figsize=(7.5, 3.3))
for i, p in enumerate(POL):
    sh = np.mean([np.array(json.loads(s)) / max(1, sum(json.loads(s))) for s in d[d.policy == p].node_share], axis=0)
    ax.bar(np.arange(10) + (i - 1.5) * .2, sh * 100, .2, color=COL[p], label=p)
ax.set_xlabel("fog node (index within fleet; shuffled per run)"); ax.set_ylabel("share of requests (%)"); ax.legend(ncol=4, frameon=False, fontsize=8)
ax.set_title("Where requests go (High load) - node indices follow a per-seed shuffle", loc="left", fontsize=10)
fig.savefig(f"{F}/node_share.png"); plt.close(fig)

# 8. energy balance illustration
areas, t0 = make_dataset(3, 0.05, theft_kind="hidden"); detr = Detector(areas, t0)
a = next(x for x in areas if x.theft is not None)
s = a.theft.start - 96; e = s + 7 * 48
t = np.arange(s, e) / 48.0 - t0 / 48.0
fig, axs = plt.subplots(2, 1, figsize=(9, 4.6), sharex=True, gridspec_kw={"height_ratios": [1, 1]})
axs[0].plot(t, a.transformer[s:e], color="#e4572e", lw=1, label="transformer meter")
axs[0].plot(t, a.meter.sum(0)[s:e] + a.loss_est[s:e], color="#5b8def", lw=1, label="sum of household meters + est. loss")
axs[0].set_ylabel("kWh / 30 min"); axs[0].legend(frameon=False, fontsize=8, ncol=2, loc="upper left")
axs[0].set_ylim(5, 58)
u = a.unaccounted[s:e]
axs[1].plot(t, u, color="#333", lw=.8); axs[1].axhline(detr.theta[a.area_id], color="#e4572e", ls="--", lw=1, label="threshold theta")
axs[1].fill_between(t, u.min(), u.max(), where=a.label[s:e], color="#e4572e", alpha=.12, label="theft active")
axs[1].set_ylabel("E_unaccounted (kWh)"); axs[1].set_xlabel("day of test period"); axs[1].legend(frameon=False, fontsize=8, ncol=2, loc="upper left")
axs[1].set_ylim(u.min(), u.max() * 1.25)
fig.suptitle("Energy-balance check on one distribution area (5% hidden load)", x=0.01, ha="left", fontsize=11)
fig.savefig(f"{F}/energy_balance.png"); plt.close(fig)

# 9. architecture
fig, ax = plt.subplots(figsize=(10, 3.9)); ax.axis("off"); ax.set_xlim(0, 104); ax.set_ylim(-4, 36)
def box(x, y, w, h, t, c, fs=8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2", fc=c, ec="#333", lw=.8))
    ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=fs)
def arr(x1, y1, x2, y2, **k): ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="->", lw=1, **k))
box(0.5, 12, 19, 12, "10 distribution areas\n~100 household meters\n+ transformer meter\n(load profiles,\ntheft injection)", "#dfe9ff", 7.5)
box(26, 12, 16, 12, "Gateway\ndetection request\n(window of readings)", "#fff1d6", 7.5)
box(49, 12, 19, 12, "LAA-FNS scheduler\n1 eligibility filter\n2 normalised score\n3 dispatch + feedback", "#ffd9cf", 7.5)
for i in range(4):
    box(76, 29 - i * 8.2, 14, 5.5, f"Fog node {i+1}", "#e3f4e1")
ax.text(83, 0.5, "... 10 nodes in total\n(CPU, queue, link delay, loss, load)", ha="center", va="top", fontsize=7.5)
box(94, 12, 9.5, 12, "E_unacc\n> theta:\nsuspected\nimbalance", "#f0e6ff", 7)
arr(20, 18, 25.5, 18); arr(42.5, 18, 48.5, 18)
for i in range(4): arr(68.5, 18, 75.5, 31.7 - i * 8.2)
arr(90.5, 18, 93.5, 18)
ax.annotate("", (58.5, 11.3), (58.5, 5.5), arrowprops=dict(arrowstyle="->", lw=1, ls="--", color="#777"))
ax.text(58.5, 5, "feedback from nodes: RTT, queue\nlength, utilisation heartbeat", fontsize=7.5, color="#555", ha="center", va="top")
fig.savefig(f"{F}/architecture.png"); plt.close(fig)
print("figures written:", sorted(os.listdir(F)))
