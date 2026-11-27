# Source in Slurm jobs (bash): activates the cluster's existing threeML + fermitools env and the package.
# Cluster rules: never run this on the login node; only inside srun/sbatch.
module load anaconda3/2025.06
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "${AGENTICLAT_ENV:-/RG/hiastrophy/vikasch/envs/bayes261029}"
export FERMI_DIR=$CONDA_PREFIX/share/fermitools
export CALDB=$FERMI_DIR/data/caldb CALDBCONFIG=$FERMI_DIR/data/caldb/software/tools/caldb.config
export CALDBALIAS=$FERMI_DIR/data/caldb/software/tools/alias_config.fits CALDBROOT=$FERMI_DIR/data/caldb
export EXTFILESSYS=$FERMI_DIR/refdata/fermi
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 GTBURST_NCPUS=1 MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
export AGENTICLAT_ROOT=${AGENTICLAT_ROOT:-/RG/hiastrophy/vikasch/agenticlat}
export PYTHONPATH="$AGENTICLAT_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
alias agenticlat='python -B -u -m agenticlat'
