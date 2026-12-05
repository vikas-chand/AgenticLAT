#!/usr/bin/env bash
# LATENT installer.
#
# Checks for conda, verifies the conda environment with the Fermitools (or creates it, after stating the download
# size and asking), runs the offline unit tests and a self-check of the launcher bin/agenticlat.
# It downloads no LAT data. It is idempotent: an existing environment is verified and never modified.
#
#   bash install.sh               verify; create the environment only if it is missing (asks first)
#   bash install.sh --check       verify only; change nothing
#   bash install.sh --env NAME    use the conda environment NAME (default: $AGENTICLAT_ENV, else threeML)
#   bash install.sh --yes         agree to the creation in advance (non-interactive use, after the user agreed)
#
# Environment recipes (environment/README.md):
#   macOS  conda create --name ENV --file environment/threeML-explicit-osx-64.txt
#          the exact conda package list of the paper's analyses (osx-64; Apple Silicon runs it under Rosetta 2)
#   Linux  conda create --name ENV -c conda-forge -c fermi fermitools
#          the Fermitools installation instructions (github.com/fermi-lat/Fermitools-conda/wiki); check results
#          against the example runs
#
# Exit codes: 0 ready, 1 a check failed, 2 usage error or environment not created.
# The unit tests create temporary fixtures under tests/ and remove them; no bytecode is written.

set -eo pipefail

repo="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$repo"

check=0
yes=0
env_name="${AGENTICLAT_ENV:-threeML}"

usage() {
    cat <<'EOF'
Usage: bash install.sh [--check] [--env NAME] [--yes]

  --check      verify only: conda, the environment, the unit tests and the launcher; change nothing
  --env NAME   conda environment to verify or create (default: $AGENTICLAT_ENV, else threeML)
  --yes        create a missing environment without asking (only after the user agreed to the download)
  -h, --help   show this help

No LAT data are downloaded. See docs/quickstart.md for the input files of the examples.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --check) check=1; shift ;;
        --env)
            if [[ $# -lt 2 || -z "$2" ]]; then echo "install.sh: --env needs a name" >&2; exit 2; fi
            env_name="$2"; shift 2 ;;
        --env=*) env_name="${1#--env=}"; shift ;;
        --yes|-y) yes=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "install.sh: unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

nfail=0
nwarn=0
ok()   { printf '  ok    %s\n' "$*"; }
info() { printf '  info  %s\n' "$*"; }
warn() { printf '  WARN  %s\n' "$*"; nwarn=$((nwarn + 1)); }
fail() { printf '  FAIL  %s\n' "$*"; nfail=$((nfail + 1)); }

version="$(tr -d '[:space:]' < AGENT_VERSION.txt 2>/dev/null || true)"
if [[ $check -eq 1 ]]; then mode="check only, nothing is changed"; else mode="verify, create the environment if missing"; fi
echo "LATENT ${version:-(no AGENT_VERSION.txt)} installer: $mode"
echo "environment: $env_name"

tmp_dir="$(mktemp -d "${TMPDIR:-/tmp}/latent_install.XXXXXX")"
trap 'rm -rf "$tmp_dir"' EXIT

# --- 1. operating system and tools --------------------------------------------------------------------------------
echo "1. System"
platform="$(uname -s)"
arch="$(uname -m)"
case "$platform" in
    Darwin|Linux) ok "$platform $arch" ;;
    *) fail "$platform is not supported: the Fermitools need macOS or Linux"; exit 1 ;;
esac
if command -v zsh >/dev/null 2>&1; then
    ok "zsh found (bin/agenticlat is a zsh script)"
else
    fail "zsh not found: bin/agenticlat is a zsh script; install zsh with your system's package manager"
fi
if command -v git >/dev/null 2>&1; then ok "git found"; else warn "git not found (needed to clone; one unit test skips)"; fi

# --- 2. conda --------------------------------------------------------------------------------------------------
# The launcher looks for conda.sh in $CONDA_SH, then in these folders; install.sh also asks a conda on PATH.
echo "2. Conda"
launcher_conda_sh=""
for c in "$HOME/anaconda3" "$HOME/miniconda3" "$HOME/miniforge3" "/opt/anaconda3"; do
    if [[ -f "$c/etc/profile.d/conda.sh" ]]; then launcher_conda_sh="$c/etc/profile.d/conda.sh"; break; fi
