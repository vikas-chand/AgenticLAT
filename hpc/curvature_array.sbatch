#!/bin/bash
#SBATCH -J lat-curvsim
#SBATCH -p work
#SBATCH -n 1 -c 1 --mem=4G -t 02:00:00
#SBATCH -o logs/%x-%A_%a.out -e logs/%x-%A_%a.err
# Curvature-test calibration: simulations of the time-evolving power-law null for one window (hpc/curvature_sims.py).
# One task = SEEDS_PER_TASK seeds; restartable (finished seeds are skipped).
# Submit (only after the PI's OK):  sbatch --array=0-39%20 --qos=basic hpc/curvature_array.sbatch
export AGENTICLAT_ROOT=${AGENTICLAT_ROOT:-/RG/hiastrophy/vikasch/agenticlat}
source "$AGENTICLAT_ROOT/hpc/env.sh"
cd "$AGENTICLAT_ROOT"
PY="$CONDA_PREFIX/bin/python"     # the environment's interpreter (plain `python` resolved to the module's 3.13)
echo "python: $PY $($PY -V 2>&1)"
B=${CURVSIM_BUNDLE:-runs/curvsim_bundle_GRB260226A_INT}
N=${SEEDS_PER_TASK:-5}
S0=$((SLURM_ARRAY_TASK_ID * N)); S1=$((S0 + N - 1))
"$PY" -B -u hpc/curvature_sims.py simulate --run "$B" --request "$B/request.json" --window INT \
    --seeds ${S0}-${S1} --out runs/curvsim_GRB260226A_INT
