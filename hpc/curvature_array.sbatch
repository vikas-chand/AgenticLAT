#!/bin/bash
#SBATCH -J lat-curvsim
#SBATCH -p work
#SBATCH -n 1 -c 1 --mem=4G -t 02:00:00
#SBATCH -o logs/%x-%A_%a.out -e logs/%x-%A_%a.err
# Curvature-test calibration: simulations of the time-evolving power-law null for one window (hpc/curvature_sims.py).
# One task = SEEDS_PER_TASK seeds; restartable (finished seeds are skipped).
# Submit (only after the PI's OK):  sbatch --array=0-39%20 --qos=basic hpc/curvature_array.sbatch
# Variants (count_scale.json in the output folder must be made for the same variant):
#   sbatch --export=ALL,CURVSIM_NULL=steady,CURVSIM_OUT=runs/curvsim_GRB260226A_INT_steady ...
#   sbatch --export=ALL,CURVSIM_EDISP=off,CURVSIM_OUT=runs/curvsim_GRB260226A_INT_evolving_noedisp ...
#   round 3: CURVSIM_BKG=all_weighted (default) and CURVSIM_INDEX_SHIFT=0.15; rounds 1-2 used CURVSIM_BKG=pool_p_lt_0.5
export AGENTICLAT_ROOT=${AGENTICLAT_ROOT:-/RG/hiastrophy/vikasch/agenticlat}
source "$AGENTICLAT_ROOT/hpc/env.sh"
cd "$AGENTICLAT_ROOT"
PY="$CONDA_PREFIX/bin/python"     # the environment's interpreter (plain `python` resolved to the module's 3.13)
echo "python: $PY $($PY -V 2>&1)"
B=${CURVSIM_BUNDLE:-runs/curvsim_bundle_GRB260226A_INT}
N=${SEEDS_PER_TASK:-5}
OUT=${CURVSIM_OUT:-runs/curvsim_GRB260226A_INT}
NULL=${CURVSIM_NULL:-evolving}
EDISP=${CURVSIM_EDISP:-on}
BKG=${CURVSIM_BKG:-all_weighted}
SHIFT=${CURVSIM_INDEX_SHIFT:-0}
echo "null=$NULL edisp=$EDISP bkg=$BKG index_shift=$SHIFT out=$OUT"
S0=$((SLURM_ARRAY_TASK_ID * N)); S1=$((S0 + N - 1))
"$PY" -B -u hpc/curvature_sims.py simulate --run "$B" --request "$B/request.json" --window INT \
    --seeds ${S0}-${S1} --out "$OUT" --null "$NULL" --edisp "$EDISP" --bkg "$BKG" --index-shift "$SHIFT"
