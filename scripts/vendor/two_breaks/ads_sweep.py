# LATENT copy of the PI's earlier code (PI rule: port by import or byte copy, never re-type; PI, 6 Dec 2026:
# vendor before the public release).
# SOURCE: the Two_Breaks harness, dev/ads_sweep.py; copied 6 Dec 2026.
# SOURCE MD5: aa05d53b67e62512c744a4afb3546398 (SHA256 221190c0137c757b9c525252851facdfe0b516bd94acb8db25f086c074900d79)
# Everything below this header is the whole source, byte for byte (MD5 aa05d53b67e62512c744a4afb3546398); no line is changed and none
# names a string of notes/release_forbidden.txt. Used by scripts/literature_collect.py: the ADS token lookup, the known-bibcode probe and the full-text query (token(), query()).
#!/usr/bin/env python3
"""Step 0a/0b — the ADS footprint for one burst, with every query's hit count recorded.

Listed as a missing tool at the bn200227306 open: the ADS sweep had no producer and
was run by hand. T12 binds it — every query records its HIT COUNT and its FIRST HIT,
and a count that is implausibly large, or whose first hit is a different object, is a
FAILED query and not a finding. T1 binds the screening: a digit-collision form such as
a bare YYMMDDfff can return papers about a different burst entirely.

The token is probed before any form is run, because a 401 and a zero look identical in
a summary table.

  python3 dev/ads_sweep.py --trig bn200227306 --forms "GRB 200227A,200227A,bn200227306,200227306,604480813"
  python3 dev/ads_sweep.py --trig bn200227306 --forms ... --out results/gcn/bn200227306/bn200227306_ads.json
"""
from __future__ import annotations
import argparse, json, os, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.adsabs.harvard.edu/v1/search/query"
ENVS = [Path.home() / "Desktop/Projects/FXTs/.env", Path.home() / ".ads/dev_key"]


def token():
    if os.environ.get("ADS_DEV_KEY"):
        return os.environ["ADS_DEV_KEY"].strip()
    for p in ENVS:
        if not p.exists():
            continue
        txt = p.read_text()
        if "ADS_DEV_KEY" in txt:
            for line in txt.splitlines():
                if line.strip().startswith("ADS_DEV_KEY"):
                    return line.split("=", 1)[1].strip().strip("'\"")
        else:
            return txt.strip()
    sys.exit("no ADS token: set ADS_DEV_KEY or provide ~/Desktop/Projects/FXTs/.env")


def query(tok, q, rows=50):
    url = f"{API}?q={urllib.parse.quote(q)}&fl=bibcode,title,year,property,doctype&rows={rows}&sort=date+desc"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read().decode())
    resp = d.get("response", {})
    return resp.get("numFound", 0), resp.get("docs", [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trig", required=True)
    ap.add_argument("--forms", required=True, help="comma-separated identity forms")
    ap.add_argument("--out")
    ap.add_argument("--rows", type=int, default=50)
    a = ap.parse_args()
    tok = token()

    # T12 probe: prove the channel answers before trusting any zero it returns
    n, _ = query(tok, "identifier:2019ApJ...886...20Y", rows=1)
    probe_ok = n == 1
    print(f"token probe: {'OK' if probe_ok else 'FAILED'} (control query returned {n}, expected 1)")
    if not probe_ok:
        sys.exit("ADS channel unverified; a zero from it would be meaningless")

    rows, seen = [], {}
    for form in [f.strip() for f in a.forms.split(",") if f.strip()]:
        q = f'full:"{form}"'
        try:
            total, docs = query(tok, q, rows=a.rows)
        except Exception as e:
            rows.append({"form": form, "query": q, "hits": None, "error": str(e)})
            print(f"  {form:20s} ERROR {e}")
            continue
        ref = sum(1 for d in docs if "REFEREED" in (d.get("property") or []))
        first = docs[0] if docs else None
        rows.append({
            "form": form, "query": q, "hits": total,
            "refereed_in_sample": ref, "sampled": len(docs),
            "first_hit": {"bibcode": first["bibcode"],
                          "title": (first.get("title") or [""])[0],
                          "year": first.get("year")} if first else None,
            "docs": [{"bibcode": d["bibcode"], "title": (d.get("title") or [""])[0],
                      "year": d.get("year"),
                      "refereed": "REFEREED" in (d.get("property") or []),
                      "doctype": d.get("doctype"),
                      "property": d.get("property") or []} for d in docs],
        })
        for d in docs:
            seen[d["bibcode"]] = (d.get("title") or [""])[0]
        ft = first["bibcode"] if first else "-"
        print(f"  {form:20s} -> {total:5d}   first: {ft}")

    union = sorted(seen)
    out = {"trigger": a.trig, "channel": "ADS full-text", "token_probe": "OK",
           "forms": rows, "union_bibcodes": union, "union_count": len(union)}
    print(f"\nunion across forms (sampled): {len(union)} distinct works")
    for b in union:
        print(f"    {b}  {seen[b][:78]}")
    print("\nT1: screen every hit against THIS burst's identity before counting it as ours.")
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=2) + "\n")
        print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
