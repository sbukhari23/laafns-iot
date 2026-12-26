#!/bin/bash
# Run all four policies against the live container fleet, then compare with the SimPy model.
set -e
cd "$(dirname "$0")"
PY=${PY:-../../.venv/bin/python}
$PY make_emulation_data.py
mkdir -p ../results
docker compose build
docker compose up -d mosquitto influxdb grafana fog1 fog2 fog3 fog4 fog5
sleep 8
for P in Random Nearest Least-loaded LAA-FNS; do
  POLICY=$P docker compose run --rm scheduler
done
$PY compare_emulation_sim.py
echo "Grafana: http://localhost:3000  (dashboard 'LAA-FNS fog emulation')"
echo "Stop everything with: docker compose down -v"
