"""SHA-256 binding of a stamped report, the producer/verifier rule, and the release.

The method is the PI's (report signer and rapid-check finalizer), written fresh for LATENT:
  - the signature binds bytes: the receipt <stem>.verify.json records the sha256 of the unstamped text the verifier
    read, of the machine record, of the draft PDF and of stamp.json; any later edit makes the state BROKEN;
  - the producer never signs its own report: the verifier must be a different party on a different AI platform;
  - a FAIL is never signed; there are no human rulings in LATENT (runs have no human gates), so a report whose stamp
    has a FAIL stays unstamped and its FAIL items go to the issues section;
  - the release text differs from the stamped text only at the four placeholder lines.
"""
import json
import re
from pathlib import Path

from . import latex as LX
from .render import PLACEHOLDERS
from .util import sha256, tex, utc_now, write_json

PLATFORMS = {
    'anthropic': {'claude', 'anthropic', 'opus', 'sonnet', 'haiku', 'fable'},
    'openai': {'codex', 'openai', 'gpt', 'chatgpt', 'o3', 'o4'},
    'google': {'gemini', 'google', 'bard'},
}


def _tokens(x):
    return {t for t in re.split(r'[^a-z0-9]+', str(x).casefold()) if t}


def platform_of(name):
    """The AI platform a party's name points to ('anthropic', 'openai', 'google'), or None."""
    toks = _tokens(name)
    for plat, words in PLATFORMS.items():
        if toks & words or any(t.startswith(w) for t in toks for w in words if len(w) > 2):
            return plat
    return None


def refuse_same_party(by, producer):
    """A reason to refuse, or None: the verifier must be another party on another AI platform."""
    by, producer = str(by).strip(), str(producer).strip()
    if len(by) < 3 or len(producer) < 3:
        return '--by and --producer must each name a real party'
    tb, tp = _tokens(by), _tokens(producer)
    overlap = len(tb & tp) / len(tb | tp)
    if overlap >= 0.5:
        return f'{by!r} and {producer!r} share {overlap:.0%} of their name tokens: not a different party'
    pb, pp = platform_of(by), platform_of(producer)
    if pb is None:
        return f'the verifier {by!r} names no AI platform; a stamp needs a named, different platform'
    if pb == pp:
        return f'the verifier ({by}) and the producer ({producer}) are on the same platform ({pb})'
    return None


def receipt_path(paths, stem):
    return paths.out / f'{stem}.verify.json'


def sign(paths, stem, rd, by, producer, summary, part_counts):
    """Write the receipt binding the stamped bytes. Refuses a FAIL, the same party, or bytes changed since the stamp."""
    why = refuse_same_party(by, producer)
    if why:
        raise PermissionError('REFUSED: ' + why)
    s = json.loads((rd / 'stamp.json').read_text())
    if s.get('verdict') != 'STAMPED' or summary['n_fail']:
        raise PermissionError(f'REFUSED: the stamp is {s.get("verdict")} with {summary["n_fail"]} FAIL; a FAIL is '
                              f'never signed')
    files = {'unstamped_tex': paths.out / f'{stem}.unstamped.tex', 'record_json': paths.out / f'{stem}.json',
             'draft_pdf': paths.out / f'{stem}_DRAFT.pdf'}
    vf = {str(Path(p).resolve() if Path(p).is_absolute() else (paths.run / p).resolve()): h
          for p, h in s['verified_files'].items()}
    for k, f in files.items():
        if vf.get(str(f.resolve())) != sha256(f):
            raise PermissionError(f'REFUSED: {f.name} is not the bytes the verifier stamped')
    rec = {'schema': 'latent-report-signature.v1', 'signed_utc': utc_now().isoformat(), 'verifier': by,
           'producer': producer, 'producer_excluded': True, 'verdict': 'STAMPED', 'summary': summary,
           'per_part': part_counts, 'stamp_round': rd.name,
           'signed_sha256': {k: sha256(f) for k, f in files.items()},
           'stamp_sha256': sha256(rd / 'stamp.json'), 'stamp_md_sha256': sha256(rd / 'STAMP.md'),
           'signature_covers': 'the unstamped text with its four placeholder lines, the machine record and the draft'}
    write_json(receipt_path(paths, stem), rec)
    return rec