done
conda_sh=""
if [[ -n "${CONDA_SH:-}" && -f "$CONDA_SH" ]]; then
    conda_sh="$CONDA_SH"
elif [[ -n "$launcher_conda_sh" ]]; then
    conda_sh="$launcher_conda_sh"
elif command -v conda >/dev/null 2>&1; then
    base="$(conda info --base 2>/dev/null || true)"
    if [[ -n "$base" && -f "$base/etc/profile.d/conda.sh" ]]; then conda_sh="$base/etc/profile.d/conda.sh"; fi
fi
if [[ -z "$conda_sh" ]]; then
    fail "conda not found. Install Miniforge, Miniconda or Anaconda, or set CONDA_SH to your conda.sh, then rerun."
    echo "Not ready: $nfail check(s) failed."
    exit 1
fi
need_conda_sh_export=0
if [[ -z "${CONDA_SH:-}" && "$conda_sh" != "$launcher_conda_sh" ]]; then need_conda_sh_export=1; fi
ok "conda.sh: $conda_sh"

conda_cmd() { ( set +eu; source "$conda_sh" >/dev/null 2>&1 || exit 97; conda "$@" ); }

# Run a command inside the activated environment with the variables bin/agenticlat sets.
in_env() {
    (
        set +eu
        source "$conda_sh" >/dev/null 2>&1 || exit 97
        conda activate "$env_name" >/dev/null 2>&1 || exit 98
        export FERMI_DIR="$CONDA_PREFIX/share/fermitools"
        export CALDB="$FERMI_DIR/data/caldb" CALDBCONFIG="$FERMI_DIR/data/caldb/software/tools/caldb.config"
        export CALDBALIAS="$FERMI_DIR/data/caldb/software/tools/alias_config.fits" CALDBROOT="$FERMI_DIR/data/caldb"
        export EXTFILESSYS="$FERMI_DIR/refdata/fermi"
        export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
        export GTBURST_NCPUS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
        unset GTBURST_TEMPLATE_PATH
        "$@"
    )
}

env_exists() { ( set +eu; source "$conda_sh" >/dev/null 2>&1 && conda activate "$env_name" >/dev/null 2>&1 ); }

# --- 3. the environment ----------------------------------------------------------------------------------------
echo "3. Environment '$env_name'"
if env_exists; then
    ok "environment found; it is verified, not modified"
else
    if [[ "$platform" == Darwin ]]; then
        create_desc="conda create --name $env_name --file environment/threeML-explicit-osx-64.txt"
        size_desc="264 conda packages from the conda-forge, fermi and xspecmodels channels: about 3.1 GB to download
        (largest: xspec-modelsonly 2.3 GB, fermitools-data 0.5 GB with the diffuse templates) and about 6 GB on
        disk, plus conda's package cache. These are the package sizes of the environment used for the paper."
    else
        create_desc="conda create --name $env_name -c conda-forge -c fermi fermitools"
        size_desc="The latest Fermitools from the fermi and conda-forge channels. The download size on Linux was not
        measured; the fermitools-data package alone is about 0.5 GB. The paper's analyses used Fermitools 2.2.0 on
        macOS: check results against the example runs (environment/README.md)."
    fi
    if [[ $check -eq 1 ]]; then
        fail "environment '$env_name' not found. To create it: bash install.sh${env_name:+ --env $env_name}"
        echo "        It would run: $create_desc"
        echo "        $size_desc"
        echo "Not ready: $nfail check(s) failed."
        exit 1
    fi
    echo "  The environment '$env_name' does not exist. Creating it runs"
    echo "      $create_desc"
    echo "  $size_desc"
    if [[ "$platform" == Darwin && "$arch" == arm64 ]]; then
        echo "  On Apple Silicon the osx-64 packages run under Rosetta 2."
        if ! /usr/bin/arch -x86_64 /usr/bin/true 2>/dev/null; then
            fail "Rosetta 2 is not installed (softwareupdate --install-rosetta); environment not created"
            exit 1
        fi
    fi
    answer=n
    if [[ $yes -eq 1 ]]; then
        answer=y
    elif [[ -t 0 ]]; then
        read -r -p "  Download and create it now? [y/N] " answer || answer=n
    fi
    case "$answer" in
        y|Y|yes|YES) ;;
        *) echo "Environment not created. Rerun with --yes after agreeing to the download, or create it yourself."
           exit 2 ;;
    esac
    if [[ "$platform" == Darwin ]]; then
        CONDA_SUBDIR=osx-64 conda_cmd create --yes --name "$env_name" --file environment/threeML-explicit-osx-64.txt
        # Keep later installs in this environment on osx-64, as in the paper's environment.
        ( set +eu; source "$conda_sh" >/dev/null 2>&1; conda activate "$env_name" && conda config --env --set subdir osx-64 )
    else
        conda_cmd create --yes --name "$env_name" -c conda-forge -c fermi fermitools
    fi
    if env_exists; then ok "environment '$env_name' created"; else fail "creation of '$env_name' failed"; exit 1; fi
