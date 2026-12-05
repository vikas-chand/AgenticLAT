"""CHANGE_ME: what it computes, from which products of a finished run, and with which assumptions."""


def main(run, out, args):
    """run: agenticlat.extensions.Run (read inputs with run.path / run.json); out: the only folder to write into;
    args: list of strings after `--`. Return a JSON-serialisable dict of results (saved as result.json)."""
    rows = run.path('report/photons.ecsv')          # recorded as an input with its hash
    return dict(note='template: replace with the computation', input=str(rows.name))