def signature_state(paths, stem):
    """UNSIGNED, RECEIPT-UNREADABLE, BROKEN (<file> edited since signing), STAMP-CHANGED, or SIGNED by <verifier>."""
    rp = receipt_path(paths, stem)
    if not rp.exists():
        return 'UNSIGNED'
    try:
        r = json.loads(rp.read_text())
    except ValueError:
        return 'RECEIPT-UNREADABLE'
    names = {'unstamped_tex': f'{stem}.unstamped.tex', 'record_json': f'{stem}.json', 'draft_pdf': f'{stem}_DRAFT.pdf'}
    for k, name in names.items():
        f = paths.out / name
        if not f.exists() or sha256(f) != r['signed_sha256'].get(k):
            return f'BROKEN ({name} edited since signing)'
    rd = paths.out / 'stamp' / r['stamp_round']
    if not (rd / 'stamp.json').exists() or sha256(rd / 'stamp.json') != r['stamp_sha256']:
        return 'STAMP-CHANGED (stamp.json is not the one signed)'
    return f'SIGNED by {r["verifier"]}'


# ------------------------------------------------------------------------------------------------ release text
PART_TITLES = {'front': 'Front page and summary', 'request': 'Request and data check',
               'navigation': 'Navigation and good time', 'selection': 'Event selection and the field',
               'windows': 'Windows and binning', 'lightcurve': 'Light curve', 'photons': 'Photons, onset and duration',
               'localization': 'Position', 'decay': 'Flux decay', 'spectra': 'Spectral models',
               'soft': 'Soft-spectrum screen', 'issues': 'Issues and verification',
               'literature': 'Comparison with the literature', 'provenance': 'Provenance',
               'appendices': 'Appendices', 'closing': 'Closing summary', 'record and other': 'Record and other'}


