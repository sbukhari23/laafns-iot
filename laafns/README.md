# LAA-FNS: Latency-Aware Fog Framework for IoT Electricity-Theft Detection

Team The NextStep – CS-335 Internet of Things (BESE-14-A).

## Layout
- `src/data.py` – CER-style synthetic load profiles, areas, transformer meter, theft injection
  (use `load_cer_profiles` for real CER data converted to a NumPy array).
- `src/detection.py` – energy-balance detector, θ = mean + 3 sd calibration, precision/recall.
- `src/fognet.py` – SimPy network + fog-node model.  `src/scenarios.py` – fleets and 6 scenarios.
- `src/scheduler.py` – LAA-FNS and the Random / Nearest / Least-loaded baselines.
- `src/experiments.py` – all experiments (10 runs, 95% CI) → `results/*.csv`.
- `src/figures.py`, `src/codeshots.py`, `src/build_report.py`, `src/build_pptx.py` – figures, code screenshots, report, slides.
- `emulation/` – Docker Compose emulation (Mosquitto, 5 fog containers with tc-netem + stress-ng, scheduler, InfluxDB, Grafana).
  **Written but not executed** (the dev machine had no Docker Compose plugin). Run `emulation/run_emulation.sh`.

## Reproduce
    python -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python src/experiments.py          # ~4 min on 8 cores; --quick for a smoke test
    .venv/bin/python src/figures.py && .venv/bin/python src/codeshots.py
    .venv/bin/python src/build_report.py && .venv/bin/python src/build_pptx.py

`src/hugepage_fix.py` is imported before numpy: on the dev machine numpy's hugepage madvise corrupted large arrays.
