# LATENT copy of the PI's earlier code (PI rule: port by import or byte copy, never re-type; PI, 6 Dec 2026:
# vendor before the public release).
# SOURCE: the Two_Breaks harness, dev/recall_skills.py; copied 6 Dec 2026.
# SOURCE MD5: 2e68e3010d2f08410001ba239be7ab91 (SHA256 c5cf1142553933aaa2b1016e6c20a6e534ce05528bf296c4e801f4036e5e9e69)
# Everything below this header is the whole source, byte for byte (MD5 2e68e3010d2f08410001ba239be7ab91); no line is changed and none
# names a string of notes/release_forbidden.txt. Used by scripts/ask_pi_log.py: the term-weighted search (search(), toks()), with SOURCES and ROOT set by the caller.
#!/usr/bin/env python3
"""dev/recall_skills.py -- ask the RECORD before asking the PI.

PI, 2026-09-18: "you can ask me one by one but then we have to find a way that we don't repeat ...
maybe you have to use RAG or regex to retrieve something I had already said". This is the regex
half, and it is deliberately not an embedding index: the rulings already live as named, one-ruling
files (the memory feedback_*.md) and as dated PI paragraphs in the freeze notes and the guides, so
a term-weighted grep over those UNITS returns the ruling with its file:line, which an agent can
open and quote. A chunk from a vector store carries no line to cite.

    python3 dev/recall_skills.py "widen the effective area bound"        # top hits, human form
    python3 dev/recall_skills.py "figures per page" --json               # for agents
    python3 dev/recall_skills.py "..." --all                            # paragraphs without a PI marker too

Protocol (BurstWalkthrough.md, ASK ONCE): a question to the PI carries this tool's output -- either
the ruling that already answers it (then it is applied and cited, not asked) or the statement that
N units were searched and none answers it.
"""
import argparse, glob, json, math, os, re, sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEM = os.path.expanduser('~/.claude/projects/-Users-salim-Desktop-Projects-SingleRest-Two-Breaks/memory')
SOURCES = [  # (directory, glob, unit) -- 'file' = one ruling per file; 'para' = blank-line paragraphs
    (MEM, 'feedback_*.md', 'file'), (MEM, 'user_*.md', 'file'), (MEM, 'project_*.md', 'para'),
    (os.path.join(ROOT, 'notes'), 'SESSION_FREEZE_*.md', 'para'),
    (os.path.join(ROOT, 'notes'), 'frozen_*/RESUME.md', 'para'),
    (os.path.join(ROOT, 'dev', 'ai_guides'), '*.md', 'para'),
    (ROOT, 'AGENTS.md', 'para'), (ROOT, 'BACKGROUND_SELECTION_PROCESS.md', 'para'),
    (os.path.join(ROOT, '.claude', 'agents'), '*.md', 'para'),
]
PI_MARK = re.compile(r'\b(PI|Vikas|ruling|RULING|verbatim|approved|APPROVED|rejected|never|NEVER|always|must|MUST|decision|DECISION)\b')
STOP = set('the a an of to in on for and or is are was were be by with as at it its this that from we you i he his our '
           'not no do does did which what when how than then so if but can will would should may into per any all one'.split())


def toks(s):
    return [t[:-1] if (t.endswith('s') and len(t) > 4) else t
            for t in re.findall(r'[a-z0-9]+', s.lower()) if t not in STOP and len(t) > 1]


def units(all_paras=False):
    for d, pat, mode in SOURCES:
        for f in sorted(glob.glob(os.path.join(d, pat))):
            try:
                text = open(f, encoding='utf-8', errors='ignore').read()
            except OSError:
                continue
            if mode == 'file':
                yield f, 1, text
                continue
            line = 1
            for para in re.split(r'\n\s*\n', text):
                if para.strip() and (all_paras or PI_MARK.search(para)):
                    yield f, line, para
                line += para.count('\n') + 2


def search(query, top=8, all_paras=False):
    q = toks(query)
    docs = list(units(all_paras))
    N = max(len(docs), 1)
    tfs = [Counter(toks(t)) for _, _, t in docs]
    df = Counter()
    for tf in tfs:
        df.update(set(tf))
    avg = (sum(sum(tf.values()) for tf in tfs) / N) or 1.0
    hits = []
    for (f, line, text), tf in zip(docs, tfs):
        L = sum(tf.values()) or 1
        s, matched = 0.0, []
        for t in set(q):
            if t in tf:
                idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * L / avg))
                matched.append(t)
        if s > 0:
            # the snippet: the line of the unit carrying most query terms, with its neighbours
            lines = text.split('\n')
            best = max(range(len(lines)), key=lambda i: sum(1 for t in matched if t in ' '.join(toks(lines[i]))))
            snip = ' '.join(l.strip() for l in lines[max(0, best - 1):best + 2])
            hits.append(dict(score=round(s, 3), file=os.path.relpath(f, ROOT) if f.startswith(ROOT) else f,
                             line=line + best, matched=sorted(matched), snippet=snip[:360]))
    hits.sort(key=lambda h: (-h['score'], h['file']))
    return N, hits[:top]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('query')
    ap.add_argument('--top', type=int, default=8)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--all', action='store_true', help='include paragraphs that carry no PI marker')
    a = ap.parse_args()
    n, hits = search(a.query, a.top, a.all)
    if a.json:
        print(json.dumps(dict(query=a.query, units_searched=n, hits=hits), indent=1, ensure_ascii=False)); return
    print('recall_skills: %d units searched for %r' % (n, a.query))
    if not hits:
        print('  NO HIT -- nothing on the record answers this; it may be asked, and the answer must be recorded.'); return
    for i, h in enumerate(hits, 1):
        print('%2d. [%.2f] %s:%d  (%s)\n    %s' % (i, h['score'], h['file'], h['line'], ', '.join(h['matched']), h['snippet']))


if __name__ == '__main__':
    main()
