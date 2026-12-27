#!/usr/bin/env bash
# Reproduce everything: tests -> traces -> experiments -> graphs/tables (~2-3 min)
set -e
python3 test_cache.py
python3 workloads/trace_gen.py traces
python3 run_experiments.py
python3 make_graphs.py
python3 run_extra.py
echo "Done. See results/ and graphs/"
