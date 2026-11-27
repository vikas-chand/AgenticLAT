"""Build the 1 Dec ARC talk deck (draft) for the Fermi LAT Agent with python-pptx.
Numbers come from talk/README.md (runs of 26-27 Nov); GBM-harness numbers from the 14 Sept HEAT talk, marked %chk.
GRB 260924A is not used anywhere. Run: python talk/build_deck.py
"""
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
PNG = HERE / 'png'
SIZES = json.loads((PNG / 'sizes.json').read_text())
OUT = HERE / 'FermiLATAgent_ARC_talk_draft_v1.pptx'

NAVY, INK, AMBER, TEAL = RGBColor(0x0B, 0x1D, 0x3A), RGBColor(0x1B, 0x2A, 0x41), RGBColor(0xD9, 0x6C, 0x13), RGBColor(0x1F, 0x7A, 0x6F)
MIST, GRAY, WHITE, ICE = RGBColor(0xEE, 0xF2, 0xF7), RGBColor(0x5B, 0x6B, 0x80), RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xC9, 0xD6, 0xEA)
HEAD, BODY = 'Cambria', 'Calibri'

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
L_TITLE_ONLY, L_BLANK = prs.slide_layouts[5], prs.slide_layouts[6]
state = {'n': 0}


def text(slide, x, y, w, h, runs, size=16, color=INK, font=BODY, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         italic=False):
    """runs: str, or list of paragraphs; each paragraph a str or a list of (text, {opts}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(6)
        for chunk in (para if isinstance(para, list) else [(para, {})]):
            t, o = chunk if isinstance(chunk, tuple) else (chunk, {})
            r = p.add_run()
            r.text = t
            f = r.font
            f.name, f.size, f.bold, f.italic = o.get('font', font), Pt(o.get('size', size)), o.get('bold', bold), o.get('italic', italic)
            f.color.rgb = o.get('color', color)
    return tb


def bullets(slide, x, y, w, h, items, size=16, color=INK):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(9)
        head, rest = (it if isinstance(it, tuple) else (None, it))
        r0 = p.add_run()
        r0.text = '▸  '
        r0.font.color.rgb, r0.font.size, r0.font.name = AMBER, Pt(size), BODY
        if head:
            r1 = p.add_run()
            r1.text = head + ' '
            r1.font.bold, r1.font.size, r1.font.name, r1.font.color.rgb = True, Pt(size), BODY, color
        r2 = p.add_run()
        r2.text = rest
        r2.font.size, r2.font.name, r2.font.color.rgb = Pt(size), BODY, color
    return tb


def card(slide, x, y, w, h, fill=MIST):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = 0.08
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    return s


def stat(slide, x, y, w, h, big, label, big_color=AMBER):
    card(slide, x, y, w, h)
    text(slide, x + 0.15, y + 0.08, w - 0.3, h * 0.55, big, size=30, color=big_color, font=HEAD, bold=True,
         anchor=MSO_ANCHOR.BOTTOM)
    text(slide, x + 0.15, y + h * 0.58, w - 0.3, h * 0.42, label, size=14, color=INK)


def image(slide, name, x, y, w, h):
    pw, ph = SIZES[name]
    s = min(w / pw, h / ph)
    iw, ih = pw * s, ph * s
    return slide.shapes.add_picture(str(PNG / f'{name}.png'), Inches(x + (w - iw) / 2), Inches(y + (h - ih) / 2),
                                    Inches(iw), Inches(ih))


def footer(slide, dark=False):
    state['n'] += 1
    c = ICE if dark else GRAY
    text(slide, 0.6, 7.0, 7, 0.35, 'Fermi LAT Agent  ·  ARC  ·  1 December 2026', size=10, color=c)
    text(slide, 11.9, 7.0, 0.85, 0.35, str(state['n']), size=10, color=c, align=PP_ALIGN.RIGHT)


def optional(slide):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(11.35), Inches(0.42), Inches(1.4), Inches(0.38))
    s.fill.solid()
    s.fill.fore_color.rgb = AMBER
    s.line.fill.background()
    tf = s.text_frame
    tf.text = 'OPTIONAL'
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.runs[0].font.size, p.runs[0].font.bold, p.runs[0].font.name = Pt(12), True, BODY
    p.runs[0].font.color.rgb = WHITE


def content(title, notes, opt=False):
    s = prs.slides.add_slide(L_TITLE_ONLY)
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Inches(0.6), Inches(0.32), Inches(10.6 if opt else 12.1), Inches(0.95)
    t.text = title
    p = t.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    f = p.runs[0].font
    f.name, f.size, f.bold, f.color.rgb = HEAD, Pt(32), True, NAVY
    t.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    if opt:
        optional(s)
    s.notes_slide.notes_text_frame.text = ('[OPTIONAL — drop if the slot is short] ' if opt else '') + notes
    footer(s)
    return s


def dark(notes):
    s = prs.slides.add_slide(L_BLANK)
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = NAVY
    s.notes_slide.notes_text_frame.text = notes
    return s


# 1 ─ title
s = dark('Title. The Fermi LAT Agent is a harness that an AI coding agent drives to run the full LAT analysis of one '
         'transient from its trigger time, position and data.')
text(s, 0.9, 1.7, 11.5, 1.2, 'Fermi LAT Agent', size=54, color=WHITE, font=HEAD, bold=True)
text(s, 0.9, 2.9, 11.5, 1.0, 'AI-run, event-by-event analysis of gamma-ray transients with Fermi-LAT', size=26, color=ICE, font=HEAD)
text(s, 0.9, 4.3, 10, 0.5, 'Vikas Chand', size=22, color=WHITE, bold=True)
text(s, 0.9, 4.8, 10, 0.45, 'Louisiana State University', size=18, color=ICE)
text(s, 0.9, 5.25, 10, 0.45, 'ARC  ·  1 December 2026', size=18, color=ICE)
footer(s, dark=True)

# 2 ─ problem
s = content('A flood of transients, and analyses that hide their choices',
            'More transients than people: EP and SVOM now, Rubin and ULTRASAT next. One burst by hand takes days. In 71 LAT '
            'GRB papers that analyse LAT data, 49 do not state the detection threshold and 38 do not state the background treatment.')
bullets(s, 0.6, 1.55, 6.2, 4.6, [
    ('More alerts than analysts.', 'Einstein Probe and SVOM trigger now; Rubin and ULTRASAT are next.'),
    ('One burst, days of expert work.', 'Data, sky model, time bins, likelihood, limits, decay — each step a choice.'),
    ('Choices left unstated.', 'We extracted the analysis recipes of 71 LAT GRB papers, each value with a verbatim quote.'),
], size=18)
stat(s, 7.3, 1.6, 2.6, 2.0, '49 / 71', 'papers do not state the detection threshold')
stat(s, 10.15, 1.6, 2.6, 2.0, '38 / 71', 'do not state how they treated the background')
card(s, 7.3, 3.9, 5.45, 2.35)
text(s, 7.5, 4.0, 5.1, 2.2, [[('So: ', {'bold': True, 'color': AMBER}),
                              ('an agent that runs the whole LAT analysis of one event, takes its defaults from the '
                               'published conventions, and records every setting it used.', {})]], size=18)

# 3 ─ idea
s = content('The method lives in files, not in the model',
            'One request, one command, an autonomous chain of steps. Skill + tools + one command: any coding agent can drive it '
            '(Claude Code, Codex). Checks and refusals stop a bad run; every product has a SHA-256.')
image(s, 'fig1', 0.6, 1.45, 12.15, 2.6)
for i, (h, b) in enumerate([('Skill', 'one Markdown procedure; a VERIFY check after every phase'),
                            ('Tools', 'Fermitools, gtburst, pyLikelihood — ported from audited analyses'),
                            ('One command', 'agenticlat run --request burst.json → report + summary.json')]):
    x = 0.6 + i * 4.1
    card(s, x, 4.35, 3.95, 1.9)
    text(s, x + 0.2, 4.45, 3.6, 0.5, h, size=20, color=NAVY, font=HEAD, bold=True)
    text(s, x + 0.2, 5.0, 3.6, 1.2, b, size=15)
text(s, 0.6, 6.4, 12.1, 0.45, 'Driven by any coding agent: Claude Code, Codex, …   ·   checks and refusals, not hand-holding',
     size=14, color=GRAY, italic=True)

# 4 ─ two agents (optional)
s = content('Two agents, one design', 'The GBM single-pulse agent handles the keV–MeV prompt emission; the Fermi LAT Agent handles '
            'the GeV emission. The GBM agent calls the LAT agent through a small JSON request and reads its summary.json.', opt=True)
for x, head, lines in ((0.6, 'GBM single-pulse agent', ['keV–MeV prompt spectra, time bins, model menu', 'sample of 106 single-pulse bursts  %chk']),
                       (7.15, 'Fermi LAT Agent', ['GeV light curves, spectra, photons', 'onset, duration, decay, position'])):
    card(s, x, 1.7, 5.6, 2.6)
    text(s, x + 0.3, 1.85, 5.0, 0.6, head, size=24, color=NAVY, font=HEAD, bold=True)
    bullets(s, x + 0.3, 2.6, 5.0, 1.7, lines, size=18)
arrow = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.3), Inches(2.95), Inches(0.75), Inches(0.75))
arrow.fill.solid()
arrow.fill.fore_color.rgb = AMBER
arrow.line.fill.background()
text(s, 0.6, 4.7, 12.1, 1.2, [[('Plug-in contract: ', {'bold': True, 'color': AMBER}),
                               ('the host agent writes request.json, runs one command as a subprocess and reads summary.json '
                                '— no shared code.', {})]], size=18)

# 5 ─ GBM harness lessons (optional)
s = content('What the GBM agent taught us', 'From the September HEAT talk; update the numbers before presenting (%chk). Eleven steps per '
            'burst, 106 bursts, ten agents in eighteen roles; seventeen failure classes from about 105 incidents — none caught by the '
            'agent that made it. Hence: checks in code, not in prose.', opt=True)
stat(s, 0.6, 1.6, 2.85, 2.0, '11 steps', 'per burst, 106 bursts  %chk', big_color=NAVY)
stat(s, 3.65, 1.6, 2.85, 2.0, '10 agents', 'against 18 specified roles  %chk', big_color=NAVY)
stat(s, 6.7, 1.6, 2.85, 2.0, '17 classes', 'of failure from ~105 incidents  %chk', big_color=NAVY)
stat(s, 9.75, 1.6, 3.0, 2.0, '0', 'caught by the agent that made them  %chk')
card(s, 0.6, 4.0, 12.15, 2.25)
text(s, 0.85, 4.15, 11.7, 2.0, [[('The agent did the analysis competently. It did not catch its own mistakes.', {'bold': True})],
                                'So the LAT agent carries its lessons as executable checks: refusals, assertions, '
                                'identities and checksums — not as sentences in a prompt.'], size=19)

# 6 ─ vs by-hand
s = content('Does it work? Against our analysis done by hand',
            'GRB 260226A, same nine Bayesian-block windows and settings as the analysis done by hand: TS within 0.4% (last window 3%), '
            'flux within 2%, photon index identical.')
image(s, 'fig2', 0.6, 1.4, 7.0, 5.4)
stat(s, 8.0, 1.6, 4.75, 1.45, 'TS within 0.4%', 'all nine windows (last one 3%)')
stat(s, 8.0, 3.25, 4.75, 1.45, 'flux within 2%', 'photon flux 0.1–100 GeV')
stat(s, 8.0, 4.9, 4.75, 1.45, 'index identical', 'same windows, same settings')

# 7 ─ vs Banerjee
s = content('Against a published table: Banerjee et al. (2026)',
            'Banerjee et al. 2026 (arXiv:2607.26129) Table S1, their 14 bins, 0.1–1 GeV: median flux ratio 1.06, every index within '
            '0.4 sigma, TS 11% lower from the background convention.')
image(s, 'fig3', 0.6, 1.4, 7.0, 5.4)
stat(s, 8.0, 1.6, 4.75, 1.45, '1.06', 'median flux ratio, 14 bins (0.1–1 GeV)')
stat(s, 8.0, 3.25, 4.75, 1.45, '≤ 0.4 σ', 'every photon index')
stat(s, 8.0, 4.9, 4.75, 1.45, 'TS −11%', 'background convention, not the source', big_color=NAVY)

# 8 ─ independent analysis + catalog
s = content('Against an independent analysis and the LAT GRB catalog',
            'GRB 261029A vs an independent analysis: median flux ratio 1.002, TS within 0.1%. GRB 180720B in the catalog windows: '
            'flux 0.97–0.99, index within 0.11 sigma, onset 11.746 s vs tl0 11.75 s; TS depends on how the isotropic background is constrained.')
image(s, 'fig7', 0.6, 1.4, 6.0, 4.9)
text(s, 0.6, 6.3, 6.0, 0.45, 'GRB 261029A: flux ratio 1.002, TS within 0.1%', size=14, color=GRAY, align=PP_ALIGN.CENTER)
card(s, 7.0, 1.55, 5.75, 4.75)
text(s, 7.25, 1.65, 5.3, 0.55, 'LAT GRB catalog — GRB 180720B', size=20, color=NAVY, font=HEAD, bold=True)
bullets(s, 7.25, 2.35, 5.3, 3.9, [('Flux', '0.97–0.99 of the catalog'), ('Index', 'within 0.11 σ'),
                                  ('Onset', '11.746 s vs catalog 11.75 s'),
                                  ('TS', 'depends on how the isotropic background is constrained'),
                                  ('Next', 'all catalog bursts, as a job array on the cluster')], size=16)

# 9 ─ automatic light curve
s = content('What it found: GRB 260226A, fully automatic',
            'Automatic run: 687 photons with P > 0.9 from 5 parent windows, 24 bins of at least 10, all detected; every bin prefers a power law.')
image(s, 'fig4', 0.6, 1.4, 7.0, 5.4)
stat(s, 8.0, 1.6, 4.75, 1.45, '687 photons', 'with P > 0.9, from 5 parent windows')
stat(s, 8.0, 3.25, 4.75, 1.45, '24 bins', '≥ 10 such photons each, all detected')
stat(s, 8.0, 4.9, 4.75, 1.45, 'power law', 'preferred in every bin', big_color=NAVY)

# 10 ─ decay
s = content('A steep early decay — and how much it depends on T0',
            'Decay with T0 at the GBM trigger: broken power law, alpha1 = 6.8 +- 0.5, break at 34.8 +- 1.3 s, alpha2 = 1.54 +- 0.06 (Delta AIC = 244). '
            'alpha1 falls from 9.2 to 1.7 over a -11 to +20 s shift of T0 and also depends on the binning; alpha2 stays 1.25–1.8.')
image(s, 'fig5', 0.6, 1.35, 12.15, 4.6)
text(s, 0.6, 6.05, 12.15, 0.8, [[('α₁ = 6.8 ± 0.5,  t_b = 34.8 s,  α₂ = 1.54 ± 0.06', {'bold': True}),
                                 ('   ·   α₁ swings from 9.2 to 1.7 as T0 moves; α₂ is robust (1.25–1.8)', {'color': GRAY})]], size=17)

# 11 ─ photons (optional)
s = content('Photons, onset, duration and position', 'Onset 15.8 s after the GBM trigger (133 MeV); highest-energy photon with P > 0.9: 1.10 GeV '
            'at 433 s; LAT T05 = 23.1 s, T95 at least 619 s; position 0.085 deg from GCN 43850 (r90 = 0.13 deg, statistical).', opt=True)
image(s, 'fig6', 0.6, 1.4, 7.2, 5.4)
stat(s, 8.1, 1.55, 2.25, 1.6, '15.8 s', 'onset after the GBM trigger')
stat(s, 10.5, 1.55, 2.25, 1.6, '1.10 GeV', 'highest-energy photon (433 s)')
stat(s, 8.1, 3.35, 2.25, 1.6, '23 s', 'LAT T05')
stat(s, 10.5, 3.35, 2.25, 1.6, '≥ 619 s', 'LAT T95')
stat(s, 8.1, 5.15, 4.65, 1.4, '0.085°', 'from the GCN position (r90 0.13°, stat.)', big_color=NAVY)

# 12 ─ exposure
s = content('A systematic it found: 30-s spacecraft rows',
            'Windows shorter than one 30-s spacecraft-file row get their exposure wrong by up to 27% with either exposure method; '
            '1-s pointing data fix it to better than 1%.')
image(s, 'fig9', 0.6, 1.4, 7.6, 5.4)
stat(s, 8.6, 1.6, 4.15, 1.6, 'up to 27%', 'exposure error in a 1.3-s window')
stat(s, 8.6, 3.4, 4.15, 1.6, '< 1%', 'with 1-s pointing data', big_color=TEAL)
text(s, 8.6, 5.2, 4.15, 1.4, 'Both exposure methods share it; the cadence of the spacecraft file is the cause.', size=15, color=INK)

# 13 ─ demo (optional)
s = content('Demo: one command, one burst', 'Real recording of bin/agenticlat run on GRB 260226A (nine windows). Replay with '
            'script -p talk/terminal_run_GRB260226A.script (add -d for no delays).', opt=True)
term = card(s, 0.6, 1.6, 12.15, 3.5, fill=NAVY)
text(s, 0.9, 1.65, 11.6, 4.3, [
    [('$ ', {'color': AMBER}), ('bin/agenticlat run --request examples/GRB260226A/request.json --out runs/demo', {'color': WHITE})],
    [('check-data  GRB 260226A  ->  OK', {'color': ICE})],
    [('prepare  GRB 260226A: 720 events after cuts; 9 of 9 windows have exposure', {'color': ICE})],
    [('BB2: ok  TS=1706.6  N=115  index=-2.96', {'color': ICE})],
    [('report: 9/9 windows, 9 detected, failed=none', {'color': ICE})],
    [('evolution: … BPL a1=9.69  a2=1.60  tb=31.1 s; preferred BPL', {'color': ICE})],
    [('localize: RA 41.870 Dec 7.751, 0.063 deg from the request position', {'color': ICE})],
], size=17, font='Courier New')
text(s, 0.6, 5.35, 12.15, 0.5, 'Replay: script -p talk/terminal_run_GRB260226A.script   (excerpt of the real output above)',
     size=14, color=GRAY, italic=True)

# 14 ─ limits and next
s = content('Limits, and what comes next',
            'LAT-only: the MeV-peaked afterglow of GRB 260226A needs GBM plus LLE. Localization radii are statistical only. Next: all LAT '
            'catalog GRBs on the cluster, the search for long soft LAT emission like GRB 260226A, short GRBs vs magnetar giant flares, public release.')
card(s, 0.6, 1.55, 5.9, 3.9)
text(s, 0.85, 1.65, 5.4, 0.6, 'Limits', size=22, color=NAVY, font=HEAD, bold=True)
bullets(s, 0.85, 2.35, 5.4, 4.0, [('LAT only:', 'the MeV afterglow of GRB 260226A needs GBM + LLE'),
                                  ('Positions:', 'statistical radii only'),
                                  ('Early decay:', 'sensitive to T0 and binning')], size=19)
card(s, 6.85, 1.55, 5.9, 3.9)
text(s, 7.1, 1.65, 5.4, 0.6, 'Next', size=22, color=TEAL, font=HEAD, bold=True)
bullets(s, 7.1, 2.35, 5.4, 4.0, [('Every LAT GRB:', 'catalog benchmark as a cluster job array'),
                                 ('Search:', 'long, soft LAT emission like GRB 260226A'),
                                 ('Short GRBs vs magnetar flares:', 'event by event'),
                                 ('Release:', 'open-source repository and paper')], size=19)

# 15 ─ take-home
s = dark('Take-home: Vikas writes this sentence.')
text(s, 0.9, 2.2, 11.5, 0.8, 'Take-home', size=24, color=AMBER, font=HEAD, bold=True)
text(s, 0.9, 3.0, 11.5, 2.0, '[Your take-home sentence]', size=36, color=WHITE, font=HEAD)
text(s, 0.9, 5.6, 11.5, 0.5, 'Fermi LAT Agent — an independent tool; not a NASA, FSSC or Fermi-LAT Collaboration product',
     size=13, color=ICE, italic=True)
footer(s, dark=True)

prs.save(OUT)
print(OUT)
