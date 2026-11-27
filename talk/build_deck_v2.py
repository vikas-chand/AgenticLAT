"""ARC talk v2, following the submitted abstract "Can AI Agents Analyze Gamma-Ray Bursts?".
Base: the 14 Sept HEAT deck (its slides stay editable). AstroSeminar (10 Nov) slides 3 and 17 are inserted as images.
New slides: skill-recall experience, the Fermi LAT Agent section (numbers from talk/README.md), roadmap, take-home.
Framing: agents compute autonomously with checks and refusals; the human approves judgement calls and results.
Sources are read only; output: talk/FermiLATAgent_ARC_talk_draft_v2.pptx
"""
import copy
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
HEAT = Path.home() / 'Desktop/Projects/SingleRest/Two_Breaks/HEAT_Meeting_Sept14_v2.pptx'
PNG, APNG = HERE / 'png', HERE / 'astro_png'
SIZES = json.loads((PNG / 'sizes.json').read_text())
OUT = HERE / 'FermiLATAgent_ARC_talk_draft_v2.pptx'

NAVY, INK, AMBER, TEAL = RGBColor(0x0B, 0x1D, 0x3A), RGBColor(0x1B, 0x2A, 0x41), RGBColor(0xD9, 0x6C, 0x13), RGBColor(0x1F, 0x7A, 0x6F)
MIST, GRAY, WHITE, ICE = RGBColor(0xEE, 0xF2, 0xF7), RGBColor(0x5B, 0x6B, 0x80), RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xC9, 0xD6, 0xEA)
HEAD, BODY = 'Cambria', 'Calibri'

prs = Presentation(str(HEAT))
BLANK = prs.slide_layouts[7]
orig = list(prs.slides)                      # HEAT slides, 1-based index = position + 1


