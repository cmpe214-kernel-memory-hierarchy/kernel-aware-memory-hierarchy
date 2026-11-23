#!/usr/bin/env bash
# Reproduce every result and figure used in the final report, in order.
#
# Run from the repository root on a Linux machine/VM with g++, python3, numpy and matplotlib
# (pycachesim is optional). PageRank needs about 8-9 GB of free RAM; everything else fits in 4 GB.
#
#   nohup bash tools/run_all_experiments.sh > run_all.log 2>&1 &
#   tail -f run_all.log
#
# Steps whose results already exist are reused (the robustness script skips finished
# configurations). Set FORCE=1 to rerun everything:  FORCE=1 bash tools/run_all_experiments.sh
# Set JOBS to the number of parallel simulator processes for the small workloads (default 2).
# PageRank always runs with one job to stay within memory.
set -euo pipefail
cd "$(dirname "$0")/.."

JOBS="${JOBS:-2}"
FORCE_FLAG=""
[ "${FORCE:-0}" = "1" ] && FORCE_FLAG="--force"
PY="env -u LD_LIBRARY_PATH python3"   # ignore a GCC 4.5.1 LD_LIBRARY_PATH from ~/.bashrc
export MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/ctcsim-matplotlib}"

step() { echo; echo "=== [$(date +%H:%M:%S)] $* ==="; }

step "1/8 Unit and reporting tests"
$PY simulator/test_sim.py | tail -1
$PY simulator/test_reporting.py | tail -1

step "2/8 L2 cross-check against pycachesim (skipped if pycachesim is not installed)"
if $PY -c "import cachesim" 2>/dev/null; then
  $PY tools/check_l2_pycachesim.py --trace workloads/spmv/spmv_32768.npz --iters 3 | tail -1
else
  echo "pycachesim not installed: pip install --break-system-packages pycachesim"
fi

step "3/8 Robustness sweeps: SpMV, Jacobi, BFS (all policies, forward and reverse)"
$PY tools/run_robustness.py --workloads spmv jacobi bfs --jobs "$JOBS" $FORCE_FLAG | tail -1

step "4/8 Robustness sweep: PageRank (about 10 minutes per configuration, 6 configurations)"
$PY tools/run_robustness.py --workloads pagerank --jobs 1 $FORCE_FLAG | tail -1

step "5/8 PageRank cache-way matrix: 8 MiB L2 at 8, 16, 32 ways (about 10 minutes each)"
bash tools/run_pagerank_cache_matrix.sh | grep -E "Running|Skipping|exit code|completed"

step "6/8 SpMV input-size sweep (capacity cliff)"
for rows in 16384 24576 40960 65536; do
  out="simulator/results/robustness/spmv_size/rows_${rows}"
  if [ -f "$out/summary.json" ] && [ -z "$FORCE_FLAG" ]; then echo "reuse $out"; continue; fi
  $PY workloads/spmv/gen_spmv_trace.py --rows "$rows" --out "/tmp/spmv_${rows}.npz" > /dev/null
  mkdir -p "$out"
  $PY simulator/ctcsim.py --trace "/tmp/spmv_${rows}.npz" --iters 12 --jobs "$JOBS" --reverse-check \
      --out "$out" > "$out/run.log" 2>&1
  echo "done $out"
done

step "7/8 Periodic re-profiling: BFS at 2, 4, 8 MiB L2; PageRank at 16 MiB L2"
for l2 in 2 4 8; do
  out="simulator/results/policy/bfs_33_adapt8_l2_${l2}mb"
  if [ -f "$out/summary.json" ] && [ -z "$FORCE_FLAG" ]; then echo "reuse $out"; continue; fi
  mkdir -p "$out"
  $PY simulator/ctcsim.py --trace workloads/bfs/bfs_web_google.npz --iters 33 --jobs "$JOBS" \
      --reverse-check --adapt-every 8 --l2-mb "$l2" --out "$out" > "$out/run.log" 2>&1
  echo "done $out"
done
out="simulator/results/policy/pagerank_l2_16mb_adapt10"
if [ -f "$out/summary.json" ] && [ -z "$FORCE_FLAG" ]; then echo "reuse $out"; else
  mkdir -p "$out"
  $PY simulator/ctcsim.py --trace workloads/pagerank/pagerank.npz --iters 50 --l2-mb 16 \
      --adapt-every 10 --jobs 1 --reverse-check --out "$out" > "$out/run.log" 2>&1
  echo "done $out"
fi

step "8/8 Figures"
$PY tools/make_figures.py

step "All done. Results: simulator/results/robustness, simulator/results/policy; figures: simulator/results/figures"
