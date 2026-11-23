#!/usr/bin/env bash
# PageRank cache-way matrix: 8 MiB L2 at 8, 16 and 32 ways, 50 iterations, all policies
# (original Ours, Ours-SW, Ours-SWP, oracle, flush-only control), forward and reverse.
# Results go to simulator/results/cacheway/. FORCE=1 reruns existing results.
# (Older results from before Ours-SW/Ours-SWP are in simulator/results/pagerank_50_8mb_*way/.)

set -u

REPO_DIR="$(git rev-parse --show-toplevel)"
cd "$REPO_DIR"

TRACE="workloads/pagerank/pagerank.npz"
ITERS=50
L2_MB=8
WAYS_LIST=(8 16 32)

for ways in "${WAYS_LIST[@]}"; do
    out="simulator/results/cacheway/pagerank_${ITERS}_${L2_MB}mb_${ways}way"
    log="${out}/run.log"
    mkdir -p "$out"

    if [[ -f "$out/summary.csv" && "${FORCE:-0}" != "1" ]]; then
        echo "Skipping existing result: $out"
        continue
    fi

    echo "Running PageRank: ${L2_MB} MiB, ${ways} ways"

    env -u LD_LIBRARY_PATH \
      python3 -u simulator/ctcsim.py \
      --trace "$TRACE" \
      --iters "$ITERS" \
      --jobs 1 \
      --reverse-check \
      --l2-mb "$L2_MB" \
      --l2-ways "$ways" \
      --out "$out" \
      > "$log" 2>&1

    status=$?

    echo "Simulator exit code: $status"
    tail -n 20 "$log"

    if [[ "$status" -ne 0 ]]; then
        echo "Run failed for ${ways} ways."
        exit "$status"
    fi
done

echo "PageRank cache-way matrix completed."