def text(slide, x, y, w, h, paras, size=16, color=INK, font=BODY, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         italic=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    for i, para in enumerate(paras if isinstance(paras, list) else [paras]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment, p.space_after = align, Pt(6)
        for chunk in (para if isinstance(para, list) else [(para, {})]):
            t, o = chunk if isinstance(chunk, tuple) else (chunk, {})
            r = p.add_run()
            r.text = t
            f = r.font
            f.name, f.size, f.bold, f.italic = o.get('font', font), Pt(o.get('size', size)), o.get('bold', bold), o.get('italic', italic)
            f.color.rgb = o.get('color', color)
    return tb


def bullets(slide, x, y, w, h, items, size=17, color=INK):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(9)
        head, rest = (it if isinstance(it, tuple) else (None, it))
        for t, b, c in (('▸  ', False, AMBER), ((head + ' ') if head else '', True, color), (rest, False, color)):
            if t:
                r = p.add_run()
                r.text = t
                r.font.size, r.font.name, r.font.bold, r.font.color.rgb = Pt(size), BODY, b, c


def card(slide, x, y, w, h, fill=MIST):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = 0.08
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    return s


def stat(slide, x, y, w, h, big, label, big_color=AMBER):
    card(slide, x, y, w, h)
    text(slide, x + 0.15, y + 0.08, w - 0.3, h * 0.55, big, size=28, color=big_color, font=HEAD, bold=True, anchor=MSO_ANCHOR.BOTTOM)
    text(slide, x + 0.15, y + h * 0.58, w - 0.3, h * 0.42, label, size=14)


def image(slide, path, pw, ph, x, y, w, h):
    s = min(w / pw, h / ph)
    iw, ih = pw * s, ph * s
    return slide.shapes.add_picture(str(path), Inches(x + (w - iw) / 2), Inches(y + (h - ih) / 2), Inches(iw), Inches(ih))


def fig(slide, name, x, y, w, h):
    return image(slide, PNG / f'{name}.png', *SIZES[name], x, y, w, h)


def tag_optional(slide):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(11.6), Inches(0.12), Inches(1.4), Inches(0.36))
    s.fill.solid()
    s.fill.fore_color.rgb = AMBER
    s.line.fill.background()
    s.text_frame.text = 'OPTIONAL'
    p = s.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.runs[0].font.size, p.runs[0].font.bold, p.runs[0].font.name, p.runs[0].font.color.rgb = Pt(12), True, BODY, WHITE


def set_notes(slide, notes, opt=False, prepend=False):
    tf = slide.notes_slide.notes_text_frame
    head = ('[OPTIONAL — drop if the slot is short] ' if opt else '') + notes
    tf.text = (head + '\n\n' + tf.text) if prepend and tf.text else head


def new(title, notes, opt=False):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()                       # the HEAT blank layout is dark; content slides are white
    s.background.fill.fore_color.rgb = WHITE
    text(s, 0.6, 0.3, 10.8 if opt else 12.1, 0.95, title, size=32, color=NAVY, font=HEAD, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.6, 7.0, 8, 0.35, 'Can AI Agents Analyze Gamma-Ray Bursts?  ·  ARC  ·  1 December 2026', size=10, color=GRAY)
    if opt:
        tag_optional(s)
    set_notes(s, notes, opt)
    return s


def astro(n, notes, opt=False):
    s = prs.slides.add_slide(BLANK)
    from PIL import Image
    p = APNG / f'astro_slide{n}.png'
    pw, ph = Image.open(p).size
    image(s, p, pw, ph, 0, 0, 13.333, 7.5)
    if opt:
        tag_optional(s)
    set_notes(s, f'[Image of AstroSeminar 10 Nov, slide {n}; edit in the source deck.] ' + notes, opt)
    return s


# ── title slide edits (HEAT slide 1) ──────────────────────────────────────────
def replace_para(slide, old_startswith, new_text):
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        for p in sh.text_frame.paragraphs:
            if p.text.strip().startswith(old_startswith) and p.runs:
                p.runs[0].text = new_text
                for r in p.runs[1:]:
                    r.text = ''
                return True
    return False


t1 = orig[0]
replace_para(t1, 'High Energy Astrophysics Team', 'ARC  ·  1 December 2026')
replace_para(t1, 'September 14, 2026', 'Louisiana State University')
replace_para(t1, 'Collaborators:', 'Collaborators: %chk')
set_notes(t1, 'Title as in the submitted abstract. %chk the collaborators line (names were on the HEAT slide).', prepend=True)

# ── new slides ────────────────────────────────────────────────────────────────
A3 = astro(3, 'What Swift gave GRB science: prompt localisation and rapid follow-up across bands (from the AstroSeminar).')
A17 = astro(17, 'Who watches the sky after Swift (from the AstroSeminar).', opt=True)

S_recall = new('Experience so far: what works and what does not',
               'Agents do the computation reliably. Human approval remains essential for judgement calls and results, because agents '
               'struggle to recall a transferred skill at the right time and place. Lessons therefore have to become checks in code.')
for i, (h, b, c) in enumerate([('Computation', 'reliable: data, fits, figures and records, run after run', TEAL),
                               ('Judgement', 'the human approves the calls and the results', NAVY),
                               ('Recall', 'the weak spot: a skill learned once is not recalled at the right time and place', AMBER)]):
    x = 0.6 + i * 4.1
    card(S_recall, x, 1.6, 3.95, 3.0)
    text(S_recall, x + 0.25, 1.75, 3.5, 0.6, h, size=24, color=c, font=HEAD, bold=True)
    text(S_recall, x + 0.25, 2.45, 3.5, 2.1, b, size=17)
card(S_recall, 0.6, 4.95, 12.15, 1.55)
text(S_recall, 0.85, 5.05, 11.7, 1.4, [[('So: ', {'bold': True, 'color': AMBER}),
                                        ('a lesson written in prose is not enough. It has to become an executable check that '
                                         'refuses or flags the run by itself. The Fermi LAT Agent is built that way.', {})]], size=18)

S_checks = new('Newest step: the Fermi LAT Agent',
               'One request, one command; the agent runs the whole LAT analysis of one event autonomously. Checks and refusals stop a bad '
               'run; every product has a checksum; the human approves the results. Examples are defects found while building it.')
fig(S_checks, 'fig1', 0.6, 1.35, 12.15, 2.3)
rows = [('Analysis region pokes out of the file\'s region', 'refuse the request'),
        ('Burst near the Earth\'s limb (zenith 91°)', 'refuse: no good time after the ROI cut'),
        ('One probability model over a long span', 'probabilities from parent windows'),
        ('Curved spectrum with a parameter at its limit', 'never preferred'),
        ('Windows shorter than a 30-s spacecraft row', 'use 1-s pointing; else flag the window')]
card(S_checks, 0.6, 3.85, 12.15, 2.95)
for j, (a, b) in enumerate(rows):
    y = 3.98 + j * 0.55
    text(S_checks, 0.85, y, 6.6, 0.5, a, size=16)
    text(S_checks, 7.5, y, 5.1, 0.5, [[('→ ', {'color': AMBER, 'bold': True}), (b, {'bold': True})]], size=16)

S_hand = new('Does it work? Against our analysis done by hand',
             'GRB 260226A, same nine Bayesian-block windows and settings as the analysis done by hand: TS within 0.4% (last window 3%), '
             'flux within 2%, photon index identical.')
fig(S_hand, 'fig2', 0.6, 1.4, 7.0, 5.4)
stat(S_hand, 8.0, 1.6, 4.75, 1.45, 'TS within 0.4%', 'all nine windows (last one 3%)')
stat(S_hand, 8.0, 3.25, 4.75, 1.45, 'flux within 2%', 'photon flux 0.1–100 GeV')
stat(S_hand, 8.0, 4.9, 4.75, 1.45, 'index identical', 'same windows, same settings')

S_ban = new('Against a published table: Banerjee et al. (2026)',
            'Banerjee et al. 2026 (arXiv:2607.26129) Table S1, 14 bins, 0.1–1 GeV: median flux ratio 1.06, every index within 0.4 sigma, '
            'TS 11% lower from the background convention.', opt=True)
fig(S_ban, 'fig3', 0.6, 1.4, 7.0, 5.4)
stat(S_ban, 8.0, 1.6, 4.75, 1.45, '1.06', 'median flux ratio, 14 bins (0.1–1 GeV)')
stat(S_ban, 8.0, 3.25, 4.75, 1.45, '≤ 0.4 σ', 'every photon index')
stat(S_ban, 8.0, 4.9, 4.75, 1.45, 'TS −11%', 'background convention, not the source', big_color=NAVY)

S_rec = new('Against an independent analysis and the LAT GRB catalog',
            'GRB 261029A vs an independent analysis: median flux ratio 1.002, TS within 0.1%. GRB 180720B in the catalog windows: flux '
            '0.97–0.99, index within 0.11 sigma, onset 11.746 s vs tl0 11.75 s; TS depends on how the isotropic background is constrained.')
fig(S_rec, 'fig7', 0.6, 1.4, 6.0, 4.9)
text(S_rec, 0.6, 6.3, 6.0, 0.45, 'GRB 261029A: flux ratio 1.002, TS within 0.1%', size=14, color=GRAY, align=PP_ALIGN.CENTER)
card(S_rec, 7.0, 1.55, 5.75, 4.75)
text(S_rec, 7.25, 1.65, 5.3, 0.55, 'LAT GRB catalog — GRB 180720B', size=20, color=NAVY, font=HEAD, bold=True)
bullets(S_rec, 7.25, 2.35, 5.3, 3.9, [('Flux', '0.97–0.99 of the catalog'), ('Index', 'within 0.11 σ'),
                                      ('Onset', '11.746 s vs catalog 11.75 s'),
                                      ('TS', 'depends on how the isotropic background is constrained')], size=17)

S_auto = new('What it found: GRB 260226A, fully automatic',
             'Automatic run from trigger time, position and data: 687 photons with P > 0.9 from 5 parent windows, 24 bins of at least 10, '
             'all detected; every bin prefers a power law.')
fig(S_auto, 'fig4', 0.6, 1.4, 7.0, 5.4)
stat(S_auto, 8.0, 1.6, 4.75, 1.45, '687 photons', 'with P > 0.9, from 5 parent windows')
stat(S_auto, 8.0, 3.25, 4.75, 1.45, '24 bins', '≥ 10 such photons each, all detected')
stat(S_auto, 8.0, 4.9, 4.75, 1.45, 'power law', 'preferred in every bin', big_color=NAVY)

S_dec = new('A steep early decay — and how much it depends on T0',
            'T0 at the GBM trigger: broken power law, alpha1 = 6.8 +- 0.5, break 34.8 +- 1.3 s, alpha2 = 1.54 +- 0.06 (Delta AIC 244). '
            'alpha1 falls from 9.2 to 1.7 over a -11 to +20 s shift of T0 and depends on the binning; alpha2 stays 1.25–1.8.')
fig(S_dec, 'fig5', 0.6, 1.35, 12.15, 4.6)
text(S_dec, 0.6, 6.05, 12.15, 0.8, [[('α₁ = 6.8 ± 0.5,  t_b = 34.8 s,  α₂ = 1.54 ± 0.06', {'bold': True}),
                                     ('   ·   α₁ swings from 9.2 to 1.7 as T0 moves; α₂ is robust (1.25–1.8)', {'color': GRAY})]], size=17)

S_exp = new('A systematic it found: 30-s spacecraft rows',
            'Windows shorter than one 30-s spacecraft-file row get their exposure wrong by up to 27% with either method; 1-s pointing '
            'data fix it to better than 1%.')
fig(S_exp, 'fig9', 0.6, 1.4, 7.6, 5.4)
stat(S_exp, 8.6, 1.6, 4.15, 1.6, 'up to 27%', 'exposure error in a 1.3-s window')
stat(S_exp, 8.6, 3.4, 4.15, 1.6, '< 1%', 'with 1-s pointing data', big_color=TEAL)
text(S_exp, 8.6, 5.2, 4.15, 1.4, 'Both exposure methods share it; the cadence of the spacecraft file is the cause.', size=15)

S_demo = new('Demo: one command, one burst', 'Real recording of bin/agenticlat run on GRB 260226A (nine windows). Replay with '
             'script -p talk/terminal_run_GRB260226A.script (add -d for no delays).', opt=True)
card(S_demo, 0.6, 1.6, 12.15, 3.5, fill=NAVY)
text(S_demo, 0.9, 1.75, 11.6, 3.2, [
    [('$ ', {'color': AMBER}), ('bin/agenticlat run --request examples/GRB260226A/request.json --out runs/demo', {'color': WHITE})],
    [('check-data  GRB 260226A  ->  OK', {'color': ICE})],
    [('prepare  GRB 260226A: 720 events after cuts; 9 of 9 windows have exposure', {'color': ICE})],
    [('BB2: ok  TS=1706.6  N=115  index=-2.96', {'color': ICE})],
    [('report: 9/9 windows, 9 detected, failed=none', {'color': ICE})],
    [('evolution: … BPL a1=9.69  a2=1.60  tb=31.1 s; preferred BPL', {'color': ICE})],
    [('localize: RA 41.870 Dec 7.751, 0.063 deg from the request position', {'color': ICE})]], size=17, font='Courier New')
text(S_demo, 0.6, 5.35, 12.15, 0.5, 'Replay: script -p talk/terminal_run_GRB260226A.script   (excerpt of the real output above)',
     size=14, color=GRAY, italic=True)

S_road = new('Roadmap', 'From the abstract: single-pulse Fermi GRBs, then multi-pulse bursts, the afterglow, multimessenger events and '
             'rapid response. The LAT agent runs beside them: every LAT GRB as a cluster job array, and the search for long soft LAT emission.')
steps = ['Single-pulse\nFermi GRBs', 'Multi-pulse\nGRBs', 'After-\nglow', 'Multi-\nmessenger', 'Rapid\nresponse']
for i, st in enumerate(steps):
    x = 0.6 + i * 2.47
    sh = S_road.shapes.add_shape(MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON, Inches(x), Inches(1.9), Inches(2.4), Inches(1.5))
    sh.fill.solid()
    sh.fill.fore_color.rgb = NAVY if i == 0 else (TEAL if i == 1 else MIST)
    sh.line.fill.background()
    tf = sh.text_frame
    tf.word_wrap = False
    tf.text = st
    for p in tf.paragraphs:
        p.alignment = PP_ALIGN.CENTER
        for r in p.runs:
            r.font.size, r.font.bold, r.font.name = Pt(14), True, BODY
            r.font.color.rgb = WHITE if i < 2 else NAVY
text(S_road, 0.6, 3.55, 12.15, 0.5, 'now  →  next  →  later', size=14, color=GRAY, italic=True)
card(S_road, 0.6, 4.35, 12.15, 2.2)
text(S_road, 0.85, 4.45, 11.7, 0.55, 'Alongside: the Fermi LAT Agent', size=20, color=NAVY, font=HEAD, bold=True)
bullets(S_road, 0.85, 5.05, 11.7, 1.5, [('Every LAT GRB:', 'catalog benchmark as a cluster job array'),
                                        ('Search:', 'long, soft LAT emission like GRB 260226A; short GRBs vs magnetar flares')], size=17)

S_take = prs.slides.add_slide(BLANK)
bg = S_take.background.fill
bg.solid()
bg.fore_color.rgb = NAVY
text(S_take, 0.9, 2.2, 11.5, 0.8, 'Take-home', size=24, color=AMBER, font=HEAD, bold=True)
text(S_take, 0.9, 3.0, 11.5, 2.0, '[Your take-home sentence]', size=36, color=WHITE, font=HEAD)
set_notes(S_take, 'Take-home: Vikas writes this sentence.')

# ── optional tags on reused HEAT slides ───────────────────────────────────────
for n in (11, 19, 22):
    tag_optional(orig[n - 1])
    set_notes(orig[n - 1], '', opt=True, prepend=True)

# ── final order (HEAT slides by number, new slides by object) ─────────────────
order = [orig[0], orig[1], orig[2], A3, A17, orig[8], orig[14], orig[9], orig[10], orig[16], orig[15], orig[18],
         orig[23], S_recall, orig[21], S_checks, S_hand, S_ban, S_rec, S_auto, S_dec, S_exp, S_demo, S_road, S_take]
sldIdLst = prs.slides._sldIdLst
id_of = {sl.slide_id: el for el, sl in zip(list(sldIdLst), list(prs.slides))}
keep_ids = [s.slide_id for s in order]
for el in list(sldIdLst):                          # drop HEAT slides not in the talk
    if el.id not in keep_ids:
        prs.part.drop_rel(el.rId)
        sldIdLst.remove(el)
for sid in keep_ids:                               # reorder
    el = id_of[sid]
    sldIdLst.remove(el)
    sldIdLst.append(el)
prs.save(OUT)
print(OUT, len(prs.slides), 'slides')
