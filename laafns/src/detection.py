"""Energy-balance theft detection: threshold calibration and scoring."""
import hugepage_fix  # noqa: F401  (must precede numpy)
import numpy as np


def calibrate_threshold(area, train_end, k=3.0):
    """theta = mean + k*std of E_unaccounted on theft-free calibration data."""
    u = area.unaccounted[:train_end]
    return float(u.mean() + k * u.std(ddof=1))


class Detector:
    """Stateless detector used by fog nodes: evaluate one (area, window)."""

    def __init__(self, areas, train_end, k=3.0):
        self.areas = areas
        self.theta = [calibrate_threshold(a, train_end, k) for a in areas]
        self.unacc = [a.unaccounted for a in areas]

    def evaluate(self, area_id, t):
        u = float(self.unacc[area_id][t])
        return u, u > self.theta[area_id]


def precision_recall(pred, label):
    pred = np.asarray(pred, bool)
    label = np.asarray(label, bool)
    tp = int((pred & label).sum())
    fp = int((pred & ~label).sum())
    fn = int((~pred & label).sum())
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    return prec, rec, tp, fp, fn