def stamp_lines(stamp, summary, part_counts, rd, stem, paths, receipt, model_label, who_short='codex'):
    """The four lines that replace the placeholders, for a STAMPED or a REFUSED stamp."""
    n, p, w, f = summary['n_claims'], summary['n_pass'], summary['n_pass_with_note'], summary['n_fail']
    st = stamp.get('stamper') or {}
    rows = '\n'.join(f'{tex(PART_TITLES.get(k, k))} & {v["n_claims"]} & {v["n_pass"]} & {v["n_pass_with_note"]} & '
                     f'{v["n_fail"]} \\\\' for k, v in part_counts.items())
    table = ('\\begin{center}\\small\\begin{tabular}{@{}lrrrr@{}}\\toprule Section & Claims & PASS & PASS-WITH-NOTE & '
             'FAIL \\\\\\midrule\n' + rows + f'\n\\midrule Total & {n} & {p} & {w} & {f} \\\\\\bottomrule\\end{{tabular}}'
             '\\end{center}')
    rel = f'stamp/{rd.name}'
    stamped = (f'unstamped text \\texttt{{{sha256(paths.out / (stem + ".unstamped.tex"))[:16]}}}\\ldots, record '
               f'\\texttt{{{sha256(paths.out / (stem + ".json"))[:16]}}}\\ldots, draft PDF '
               f'\\texttt{{{sha256(paths.out / (stem + "_DRAFT.pdf"))[:16]}}}\\ldots')
    who = tex(f'{model_label}; {st.get("sandbox", "sandbox not stated")}' if isinstance(st, dict) else str(st))
    if f == 0:
        status = (f'\\textbf{{Independent stamp:}} {tex(who_short)} re-derived all {n} claims in this report with its own code '
                  f'({p} PASS, {w} PASS-WITH-NOTE, 0 FAIL); see Provenance (Section~\\ref{{sec:provenance}}).')
        issues = (f'The independent stamp ({tex(rel)}) found no failing claim; its {w} PASS-WITH-NOTE caveats are listed '
                  f'in \\texttt{{{tex(rel)}/STAMP.md}}.')
        prov = (f'\\noindent\\textbf{{Independent stamp.}} {who}; {tex(stamp.get("started_utc", ""))} to '
                f'{tex(stamp.get("finished_utc", ""))}. The verifier listed {n} claims (numbers, table cells, captions, '
                f'inputs, interpretations, figures and hashes) and re-derived each with its own code from the run\'s '
                f'files, not with the report\'s: {p} PASS, {w} PASS-WITH-NOTE, 0 FAIL. Stamped bytes: {stamped}; stamp '
                f'file \\texttt{{{tex(rel)}/stamp.json}} \\texttt{{{sha256(rd / "stamp.json")[:16]}}}\\ldots; '
                f'signature receipt \\texttt{{{tex(stem)}.verify.json}} (producer excluded: '
                f'{tex(receipt["producer"])}). This PDF differs from the stamped text only in the four stamp lines.')
        closing = ('\\noindent\\textbf{Verification stamp.} ' + status.replace('\\textbf{Independent stamp:} ', '')
                   + ' Claims by section:\n' + table)
    else:
        fails = [c for c in stamp['claims'] if c.get('verdict') == 'FAIL']
        status = (f'\\textbf{{UNSTAMPED:}} the independent stamp ({tex(rel)}) REFUSED this text: {f} of {n} claims FAIL '
                  f'(Section~\\ref{{sec:issues}}). Not for distribution.')
        items = '\n'.join(f'\\item \\texttt{{{tex(c["id"])}}} ({tex(c.get("location", ""))}): {tex(c.get("text", ""))}. '
                          f'{tex(c.get("note", ""))}' for c in fails[:60])
        issues = (f'\\textbf{{Independent stamp: REFUSED}} ({tex(rel)}, {f} FAIL of {n} claims). The failing claims, '
                  f'for the PI:\n\\begin{{enumerate}}\\small\n{items}\n\\end{{enumerate}}')
        prov = (f'\\noindent\\textbf{{Independent stamp: REFUSED.}} {who}; {p} PASS, {w} PASS-WITH-NOTE, {f} FAIL of {n} '
                f'claims. Stamped bytes: {stamped}. The report stays unstamped.')
        closing = '\\noindent\\textbf{Verification stamp: REFUSED.} Claims by section:\n' + table
    return dict(zip(PLACEHOLDERS, (status, issues, prov, closing)))


def fill(text, lines):
    """Replace each placeholder line (which must occur exactly once) by its stamp line."""
    out = text.split('\n')
    for ph, new in lines.items():
        idx = [i for i, l in enumerate(out) if l == ph]
        if len(idx) != 1:
            raise ValueError(f'placeholder {ph} occurs {len(idx)} times')
        out[idx[0]] = new.replace('\n', ' ')                 # one line for one line: the text keeps its line numbers
    return '\n'.join(out)


def differs_only_at_placeholders(unstamped, released, lines):
    """True when the released text, with each stamp line put back to its placeholder, is the unstamped text."""
    back = released.split('\n')
    u = unstamped.split('\n')
    if len(back) != len(u):
        return False
    rev = {v.replace('\n', ' '): k for k, v in lines.items()}
    return all(a == b or (b in rev and rev[b] == a) for a, b in zip(u, back))


