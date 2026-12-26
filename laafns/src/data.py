"""Smart-meter data layer: CER-style synthetic load profiles, distribution areas,
transformer metering and theft injection.

The Irish CER trial files need a signed data-use agreement and cannot be
downloaded automatically, so `generate_profiles` produces profiles with the same
structure (30-minute kWh readings, daily/weekly cycles, per-household scale).
`load_cer_profiles` accepts real CER data in the same array shape.
"""
import hugepage_fix  # noqa: F401  (must precede numpy)
from dataclasses import dataclass, field
import numpy as np

STEPS_PER_DAY = 48           # 30-minute readings
N_AREAS = 10
HH_PER_AREA = 100


def generate_profiles(n_hh, n_days, rng):
    """Return array [n_hh, n_days*48] of household energy per 30 min (kWh)."""
    T = n_days * STEPS_PER_DAY
    t = np.arange(T)
    hod = (t % STEPS_PER_DAY) / 2.0                       # hour of day
    dow = (t // STEPS_PER_DAY) % 7
    weekend = (dow >= 5).astype(float)

    def bump(h, mu, sd):
        d = np.minimum(abs(h - mu), 24 - abs(h - mu))
        return np.exp(-0.5 * (d / sd) ** 2)

    # shared diurnal shape: morning and evening peaks, overnight base
    base = (0.35 + 0.55 * bump(hod, 7.5, 1.3) * (1 - 0.3 * weekend)
            + 0.45 * bump(hod, 13, 2.5) * (0.5 + 0.5 * weekend)
            + 1.25 * bump(hod, 19, 2.0))
    season = 1 + 0.12 * np.sin(2 * np.pi * t / (STEPS_PER_DAY * 365.0 / 4))
    shared_noise = 1 + 0.03 * rng.standard_normal(T)      # weather / grid-wide effects
    scale = rng.lognormal(mean=-1.55, sigma=0.45, size=(n_hh, 1))   # household size
    phase = rng.integers(-3, 4, size=n_hh)                # lifestyle shift (+-1.5 h)
    # household-specific diurnal shape: circular shift of the shared shape by `phase`
    idx = (np.arange(T)[None, :] - phase[:, None]) % T
    shape = base[idx]                                     # [n_hh, T]
    ev = rng.gamma(shape=2.0, scale=0.5, size=(n_hh, T))  # appliance events: heavy-tailed noise
    spikes = (rng.random((n_hh, T)) < 0.04) * rng.gamma(2.0, 0.6, size=(n_hh, T))
    common = season * shared_noise                        # [T]
    prof = np.empty((n_hh, T))
    np.multiply(shape, ev, out=prof)
    np.multiply(prof, common[None, :], out=prof)
    prof += 0.05 * spikes
    np.multiply(prof, scale, out=prof)
    np.maximum(prof, 0.005, out=prof)
    return prof


def load_cer_profiles(path, n_hh, n_days):
    """Load real CER data pre-converted to a .npy array [households, steps] (kWh/30 min)."""
    arr = np.load(path)
    return arr[:n_hh, : n_days * STEPS_PER_DAY]


@dataclass
class TheftSpec:
    kind: str            # "hidden" (unmetered tap) or "underreport" (tampered meter)
    magnitude: float     # fraction of the area's mean energy that is stolen
    start: int
    end: int
    hh: tuple = ()       # tampered households for under-reporting


@dataclass
class AreaData:
    area_id: int
    true_hh: np.ndarray                   # [n_hh, T] actual consumption
    meter: np.ndarray                     # [n_hh, T] reported consumption
    transformer: np.ndarray               # [T] transformer meter reading
    loss_est: np.ndarray                  # [T] detector's loss estimate
    label: np.ndarray                     # [T] bool, theft active
    theft: TheftSpec = None

    @property
    def unaccounted(self):
        """E_unaccounted = E_transformer - sum(E_meter) - E_loss  (per window)."""
        return self.transformer - self.meter.sum(axis=0) - self.loss_est


LOSS_FRAC = 0.04            # technical losses ~4 % of delivered energy at mean load
LOSS_EST_ERR = 0.05         # detector loss model is off by ~5 % (calibration error)
METER_NOISE = 0.01          # 1 % random error per household meter reading
LOSS_NOISE = 0.004          # random fluctuation of true technical loss (fraction of load)


def build_area(area_id, hh_profiles, rng, theft=None):
    """Build transformer-side and meter-side series for one distribution area."""
    n_hh, T = hh_profiles.shape
    mean_e = hh_profiles.sum(axis=0).mean()
    alpha = LOSS_FRAC / mean_e              # loss = alpha * E^2 (I^2 R behaviour)
    meter = hh_profiles * (1 + METER_NOISE * rng.standard_normal(hh_profiles.shape))
    label = np.zeros(T, dtype=bool)
    hidden = np.zeros(T)
    if theft is not None:
        sl = slice(theft.start, theft.end)
        label[sl] = True
        stolen = theft.magnitude * mean_e
        if theft.kind == "hidden":
            hidden[sl] = stolen * (0.8 + 0.4 * rng.random(theft.end - theft.start))
        else:   # under-reporting: tampered meters report only part of the true energy
            hh = list(theft.hh)
            true_e = hh_profiles[hh][:, sl].sum(axis=0)
            want = stolen * np.ones(theft.end - theft.start)
            frac = np.clip(want / np.maximum(true_e, 1e-9), 0, 0.95)
            meter[np.ix_(hh, np.arange(theft.start, theft.end))] *= (1 - frac)
    total_true = hh_profiles.sum(axis=0) + hidden
    loss_true = alpha * total_true ** 2 * (1 + LOSS_NOISE / LOSS_FRAC * rng.standard_normal(T))
    transformer = total_true + loss_true
    alpha_est = alpha * (1 + LOSS_EST_ERR * rng.standard_normal())
    loss_est = alpha_est * meter.sum(axis=0) ** 2
    return AreaData(area_id, hh_profiles, meter, transformer, loss_est, label, theft)


def make_dataset(seed, theft_magnitude=0.0, theft_kind="mixed", n_days=28, train_days=14,
                 n_areas=N_AREAS, hh_per_area=HH_PER_AREA, theft_coverage=0.4, areas_with_theft=1.0):
    """Create all areas. The first `train_days` are theft-free (threshold calibration)."""
    rng = np.random.default_rng(seed)
    with np.errstate(all="ignore"):
        profiles = generate_profiles(n_areas * hh_per_area, n_days, rng)
    T = n_days * STEPS_PER_DAY
    t0 = train_days * STEPS_PER_DAY
    areas = []
    for a in range(n_areas):
        hp = profiles[a * hh_per_area:(a + 1) * hh_per_area]
        spec = None
        if theft_magnitude > 0 and rng.random() < areas_with_theft:
            kind = theft_kind if theft_kind != "mixed" else rng.choice(["hidden", "underreport"])
            dur = int((T - t0) * theft_coverage)
            start = int(rng.integers(t0, T - dur + 1))
            hh = tuple(rng.choice(hh_per_area, size=max(5, int(round(theft_magnitude * hh_per_area * 3))), replace=False)) if kind == "underreport" else ()
            spec = TheftSpec(kind, theft_magnitude, start, start + dur, hh)
        with np.errstate(all="ignore"):     # numpy sometimes leaks stale FP flags as warnings
            area = build_area(a, hp, rng, spec)
        if not (np.isfinite(area.transformer).all() and np.isfinite(area.unaccounted).all()):
            raise ValueError(f"non-finite data in area {a}")     # real corruption still fails loudly
        areas.append(area)
    return areas, t0
