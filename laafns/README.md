# LAA-FNS: Latency-Aware Fog Framework for IoT Electricity-Theft Detection

Team The NextStep – CS-335 Internet of Things (BESE-14-A).

Members: Huzaifa Hanif (455664), Muhammad Suleman Faisal (470297), Syed Muneeb Ur Rehman Bukhari (465315), Abdullah Yaseen Khan (478207).

## Layout
- `src/data.py` – CER-style synthetic load profiles, areas, transformer meter, theft injection
  (use `load_cer_profiles` for real CER data converted to a NumPy array).
- `src/detection.py` – energy-balance detector, θ = mean + 3 sd calibration, precision/recall.
- `src/fognet.py` – SimPy network + fog-node model.  `src/scenarios.py` – fleets and 6 scenarios.
- `src/scheduler.py` – LAA-FNS and the Random / Nearest / Least-loaded baselines.
- `src/experiments.py` – all experiments (10 runs, 95% CI) → `results/*.csv`.
- `src/figures.py`, `src/codeshots.py`, `src/build_report.py` – figures, code screenshots, report.
- The slides (`IoT_Project_Presentation_LAA-FNS.pptx` at the repository root) are edited in PowerPoint; no script builds them.
- `emulation/` – Docker Compose emulation (Mosquitto, 5 fog containers with tc-netem + stress-ng, scheduler, InfluxDB, Grafana).
  Run once per policy; it agrees with the simulator for Random and Nearest, not for LAA-FNS or Least-loaded
  (`results/emulation_vs_sim.csv`, dashboard in `figures/grafana_dashboard.png`).
- `tests/` – pytest tests.

## Reproduce (Windows PowerShell)
Run from the repository root (the folder above `laafns/`); the virtual environment is `.venv` there.

    python -m venv .venv                                   # Python 3.12
    .venv\Scripts\python -m pip install -r laafns\requirements.txt
    .venv\Scripts\python -m pytest laafns\tests -q
    .venv\Scripts\python laafns\src\experiments.py --quick   # smoke test, writes laafns\results_quick\
    .venv\Scripts\python laafns\src\experiments.py           # full run, overwrites laafns\results
    .venv\Scripts\python laafns\src\figures.py
    .venv\Scripts\python laafns\src\codeshots.py
    .venv\Scripts\python laafns\src\build_report.py

## Emulation (Linux or WSL with Docker Compose)
Needs a Python environment with `requirements.txt` installed; point `PY` at it:

    cd laafns/emulation
    PY=~/laafns-venv/bin/python ./run_emulation.sh
    docker compose down -v                                 # stop everything

`src/hugepage_fix.py` is imported before numpy: on the dev machine numpy's hugepage madvise corrupted large arrays.