fi

# --- 4. packages and Fermitools files ---------------------------------------------------------------------------
echo "4. Packages"
set +e
in_env python -B - <<'PY'
import glob, importlib, json, os, shutil, sys
from importlib import metadata

bad = 0
def ok(m): print(f'  ok    {m}')
def warn(m): print(f'  WARN  {m}')
def fail(m):
    global bad
    bad += 1
    print(f'  FAIL  {m}')

ok(f'Python {sys.version.split()[0]}')
for mod, pkg in (('numpy', 'numpy'), ('scipy', 'scipy'), ('astropy', 'astropy'), ('matplotlib', 'matplotlib')):
    try:
        m = importlib.import_module(mod)
        ok(f'{mod} {getattr(m, "__version__", "")}')
    except Exception as exc:
        fail(f'{mod} does not import ({exc}); conda install -c conda-forge {pkg}')
for mod in ('pyLikelihood', 'UnbinnedAnalysis', 'GtBurst.IRFS'):
    try:
        importlib.import_module(mod)
        ok(f'{mod} imports (Fermitools)')
    except Exception as exc:
        fail(f'{mod} does not import ({exc}): the environment lacks the Fermitools')
prefix = os.environ.get('CONDA_PREFIX', '')
recs = {}
for f in glob.glob(os.path.join(prefix, 'conda-meta', 'fermitools*.json')):
    try:
        d = json.load(open(f))
        recs[d['name']] = d['version']
    except Exception:
        pass
if 'fermitools' in recs:
    v = recs['fermitools']
    note = '' if v == '2.2.0' else '; the paper used 2.2.0: check results against the example runs'
    ok(f'fermitools {v}, fermitools-data {recs.get("fermitools-data", "?")}{note}')
else:
    fail('no fermitools conda package in this environment')
fermi = os.environ.get('FERMI_DIR', '')
for rel, what in (('data/caldb', 'CALDB'), ('refdata/fermi/galdiffuse/gll_iem_v07.fits', 'Galactic diffuse template')):
    p = os.path.join(fermi, rel)
    (ok if os.path.exists(p) else fail)(f'{what} {"found" if os.path.exists(p) else "missing"} under $FERMI_DIR/{rel}')
(ok if shutil.which('gtselect') else fail)('gtselect on PATH' if shutil.which('gtselect') else 'gtselect not on PATH')
for pkg, why in (('jsonschema', 'requests are also checked against schemas/request.schema.json'),
                 ('threeml', 'the paper environment held threeML 2.5.0; the engine does not import it')):
    try:
        ok(f'{pkg} {metadata.version(pkg)} (optional: {why})')
    except metadata.PackageNotFoundError:
        warn(f'{pkg} not installed (optional: {why})')
sys.exit(1 if bad else 0)
PY
rc=$?
set -e
case $rc in
    0) ;;
    97) fail "conda.sh could not be sourced" ;;
    98) fail "conda activate $env_name failed" ;;
    *) fail "required packages or Fermitools files are missing (see above)" ;;
esac

