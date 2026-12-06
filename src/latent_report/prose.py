"""Prose slots: the only free text of the report, written by the coding agent to a stated intent.

  scaffold(record) -> {'summary': {'findings': {intent, text}}, '<part>': {'<slot>': {intent, text}}}
  lint(record with prose merged) -> problems; [] means the prose may be rendered.

Lint rules: every slot is filled; the text is LaTeX-ready (balanced $, no bare _ % & # ^ outside math); and every number
in a slot is in that part's data (the summary may use any part's data), at the precision it is written, allowing the
unit changes MeV<->GeV, deg<->arcmin and fraction<->percent. A number that is not in the data is a defect: write it
into the data through the run's files, or leave it out.
"""
import json
import re
from pathlib import Path

from .util import finite


def scaffold(rec):
    out = {'summary': {k: dict(v) for k, v in rec['summary']['prose'].items()}}
    for p in rec['parts']:
        out[p['key']] = {k: dict(v) for k, v in p['prose'].items()}
    return out


def merge(rec, prose):
    """Copy the texts of a prose file into the record (intents must match the record's)."""
    bad = []
    for k, slots in prose.items():
        target = rec['summary']['prose'] if k == 'summary' else next((p['prose'] for p in rec['parts']
                                                                      if p['key'] == k), None)
        if target is None:
            bad.append(f'prose for unknown part {k!r}')
            continue
        for s, v in slots.items():
            if s not in target:
                bad.append(f'{k}/{s}: no such slot')
                continue
            if v.get('intent') != target[s]['intent']:
                bad.append(f'{k}/{s}: the intent was edited; intents are fixed by the renderer')
            target[s]['text'] = v.get('text', '')
    return bad


def add_missing(prose, rec):
    """Add to a prose file (in place) the slots of the record it lacks, with empty text, for example the slots of the
    literature part when the comparison was written after the prose. Returns their names, part/slot."""
    added = []
    for k, slots in scaffold(rec).items():
        have = prose.setdefault(k, {})
        for s, v in slots.items():
            if s not in have:
                have[s] = {'intent': v['intent'], 'text': ''}
                added.append(f'{k}/{s}')
    return added


def load(path):
    return json.loads(Path(path).read_text())


# ------------------------------------------------------------------------------------------------ number pool
def _pool(node, acc):
    if isinstance(node, bool) or node is None:
        return
    if isinstance(node, (int, float)):
        if finite(node):
            acc.append(float(node))
    elif isinstance(node, str):
        for m in re.finditer(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', node):
            try:
                acc.append(float(m.group(0)))
            except ValueError:
                pass
    elif isinstance(node, dict):
        for k, v in node.items():
            try:
                acc.append(float(k))
            except (TypeError, ValueError):
                pass
            _pool(v, acc)
    elif isinstance(node, (list, tuple)):
        for v in node:
            _pool(v, acc)


def part_pool(part):
    acc = []
    _pool({k: v['value'] for k, v in part.get('values', {}).items()}, acc)
    _pool({k: v['value'] for k, v in part.get('presentation', {}).items()}, acc)
    for t in part.get('tables', []):
        _pool(t.get('rows'), acc)
    return acc


SCALES = (1.0, -1.0, 1e-3, 1e3, 60.0, 1 / 60.0, 100.0, 0.01, 3600.0)


def prose_numbers(text):
    """(written string, value, decimals) for every number a reader sees in a LaTeX prose slot."""
    t = re.sub(r'\\(ref|label|cite\w*|eqref|pageref)\{[^}]*\}', ' ', text)
    t = re.sub(r'SHA-?256|sha256', ' ', t)
    t = re.sub(r'\(\s*([-+−]?\d+(?:\.\d+)?)\s*\\pm\s*(\d+(?:\.\d+)?)\s*\)\s*\\times\s*10\^\{?\s*([-+−]?\d+)\s*\}?',
               lambda m: f' {m.group(1)}e{m.group(3)} {m.group(2)}e{m.group(3)} ', t)
    t = re.sub(r'(\d+(?:\.\d+)?)\s*\\times\s*10\^\{?\s*([-+−]?\d+)\s*\}?', lambda m: f'{m.group(1)}e{m.group(2)}', t)
    t = re.sub(r'(?<=[A-Za-z])_\{[^}]*\}', ' ', t)
    t = re.sub(r'(?<=[A-Za-z])_[0-9A-Za-z]', ' ', t)
    t = re.sub(r'(?<=[A-Za-z])\^\{[^}]*\}', ' ', t)
    t = re.sub(r'(?<=[A-Za-z])\^[0-9A-Za-z]', ' ', t)
    t = re.sub(r'\\[A-Za-z]+', ' ', t)
    t = t.replace('−', '-').replace('{', ' ').replace('}', ' ').replace('$', ' ').replace('~', ' ')
    out = []
    for m in re.finditer(r'(?<![A-Za-z0-9.])[-+]?\d+(?:\.(\d+))?(?:[eE]([-+]?\d+))?', t):
        s = m.group(0)
        dec = len(m.group(1) or '')
        if m.group(2):
            dec = dec - int(m.group(2))
        try:
            out.append((s, float(s), dec))
        except ValueError:
            pass
    return out


def in_pool(value, dec, pool):
    tol = 0.5 * 10 ** (-dec) + 1e-9 * max(1.0, abs(value))
    for v in pool:
        for s in SCALES:
            if abs(v * s - value) <= tol:
                return True
    return False


# ------------------------------------------------------------------------------------------------ LaTeX
def latex_hazards(text):
    bad = []
    if len(re.findall(r'(?<!\\)\$', text)) % 2:
        bad.append('unbalanced $')
    body = re.sub(r'\$[^$]*\$', '', text)
    for c in '_%&#^':
        for m in re.finditer(r'(?<!\\)' + re.escape(c), body):
            bad.append(f'bare {c!r} outside math near {body[max(0, m.start() - 25):m.start() + 5]!r}')
    if re.search(r'\\\\(textbf|texttt|emph|ref)\b', body):
        bad.append('a doubled backslash before a macro (prints the macro name)')
    return bad


def lint(rec):
    problems = []
    all_pool = []
    for p in rec['parts']:
        all_pool += part_pool(p)
    _pool({k: v['value'] for k, v in rec['summary']['values'].items()}, all_pool)
    slots = [('summary', s, v, all_pool) for s, v in rec['summary']['prose'].items()]
    for p in rec['parts']:
        pool = part_pool(p)
        slots += [(p['key'], s, v, pool) for s, v in p['prose'].items()]
    for key, slot, v, pool in slots:
        text = (v.get('text') or '').strip()
        if not text:
            problems.append(f'{key}/{slot}: empty (intent: {v["intent"]})')
            continue
        for h in latex_hazards(text):
            problems.append(f'{key}/{slot}: {h}')
        for s, x, dec in prose_numbers(text):
            if not in_pool(x, dec, pool):
                problems.append(f'{key}/{slot}: the number {s} is not in the data of this part')
    return problems
