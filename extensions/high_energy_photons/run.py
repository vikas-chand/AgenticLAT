"""high_energy_photons: the photons above --emin MeV with P(GRB) > --pmin, from report/photons.ecsv of a finished run
(times in seconds from the window T0 of the run). An example extension; unreviewed."""
import argparse


def main(run, out, args):
    from astropy.table import Table
    ap = argparse.ArgumentParser(prog='high_energy_photons')
    ap.add_argument('--emin', type=float, default=1000.0)
    ap.add_argument('--pmin', type=float, default=0.9)
    a = ap.parse_args(args)
    t = Table.read(run.path('report/photons.ecsv'))
    sel = t[(t['energy_MeV'] > a.emin) & (t['P_GRB'] > a.pmin)]
    sel.write(out / 'photons_selected.ecsv', overwrite=False)
    return dict(emin_MeV=a.emin, pmin=a.pmin, n_photons=int(len(sel)),
                max_energy_MeV=float(sel['energy_MeV'].max()) if len(sel) else None,
                first_time_s=float(sel['t'].min()) if len(sel) else None)
