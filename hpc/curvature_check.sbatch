#!/bin/bash
#SBATCH -J lat-curvcheck
#SBATCH -p work
#SBATCH -n 1 -c 1 --mem=4G -t 00:45:00
#SBATCH -o logs/%x-%j.out -e logs/%x-%j.err
# Step 2 of notes/CURVATURE_SIMS_plan.md: environment check, the real window refitted with this cluster's Fermitools
# (must reproduce TS_curv ~4.125 from the Mac), and the count scale for the simulations. Submit from $AGENTICLAT_ROOT.
export AGENTICLAT_ROOT=${AGENTICLAT_ROOT:-/RG/hiastrophy/vikasch/agenticlat}
source "$AGENTICLAT_ROOT/hpc/env.sh"
cd "$AGENTICLAT_ROOT"
PY="$CONDA_PREFIX/bin/python"     # the environment's interpreter (plain `python` resolved to the module's 3.13)
echo "python: $PY $($PY -V 2>&1)"
B=runs/curvsim_bundle_GRB260226A_INT
O=runs/curvsim_GRB260226A_INT
"$PY" -B -c "import pyLikelihood, UnbinnedAnalysis, GtBurst; print('env ok')"
which gtobssim gtdiffrsp gtbin gtexposure
echo "FERMI_DIR=$FERMI_DIR"; ls "$FERMI_DIR/refdata/fermi/galdiffuse/gll_iem_v07.fits"
conda list 2>/dev/null | grep -i '^fermitools'
"$PY" -B -u hpc/curvature_sims.py observed --run $B --request $B/request.json --window INT --out $O
"$PY" -B -u hpc/curvature_sims.py calibrate --run $B --request $B/request.json --window INT --out $O
