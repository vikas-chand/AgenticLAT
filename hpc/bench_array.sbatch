#!/bin/bash
#SBATCH -J lat-bench
#SBATCH -p work
#SBATCH -n 1 -c 4 --mem=8G -t 02:00:00
#SBATCH -o logs/%x-%A_%a.out -e logs/%x-%A_%a.err
# Step 4: one catalog burst per array task (catalog windows + automatic run); restartable: finished runs are skipped.
# Submit (only after the PI's OK):  sbatch --array=0-$((N-1))%10 --qos=basic hpc/bench_array.sbatch
source "$AGENTICLAT_ROOT/hpc/env.sh"
cd "$AGENTICLAT_ROOT"
BN=$(sed -n "$((SLURM_ARRAY_TASK_ID+1))p" runs/bench/bursts.txt)
[ -n "$BN" ] || exit 0
python -B -u -m agenticlat batch runs/bench/requests/${BN}_catalog.json runs/bench/requests/${BN}_auto.json \
    --out-root runs/bench --jobs ${SLURM_CPUS_PER_TASK:-4}
