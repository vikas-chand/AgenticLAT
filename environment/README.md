# Environment

`threeML-explicit-osx-64.txt` is the exact conda environment (package URLs with MD5 hashes) used for the analyses
of 26 Nov 2026: Fermitools 2.2.0, threeML 2.5.0, astromodels 2.4.2, Python 3.9. Recreate it with

    conda create --name threeML --file environment/threeML-explicit-osx-64.txt

On other platforms, install fermitools and threeml from conda-forge/fermi; results should be checked against the
example runs (the cluster environment uses Fermitools 2.5.1).
