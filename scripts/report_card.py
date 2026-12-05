#!/usr/bin/env python3
"""One-page report of a finished LATENT run: the key numbers, the figures and the verification stamp.

Reads a run folder (never writes into it) and writes a self-contained HTML file (figures embedded) and, with --pdf,
a PDF printed from it by headless Chrome. Every number comes from the run's summary.json; the stamp is the result of
`verify` (SHA-256 of every product) at the time the report is made, plus a slot for an independent reviewer.

  python scripts/report_card.py runs/v7/GRB260226A_auto --out runs/report_cards/GRB260226A_auto.html --pdf
"""
import argparse
import base64
import datetime as dt
import html
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'src'))
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'


def fmt(v, f='{:.3g}'):
    if v is None:
        return '–'
    if isinstance(v, (int, float)):
        return f.format(v)
    return html.escape(str(v))


def pm(v, e, f='{:.2f}'):
    if v is None:
        return '–'
    return f.format(v) + ('' if e is None else ' ± ' + f.format(e))


def img(p):
    p = Path(p)
    if not p.exists():
        return ''
    return f'<img src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}" alt="{html.escape(p.stem)}">'


def group_warnings(warnings):
    """Per-window warnings with the same message, numbers removed, become one line with the windows named."""
    import re
    groups, order = {}, []
    for w in warnings:
        m = re.match(r'^([A-Z][A-Za-z0-9_]{1,8}): (.*)$', w)
        if not m:
            key, win = w, None
        else:
            key, win = re.sub(r'[-+]?\d+(\.\d+)?(e[-+]?\d+)?', '#', m.group(2)), m.group(1)
        if key not in groups:
            groups[key] = (w if win is None else m.group(2), [])
            order.append(key)
        if win:
            groups[key][1].append(win)
    out = []
    for k in order:
        text, wins = groups[k]
        out.append(text if not wins else (f'{text} ({len(wins)} windows: {", ".join(wins[:6])}'
                                          f'{", ..." if len(wins) > 6 else ""})' if len(wins) > 1 else f'{wins[0]}: {text}'))
    return out


def stamp(run):
    from agenticlat import verify
    from agenticlat.extensions import verify_extensions
    ps = verify.product_states(run)
    if ps is None:
        return dict(ok=False, text='no summary.json')
    states, bad, s = ps
    ok = not bad and bool(s.get('products')) and s.get('run_status') == 'complete'
    ext = verify_extensions(run)
    return dict(ok=ok, bound=states['BOUND'], drifted=states['DRIFTED'], missing=states['MISSING'],
                run_status=s.get('run_status'), extensions=ext,
                made=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))


def issues_html(s):
    """The run's issue report (summary.json issues; the same as report/issues.md): the items that need the PI's
    action first, then the handled ones."""
    items = s.get('issues')
    if items is None:
        return '<h3>Issues</h3><p class="small">No issue list in this summary (a run made before 5 Dec 2026).</p>'
    if not items:
        return '<h3>Issues</h3><p>None: no step failed or refused, no window was set aside.</p>'
    out = []
    for title, sel in (("Needs the PI's action", True), ('Handled (informative)', False)):
        group = [i for i in items if bool(i.get('needs_PI_action')) == sel]
        if not group:
            continue
        li = []
        for i in group:
            where = ', '.join(x for x in (f"window {i['window']}" if i.get('window') else '',
                                          f"{i['product']}" if i.get('product') else '') if x)
            att = '; '.join(f"{a.get('optimizer') or a.get('tool')} "
                            f"({', '.join(str(v) for v in (a.get('return_code'), a.get('exit_code'), a.get('status')) if v is not None)})"
                            for a in i.get('attempts') or [])
            li.append(f"<li><b>{html.escape(i.get('kind', ''))}</b> (step {html.escape(str(i.get('step')))}"
                      f"{', ' + html.escape(where) if where else ''}): {html.escape(str(i.get('error')))}"
                      + (f"<br><span class='small'>attempts: {html.escape(att)}</span>" if att else '')
                      + f"<br><span class='small'>handled: {html.escape(str(i.get('handled')))}</span>"
                      + (f"<br><b>request:</b> {html.escape(str(i['request']))}" if i.get('request') else '')
                      + '</li>')
        out.append(f'<h4>{title} ({len(group)})</h4><ul>{"".join(li)}</ul>')
    return '<h3>Issues</h3>' + ''.join(out)


