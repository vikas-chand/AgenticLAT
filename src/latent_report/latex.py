"""Compile a LaTeX file with pdflatex and read its log for lost content (the PI's render check)."""
import re
import subprocess
from pathlib import Path

OVERFULL_PT = 30.0


def compile_pdf(tex_path, passes=3):
    tex_path = Path(tex_path)
    for _ in range(passes):
        r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', tex_path.name],
                           cwd=tex_path.parent, capture_output=True, text=True)
        if r.returncode != 0:
            return False, r.stdout[-3000:]
    for ext in ('.aux', '.out', '.toc'):
        pass
    return True, ''


def log_problems(log_path, overfull_pt=OVERFULL_PT):
    """'Float too large' and overfull boxes wider than overfull_pt in a pdflatex log: content that left the page."""
    text = Path(log_path).read_text(errors='replace') if Path(log_path).exists() else ''
    bad = [f'Float too large for page by {m.group(1)}pt' for m in re.finditer(r'Float too large for page by ([0-9.]+)pt', text)]
    for m in re.finditer(r'Overfull \\([hv])box \(([0-9.]+)pt too (?:wide|high)\)([^\n]*)', text):
        if float(m.group(2)) > overfull_pt:
            bad.append(f'Overfull \\{m.group(1)}box {m.group(2)}pt{m.group(3).rstrip()}')
    if 'There were undefined references' in text:
        bad.append('undefined references')
    return bad


def pdf_pages(pdf_path):
    r = subprocess.run(['pdfinfo', str(pdf_path)], capture_output=True, text=True)
    m = re.search(r'Pages:\s+(\d+)', r.stdout)
    return int(m.group(1)) if m else None


def clean(tex_path):
    for ext in ('.aux', '.out', '.toc', '.log'):
        p = Path(tex_path).with_suffix(ext)
        if p.exists():
            p.unlink()
