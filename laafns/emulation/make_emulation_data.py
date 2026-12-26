"""Export a compact dataset (per-window transformer/meter/loss values) for the containers."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import hugepage_fix  # noqa: F401
import numpy as np
from data import make_dataset
from detection import Detector

areas, t0 = make_dataset(seed=7, theft_magnitude=0.05)
det = Detector(areas, t0)
out = {}
for a in areas:
    T = len(a.label)
    out[str(a.area_id)] = dict(theta=det.theta[a.area_id],
                               w={str(t): [float(a.transformer[t]), float(a.meter.sum(0)[t]), float(a.loss_est[t])] for t in range(t0, T)},
                               label={str(t): bool(a.label[t]) for t in range(t0, T)})
rng = np.random.default_rng(7)
pool = [[a.area_id, t] for a in areas for t in range(t0, len(a.label))]
rng.shuffle(pool)
out["pool"] = pool[:3000]
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"), exist_ok=True)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "areas.json"), "w"))
print("wrote data/areas.json", len(out["pool"]), "pool windows")