def card(run):
    run = Path(run).resolve()
    s = json.loads((run / 'summary.json').read_text())
    h = s.get('headline') or {}          # a refused or failed run has no headline, only its issues
    st = stamp(run)
    commit = (run.parent / 'COMMIT.txt').read_text().split()[0] if (run.parent / 'COMMIT.txt').exists() else '–'
    det, ti, tm, dc = h.get('lat_detection') or {}, h.get('time_integrated') or {}, h.get('timing') or {}, h.get('decay') or {}
    soft, loc, sm, mx = h.get('soft_component') or {}, h.get('localization') or {}, h.get('spectral_models') or {}, \
        h.get('max_energy_photon') or {}
    cmp_ = s.get('comparison') or {}
    rows = [
        ('LAT detection', f"{fmt(det.get('status'))} (TS {fmt(det.get('TS'), '{:.1f}')}, "
                          f"{fmt(det.get('n_P_gt_0p9'), '{:d}')} photons with P &gt; 0.9 in {fmt(det.get('window'))})"),
        ('Time-integrated fit', f"flux {fmt(ti.get('photon_flux'), '{:.3e}')} ± {fmt(ti.get('photon_flux_err'), '{:.1e}')} ph cm⁻² s⁻¹ (0.1–100 GeV), "
                                f"index {pm(ti.get('index'), ti.get('index_err'))}" if ti else '–'),
        ('Light curve', f"{h.get('n_windows')} windows, {h.get('n_detected')} detected (TS ≥ threshold)"),
        ('Highest-energy photon', f"{fmt(mx.get('energy_MeV'), '{:.0f}')} MeV at {fmt(mx.get('t'), '{:.1f}')} s "
                                  f"(P = {fmt(mx.get('P_GRB'), '{:.3f}')})" if mx else '–'),
        ('Onset', f"{pm(tm.get('onset_s'), tm.get('onset_err_s'))} s from {fmt(tm.get('T0_source'))}" if tm else '–'),
        ('Duration', (f"T05 {fmt(tm.get('T05'), '{:.1f}')} s, T95 {'≥ ' if tm.get('T95_is_lower_limit') else ''}"
                      f"{fmt(tm.get('T95'), '{:.1f}')} s ({fmt(tm.get('duration_estimate'))})") if tm else '–'),
        ('Decay', (f"{fmt(dc.get('preferred'))} preferred; PL α = {fmt(dc.get('PL_alpha'), '{:.2f}')}"
                   + (f"; BPL α₁ = {fmt((dc.get('BPL') or {}).get('alpha1'), '{:.2f}')}, "
                      f"α₂ = {fmt((dc.get('BPL') or {}).get('alpha2'), '{:.3f}')}, "
                      f"t_b = {fmt((dc.get('BPL') or {}).get('t_break'), '{:.1f}')} s; "
                      f"ΔAIC = {fmt(dc.get('delta_AIC_PL_minus_BPL'), '{:.0f}')}" if dc.get('BPL') else '')
                   + f" ({fmt(dc.get('method'))})") if dc else '–'),
        ('Spectral curvature', (', '.join(f'{k} in {v}' for k, v in (sm.get('preferred_counts') or {}).items() if v)
                                + ' light-curve windows; a curved model preferred in: '
                                + (', '.join(sm.get('windows_preferring_curvature') or []) or 'none')
                                + ' (a preference at ΔAIC > 2, not a detection)') if sm else '–'),
        ('Soft-spectrum screen', (f"{'flagged' if soft.get('flagged') else 'not flagged'} ({fmt(soft.get('status'))}); "
                                  f"trials p = {fmt(soft.get('p_value_trials'))}") if soft else '–'),
        ('Position', (f"RA {fmt(loc.get('best_ra_deg'), '{:.3f}')}°, Dec {fmt(loc.get('best_dec_deg'), '{:.3f}')}°, "
                      f"r90 (stat) {fmt((loc.get('stat_radii_deg') or {}).get('0.9'), '{:.3f}')}°") if loc else '–'),
    ]
    if cmp_.get('n_matched'):
        rows.append(('Comparison', f"{fmt(cmp_.get('reference'))}: median TS ratio "
                                   f"{fmt(cmp_.get('median_TS_ratio'), '{:.3f}')} ({cmp_.get('n_TS')}), flux ratio "
                                   f"{fmt(cmp_.get('median_flux_ratio'), '{:.3f}')} ({cmp_.get('n_flux')} detected in both)"))
    warn = ''.join(f'<li>{html.escape(w)}</li>' for w in group_warnings(s.get('warnings') or [])[:10])
    more = len(group_warnings(s.get('warnings') or [])) - 10
    ext = ''.join(f'<li>{html.escape(n)}: {html.escape(state)} (unreviewed extension)</li>' for n, state, _ in st.get('extensions', []))
    figs = '<div class="figs">' + ''.join(img(run / 'report' / f) for f in ('figA_lightcurve.png', 'figC_decay.png',
                                                                            'figB_photons.png')) + '</div>'
    ok = st.get('ok')
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(str(s.get('event')))} — LATENT report</title>
<style>
body{{font-family:-apple-system,Helvetica,Arial,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;color:#1b1f23;font-size:14px}}
h1{{font-size:22px;margin:0}} .sub{{color:#555;margin:2px 0 14px}}
table{{border-collapse:collapse;width:100%;margin:8px 0}} td{{border-top:1px solid #e3e3e3;padding:5px 8px;vertical-align:top}}
td:first-child{{width:28%;color:#444;font-weight:600}}
.stamp{{border:2px solid {'#1a7f37' if ok else '#cf222e'};border-radius:6px;padding:8px 12px;margin:12px 0;background:{'#eefbf1' if ok else '#fff1f0'}}}
.figs{{display:grid;grid-template-columns:1fr 1fr;gap:6px}} img{{width:100%;border:1px solid #eee}} ul{{margin:4px 0 4px 18px;padding:0}} .small{{color:#666;font-size:12px}}
@media print{{body{{margin:0}} img{{page-break-inside:avoid}}}}
</style></head><body>
<h1>{html.escape(str(s.get('event')))}</h1>
<div class="sub">LATENT run report · T0 = MET {fmt(s.get('T0_MET'), '{:.3f}')} · run {html.escape(run.name)} · engine {html.escape(commit)} · made {html.escape(str(s.get('made_utc')))}</div>
<div class="stamp"><b>{'VERIFIED' if ok else 'NOT VERIFIED'}</b> — verify: {st.get('bound')} products bound, {st.get('drifted')} drifted,
{st.get('missing')} missing; run status {html.escape(str(st.get('run_status')))}; checked {st.get('made')}.<br>
<span class="small">Every number below is read from summary.json, whose products carry SHA-256 hashes. Independent reviewer stamp: not yet reviewed.</span></div>
<table>{''.join(f'<tr><td>{k}</td><td>{v}</td></tr>' for k, v in rows)}</table>
{figs}
{issues_html(s)}
<h3>Warnings</h3><ul>{warn or '<li>none</li>'}{f'<li>… {more} more in summary.json</li>' if more > 0 else ''}</ul>
{f'<h3>Extensions</h3><ul>{ext}</ul>' if ext else ''}
<p class="small">LATENT, a Fermi-LAT AI agent for transient events. Independent tool; not a NASA/FSSC or LAT Collaboration product.
Index convention dN/dE ∝ E^index; times in s from T0.</p>
</body></html>"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('run')
    ap.add_argument('--out', required=True)
    ap.add_argument('--pdf', action='store_true')
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(card(a.run))
    print(f'report: {out}')
    if a.pdf and Path(CHROME).exists():
        pdf = out.with_suffix('.pdf')
        subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
                        f'--print-to-pdf={pdf.resolve()}', out.resolve().as_uri()], capture_output=True, timeout=120)
        print(f'report: {pdf}' if pdf.exists() else 'report: PDF not made (Chrome)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
