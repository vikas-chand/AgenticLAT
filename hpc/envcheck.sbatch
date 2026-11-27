#!/bin/bash
#SBATCH -J lat-envcheck
#SBATCH -p work
#SBATCH -n 1 -c 1 --mem=2G -t 00:10:00
#SBATCH -o %x-%j.out -e %x-%j.err
# Step 1: does the existing env activate and import the Fermitools?
source "$(dirname "$0")/env.sh" 2>/dev/null || source "$AGENTICLAT_ROOT/hpc/env.sh"
python -c "import pyLikelihood, UnbinnedAnalysis, threeML; from GtBurst.dataHandling import LATData; print('imports OK')"
for t in gtselect gtmktime gtltcube gtexpmap gtsrcprob; do command -v $t >/dev/null && echo "$t ok" || echo "$t MISSING"; done
ls "$CONDA_PREFIX"/conda-meta | grep -E '^fermitools-[0-9]|^threeml-[0-9]'
cd "$AGENTICLAT_ROOT" && python -m unittest discover -s tests 2>&1 | tail -1