# --- 5. repository files ----------------------------------------------------------------------------------------
echo "5. Repository"
[[ -x bin/agenticlat ]] && ok "bin/agenticlat is executable" || fail "bin/agenticlat missing or not executable"
for link in .claude/skills/fermi-lat-agent/SKILL.md .agents/skills/fermi-lat-agent/SKILL.md; do
    if [[ -f "$link" ]] && cmp -s "$link" skills/fermi-lat-agent/SKILL.md; then
        ok "$link -> skills/fermi-lat-agent/SKILL.md"
    else
        fail "$link does not resolve to skills/fermi-lat-agent/SKILL.md"
    fi
done
[[ -f .agents/skills/fermi-lat-agent/agents/openai.yaml ]] && ok "Codex skill metadata found" \
    || warn ".agents/skills/fermi-lat-agent/agents/openai.yaml missing"

# --- 6. unit tests (no Fermitools needed, no data) ---------------------------------------------------------------
echo "6. Unit tests"
set +e
in_env env PYTHONPATH="$repo/src" python -B -m unittest discover -s tests > "$tmp_dir/tests.log" 2>&1
rc=$?
set -e
summary="$(grep -E '^Ran [0-9]+ tests' "$tmp_dir/tests.log" | tail -1)"
if [[ $rc -eq 0 ]]; then
    ok "${summary:-tests ran}: OK"
else
    fail "unit tests failed (${summary:-no summary}); last lines:"
    tail -15 "$tmp_dir/tests.log" | sed 's/^/        /'
fi

# --- 7. launcher self-check ----------------------------------------------------------------------------------------
echo "7. Launcher"
export AGENTICLAT_ENV="$env_name"
export CONDA_SH="$conda_sh"
for args in "--help" "verify --help"; do
    # shellcheck disable=SC2086
    if bin/agenticlat $args > "$tmp_dir/launcher.log" 2>&1; then
        ok "bin/agenticlat $args"
    else
        fail "bin/agenticlat $args failed:"
        tail -5 "$tmp_dir/launcher.log" | sed 's/^/        /'
    fi
done

# --- 8. input files of the examples (information only; nothing is downloaded) ----------------------------------------
echo "8. Example inputs (not downloaded by this script)"
in_env python -B - <<'PY' || true
import json, os
reqs = ['examples/GRB260226A/request_auto.json', 'examples/GRB130427A/request_auto.json']
cat = 'data/catalogs/gll_psc_v32.xml'
if os.path.isfile(cat):
    print(f'  ok    {cat} ({os.path.getsize(cat) / 1e6:.1f} MB)')
else:
    print(f'  info  {cat} not found: the example requests use the 4FGL-DR4 XML (12.7 MB, FSSC); '
          'see docs/data_attribution.md')
for r in reqs:
    d = json.load(open(r))
    base = os.path.dirname(r)
    paths = []
    for v in d['data'].values():
        paths += v if isinstance(v, list) else [v]
    missing = [p for p in paths if not os.path.isfile(os.path.join(base, p))]
    if missing:
        print(f'  info  {r}: {len(missing)} of {len(paths)} data files not on disk ({", ".join(os.path.basename(p) for p in missing)})')
    else:
        print(f'  ok    {r}: all {len(paths)} data files on disk')
PY

# --- summary ---------------------------------------------------------------------------------------------------
echo
if [[ $nfail -eq 0 ]]; then
    echo "LATENT ${version:-} is ready with environment '$env_name' ($nwarn warning(s))."
    if [[ "$env_name" != threeML ]]; then
        echo "bin/agenticlat uses the environment threeML unless told otherwise; add to your shell profile:"
        echo "    export AGENTICLAT_ENV=$env_name"
    fi
    if [[ $need_conda_sh_export -eq 1 ]]; then
        echo "bin/agenticlat will not find this conda by itself; add to your shell profile:"
        echo "    export CONDA_SH=$conda_sh"
    fi
    echo "Next: open this folder in Claude Code or Codex and ask, e.g., \"Analyze GRB 260226A\"; or see docs/quickstart.md."
    exit 0
fi
echo "Not ready: $nfail check(s) failed, $nwarn warning(s)."
exit 1