def verifier_labels(call, model):
    """(label for the receipt, short name for the stamp line) of the platform that stamped a round."""
    if str(call.get('verifier', '')).startswith('external'):
        return f'ChatGPT (OpenAI, {model or "model not stated"})', 'ChatGPT (OpenAI)'
    if call.get('verifier') == 'gemini':                  # the model the call asked for, not the one the stamp reports
        return f'Gemini ({call["model"]}, through AGy)', 'gemini'
    return f'Codex ({model or call.get("model") or "model not stated"})', 'codex'


def stage_release(paths, n=None):
    from .cli import stem_of
    from .stamp import per_part, validate_round
    rec = json.loads((paths.out / 'record_data.json').read_text())
    stem = stem_of(rec['event'])
    bad, summary, rd = validate_round(paths, n)
    if rd is None or summary is None:
        print('release: REFUSED: no valid stamp round: ' + '; '.join(bad[:5]))
        return 2
    if bad:
        print(f'release: REFUSED: the stamp {rd.name} does not validate ({len(bad)} problem(s)); run --stage validate')
        return 2
    stamp = json.loads((rd / 'stamp.json').read_text())
    part_lines = json.loads((paths.out / 'part_lines.json').read_text())
    counts = per_part(stamp, part_lines, f'{stem}.unstamped.tex')
    call = json.loads((paths.out / 'verification' / f'{rd.name}_call.json').read_text()) \
        if (paths.out / 'verification' / f'{rd.name}_call.json').exists() else {}
    stamper = stamp.get('stamper')
    model = stamper.get('model') if isinstance(stamper, dict) else (str(stamper) if stamper else None)
    model_label, who_short = verifier_labels(call, model)
    by = f'report-part-verifier ({model_label})'
    from .stamp import PRODUCER
    unstamped = (paths.out / f'{stem}.unstamped.tex').read_text()
    if summary['n_fail'] == 0:
        try:
            receipt = sign(paths, stem, rd, by, PRODUCER, summary, counts)
        except PermissionError as exc:
            print(f'release: {exc}')
            return 2
        lines = stamp_lines(stamp, summary, counts, rd, stem, paths, receipt, model_label, who_short)
        out_name = f'{stem}.tex'
    else:
        lines = stamp_lines(stamp, summary, counts, rd, stem, paths, {'producer': PRODUCER}, model_label, who_short)
        out_name = f'{stem}_UNSTAMPED.tex'
    released = fill(unstamped, lines)
    if not differs_only_at_placeholders(unstamped, released, lines):
        print('release: REFUSED: the release text differs from the stamped text outside the stamp lines')
        return 1
    (paths.out / out_name).write_text(released)
    ok, log = LX.compile_pdf(paths.out / out_name)
    if not ok:
        print('release: pdflatex FAILED:\n' + log)
        return 1
    probs = LX.log_problems((paths.out / out_name).with_suffix('.log'))
    if probs:
        print('release: the rendered PDF lost content:\n  ' + '\n  '.join(probs))
        return 1
    pdf = (paths.out / out_name).with_suffix('.pdf')
    if summary['n_fail']:
        print(f'release: the stamp REFUSED ({summary["n_fail"]} FAIL); the report stays UNSTAMPED: {pdf}')
        return 1
    state = signature_state(paths, stem)
    rel = {'released_utc': utc_now().isoformat(), 'pdf': pdf.name, 'pdf_sha256': sha256(pdf),
           'tex_sha256': sha256(paths.out / out_name), 'stamp_round': rd.name,
           'stamp_sha256': sha256(rd / 'stamp.json'), 'receipt_sha256': sha256(receipt_path(paths, stem)),
           'signature_state': state, 'stamp_summary': summary, 'per_part': counts, 'pages': LX.pdf_pages(pdf)}
    write_json(paths.out / f'{stem}.release.json', rel)
    print(f'release: {pdf} ({rel["pages"]} pages); {state}; {summary["n_claims"]} claims, {summary["n_pass"]} PASS, '
          f'{summary["n_pass_with_note"]} PASS-WITH-NOTE, 0 FAIL')
    return 0
